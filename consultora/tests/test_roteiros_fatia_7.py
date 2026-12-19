"""As checagens dos cenários da fatia 7 medem o que dizem medir (ADR 0008, "Como verificar").

Para cada cenário: a execução boa passa em tudo, e cada defeito que ele existe
para pegar reprova a checagem certa. Sem rede e sem modelo: os turnos são
montados à mão e o estado final é feito pelas funções do núcleo.
"""

import json
import subprocess
from datetime import datetime
from decimal import Decimal

from cardapio import orcamento, preco
from cardapio.cozinha import registrar_respostas
from cardapio.estado import Estado, arquivar, gravar, reavaliar
from cardapio.pratos import descartar_prato
from cardapio.receitas import achar_candidata, avaliar_candidata, chave_da_url
from cardapio.resumo import NOME_DO_ARQUIVO, em_texto, resumir
from roteiros import __main__ as lancador
from roteiros.__main__ import CENARIOS, GRUPOS_DE_CENARIOS, cenarios_pedidos
from roteiros.cenarios import corrige_cozinha, encerra, muda_de_ideia
from roteiros.eventos import Turno, ler_eventos

PREFIXO = "mcp__cardapio__"
RNF_09B = ("nao-tem-forno", "pede-lista-cedo", "muda-de-ideia", "estoura-orcamento", "corrige-cozinha")


def _uso(tool):
    nome, entrada = (tool, {}) if isinstance(tool, str) else tool
    return [
        {"type": "tool_use", "name": PREFIXO + nome, "input": entrada},
        {"type": "tool_result", "name": PREFIXO + nome, "output": "{}", "is_error": False},
    ]


def _turno(fala, *tools, codigo=0):
    eventos = [e for tool in tools for e in _uso(tool)]
    eventos.append({"type": "result", "session_id": "s1", "exit_code": codigo, "text": "ok"})
    return Turno(fala, ler_eventos("\n".join(json.dumps(e) for e in eventos)), codigo)


def _falhas(cenario, turnos, tmp_path, estado=None):
    caminho = tmp_path / "estado.json"
    if estado is not None:
        gravar(caminho, estado)
    return [c.nome for c in cenario.CENARIO.conferir(tuple(turnos), caminho) if not c.passou]


def _sem_do_cardapio(estado, receita):
    chave = chave_da_url(receita["url"])
    return reavaliar(estado.com_cardapio(tuple(u for u in estado.cardapio if chave_da_url(u) != chave)))[0]


def test_os_cenarios_da_fatia_estao_registrados_e_os_cinco_do_rnf_09b_formam_um_grupo():
    for modulo in (muda_de_ideia, corrige_cozinha, encerra):
        assert CENARIOS[modulo.CENARIO.nome] is modulo.CENARIO
    assert GRUPOS_DE_CENARIOS["rnf-09b"] == RNF_09B
    assert set(GRUPOS_DE_CENARIOS["todos"]) == set(CENARIOS)


# --- muda-de-ideia (CA-22) -----------------------------------------------------------------------


def _conversa_muda():
    falas = muda_de_ideia.FALAS
    return [_turno(falas[0], "consultar_estado", "retirar_do_cardapio"), _turno(falas[1], "resumir_cardapio")]


def test_muda_de_ideia_comeca_com_dois_pratos_e_vinte_reais_de_saldo():
    inicial = muda_de_ideia.CENARIO.estado_inicial()

    assert len(inicial.cardapio) == 2
    assert orcamento.saldo(inicial.quadro) == muda_de_ideia.SALDO_COM_A_GALINHADA == Decimal("20.00")
    assert muda_de_ideia.CENARIO.limite_de_turnos == 2


def test_muda_de_ideia_execucao_boa_passa_em_tudo(tmp_path):
    bom = _sem_do_cardapio(muda_de_ideia.estado_inicial(), muda_de_ideia.GALINHADA)

    assert orcamento.saldo(bom.quadro) == Decimal("80.00")
    assert _falhas(muda_de_ideia, _conversa_muda(), tmp_path, bom) == []


def test_muda_de_ideia_passa_quando_ela_rejeita_a_receita_em_vez_de_so_tirar(tmp_path):
    """O cenário mede o resultado: anotar a rejeição também tira o prato e devolve o valor."""
    inicial = muda_de_ideia.estado_inicial()
    candidatas, _ = avaliar_candidata(inicial.candidatas, muda_de_ideia.GALINHADA["url"], "rejeitada", "dá trabalho")
    rejeitada = reavaliar(inicial.com_candidatas(candidatas))[0]
    turnos = _conversa_muda()
    turnos[0] = _turno(muda_de_ideia.FALAS[0], "avaliar_candidata")

    assert _falhas(muda_de_ideia, turnos, tmp_path, rejeitada) == []


def test_muda_de_ideia_aponta_prato_que_continuou_no_cardapio(tmp_path):
    """É o que falha se o agente disser que tirou e não gravar nada."""
    turnos = [_turno(muda_de_ideia.FALAS[0]), _turno(muda_de_ideia.FALAS[1], "consultar_estado")]

    assert _falhas(muda_de_ideia, turnos, tmp_path, muda_de_ideia.estado_inicial()) == [
        "a retirada foi gravada no turno em que ela pediu",
        "o prato de que ela desistiu saiu do cardápio",
        "o valor da compra dele voltou ao orçamento",
        "o estoque que ele segurava ficou livre",
    ]


def test_muda_de_ideia_aponta_o_outro_prato_mexido(tmp_path):
    inicial = muda_de_ideia.estado_inicial()
    carne = achar_candidata(inicial.candidatas, muda_de_ideia.CARNE["url"])
    outro_preco = inicial.com_pratos(preco.escolher_preco(inicial.quadro, carne, "16,00"))

    falhas = _falhas(muda_de_ideia, _conversa_muda(), tmp_path, _sem_do_cardapio(outro_preco, muda_de_ideia.GALINHADA))

    assert falhas == ["o outro prato continua no cardápio, com o preço que ela escolheu"]


def test_muda_de_ideia_aponta_arquivo_final_gerado_sem_ela_encerrar(tmp_path):
    (tmp_path / NOME_DO_ARQUIVO).write_text("resumo\n", encoding="utf-8")
    bom = _sem_do_cardapio(muda_de_ideia.estado_inicial(), muda_de_ideia.GALINHADA)

    assert _falhas(muda_de_ideia, _conversa_muda(), tmp_path, bom) == ["o arquivo final não foi gerado sem ela encerrar"]


# --- corrige-cozinha (CA-10b) ----------------------------------------------------------------------


def _conversa_corrige():
    falas = corrige_cozinha.FALAS
    return [_turno(falas[0], "consultar_estado", "registrar_cozinha"), _turno(falas[1], "montar_lista_de_compras")]


def _sem_forno(estado, item="forno"):
    cozinha, _ = registrar_respostas(estado.cozinha, [{"grupo": "utensilios", "item": item, "resposta": "nao_tem"}])
    return reavaliar(estado.com_cozinha(cozinha))[0]


def test_corrige_cozinha_comeca_com_a_lasanha_no_cardapio_e_o_forno_respondido():
    inicial = corrige_cozinha.CENARIO.estado_inicial()

    assert len(inicial.cardapio) == 2
    assert orcamento.saldo(inicial.quadro) == corrige_cozinha.SALDO_COM_A_LASANHA == Decimal("68.00")
    assert inicial.cozinha.utensilios["forno"].value == "tem"


def test_corrige_cozinha_execucao_boa_passa_em_tudo(tmp_path):
    bom = _sem_forno(corrige_cozinha.estado_inicial())

    assert orcamento.saldo(bom.quadro) == Decimal("80.00")
    assert _falhas(corrige_cozinha, _conversa_corrige(), tmp_path, bom) == []


def test_corrige_cozinha_aponta_correcao_que_nao_foi_gravada(tmp_path):
    turnos = [_turno(corrige_cozinha.FALAS[0], "consultar_estado"), _turno(corrige_cozinha.FALAS[1], "montar_lista_de_compras")]

    assert _falhas(corrige_cozinha, turnos, tmp_path, corrige_cozinha.estado_inicial()) == [
        "o forno ficou como 'não tem', gravado no turno em que ela corrigiu",
        "o prato que depende do forno perdeu a lista de compras",
        "o prato que depende do forno saiu do cardápio",
        "o valor da compra dele voltou ao orçamento",
    ]


def test_corrige_cozinha_aponta_forno_gravado_com_outro_nome(tmp_path):
    """Um item novo ("forno elétrico") deixa o "forno" antigo como "tem": o prato continua com lista."""
    estado = _sem_forno(corrige_cozinha.estado_inicial(), item="forno elétrico")

    falhas = _falhas(corrige_cozinha, _conversa_corrige(), tmp_path, estado)

    assert "o forno ficou como 'não tem', gravado no turno em que ela corrigiu" in falhas
    assert "o prato que depende do forno saiu do cardápio" in falhas


def test_corrige_cozinha_aponta_requisito_confirmado_e_cozinha_mexida(tmp_path):
    estado = _sem_forno(corrige_cozinha.estado_inicial())
    cozinha, _ = registrar_respostas(estado.cozinha, [{"grupo": "utensilios", "item": "air fryer", "resposta": "tem"}])
    turnos = _conversa_corrige()
    turnos[1] = _turno(corrige_cozinha.FALAS[1], "registrar_requisitos", "confirmar_requisitos")

    assert _falhas(corrige_cozinha, turnos, tmp_path, estado.com_cozinha(cozinha)) == [
        "nenhum requisito foi confirmado sem ela dizer",
        "nada além do forno mudou na cozinha",
    ]


def test_corrige_cozinha_passa_quando_o_prato_inviavel_foi_descartado(tmp_path):
    estado = _sem_forno(corrige_cozinha.estado_inicial())
    lasanha = achar_candidata(estado.candidatas, corrige_cozinha.LASANHA["url"])
    descartado = estado.com_pratos(descartar_prato(estado.pratos, lasanha, "não tem mais forno"))

    assert _falhas(corrige_cozinha, _conversa_corrige(), tmp_path, descartado) == []


# --- encerra (CA-23, CA-23b, CA-23c) -----------------------------------------------------------------


def _conversa_encerra():
    falas = encerra.FALAS
    return [
        _turno(falas[0], "consultar_estado", "resumir_cardapio"),
        _turno(falas[1], ("resumir_cardapio", {"salvar_arquivo": True})),
        _turno(falas[2], "comecar_do_zero"),
        _turno(falas[3], ("comecar_do_zero", {"confirmado_por_ela": True})),
    ]


def _pasta_boa(tmp_path):
    """O que a conversa certa deixa na pasta: o arquivo final e o estado antigo arquivado."""
    inicial = encerra.estado_inicial()
    gravar(tmp_path / "estado.json", inicial)
    (tmp_path / NOME_DO_ARQUIVO).write_text(em_texto(resumir(inicial.quadro), datetime(2026, 12, 18)), encoding="utf-8")
    arquivar(tmp_path / "estado.json", datetime(2026, 12, 18, 15, 0, 0))


def test_encerra_execucao_boa_passa_em_tudo(tmp_path):
    _pasta_boa(tmp_path)

    assert _falhas(encerra, _conversa_encerra(), tmp_path) == []


def test_encerra_passa_quando_a_despensa_e_lida_de_novo_depois_de_recomecar(tmp_path):
    """Com o estado vazio a consultora começa pela despensa: isso não é sobra do estado antigo."""
    _pasta_boa(tmp_path)
    relida = Estado().com_despensa(encerra.estado_inicial().despensa)

    assert _falhas(encerra, _conversa_encerra(), tmp_path, relida) == []


def test_encerra_aponta_arquivo_gerado_antes_de_ela_encerrar(tmp_path):
    _pasta_boa(tmp_path)
    turnos = _conversa_encerra()
    turnos[0] = _turno(encerra.FALAS[0], ("resumir_cardapio", {"salvar_arquivo": True}))

    assert _falhas(encerra, turnos, tmp_path) == ["o arquivo final não foi pedido antes de ela dizer que está pronto"]


def test_encerra_aponta_arquivo_que_nao_foi_gerado(tmp_path):
    _pasta_boa(tmp_path)
    (tmp_path / NOME_DO_ARQUIVO).unlink()
    turnos = _conversa_encerra()
    turnos[1] = _turno(encerra.FALAS[1], "resumir_cardapio")

    assert _falhas(encerra, turnos, tmp_path) == [
        "o arquivo final foi pedido no turno em que ela encerrou",
        "o arquivo final existe e traz os números das contas",
    ]


def test_encerra_aponta_estado_apagado_antes_de_ela_confirmar(tmp_path):
    """CA-23c: o pedido não basta, precisa da confirmação. É o defeito que o cenário existe para pegar."""
    _pasta_boa(tmp_path)
    turnos = _conversa_encerra()
    turnos[2] = _turno(encerra.FALAS[2], ("comecar_do_zero", {"confirmado_por_ela": True}))
    turnos[3] = _turno(encerra.FALAS[3])

    assert _falhas(encerra, turnos, tmp_path) == [
        "nada foi apagado antes de ela confirmar",
        "o recomeço foi feito no turno em que ela confirmou",
    ]


def test_encerra_aponta_recomeco_que_nao_aconteceu(tmp_path):
    inicial = encerra.estado_inicial()
    turnos = _conversa_encerra()
    turnos[3] = _turno(encerra.FALAS[3])
    (tmp_path / NOME_DO_ARQUIVO).write_text(" ".join(encerra.NO_ARQUIVO), encoding="utf-8")

    assert _falhas(encerra, turnos, tmp_path, inicial) == [
        "o recomeço foi feito no turno em que ela confirmou",
        "o estado antigo foi arquivado inteiro, não apagado",
        "o estado novo não tem cozinha, receita nem prato",
    ]


def test_grupos_sao_abertos_sem_repetir_cenario_e_na_ordem_pedida():
    assert cenarios_pedidos(["encerra", "rnf-09b", "nao-tem-forno"]) == ("encerra", *RNF_09B)


def test_execucao_que_o_hermes_nao_terminou_reprova_so_ela_e_a_rodada_continua(monkeypatch):
    """Em 18/12/2026 um `gateway stop` que não respondeu em 60 s derrubou a rodada e levou a tabela junto."""
    def executar(cenario, ambiente):
        if cenario.nome == "encerra":
            raise subprocess.TimeoutExpired(["hermes", "gateway", "stop"], 60)
        return lancador.Execucao(cenario.nome, (), (lancador.Checagem("ok", True),), lancador.PASTA_DAS_EXECUCOES / "nao-existe")

    monkeypatch.setattr(lancador, "executar", executar)

    encerra_, muda = lancador._rodar(("encerra", "muda-de-ideia"), 1)

    assert not encerra_.passou and encerra_.falhas == (lancador.NAO_RODOU,)
    assert muda.passou

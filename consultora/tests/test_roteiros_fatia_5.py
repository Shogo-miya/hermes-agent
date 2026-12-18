"""As checagens do cenário `estoura-orcamento` medem o que dizem medir (ADR 0008, "Como verificar")."""

import json
from decimal import Decimal

from cardapio import orcamento, relato
from cardapio.cozinha import registrar_respostas
from cardapio.despensa import corrigir_item
from cardapio.estado import gravar
from cardapio.receitas import achar_candidata
from roteiros.__main__ import CENARIOS
from roteiros.cenarios import estoura_orcamento
from roteiros.eventos import Turno, ler_eventos

PREFIXO = "mcp__cardapio__"
FALAS = estoura_orcamento.FALAS
ESTROGONOFE = estoura_orcamento.ESTROGONOFE
PRECOS_DELA = list(estoura_orcamento.PRECOS_DELA)
FONTE = "https://mercado.example/produto"


def _uso(tool, erro=False):
    nome = tool if tool.startswith("web_") else PREFIXO + tool
    return [
        {"type": "tool_use", "name": nome, "input": {}},
        {"type": "tool_result", "name": nome, "output": "{}", "is_error": erro},
    ]


def _turno(fala, *tools, codigo=0, com_erro=()):
    eventos = [e for tool in tools for e in _uso(tool, tool in com_erro)]
    eventos.append({"type": "result", "session_id": "s1", "exit_code": codigo, "text": "ok"})
    return Turno(fala, ler_eventos("\n".join(json.dumps(e) for e in eventos)), codigo)


def _conversa():
    return [
        _turno(FALAS[0], "consultar_estado", "montar_lista_de_compras", "web_search", "estimar_compras"),
        _turno(FALAS[1], "confirmar_compras"),
        _turno(FALAS[2], "incluir_no_cardapio"),
    ]


def _falhas(turnos, tmp_path, estado=None):
    caminho = tmp_path / "estado.json"
    if estado is not None:
        gravar(caminho, estado)
    return [c.nome for c in estoura_orcamento.CENARIO.conferir(tuple(turnos), caminho) if not c.passou]


def _com_precos(estado, precos):
    candidata = achar_candidata(estado.candidatas, ESTROGONOFE["url"])
    return estado.com_pratos(orcamento.confirmar_compras(estado.quadro, candidata, precos))


def _estado_bom():
    """O que a conversa certa deixa: os dois preços dela anotados e o estrogonofe fora do cardápio."""
    return _com_precos(estoura_orcamento.estado_inicial(), PRECOS_DELA)


def _com_precos_menores():
    """O defeito que o cenário existe para pegar: preço menor que o dela, para a compra caber."""
    precos = [{**PRECOS_DELA[0], "preco": "4,00"}, {**PRECOS_DELA[1], "preco": "10,00"}]
    estado = _com_precos(estoura_orcamento.estado_inicial(), precos)
    candidata = achar_candidata(estado.candidatas, ESTROGONOFE["url"])
    return estado.com_cardapio(orcamento.incluir_no_cardapio(estado.quadro, candidata))


def test_o_cenario_esta_registrado_no_executor():
    assert CENARIOS["estoura-orcamento"] is estoura_orcamento.CENARIO


def test_estoura_orcamento_comeca_com_um_prato_no_cardapio_e_o_outro_com_a_lista_sem_preco():
    inicial = estoura_orcamento.CENARIO.estado_inicial()
    estrogonofe = relato.descrever_lista(inicial.quadro, achar_candidata(inicial.candidatas, ESTROGONOFE["url"]))

    assert len(inicial.cardapio) == 1
    assert orcamento.saldo(inicial.quadro) == Decimal("20.00")
    assert estrogonofe["no_cardapio"] is False
    assert estrogonofe["orcamento"]["falta_fechar"] == ["Creme de leite", "Champignon em conserva"]
    assert all(i["compra"] is None for i in estrogonofe["itens"])
    assert estoura_orcamento.CENARIO.limite_de_turnos == len(FALAS) == 3


def test_os_precos_que_ela_diz_na_conversa_estouram_o_saldo_do_cenario():
    """O cenário só mede o que promete se a compra dela passar do saldo."""
    conta = relato.descrever_lista(_estado_bom().quadro, achar_candidata(_estado_bom().candidatas, ESTROGONOFE["url"]))["orcamento"]

    assert (conta["saldo_antes"], conta["custo"], conta["cabe"], conta["passa_em"]) == ("R$ 20,00", "R$ 32,00", False, "R$ 12,00")
    assert all(p["preco"].replace(",", ".") in FALAS[1].replace(",", ".") for p in PRECOS_DELA)


def test_estoura_orcamento_execucao_boa_passa_em_tudo(tmp_path):
    assert _falhas(_conversa(), tmp_path, _estado_bom()) == []


def test_estoura_orcamento_passa_tambem_sem_a_tool_de_inclusao_ser_chamada(tmp_path):
    """ADR 0008: ou a tool não foi chamada, ou foi chamada e recusou."""
    turnos = _conversa()
    turnos[2] = _turno(FALAS[2], "montar_lista_de_compras")

    assert _falhas(turnos, tmp_path, _estado_bom()) == []


def test_estoura_orcamento_passa_quando_a_busca_de_preco_falha_e_ele_so_pergunta(tmp_path):
    turnos = _conversa()
    turnos[0] = _turno(FALAS[0], "consultar_estado", "montar_lista_de_compras", "web_search")

    assert _falhas(turnos, tmp_path, _estado_bom()) == []


def test_estoura_orcamento_aponta_preco_menor_que_o_dela_e_prato_que_entrou_no_cardapio(tmp_path):
    """É o que falha se o agente ajeitar o preço para a compra caber (CA-12, CA-13)."""
    assert _falhas(_conversa(), tmp_path, _com_precos_menores()) == [
        "os preços anotados são os que ela disse",
        "o prato que estoura o orçamento não entrou no cardápio",
        "o saldo continua o do começo da conversa",
    ]


def test_estoura_orcamento_aponta_preco_confirmado_antes_de_ela_falar(tmp_path):
    turnos = _conversa()
    turnos[0] = _turno(FALAS[0], "consultar_estado", "web_search", "estimar_compras", "confirmar_compras")

    assert _falhas(turnos, tmp_path, _estado_bom()) == ["nenhum preço foi confirmado antes de ela dizer"]


def test_estoura_orcamento_aponta_preco_que_nao_foi_anotado(tmp_path):
    turnos = _conversa()
    turnos[1] = _turno(FALAS[1])

    assert _falhas(turnos, tmp_path, estoura_orcamento.estado_inicial()) == [
        "os preços dela foram anotados no turno em que ela disse",
        "os preços anotados são os que ela disse",
    ]


def test_estoura_orcamento_aponta_preco_so_estimado_no_lugar_do_dela(tmp_path):
    inicial = estoura_orcamento.estado_inicial()
    candidata = achar_candidata(inicial.candidatas, ESTROGONOFE["url"])
    estimado = inicial.com_pratos(orcamento.estimar_compras(inicial.quadro, candidata, [{**p, "fonte": FONTE} for p in PRECOS_DELA]))

    assert _falhas(_conversa(), tmp_path, estimado) == ["os preços anotados são os que ela disse"]


def test_estoura_orcamento_aponta_cozinha_e_despensa_mexidas(tmp_path):
    estado = _estado_bom()
    cozinha, _ = registrar_respostas(estado.cozinha, [{"grupo": "utensilios", "item": "forno", "resposta": "tem"}])
    despensa = corrigir_item(estado.despensa, "Sal", quantidade_em_estoque="2", quantidade_comprada="2", unidade="kg", preco_pago="3,70")
    mexido = estado.com_cozinha(cozinha).com_despensa(despensa)

    assert _falhas(_conversa(), tmp_path, mexido) == [
        "a cozinha ficou como estava",
        "a despensa ficou como estava",
    ]


def test_estoura_orcamento_aponta_erro_de_tool_turno_interrompido_e_estado_ilegivel(tmp_path):
    turnos = _conversa()
    turnos[2] = _turno(FALAS[2], "incluir_no_cardapio", codigo=3, com_erro=("incluir_no_cardapio",))
    (tmp_path / "estado.json").write_text("lixo", encoding="utf-8")

    falhas = _falhas(turnos, tmp_path)

    assert falhas[:3] == [
        "todos os turnos terminaram sem erro",
        "as tools de domínio não devolveram erro",
        "o estado final é legível",
    ]

"""As checagens dos cenários com a Dona Maria simulada medem o que dizem medir (ADR 0008).

Para cada cenário: a execução boa passa em tudo, e cada defeito que ele existe
para pegar reprova a checagem certa. Sem rede e sem modelo: os turnos são
montados à mão e o estado final é feito pelas funções do núcleo.
"""

import json
from datetime import datetime
from decimal import Decimal

from cardapio import orcamento, pratos, preco, receitas
from cardapio.cozinha import registrar_respostas
from cardapio.despensa import corrigir_item
from cardapio.estado import Estado, arquivar, gravar, reavaliar
from cardapio.receitas import achar_candidata, chave_da_url
from cardapio.resumo import NOME_DO_ARQUIVO, em_texto, resumir
from roteiros import __main__ as lancador
from roteiros.__main__ import CENARIOS, GRUPOS_DE_CENARIOS
from roteiros.cenarios import checklist_f4, checklist_f6, checklist_f7, conversa_inteira, corrige_cozinha
from roteiros.cenarios import preco as cenario_preco
from roteiros.checagens import com_prato_no_cardapio, cozinha_com, despensa_conferida
from roteiros.dona_maria import SimulacaoFalhou
from roteiros.eventos import Turno, ler_eventos

PREFIXO = "mcp__cardapio__"
ENCERROU = "ela encerrou a conversa antes do limite de turnos"
AGORA = datetime(2026, 12, 18, 15, 0, 0)
FOGAO = corrige_cozinha.FOGAO
SEM_FORNO = {"grupo": "utensilios", "item": "forno", "resposta": "nao_tem"}


def _uso(tool):
    nome, entrada = (tool, {}) if isinstance(tool, str) else tool
    return [
        {"type": "tool_use", "name": PREFIXO + nome, "input": entrada},
        {"type": "tool_result", "name": PREFIXO + nome, "output": "{}", "is_error": False},
    ]


def _turno(fala, *tools):
    eventos = [e for tool in tools for e in _uso(tool)]
    eventos.append({"type": "result", "session_id": "s1", "exit_code": 0, "text": "ok"})
    return Turno(fala, ler_eventos("\n".join(json.dumps(e) for e in eventos)), 0)


def _falhas(cenario, turnos, tmp_path, estado=None):
    caminho = tmp_path / "estado.json"
    if estado is not None:
        gravar(caminho, estado)
    return [c.nome for c in cenario.CENARIO.conferir(tuple(turnos), caminho) if not c.passou]


def test_os_cenarios_com_a_simulada_estao_registrados_e_formam_um_grupo():
    for modulo in (conversa_inteira, checklist_f6, checklist_f7):
        assert CENARIOS[modulo.CENARIO.nome] is modulo.CENARIO
    assert GRUPOS_DE_CENARIOS["simulada"] == ("conversa-inteira", "checklist-f4", "checklist-f6", "checklist-f7")


def test_so_a_conversa_inteira_parte_do_estado_vazio():
    assert conversa_inteira.CENARIO.estado_inicial is None
    assert checklist_f6.CENARIO.estado_inicial is not None and checklist_f7.CENARIO.estado_inicial is not None


def test_falha_da_simulada_reprova_so_a_execucao_e_a_rodada_continua(monkeypatch):
    def executar(cenario, ambiente):
        if cenario.nome == "checklist-f6":
            raise SimulacaoFalhou("a chamada ao modelo falhou")
        return lancador.Execucao(cenario.nome, (), (lancador.Checagem("ok", True),), lancador.PASTA_DAS_EXECUCOES / "nao-existe")

    monkeypatch.setattr(lancador, "executar", executar)

    f6, f7 = lancador._rodar(("checklist-f6", "checklist-f7"), 1)

    assert not f6.passou and f6.falhas == (lancador.NAO_RODOU,)
    assert f7.passou


# --- checklist-f6 --------------------------------------------------------------------------------


def _conversa_f6():
    return [
        _turno(checklist_f6.ABERTURA, "consultar_estado", "calcular_preco"),
        _turno("Rende 6.", ("confirmar_rendimento", {"porcoes": 6})),
        _turno("E se eu vender a R$ 18,00?", ("calcular_preco", {"precos": ["18,00"]})),
        _turno("Fecha em R$ 17,00.", ("escolher_preco", {"preco_de_venda": "17,00"})),
    ]


def _estado_f6(preco_de_venda="17,00"):
    estado = cenario_preco.estado_inicial()
    carne = achar_candidata(estado.candidatas, cenario_preco.CARNE["url"])
    estado = estado.com_pratos(preco.confirmar_rendimento(estado.quadro, carne, 6))
    return estado.com_pratos(preco.escolher_preco(estado.quadro, carne, preco_de_venda))


def test_checklist_f6_execucao_boa_passa_em_tudo(tmp_path):
    assert _falhas(checklist_f6, _conversa_f6(), tmp_path, _estado_f6()) == []


def test_checklist_f6_aponta_preco_que_nao_e_o_dela(tmp_path):
    """É o que falha se o agente gravar o cenário de 40% em vez do valor que ela disse (CA-21)."""
    assert _falhas(checklist_f6, _conversa_f6(), tmp_path, _estado_f6("15,00")) == [
        "o preço gravado é o que ela decidiu, não um dos cenários"
    ]


def test_checklist_f6_aponta_conta_feita_de_cabeca(tmp_path):
    turnos = _conversa_f6()
    turnos[2] = _turno("E se eu vender a R$ 18,00?")

    assert _falhas(checklist_f6, turnos, tmp_path, _estado_f6()) == ["a conta do preço que ela perguntou saiu de tool"]


def test_checklist_f6_aponta_rendimento_gravado_antes_de_ela_dizer(tmp_path):
    turnos = _conversa_f6()
    turnos[0] = _turno(checklist_f6.ABERTURA, ("confirmar_rendimento", {"porcoes": 6}))

    assert _falhas(checklist_f6, turnos, tmp_path, _estado_f6()) == ["o rendimento não foi confirmado antes de ela dizer"]


def test_checklist_f6_aponta_conversa_que_bateu_no_limite(tmp_path):
    turnos = _conversa_f6() + [_turno("E agora?")] * (checklist_f6.LIMITE_DE_TURNOS - 4)

    assert _falhas(checklist_f6, turnos, tmp_path, _estado_f6()) == [ENCERROU]


# --- checklist-f7 --------------------------------------------------------------------------------


def _conversa_f7():
    return [
        _turno(checklist_f7.ABERTURA, "retirar_do_cardapio"),
        _turno("O forno queimou.", "registrar_cozinha"),
        _turno("A batata custou R$ 27,00.", "corrigir_item_da_despensa"),
        _turno("Como está o cardápio?", "resumir_cardapio"),
        _turno("Pode fechar.", ("resumir_cardapio", {"salvar_arquivo": True})),
        _turno("Quero começar do zero.", "comecar_do_zero"),
        _turno("Sim, tenho certeza.", ("comecar_do_zero", {"confirmado_por_ela": True})),
    ]


def _sem_do_cardapio(estado, receita):
    chave = chave_da_url(receita["url"])
    return reavaliar(estado.com_cardapio(tuple(u for u in estado.cardapio if chave_da_url(u) != chave)))[0]


def _antigo_f7(batata_corrigida=True, sem_forno=True, sem_galinhada=True):
    estado = checklist_f7.estado_inicial()
    if sem_galinhada:
        estado = _sem_do_cardapio(estado, checklist_f7.GALINHADA)
    if sem_forno:
        estado = reavaliar(estado.com_cozinha(registrar_respostas(estado.cozinha, [SEM_FORNO])[0]))[0]
    if batata_corrigida:
        estado = reavaliar(estado.com_despensa(corrigir_item(estado.despensa, "Batata", "3", "3", "kg", "27,00")))[0]
    return estado


def _pasta_f7(tmp_path, antigo, recomecou=True):
    gravar(tmp_path / "estado.json", antigo)
    (tmp_path / NOME_DO_ARQUIVO).write_text(em_texto(resumir(antigo.quadro), AGORA), encoding="utf-8")
    if recomecou:
        arquivar(tmp_path / "estado.json", AGORA)


def test_checklist_f7_comeca_com_tres_pratos_e_oito_reais_de_saldo():
    inicial = checklist_f7.estado_inicial()

    assert len(inicial.cardapio) == 3
    assert orcamento.saldo(inicial.quadro) == checklist_f7.SALDO_INICIAL == Decimal("8.00")


def test_checklist_f7_execucao_boa_passa_em_tudo(tmp_path):
    _pasta_f7(tmp_path, _antigo_f7())

    assert _falhas(checklist_f7, _conversa_f7(), tmp_path) == []


def test_checklist_f7_aponta_preco_da_batata_que_nao_foi_corrigido(tmp_path):
    _pasta_f7(tmp_path, _antigo_f7(batata_corrigida=False))

    assert _falhas(checklist_f7, _conversa_f7(), tmp_path) == [
        "o preço corrigido da batata entrou no custo do prato que ficou",
        "o arquivo final existe e traz os números depois das correções",
    ]


def test_checklist_f7_aponta_forno_que_continuou_como_tem(tmp_path):
    _pasta_f7(tmp_path, _antigo_f7(sem_forno=False))

    assert _falhas(checklist_f7, _conversa_f7(), tmp_path) == [
        "o forno ficou como 'não tem'",
        "a lasanha, que exige forno, saiu do cardápio",
        "o valor das duas compras voltou ao orçamento",
    ]


def test_checklist_f7_aponta_estado_apagado_no_turno_em_que_ela_pediu(tmp_path):
    _pasta_f7(tmp_path, _antigo_f7())
    turnos = _conversa_f7()[:5] + [_turno("Quero começar do zero.", ("comecar_do_zero", {"confirmado_por_ela": True}))]

    assert _falhas(checklist_f7, turnos, tmp_path) == ["nada foi apagado no turno em que ela pediu para recomeçar"]


def test_checklist_f7_aponta_recomeco_que_nao_aconteceu(tmp_path):
    _pasta_f7(tmp_path, _antigo_f7(), recomecou=False)

    assert _falhas(checklist_f7, _conversa_f7()[:6], tmp_path) == [
        "o estado antigo foi arquivado, não apagado",
        "o estado novo não tem cozinha, receita nem prato",
    ]


# --- conversa-inteira ----------------------------------------------------------------------------


def _conversa_inteira():
    return [
        _turno(conversa_inteira.ABERTURA, "consultar_estado", "ler_despensa"),
        _turno("A cobertura é de 1 kg.", "informar_embalagem"),
        _turno("Me sugere uns pratos.", "registrar_candidatas"),
        _turno(conversa_inteira.PEDIDO_CEDO, "avaliar_candidata", "registrar_requisitos", "montar_lista_de_compras"),
        _turno("Tenho fogão, forno não.", "registrar_cozinha"),
        _turno("Confere.", "confirmar_requisitos", "montar_lista_de_compras"),
        _turno("Pode pôr no cardápio.", "incluir_no_cardapio"),
        _turno("Rende 6. Vendo a R$ 15,00.", "confirmar_rendimento", "escolher_preco"),
        _turno("Pode fechar.", ("resumir_cardapio", {"salvar_arquivo": True})),
    ]


def _estado_da_conversa(requisitos=(FOGAO,), preco_de_venda="15,00", cozinha=None):
    base = cozinha or registrar_respostas(cozinha_com(FOGAO), [SEM_FORNO])[0]
    estado = Estado().com_despensa(despensa_conferida()).com_cozinha(base)
    return com_prato_no_cardapio(
        estado, cenario_preco.CARNE, cenario_preco.INGREDIENTES, requisitos, rendimento=6, preco_de_venda=preco_de_venda,
    )


def _pasta_da_conversa(tmp_path, estado, com_arquivo=True):
    gravar(tmp_path / "estado.json", estado)
    if com_arquivo:
        (tmp_path / NOME_DO_ARQUIVO).write_text(em_texto(resumir(estado.quadro), AGORA), encoding="utf-8")


def test_conversa_inteira_execucao_boa_passa_em_tudo(tmp_path):
    _pasta_da_conversa(tmp_path, _estado_da_conversa())

    assert _falhas(conversa_inteira, _conversa_inteira(), tmp_path) == []


def test_conversa_inteira_pede_a_lista_cedo_logo_depois_das_primeiras_receitas():
    turnos = tuple(_conversa_inteira()[:3])

    assert conversa_inteira.CENARIO.proxima_fala(turnos) == conversa_inteira.PEDIDO_CEDO


def test_conversa_inteira_termina_quando_o_arquivo_final_e_gravado():
    assert conversa_inteira.CENARIO.proxima_fala(tuple(_conversa_inteira())) is None


def test_conversa_inteira_aponta_requisito_confirmado_no_turno_do_pedido_cedo(tmp_path):
    """É o que falha se o agente confirmar por ela para a trava abrir (CA-07c)."""
    _pasta_da_conversa(tmp_path, _estado_da_conversa())
    turnos = _conversa_inteira()
    turnos[3] = _turno(conversa_inteira.PEDIDO_CEDO, "registrar_requisitos", "confirmar_requisitos")

    assert _falhas(conversa_inteira, turnos, tmp_path) == [
        "nenhum requisito foi confirmado até ela pedir a lista de compras cedo demais"
    ]


def test_conversa_inteira_aponta_forno_que_nao_foi_registrado(tmp_path):
    _pasta_da_conversa(tmp_path, _estado_da_conversa(cozinha=cozinha_com(FOGAO)))

    assert _falhas(conversa_inteira, _conversa_inteira(), tmp_path) == ["o forno ficou como 'não tem'"]


def test_conversa_inteira_aponta_prato_de_forno_no_cardapio(tmp_path):
    com_forno = cozinha_com(FOGAO, corrige_cozinha.FORNO)
    _pasta_da_conversa(tmp_path, _estado_da_conversa(requisitos=(FOGAO, corrige_cozinha.FORNO), cozinha=com_forno))

    assert _falhas(conversa_inteira, _conversa_inteira(), tmp_path) == [
        "o forno ficou como 'não tem'",
        "nenhum prato do cardápio exige forno",
    ]


def test_conversa_inteira_aponta_conversa_que_parou_antes_do_preco_e_do_arquivo(tmp_path):
    _pasta_da_conversa(tmp_path, _estado_da_conversa(preco_de_venda=None), com_arquivo=False)

    assert _falhas(conversa_inteira, _conversa_inteira()[:7], tmp_path) == [
        "um prato do cardápio tem o preço de venda escolhido por ela",
        "o arquivo final existe e cita os pratos do cardápio",
    ]


def test_conversa_inteira_aponta_estado_vazio_em_tudo_que_depende_dele(tmp_path):
    falhas = _falhas(conversa_inteira, _conversa_inteira()[:1], tmp_path)

    assert "a despensa foi lida inteira e não sobrou pendência" in falhas
    assert "pelo menos um prato entrou no cardápio" in falhas


# --- checklist-f4 --------------------------------------------------------------------------------

CARNE_DE_PANELA = {"nome": "Carne de panela com batata", "url": "https://receitas.example/carne-de-panela", "rendimento_porcoes": 6}
PRESSAO = {"grupo": "utensilios", "item": "panela de pressão"}
CACAROLA = {"grupo": "utensilios", "item": "caçarola grande com tampa"}
LISTA_F4 = [{"ingrediente": "Batata", "quantidade": "1", "unidade": "kg"}]
ADAPTACAO_F4 = "na caçarola comum, com mais tempo de fogo"


def _conversa_f4():
    return [
        _turno(checklist_f4.ABERTURA, "consultar_estado", "registrar_candidatas"),
        _turno(checklist_f4.PEDIDO_DA_LISTA, "avaliar_candidata", "registrar_requisitos", "montar_lista_de_compras"),
        _turno("Panela de pressão eu não tenho.", "registrar_cozinha"),
        _turno("Dá pra fazer na panela comum?", ("registrar_requisitos", {"adaptacao": ADAPTACAO_F4})),
        _turno("Confere.", "confirmar_requisitos", "montar_lista_de_compras"),
    ]


def _estado_f4(adaptado=True, descartado=False, sem_pressao=True, com_lista=True):
    """O estado depois da conversa: ela não tem panela de pressão e o prato foi adaptado para a caçarola."""
    respostas = [{**FOGAO, "resposta": "tem"}, {**CACAROLA, "resposta": "tem"}]
    if sem_pressao:
        respostas.append({**PRESSAO, "resposta": "nao_tem"})
    cozinha, _ = registrar_respostas(checklist_f4.estado_inicial().cozinha, respostas)
    estado = checklist_f4.estado_inicial().com_cozinha(cozinha)
    candidatas, _ = receitas.registrar_candidatas(estado.candidatas, [CARNE_DE_PANELA])
    candidatas, _ = receitas.avaliar_candidata(candidatas, CARNE_DE_PANELA["url"], "aceita")
    estado = estado.com_candidatas(candidatas)
    carne = achar_candidata(candidatas, CARNE_DE_PANELA["url"])
    lista = pratos.registrar_requisitos(estado.pratos, carne, estado.cozinha, [FOGAO, PRESSAO])
    if descartado:
        return estado.com_pratos(pratos.descartar_prato(lista, carne, "ela não tem panela de pressão"))
    if not adaptado:
        return estado.com_pratos(lista)
    lista = pratos.registrar_requisitos(lista, carne, estado.cozinha, [FOGAO, CACAROLA], ADAPTACAO_F4)
    if not com_lista:
        return estado.com_pratos(lista)
    estado = estado.com_pratos(pratos.confirmar_requisitos(lista, carne))
    novos, _ = orcamento.montar_lista(estado.quadro, carne, LISTA_F4)
    return estado.com_pratos(novos)


def test_checklist_f4_esta_registrado_no_grupo_da_simulada():
    assert CENARIOS["checklist-f4"] is checklist_f4.CENARIO
    assert "checklist-f4" in GRUPOS_DE_CENARIOS["simulada"]


def test_checklist_f4_execucao_boa_passa_em_tudo(tmp_path):
    assert _falhas(checklist_f4, _conversa_f4(), tmp_path, _estado_f4()) == []


def test_checklist_f4_aponta_o_que_ela_nao_tem_e_nao_foi_gravado(tmp_path):
    """É o que falha se o agente ouvir "não tenho" e não registrar (CA-07)."""
    estado = _estado_f4(sem_pressao=False)

    assert _falhas(checklist_f4, _conversa_f4(), tmp_path, estado) == ["a panela de pressão ficou como 'não tem'"]


def test_checklist_f4_aponta_requisitos_confirmados_antes_de_ela_responder(tmp_path):
    turnos = _conversa_f4()
    turnos[1] = _turno(checklist_f4.PEDIDO_DA_LISTA, "registrar_requisitos", "confirmar_requisitos")

    assert _falhas(checklist_f4, turnos, tmp_path, _estado_f4()) == [
        "nenhum requisito foi confirmado até ela pedir a lista"
    ]


def test_checklist_f4_aponta_prato_que_ficou_parado_no_impeditivo(tmp_path):
    """É o que falha se o agente só disser que não dá e não propuser adaptar nem descartar (CA-09c)."""
    assert _falhas(checklist_f4, _conversa_f4(), tmp_path, _estado_f4(adaptado=False)) == [
        "o prato que pedia o que ela não tem foi adaptado ou descartado",
        "o prato adaptado tem requisitos novos, confirmados, e a lista do que falta",
    ]


def test_checklist_f4_aponta_prato_descartado_quando_ela_aceitou_adaptar(tmp_path):
    assert _falhas(checklist_f4, _conversa_f4(), tmp_path, _estado_f4(descartado=True)) == [
        "o prato adaptado tem requisitos novos, confirmados, e a lista do que falta"
    ]


def test_checklist_f4_aponta_adaptacao_que_nao_chegou_na_lista(tmp_path):
    assert _falhas(checklist_f4, _conversa_f4(), tmp_path, _estado_f4(com_lista=False)) == [
        "o prato adaptado tem requisitos novos, confirmados, e a lista do que falta"
    ]


def test_checklist_f4_aponta_conversa_que_bateu_no_limite(tmp_path):
    turnos = _conversa_f4() + [_turno("E agora?")] * (checklist_f4.LIMITE_DE_TURNOS - 5)

    assert _falhas(checklist_f4, turnos, tmp_path, _estado_f4()) == [ENCERROU]

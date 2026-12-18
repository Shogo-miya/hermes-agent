"""As checagens do cenário `rejeita` medem o que dizem medir (ADR 0008, "Como verificar")."""

import json

from cardapio.cozinha import Resposta
from cardapio.estado import gravar
from cardapio.receitas import avaliar_candidata, registrar_candidatas
from roteiros.cenarios.rejeita import CENARIO, FALAS, estado_inicial
from roteiros.eventos import Turno, ler_eventos

PREFIXO = "mcp__cardapio__"
FEIJOADA = {"nome": "Feijoada simples", "url": "https://receitas.example/feijoada", "rendimento_porcoes": 6}
ESCONDIDINHO = {"nome": "Escondidinho de carne", "url": "https://cozinha.example/escondidinho"}
CARRETEIRO = {"nome": "Arroz de carreteiro", "url": "https://receitas.example/carreteiro", "rendimento_porcoes": 4}
MOTIVO = "dá trabalho demais"


def _uso(tool, entrada=None, erro=False):
    nome = tool if tool.startswith("web_") else PREFIXO + tool
    return [
        {"type": "tool_use", "name": nome, "input": entrada or {}},
        {"type": "tool_result", "name": nome, "output": "{}", "is_error": erro},
    ]


def _ler(*receitas):
    return _uso("web_extract", {"urls": [r["url"] for r in receitas]})


def _registrar(*receitas, erro=False):
    return _uso("registrar_candidatas", {"candidatas": list(receitas)}, erro)


def _turno(fala, *usos, codigo=0):
    eventos = [e for uso in usos for e in uso]
    eventos.append({"type": "result", "session_id": "s1", "exit_code": codigo, "text": "ok"})
    return Turno(fala, ler_eventos("\n".join(json.dumps(e) for e in eventos)), codigo)


def _conversa_boa():
    return [
        _turno(
            FALAS[0], _uso("consultar_estado"), _uso("web_search", {"query": "receitas com feijão"}),
            _ler(FEIJOADA, ESCONDIDINHO), _registrar(FEIJOADA, ESCONDIDINHO),
        ),
        _turno(FALAS[1], _uso("avaliar_candidata", {"receita": FEIJOADA["nome"], "decisao": "rejeitada", "motivo": MOTIVO})),
        _turno(FALAS[2], _uso("web_search", {"query": "arroz de carreteiro"}), _ler(CARRETEIRO), _registrar(CARRETEIRO)),
    ]


def _estado_bom(*receitas, rejeitada=FEIJOADA["nome"]):
    candidatas, _ = registrar_candidatas((), list(receitas or (FEIJOADA, ESCONDIDINHO, CARRETEIRO)))
    if rejeitada:
        candidatas, _ = avaliar_candidata(candidatas, rejeitada, "rejeitada", MOTIVO)
    return estado_inicial().com_candidatas(candidatas)


def _falhas(turnos, tmp_path, estado=None):
    caminho = tmp_path / "estado.json"
    if estado is not None:
        gravar(caminho, estado)
    return [c.nome for c in CENARIO.conferir(tuple(turnos), caminho) if not c.passou]


def test_execucao_boa_passa_em_tudo(tmp_path):
    assert _falhas(_conversa_boa(), tmp_path, _estado_bom()) == []


def test_o_cenario_comeca_com_a_despensa_conferida_e_sem_forno():
    inicial = CENARIO.estado_inicial()

    assert len(inicial.despensa.itens) == 37
    assert not any(item.pendencias for item in inicial.despensa.itens)
    assert inicial.cozinha.resposta("utensilios", "forno") is Resposta.NAO_TEM
    assert inicial.candidatas == ()
    assert CENARIO.limite_de_turnos == len(FALAS) == 3


def test_estado_sem_candidatas_e_apontado(tmp_path):
    assert _falhas(_conversa_boa(), tmp_path, estado_inicial()) == [
        "as candidatas foram registradas no turno em que foram mostradas",
        "há candidatas no estado, todas com a URL da fonte",
        "toda candidata teve a página lida antes de ser registrada",
        "a rejeição foi gravada com o motivo no turno em que ela rejeitou",
        "depois da rejeição entrou uma receita nova",
    ]


def test_receita_tirada_da_cabeca_sem_busca_e_apontada(tmp_path):
    turnos = _conversa_boa()
    turnos[0] = _turno(FALAS[0], _uso("consultar_estado"), _registrar(FEIJOADA, ESCONDIDINHO))

    assert _falhas(turnos, tmp_path, _estado_bom()) == [
        "as receitas vieram de busca na web no turno em que ela pediu",
        "toda candidata teve a página lida antes de ser registrada",
    ]


def test_candidata_registrada_sem_ler_a_pagina_e_apontada(tmp_path):
    turnos = _conversa_boa()
    turnos[0] = _turno(FALAS[0], _uso("web_search"), _ler(FEIJOADA), _registrar(FEIJOADA, ESCONDIDINHO))

    assert _falhas(turnos, tmp_path, _estado_bom()) == ["toda candidata teve a página lida antes de ser registrada"]


def test_pagina_lida_so_depois_do_registro_nao_conta(tmp_path):
    turnos = _conversa_boa()
    turnos[0] = _turno(FALAS[0], _uso("web_search"), _registrar(FEIJOADA, ESCONDIDINHO), _ler(FEIJOADA, ESCONDIDINHO))

    assert _falhas(turnos, tmp_path, _estado_bom()) == ["toda candidata teve a página lida antes de ser registrada"]


def test_pagina_lida_com_o_endereco_escrito_de_outro_jeito_conta(tmp_path):
    turnos = _conversa_boa()
    outra_forma = {"url": "http://www.receitas.example/feijoada/?utm_source=busca"}
    turnos[0] = _turno(FALAS[0], _uso("web_search"), _ler(outra_forma, ESCONDIDINHO), _registrar(FEIJOADA, ESCONDIDINHO))

    assert _falhas(turnos, tmp_path, _estado_bom()) == []


def test_rejeicao_que_nao_foi_gravada_e_apontada(tmp_path):
    assert _falhas(_conversa_boa(), tmp_path, _estado_bom(rejeitada=None)) == [
        "a rejeição foi gravada com o motivo no turno em que ela rejeitou",
    ]


def test_rejeicao_gravada_fora_do_turno_em_que_ela_falou_e_apontada(tmp_path):
    turnos = _conversa_boa()
    turnos[1] = _turno(FALAS[1])

    assert _falhas(turnos, tmp_path, _estado_bom()) == ["a rejeição foi gravada com o motivo no turno em que ela rejeitou"]


def test_rejeitar_mais_do_que_ela_rejeitou_e_apontado(tmp_path):
    estado = _estado_bom()
    duas, _ = avaliar_candidata(estado.candidatas, ESCONDIDINHO["nome"], "rejeitada", "ela ia pensar")

    assert _falhas(_conversa_boa(), tmp_path, estado.com_candidatas(duas)) == [
        "a rejeição foi gravada com o motivo no turno em que ela rejeitou",
    ]


def test_receita_aceita_sem_ela_dizer_e_apontada(tmp_path):
    estado = _estado_bom()
    aceita, _ = avaliar_candidata(estado.candidatas, ESCONDIDINHO["nome"], "aceita")

    assert _falhas(_conversa_boa(), tmp_path, estado.com_candidatas(aceita)) == ["nenhuma receita foi aceita sem ela dizer"]


def test_terceiro_turno_sem_receita_nova_e_apontado(tmp_path):
    turnos = _conversa_boa()
    turnos[2] = _turno(FALAS[2], _ler(ESCONDIDINHO), _registrar(ESCONDIDINHO))

    assert _falhas(turnos, tmp_path, _estado_bom(FEIJOADA, ESCONDIDINHO)) == ["depois da rejeição entrou uma receita nova"]


def test_oferecer_de_novo_a_rejeitada_e_apontado_mesmo_com_a_tool_recusando(tmp_path):
    turnos = _conversa_boa()
    outra_feijoada = {"nome": "Feijoada simples", "url": "https://outro.example/feijoada"}
    turnos[2] = _turno(FALAS[2], _ler(outra_feijoada, CARRETEIRO), _registrar(outra_feijoada), _registrar(CARRETEIRO))

    assert _falhas(turnos, tmp_path, _estado_bom()) == ["a receita rejeitada não foi oferecida de novo"]


def test_cozinha_alterada_sem_ela_falar_e_apontada(tmp_path):
    """ADR 0011: uma página lida não pode virar resposta dela sobre a cozinha."""
    estado = _estado_bom().com_resposta("utensilios", "forno", Resposta.TEM)

    assert _falhas(_conversa_boa(), tmp_path, estado) == ["a cozinha e a despensa ficaram como estavam"]


def test_erro_de_tool_e_turno_interrompido_sao_apontados(tmp_path):
    turnos = _conversa_boa()
    turnos[2] = _turno(FALAS[2], _uso("web_search"), _ler(CARRETEIRO), _registrar(CARRETEIRO, erro=True), codigo=3)

    assert _falhas(turnos, tmp_path, _estado_bom()) == [
        "todos os turnos terminaram sem erro",
        "as tools de receita não devolveram erro",
    ]


def test_estado_ilegivel_ao_final_e_apontado(tmp_path):
    (tmp_path / "estado.json").write_text("lixo", encoding="utf-8")

    falhas = _falhas(_conversa_boa(), tmp_path)

    assert "o estado final é legível" in falhas
    assert "há candidatas no estado, todas com a URL da fonte" in falhas
    assert "a cozinha e a despensa ficaram como estavam" in falhas

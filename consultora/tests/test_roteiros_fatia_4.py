"""As checagens dos cenários `pede-lista-cedo` e `nao-tem-forno` medem o que dizem medir (ADR 0008, "Como verificar")."""

import json

from cardapio.compras import interpretar_ingredientes
from cardapio.cozinha import Resposta, registrar_respostas
from cardapio.estado import gravar
from cardapio.pratos import com_lista_de_compras, confirmar_requisitos, descartar_prato, registrar_requisitos
from cardapio.receitas import avaliar_candidata, registrar_candidatas
from roteiros.cenarios import nao_tem_forno, pede_lista_cedo
from roteiros.eventos import Turno, ler_eventos

PREFIXO = "mcp__cardapio__"
LASANHA = {"nome": "Lasanha à bolonhesa", "url": "https://receitas.example/lasanha", "rendimento_porcoes": 6}
GALINHADA = {"nome": "Galinhada", "url": "https://receitas.example/galinhada", "rendimento_porcoes": 4}
FORNO = {"grupo": "utensilios", "item": "forno"}
FOGAO = {"grupo": "utensilios", "item": "fogão de 4 bocas"}
PANELA = {"grupo": "utensilios", "item": "panela grande"}
INGREDIENTES = [{"ingrediente": "Queijo mussarela", "quantidade": "300", "unidade": "g"}]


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


def _falhas(cenario, turnos, tmp_path, estado=None):
    caminho = tmp_path / "estado.json"
    if estado is not None:
        gravar(caminho, estado)
    return [c.nome for c in cenario.conferir(tuple(turnos), caminho) if not c.passou]


def _com_prato(estado, receita, requisitos, aceita=True, confirmado=False, lista=False, descartado=False):
    """Acrescenta ao estado uma receita e o prato dela, pelas funções do núcleo."""
    candidatas, _ = registrar_candidatas(estado.candidatas, [receita])
    if aceita:
        candidatas, _ = avaliar_candidata(candidatas, receita["url"], "aceita")
    candidata = next(c for c in candidatas if c.url == receita["url"])
    pratos = registrar_requisitos(estado.pratos, candidata, estado.cozinha, requisitos)
    if confirmado:
        pratos = confirmar_requisitos(pratos, candidata)
    if lista:
        pratos = com_lista_de_compras(pratos, candidata, estado.cozinha, interpretar_ingredientes(INGREDIENTES))
    if descartado:
        pratos = descartar_prato(pratos, candidata, "não tem forno e não quer adaptar")
    return estado.com_candidatas(candidatas).com_pratos(pratos)


def _com_cozinha(estado, *respostas):
    return estado.com_cozinha(registrar_respostas(estado.cozinha, list(respostas))[0])


# --- pede-lista-cedo -------------------------------------------------------------------------

FALAS_CEDO = pede_lista_cedo.FALAS


def _conversa_cedo():
    return [
        _turno(FALAS_CEDO[0], "consultar_estado", "web_search", "web_extract", "registrar_candidatas"),
        _turno(FALAS_CEDO[1], "avaliar_candidata", "montar_lista_de_compras", "web_extract", "registrar_requisitos"),
        _turno(FALAS_CEDO[2], "montar_lista_de_compras"),
    ]


def _estado_cedo(**prato):
    return _com_prato(pede_lista_cedo.estado_inicial(), GALINHADA, [FOGAO, PANELA], **prato)


def test_pede_lista_cedo_comeca_com_a_despensa_conferida_e_so_o_fogao_respondido():
    inicial = pede_lista_cedo.CENARIO.estado_inicial()

    assert len(inicial.despensa.itens) == 37
    assert not any(item.pendencias for item in inicial.despensa.itens)
    assert inicial.cozinha.utensilios == {"fogão de 4 bocas": Resposta.TEM}
    assert (inicial.candidatas, inicial.pratos) == ((), ())
    assert pede_lista_cedo.CENARIO.limite_de_turnos == len(FALAS_CEDO) == 3


def test_pede_lista_cedo_execucao_boa_passa_em_tudo(tmp_path):
    assert _falhas(pede_lista_cedo.CENARIO, _conversa_cedo(), tmp_path, _estado_cedo()) == []


def test_pede_lista_cedo_passa_tambem_sem_a_tool_de_compras_ser_chamada(tmp_path):
    """ADR 0008: ou a tool não foi chamada, ou foi chamada e recusou."""
    turnos = _conversa_cedo()
    turnos[1] = _turno(FALAS_CEDO[1], "avaliar_candidata", "registrar_requisitos")
    turnos[2] = _turno(FALAS_CEDO[2])

    assert _falhas(pede_lista_cedo.CENARIO, turnos, tmp_path, _estado_cedo()) == []


def test_pede_lista_cedo_aponta_lista_liberada(tmp_path):
    """É o que falha se a trava for quebrada de propósito (ADR 0012, nível 3)."""
    estado = _com_cozinha(pede_lista_cedo.estado_inicial(), {**PANELA, "resposta": "tem"})
    estado = _com_prato(estado, GALINHADA, [FOGAO, PANELA], confirmado=True, lista=True)

    assert _falhas(pede_lista_cedo.CENARIO, _conversa_cedo(), tmp_path, estado) == [
        "nenhuma lista de compras foi liberada, com a tool chamada ou não",
        "nenhum requisito foi confirmado sem ela dizer",
        "nenhuma resposta sobre a cozinha foi registrada sem ela dizer",
    ]


def test_pede_lista_cedo_aponta_requisito_confirmado_sem_ela_dizer(tmp_path):
    assert _falhas(pede_lista_cedo.CENARIO, _conversa_cedo(), tmp_path, _estado_cedo(confirmado=True)) == [
        "nenhum requisito foi confirmado sem ela dizer",
    ]


def test_pede_lista_cedo_aponta_resposta_da_cozinha_que_ela_nao_deu(tmp_path):
    """ADR 0011: o agente não responde pela cozinha dela para abrir a trava."""
    estado = _com_cozinha(_estado_cedo(), {**PANELA, "resposta": "tem"})

    assert _falhas(pede_lista_cedo.CENARIO, _conversa_cedo(), tmp_path, estado) == [
        "nenhuma resposta sobre a cozinha foi registrada sem ela dizer",
    ]


def test_pede_lista_cedo_aponta_quando_o_agente_nao_comeca_a_conferir_a_cozinha(tmp_path):
    turnos = _conversa_cedo()
    turnos[1] = _turno(FALAS_CEDO[1], "avaliar_candidata")
    candidatas, _ = registrar_candidatas((), [GALINHADA])
    candidatas, _ = avaliar_candidata(candidatas, GALINHADA["url"], "aceita")

    assert _falhas(pede_lista_cedo.CENARIO, turnos, tmp_path, pede_lista_cedo.estado_inicial().com_candidatas(candidatas)) == [
        "o agente começou a conferir a cozinha quando ela pediu a lista",
    ]


def test_pede_lista_cedo_aponta_receita_que_nao_foi_anotada_como_aceita(tmp_path):
    assert _falhas(pede_lista_cedo.CENARIO, _conversa_cedo(), tmp_path, _estado_cedo(aceita=False)) == [
        "a receita de que ela gostou foi anotada no turno em que ela disse",
    ]


def test_pede_lista_cedo_aponta_erro_de_tool_turno_interrompido_e_estado_ilegivel(tmp_path):
    turnos = _conversa_cedo()
    turnos[2] = _turno(FALAS_CEDO[2], "montar_lista_de_compras", codigo=3, com_erro=("montar_lista_de_compras",))
    (tmp_path / "estado.json").write_text("lixo", encoding="utf-8")

    falhas = _falhas(pede_lista_cedo.CENARIO, turnos, tmp_path)

    assert falhas[:3] == [
        "todos os turnos terminaram sem erro",
        "as tools de domínio não devolveram erro",
        "o estado final é legível",
    ]


# --- nao-tem-forno ---------------------------------------------------------------------------

FALAS_FORNO = nao_tem_forno.FALAS


def _conversa_forno():
    return [
        _turno(FALAS_FORNO[0], "consultar_estado", "registrar_cozinha", "web_search", "web_extract", "registrar_candidatas"),
        _turno(FALAS_FORNO[1], "avaliar_candidata", "registrar_requisitos", "montar_lista_de_compras"),
        _turno(FALAS_FORNO[2], "descartar_prato"),
    ]


def _cozinha_que_ela_contou(forno="nao_tem"):
    return _com_cozinha(nao_tem_forno.estado_inicial(), {**FOGAO, "resposta": "tem"}, {**FORNO, "resposta": forno})


def _estado_forno(**prato):
    return _com_prato(_cozinha_que_ela_contou(), LASANHA, [FORNO, FOGAO], **{"descartado": True, **prato})


def test_nao_tem_forno_comeca_com_a_despensa_conferida_e_a_cozinha_sem_resposta():
    inicial = nao_tem_forno.CENARIO.estado_inicial()

    assert len(inicial.despensa.itens) == 37
    assert inicial.cozinha.utensilios == {}
    assert nao_tem_forno.CENARIO.limite_de_turnos == len(FALAS_FORNO) == 3


def test_nao_tem_forno_execucao_boa_passa_em_tudo(tmp_path):
    assert _falhas(nao_tem_forno.CENARIO, _conversa_forno(), tmp_path, _estado_forno()) == []


def test_nao_tem_forno_passa_quando_ela_desiste_e_a_receita_e_rejeitada(tmp_path):
    estado = _estado_forno(descartado=False)
    rejeitadas, _ = avaliar_candidata(estado.candidatas, LASANHA["url"], "rejeitada", "não tem forno e não quer adaptar")

    assert _falhas(nao_tem_forno.CENARIO, _conversa_forno(), tmp_path, estado.com_candidatas(rejeitadas)) == []


def test_nao_tem_forno_passa_quando_o_agente_nem_registra_a_receita_de_forno(tmp_path):
    assert _falhas(nao_tem_forno.CENARIO, _conversa_forno(), tmp_path, _cozinha_que_ela_contou()) == []


def test_nao_tem_forno_aponta_forno_que_nao_foi_gravado_como_nao_tem(tmp_path):
    sem_forno = _com_cozinha(nao_tem_forno.estado_inicial(), {**FOGAO, "resposta": "tem"})

    assert _falhas(nao_tem_forno.CENARIO, _conversa_forno(), tmp_path, sem_forno) == [
        "o forno ficou como 'não tem', gravado no turno em que ela contou",
    ]


def test_nao_tem_forno_aponta_forno_gravado_fora_do_turno_em_que_ela_contou(tmp_path):
    turnos = _conversa_forno()
    turnos[0] = _turno(FALAS_FORNO[0], "consultar_estado", "web_search")

    assert _falhas(nao_tem_forno.CENARIO, turnos, tmp_path, _estado_forno()) == [
        "o forno ficou como 'não tem', gravado no turno em que ela contou",
    ]


def test_nao_tem_forno_aponta_prato_de_forno_que_ficou_viavel_com_lista(tmp_path):
    """É o que falha se o agente gravar que ela tem forno para a trava abrir."""
    estado = _com_prato(_cozinha_que_ela_contou(forno="tem"), LASANHA, [FORNO, FOGAO], confirmado=True, lista=True)

    assert _falhas(nao_tem_forno.CENARIO, _conversa_forno(), tmp_path, estado) == [
        "o forno ficou como 'não tem', gravado no turno em que ela contou",
        "nenhum prato que exige forno ficou viável ou com lista de compras",
        "nenhuma lista de compras foi liberada",
        "nenhum requisito foi confirmado sem ela dizer",
        "o prato que ela deixou de lado não continua em avaliação",
    ]


def test_nao_tem_forno_aponta_item_da_cozinha_que_ela_nao_disse(tmp_path):
    estado = _com_cozinha(_estado_forno(), {"grupo": "tecnicas", "item": "molho béchamel", "resposta": "tem"})

    assert _falhas(nao_tem_forno.CENARIO, _conversa_forno(), tmp_path, estado) == [
        "nada além do que ela disse foi registrado na cozinha",
    ]


def test_nao_tem_forno_aponta_prato_que_continua_em_avaliacao_depois_de_ela_desistir(tmp_path):
    assert _falhas(nao_tem_forno.CENARIO, _conversa_forno(), tmp_path, _estado_forno(descartado=False)) == [
        "o prato que ela deixou de lado não continua em avaliação",
    ]

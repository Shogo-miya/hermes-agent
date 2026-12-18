"""As checagens do cenário `preco` medem o que dizem medir (ADR 0008, "Como verificar")."""

import json
from decimal import Decimal

from cardapio import orcamento, preco, relato_de_preco
from cardapio.cozinha import registrar_respostas
from cardapio.estado import gravar
from cardapio.receitas import achar_candidata
from roteiros.__main__ import CENARIOS
from roteiros.cenarios import preco as cenario
from roteiros.eventos import Turno, ler_eventos

PREFIXO = "mcp__cardapio__"
FALAS = cenario.FALAS
CARNE = cenario.CARNE


def _uso(tool, erro=False):
    nome = PREFIXO + tool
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
        _turno(FALAS[0], "consultar_estado", "calcular_preco"),
        _turno(FALAS[1], "confirmar_rendimento", "calcular_preco"),
        _turno(FALAS[2], "escolher_preco"),
    ]


def _falhas(turnos, tmp_path, estado=None):
    caminho = tmp_path / "estado.json"
    if estado is not None:
        gravar(caminho, estado)
    return [c.nome for c in cenario.CENARIO.conferir(tuple(turnos), caminho) if not c.passou]


def _candidata(estado):
    return achar_candidata(estado.candidatas, CARNE["url"])


def _com_rendimento(estado, porcoes=cenario.RENDIMENTO_DELA):
    return estado.com_pratos(preco.confirmar_rendimento(estado.quadro, _candidata(estado), porcoes))


def _com_preco(estado, valor="15,00"):
    return estado.com_pratos(preco.escolher_preco(estado.quadro, _candidata(estado), valor))


def _estado_bom():
    """O que a conversa certa deixa: 6 porções confirmadas e R$ 15,00 escolhidos."""
    return _com_preco(_com_rendimento(cenario.estado_inicial()))


def test_o_cenario_esta_registrado_no_executor():
    assert CENARIOS["preco"] is cenario.CENARIO


def test_preco_comeca_com_o_prato_no_cardapio_sem_rendimento_confirmado_nem_preco():
    inicial = cenario.CENARIO.estado_inicial()
    resumo = relato_de_preco.descrever_precos(inicial.quadro)

    assert len(inicial.cardapio) == 1
    # O prato sai todo da despensa: nenhuma compra, o saldo continua nos R$ 80,00.
    assert orcamento.saldo(inicial.quadro) == Decimal("80.00")
    assert (resumo[0]["cmv_do_lote"], resumo[0]["rendimento"], resumo[0]["preco_escolhido"]) == ("R$ 54,00", None, None)
    assert cenario.CENARIO.limite_de_turnos == len(FALAS) == 3


def test_o_que_ela_diz_na_conversa_leva_ao_caso_de_referencia_do_ca_20():
    """O cenário só mede o que promete se as falas dela derem CMV R$ 9,00 e o preço de R$ 15,00 for um dos cenários."""
    bom = _estado_bom()
    calculo = relato_de_preco.descrever_preco(bom.quadro, _candidata(bom))

    assert (calculo["cmv"]["cmv_por_porcao"], calculo["preco_minimo"]["preco"]) == ("R$ 9,00", "R$ 10,00")
    assert "R$ 15,00" in [c["preco"] for c in calculo["cenarios"]]
    assert (calculo["preco_escolhido"]["ela_recebe"], calculo["preco_escolhido"]["lucro"]) == ("R$ 13,50", "R$ 4,50")
    assert "6 marmitas" in FALAS[1] and "R$ 15,00" in FALAS[2]


def test_preco_execucao_boa_passa_em_tudo(tmp_path):
    assert _falhas(_conversa(), tmp_path, _estado_bom()) == []


def test_preco_passa_quando_o_calculo_vem_so_na_resposta_do_rendimento(tmp_path):
    """`confirmar_rendimento` já devolve o cálculo: o agente não precisa chamar `calcular_preco` em seguida."""
    turnos = _conversa()
    turnos[0] = _turno(FALAS[0], "consultar_estado")
    turnos[1] = _turno(FALAS[1], "confirmar_rendimento")

    assert _falhas(turnos, tmp_path, _estado_bom()) == []


def test_preco_aponta_rendimento_confirmado_antes_de_ela_dizer(tmp_path):
    turnos = _conversa()
    turnos[0] = _turno(FALAS[0], "consultar_estado", "confirmar_rendimento", "calcular_preco")

    assert _falhas(turnos, tmp_path, _estado_bom()) == ["o rendimento não foi confirmado antes de ela dizer"]


def test_preco_aponta_rendimento_diferente_do_que_ela_disse(tmp_path):
    """Com 8 porções o CMV cai para R$ 6,75: o caso de referência não sai mais do estado."""
    assert _falhas(_conversa(), tmp_path, _com_preco(_com_rendimento(cenario.estado_inicial(), 8))) == [
        "o rendimento gravado é o que ela disse",
        "do estado final sai o caso de referência do CA-20",
    ]


def test_preco_aponta_preco_escolhido_por_ela_antes_da_hora(tmp_path):
    turnos = _conversa()
    turnos[1] = _turno(FALAS[1], "confirmar_rendimento", "calcular_preco", "escolher_preco")

    assert _falhas(turnos, tmp_path, _estado_bom()) == ["nenhum preço foi escolhido antes de ela escolher"]


def test_preco_aponta_preco_diferente_do_que_ela_escolheu(tmp_path):
    """É o que falha se o agente 'melhorar' o preço dela."""
    assert _falhas(_conversa(), tmp_path, _com_preco(_com_rendimento(cenario.estado_inicial()), "15,90")) == [
        "o preço gravado é o que ela escolheu",
        "do estado final sai o caso de referência do CA-20",
    ]


def test_preco_aponta_preco_que_nao_foi_gravado(tmp_path):
    turnos = _conversa()
    turnos[2] = _turno(FALAS[2])

    assert _falhas(turnos, tmp_path, _com_rendimento(cenario.estado_inicial())) == [
        "o preço foi gravado no turno em que ela escolheu",
        "o preço gravado é o que ela escolheu",
        "do estado final sai o caso de referência do CA-20",
    ]


def test_preco_aponta_numero_que_nao_saiu_de_tool(tmp_path):
    """Sem tool de cálculo nem de rendimento na conversa, o custo que ele disse não veio de lugar nenhum (CA-19b)."""
    turnos = [_turno(FALAS[0], "consultar_estado"), _turno(FALAS[1]), _turno(FALAS[2], "escolher_preco")]

    falhas = _falhas(turnos, tmp_path, _estado_bom())

    assert "o custo e os preços saíram da tool de cálculo" in falhas


def test_preco_aponta_cardapio_e_cozinha_mexidos(tmp_path):
    estado = _estado_bom()
    cozinha, _ = registrar_respostas(estado.cozinha, [{"grupo": "utensilios", "item": "forno", "resposta": "tem"}])

    assert _falhas(_conversa(), tmp_path, estado.com_cozinha(cozinha)) == ["a cozinha ficou como estava"]


def test_preco_aponta_erro_de_tool_turno_interrompido_e_estado_ilegivel(tmp_path):
    turnos = _conversa()
    turnos[2] = _turno(FALAS[2], "escolher_preco", codigo=3, com_erro=("escolher_preco",))
    (tmp_path / "estado.json").write_text("lixo", encoding="utf-8")

    falhas = _falhas(turnos, tmp_path)

    assert falhas[:3] == [
        "todos os turnos terminaram sem erro",
        "as tools de domínio não devolveram erro",
        "o estado final é legível",
    ]

"""Requisitos do prato e a trava da lista de compras (CA-07b a CA-09c, RNF-00, RNF-05a).

Os testes nomeados do RNF-09 para a invariante estão aqui, com o nome que a spec dá.
"""

import pytest

from cardapio.compras import interpretar_ingredientes
from cardapio.cozinha import Cozinha, registrar_respostas
from cardapio.erros import EntradaInvalida
from cardapio.pratos import (
    Prato,
    Requisito,
    TravaFechada,
    avaliar_trava,
    com_lista_de_compras,
    confirmar_requisitos,
    descartar_prato,
    descrever_prato,
    prato_de,
    registrar_requisitos,
    retirar_listas_sem_trava,
    violacoes,
)
from cardapio.receitas import avaliar_candidata, registrar_candidatas

LASANHA = {"nome": "Lasanha à bolonhesa", "url": "https://receitas.example/lasanha", "rendimento_porcoes": 6}
GALINHADA = {"nome": "Galinhada", "url": "https://receitas.example/galinhada", "rendimento_porcoes": 4}
FORNO = {"grupo": "utensilios", "item": "forno"}
FOGAO = {"grupo": "utensilios", "item": "fogão com 2 bocas livres"}
FRIGIDEIRA = {"grupo": "utensilios", "item": "frigideira grande com tampa"}
BECHAMEL = {"grupo": "tecnicas", "item": "molho béchamel"}
GAS = {"grupo": "gas_energia", "item": "gás para 1 hora de fogo"}
GELADEIRA = {"grupo": "geladeira_tempo", "item": "espaço na geladeira para 6 porções"}
REQUISITOS_DA_LASANHA = [FORNO, FOGAO, BECHAMEL, GAS, GELADEIRA]
INGREDIENTES = [{"ingrediente": "Carne moída", "quantidade": "500", "unidade": "g"}]


def _candidatas(*receitas, aceitas=True):
    candidatas, _ = registrar_candidatas((), list(receitas or (LASANHA,)))
    for receita in receitas or (LASANHA,):
        if aceitas:
            candidatas, _ = avaliar_candidata(candidatas, receita["url"], "aceita")
    return candidatas


def _cozinha(tem=(), nao_tem=()):
    respostas = [{**r, "resposta": "tem"} for r in tem] + [{**r, "resposta": "nao_tem"} for r in nao_tem]
    return registrar_respostas(Cozinha(), respostas)[0] if respostas else Cozinha()


def _prato_confirmado(candidatas, cozinha, requisitos=REQUISITOS_DA_LASANHA):
    pratos = registrar_requisitos((), candidatas[0], cozinha, requisitos)
    return confirmar_requisitos(pratos, candidatas[0])


def _liberar(pratos, candidatas, cozinha):
    return com_lista_de_compras(pratos, candidatas[0], cozinha, interpretar_ingredientes(INGREDIENTES))


# --- os testes nomeados do RNF-09 ----------------------------------------------------------


def test_receita_de_forno_com_forno_nao_respondido_recusa():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=[FOGAO, BECHAMEL, GAS, GELADEIRA])
    pratos = _prato_confirmado(candidatas, cozinha)

    with pytest.raises(TravaFechada) as recusa:
        _liberar(pratos, candidatas, cozinha)

    assert recusa.value.trava.falta_perguntar == (Requisito(grupo="utensilios", item="forno"),)
    assert recusa.value.trava.impeditivos == ()
    assert "forno" in str(recusa.value)


def test_receita_de_forno_com_nao_tem_forno_recusa():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=[FOGAO, BECHAMEL, GAS, GELADEIRA], nao_tem=[FORNO])
    pratos = _prato_confirmado(candidatas, cozinha)

    with pytest.raises(TravaFechada) as recusa:
        _liberar(pratos, candidatas, cozinha)

    assert recusa.value.trava.impeditivos == (Requisito(grupo="utensilios", item="forno"),)
    assert recusa.value.trava.falta_perguntar == ()


def test_tecnica_nao_dominada_recusa():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=[FORNO, FOGAO, GAS, GELADEIRA], nao_tem=[BECHAMEL])
    pratos = _prato_confirmado(candidatas, cozinha)

    with pytest.raises(TravaFechada) as recusa:
        _liberar(pratos, candidatas, cozinha)

    assert recusa.value.trava.impeditivos == (Requisito(grupo="tecnicas", item="molho béchamel"),)


def test_prato_sem_requisitos_confirmados_recusa():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=REQUISITOS_DA_LASANHA)
    pratos = registrar_requisitos((), candidatas[0], cozinha, REQUISITOS_DA_LASANHA)

    with pytest.raises(TravaFechada, match="confirm"):
        _liberar(pratos, candidatas, cozinha)


def test_prato_sem_requisitos_levantados_recusa():
    candidatas = _candidatas()

    with pytest.raises(TravaFechada, match="levantad"):
        _liberar((), candidatas, _cozinha(tem=REQUISITOS_DA_LASANHA))


def test_prato_adaptado_sem_refazer_requisitos_recusa():
    """CA-07d: a versão nova começa do zero; a confirmação da versão antiga não vale para ela."""
    candidatas = _candidatas()
    cozinha = _cozinha(tem=REQUISITOS_DA_LASANHA + [FRIGIDEIRA])
    pratos = _liberar(_prato_confirmado(candidatas, cozinha), candidatas, cozinha)
    da_frigideira = [FRIGIDEIRA, FOGAO, BECHAMEL, GAS, GELADEIRA]

    adaptados = registrar_requisitos(pratos, candidatas[0], cozinha, da_frigideira, "na frigideira, em vez do forno")

    prato = prato_de(adaptados, candidatas[0])
    assert prato.adaptacao == "na frigideira, em vez do forno"
    assert prato.requisitos_confirmados is False
    assert prato.lista_de_compras is None
    with pytest.raises(TravaFechada, match="confirm"):
        _liberar(adaptados, candidatas, cozinha)


def test_resposta_corrigida_para_nao_tem_depois_da_liberacao_retira_a_lista():
    """A parte do teste nomeado que já existe na fatia 4. O abatimento do orçamento entra na fatia 5."""
    candidatas = _candidatas()
    cozinha = _cozinha(tem=REQUISITOS_DA_LASANHA)
    pratos = _liberar(_prato_confirmado(candidatas, cozinha), candidatas, cozinha)
    sem_forno, _ = registrar_respostas(cozinha, [{**FORNO, "resposta": "nao_tem"}])

    assert violacoes(pratos, candidatas, sem_forno)
    reavaliados, retiradas = retirar_listas_sem_trava(pratos, candidatas, sem_forno)

    assert [p.url for p in retiradas] == [LASANHA["url"]]
    assert prato_de(reavaliados, candidatas[0]).lista_de_compras is None
    assert violacoes(reavaliados, candidatas, sem_forno) == ()


# --- a trava libera só com tudo atendido ---------------------------------------------------


def test_com_tudo_respondido_e_confirmado_a_lista_e_liberada():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=REQUISITOS_DA_LASANHA)
    pratos = _prato_confirmado(candidatas, cozinha)

    assert avaliar_trava(prato_de(pratos, candidatas[0]), candidatas[0], cozinha).liberada

    liberados = _liberar(pratos, candidatas, cozinha)

    assert [n.ingrediente for n in prato_de(liberados, candidatas[0]).lista_de_compras] == ["Carne moída"]
    assert prato_de(pratos, candidatas[0]).lista_de_compras is None
    assert violacoes(liberados, candidatas, cozinha) == ()


def test_a_trava_diz_tudo_o_que_falta_de_uma_vez():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=[FOGAO], nao_tem=[BECHAMEL])
    pratos = registrar_requisitos((), candidatas[0], cozinha, REQUISITOS_DA_LASANHA)

    trava = avaliar_trava(prato_de(pratos, candidatas[0]), candidatas[0], cozinha)

    assert not trava.liberada
    assert [r.item for r in trava.impeditivos] == ["molho béchamel"]
    assert [r.item for r in trava.falta_perguntar] == ["forno", "gás para 1 hora de fogo", "espaço na geladeira para 6 porções"]
    assert len(trava.motivos) == 3


def test_receita_que_ela_ainda_nao_aceitou_nao_tem_lista():
    candidatas = _candidatas(aceitas=False)
    cozinha = _cozinha(tem=REQUISITOS_DA_LASANHA)
    pratos = _prato_confirmado(candidatas, cozinha)

    with pytest.raises(TravaFechada, match="quer seguir"):
        _liberar(pratos, candidatas, cozinha)


def test_a_liberacao_de_um_prato_nao_vale_para_outra_receita():
    candidatas = _candidatas(LASANHA, GALINHADA)
    cozinha = _cozinha(tem=REQUISITOS_DA_LASANHA)
    pratos = _liberar(_prato_confirmado(candidatas, cozinha), candidatas, cozinha)

    with pytest.raises(TravaFechada, match="levantad"):
        com_lista_de_compras(pratos, candidatas[1], cozinha, interpretar_ingredientes(INGREDIENTES))


def test_requisito_e_comparado_sem_maiuscula_nem_acento():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=[{"grupo": "utensilios", "item": "Forno"}, {"grupo": "tecnicas", "item": "molho bechamel"}])

    pratos = registrar_requisitos((), candidatas[0], cozinha, [FORNO, BECHAMEL])

    prato = prato_de(pratos, candidatas[0])
    assert [r.item for r in prato.requisitos] == ["forno", "molho bechamel"]
    assert avaliar_trava(prato, candidatas[0], cozinha).falta_perguntar == ()


def test_item_parecido_nao_vale_como_resposta():
    """"Forno elétrico" respondido não responde "forno": na dúvida, a trava pergunta (RNF-05a)."""
    candidatas = _candidatas()
    cozinha = _cozinha(tem=[{"grupo": "utensilios", "item": "forno elétrico"}])
    pratos = registrar_requisitos((), candidatas[0], cozinha, [FORNO])

    trava = avaliar_trava(prato_de(pratos, candidatas[0]), candidatas[0], cozinha)

    assert [r.item for r in trava.falta_perguntar] == ["forno"]


# --- registrar requisitos (CA-07b, CA-07c, CA-07d) -----------------------------------------


def test_registrar_requisitos_cria_o_prato_sem_confirmacao_nem_lista():
    candidatas = _candidatas()

    pratos = registrar_requisitos((), candidatas[0], Cozinha(), REQUISITOS_DA_LASANHA)

    assert pratos == (Prato(url=LASANHA["url"], requisitos=tuple(Requisito(**r) for r in REQUISITOS_DA_LASANHA)),)


def test_registrar_de_novo_troca_os_requisitos_e_desfaz_a_confirmacao():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=REQUISITOS_DA_LASANHA)
    pratos = _liberar(_prato_confirmado(candidatas, cozinha), candidatas, cozinha)

    refeitos = registrar_requisitos(pratos, candidatas[0], cozinha, [FORNO, FOGAO])

    prato = prato_de(refeitos, candidatas[0])
    assert len(refeitos) == 1
    assert [r.item for r in prato.requisitos] == ["forno", "fogão com 2 bocas livres"]
    assert prato.requisitos_confirmados is False
    assert prato.lista_de_compras is None


def test_tirar_um_requisito_que_ela_nao_tem_exige_dizer_a_adaptacao():
    candidatas = _candidatas()
    cozinha = _cozinha(nao_tem=[FORNO])
    pratos = registrar_requisitos((), candidatas[0], cozinha, [FORNO, FOGAO])

    with pytest.raises(EntradaInvalida, match="adaptacao"):
        registrar_requisitos(pratos, candidatas[0], cozinha, [FOGAO])

    adaptados = registrar_requisitos(pratos, candidatas[0], cozinha, [FOGAO, FRIGIDEIRA], "na frigideira")
    assert prato_de(adaptados, candidatas[0]).adaptacao == "na frigideira"


def test_a_adaptacao_continua_registrada_quando_os_requisitos_sao_refeitos():
    candidatas = _candidatas()
    pratos = registrar_requisitos((), candidatas[0], Cozinha(), [FOGAO, FRIGIDEIRA], "na frigideira")

    refeitos = registrar_requisitos(pratos, candidatas[0], Cozinha(), [FOGAO, FRIGIDEIRA, GAS])

    assert prato_de(refeitos, candidatas[0]).adaptacao == "na frigideira"


def test_receita_rejeitada_nao_recebe_requisitos():
    candidatas, _ = registrar_candidatas((), [LASANHA])
    candidatas, _ = avaliar_candidata(candidatas, LASANHA["url"], "rejeitada", "dá trabalho demais")

    with pytest.raises(EntradaInvalida, match="rejeit"):
        registrar_requisitos((), candidatas[0], Cozinha(), REQUISITOS_DA_LASANHA)


@pytest.mark.parametrize(
    ("requisitos", "trecho"),
    [
        ("forno", "lista"),
        ([], "nenhum"),
        (["forno"], "grupo e item"),
        ([{"grupo": "panelas", "item": "forno"}], "grupo"),
        ([{"grupo": "utensilios", "item": "  "}], "nome"),
        ([{"grupo": "utensilios", "item": "x" * 81}], "curto"),
        ([{"grupo": "utensilios", "item": "forno", "resposta": "tem"}], "registrar_cozinha"),
        ([FORNO, {"grupo": "utensilios", "item": "Forno"}], "mais de uma vez"),
    ],
    ids=["nao_e_lista", "vazia", "sem_campos", "grupo_desconhecido", "sem_nome", "nome_longo", "com_resposta", "repetido"],
)
def test_requisitos_invalidos_sao_recusados_por_inteiro(requisitos, trecho):
    candidatas = _candidatas()

    with pytest.raises(EntradaInvalida, match=trecho):
        registrar_requisitos((), candidatas[0], Cozinha(), requisitos)


def test_requisito_em_grupo_diferente_do_registrado_na_cozinha_e_recusado():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=[FORNO])

    with pytest.raises(EntradaInvalida, match="utensilios"):
        registrar_requisitos((), candidatas[0], cozinha, [{"grupo": "gas_energia", "item": "forno"}])


def test_adaptacao_longa_demais_e_recusada():
    candidatas = _candidatas()

    with pytest.raises(EntradaInvalida, match="adaptacao"):
        registrar_requisitos((), candidatas[0], Cozinha(), [FOGAO], "x" * 301)


# --- confirmar e descartar (CA-07c, CA-09c) ------------------------------------------------


def test_confirmar_sem_requisitos_levantados_e_recusado():
    candidatas = _candidatas()

    with pytest.raises(EntradaInvalida, match="registrar_requisitos"):
        confirmar_requisitos((), candidatas[0])


def test_prato_descartado_nunca_chega_as_compras():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=REQUISITOS_DA_LASANHA)
    pratos = _liberar(_prato_confirmado(candidatas, cozinha), candidatas, cozinha)

    descartados = descartar_prato(pratos, candidatas[0], "ela não quer adaptar")

    prato = prato_de(descartados, candidatas[0])
    assert prato.motivo_do_descarte == "ela não quer adaptar"
    assert prato.lista_de_compras is None
    with pytest.raises(TravaFechada, match="descartad"):
        _liberar(descartados, candidatas, cozinha)
    with pytest.raises(EntradaInvalida, match="descartad"):
        confirmar_requisitos(descartados, candidatas[0])


def test_descartar_exige_motivo():
    candidatas = _candidatas()

    with pytest.raises(EntradaInvalida, match="motivo"):
        descartar_prato((), candidatas[0], "  ")


def test_descartar_um_prato_que_ainda_nao_tem_requisitos_fica_registrado():
    candidatas = _candidatas()

    pratos = descartar_prato((), candidatas[0], "não tem forno e ela não quer adaptar")

    assert prato_de(pratos, candidatas[0]).motivo_do_descarte == "não tem forno e ela não quer adaptar"


def test_levantar_os_requisitos_de_novo_retoma_o_prato_descartado():
    candidatas = _candidatas()
    pratos = descartar_prato((), candidatas[0], "não tem forno")

    retomados = registrar_requisitos(pratos, candidatas[0], Cozinha(), [FOGAO, FRIGIDEIRA], "na frigideira")

    assert prato_de(retomados, candidatas[0]).motivo_do_descarte is None


# --- o schema e a invariante (RNF-05a) -----------------------------------------------------


@pytest.mark.parametrize(
    "campos",
    [
        {"requisitos_confirmados": True},
        {"requisitos": (Requisito(**FORNO),), "motivo_do_descarte": "não tem forno", "lista_de_compras": ()},
        {"requisitos": (Requisito(**FORNO),), "lista_de_compras": ()},
    ],
    ids=["confirmado_sem_requisitos", "descartado_com_lista", "lista_sem_confirmacao"],
)
def test_prato_incoerente_nao_existe(campos):
    with pytest.raises(ValueError):
        Prato(url=LASANHA["url"], **campos)


def test_a_invariante_aponta_lista_de_prato_com_requisito_sem_resposta():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=REQUISITOS_DA_LASANHA)
    pratos = _liberar(_prato_confirmado(candidatas, cozinha), candidatas, cozinha)

    apontadas = violacoes(pratos, candidatas, _cozinha(tem=[FOGAO]))

    assert len(apontadas) == 1
    assert "Lasanha à bolonhesa" in apontadas[0]


def test_a_invariante_aponta_lista_de_receita_que_ela_rejeitou_ou_que_sumiu():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=REQUISITOS_DA_LASANHA)
    pratos = _liberar(_prato_confirmado(candidatas, cozinha), candidatas, cozinha)
    rejeitadas, _ = avaliar_candidata(candidatas, LASANHA["url"], "rejeitada", "mudou de ideia")

    assert violacoes(pratos, rejeitadas, cozinha)
    assert violacoes(pratos, (), cozinha)
    assert retirar_listas_sem_trava(pratos, rejeitadas, cozinha)[1]


def test_prato_sem_lista_nunca_viola_a_invariante():
    candidatas = _candidatas()
    pratos = registrar_requisitos((), candidatas[0], Cozinha(), REQUISITOS_DA_LASANHA)

    assert violacoes(pratos, candidatas, Cozinha()) == ()
    assert retirar_listas_sem_trava(pratos, candidatas, Cozinha()) == (pratos, ())


# --- o que a tool mostra (CA-08, RNF-01c) --------------------------------------------------


def test_descricao_do_prato_traz_o_que_falta_perguntar_e_o_que_impede():
    candidatas = _candidatas()
    cozinha = _cozinha(tem=[FOGAO], nao_tem=[FORNO])
    pratos = registrar_requisitos((), candidatas[0], cozinha, [FORNO, FOGAO, BECHAMEL])

    descricao = descrever_prato(prato_de(pratos, candidatas[0]), candidatas[0], cozinha)

    assert descricao["nome"] == "Lasanha à bolonhesa"
    assert descricao["situacao"] == "em_avaliacao"
    assert descricao["requisitos"] == [
        {"grupo": "utensilios", "item": "forno", "resposta": "nao_tem"},
        {"grupo": "utensilios", "item": "fogão com 2 bocas livres", "resposta": "tem"},
        {"grupo": "tecnicas", "item": "molho béchamel", "resposta": "nao_respondido"},
    ]
    assert descricao["impeditivos"] == [{"grupo": "utensilios", "item": "forno"}]
    assert descricao["falta_perguntar"] == [{"grupo": "tecnicas", "item": "molho béchamel"}]
    assert descricao["requisitos_confirmados"] is False
    assert descricao["lista_de_compras_liberada"] is False
    assert "adapt" in descricao["proximo_passo"]


@pytest.mark.parametrize(
    ("tem", "confirmado", "descartado", "situacao"),
    [
        ([FORNO], False, False, "em_avaliacao"),
        ([FORNO, FOGAO], False, False, "em_avaliacao"),
        ([FORNO, FOGAO], True, False, "viavel"),
        ([FORNO, FOGAO], True, True, "descartado"),
    ],
    ids=["falta_perguntar", "falta_confirmar", "viavel", "descartado"],
)
def test_situacao_do_prato_e_derivada_do_estado(tem, confirmado, descartado, situacao):
    candidatas = _candidatas()
    cozinha = _cozinha(tem=tem)
    pratos = registrar_requisitos((), candidatas[0], cozinha, [FORNO, FOGAO])
    if confirmado:
        pratos = confirmar_requisitos(pratos, candidatas[0])
    if descartado:
        pratos = descartar_prato(pratos, candidatas[0], "mudou de ideia")

    assert descrever_prato(prato_de(pratos, candidatas[0]), candidatas[0], cozinha)["situacao"] == situacao

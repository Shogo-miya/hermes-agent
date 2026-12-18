"""Fechamento dos ingredientes: lista com conversão, compras, saldo e estoque derivados (CA-11 a CA-14, CA-16c).

Os testes nomeados do RNF-09 desta fatia estão aqui: estouro de orçamento e estoque
comprometido entre pratos. O da resposta corrigida depois da liberação está em `test_estado.py`.
"""

from decimal import Decimal

import pytest
from apoio_compras import (
    CREME,
    ESTROGONOFE,
    FRANGO_1KG,
    GALINHADA,
    INGREDIENTES_DA_GALINHADA,
    LASANHA,
    PRECO_DA_LINGUICA,
    PRECO_DO_CHAMPIGNON,
    PRECO_DO_CREME,
    candidata,
    com_precos,
    com_prato,
    estado_base,
    estrogonofe_com_precos,
    galinhada_no_cardapio,
    item,
    lista,
    no_cardapio,
)

from cardapio import orcamento, relato
from cardapio.despensa import montar_despensa
from cardapio.erros import EntradaInvalida
from cardapio.estado import Estado, reavaliar
from cardapio.orcamento import ForaDoOrcamento, ListaEmAberto
from cardapio.planilha import ler_planilha
from cardapio.pratos import TravaFechada, registrar_requisitos
from cardapio.receitas import avaliar_candidata

MASSA = {"ingrediente": "Massa para lasanha", "quantidade": "500", "unidade": "g"}
MUSSARELA_800G = {"ingrediente": "Queijo mussarela", "quantidade": "800", "unidade": "g"}
QUEIJO_PROPOSTO = {"ingrediente": "Queijo", "quantidade": "200", "unidade": "g", "item_da_despensa": "Queijo mussarela"}
FONTE = "https://mercado.example/massa-para-lasanha"
ESTIMATIVA_DA_MASSA = {"ingrediente": "Massa para lasanha", "embalagem": "500 g", "preco": "6,90", "fonte": FONTE}


def _lasanha(*ingredientes, estado=None):
    return com_prato(estado or estado_base(), LASANHA, list(ingredientes))


def _item(*ingredientes, estado=None):
    return item(_lasanha(*ingredientes, estado=estado), LASANHA, ingredientes[0]["ingrediente"])


def _estimar(estado, receita, *estimativas):
    return estado.com_pratos(orcamento.estimar_compras(estado.quadro, candidata(estado, receita), list(estimativas)))


def _corresponder(estado, receita, ingrediente, item_da_despensa):
    pratos = orcamento.confirmar_correspondencia(estado.quadro, candidata(estado, receita), ingrediente, item_da_despensa)
    return estado.com_pratos(pratos)


def _rejeitar(estado, receita):
    candidatas, _ = avaliar_candidata(estado.candidatas, receita["url"], "rejeitada", "mudou de ideia")
    return estado.com_candidatas(candidatas)


# --- necessário, estoque e falta (CA-11) ---------------------------------------------------


def test_ingrediente_que_a_despensa_tem_de_sobra():
    assert _item({"ingrediente": "arroz branco tipo 1", "quantidade": "500", "unidade": "g"}) == {
        "ingrediente": "arroz branco tipo 1",
        "necessario": "0,5 kg",
        "necessario_na_base": "0,5 kg",
        "conversao": None,
        "item_da_despensa": "Arroz branco tipo 1",
        "correspondencia": "exata",
        "em_estoque": "5 kg",
        "falta": None,
        "situacao": "tem_o_bastante",
        "compra": None,
        "observacao": None,
    }


def test_ingrediente_que_a_despensa_tem_em_parte():
    achado = _item({"ingrediente": "Arroz branco tipo 1", "quantidade": "6,5", "unidade": "kg"})

    assert (achado["necessario"], achado["em_estoque"], achado["falta"]) == ("6,5 kg", "5 kg", "1,5 kg")
    assert achado["situacao"] == "falta_parte"


def test_ingrediente_contado_por_unidade():
    achado = _item({"ingrediente": "Ovos", "quantidade": 36, "unidade": "un"})

    assert (achado["necessario"], achado["em_estoque"], achado["falta"]) == ("36 un", "30 un", "6 un")


def test_ingrediente_que_nao_esta_na_despensa_falta_inteiro():
    achado = _item(MASSA)

    assert (achado["item_da_despensa"], achado["correspondencia"], achado["em_estoque"]) == (None, None, None)
    assert achado["falta"] == "0,5 kg"
    assert achado["situacao"] == "nao_esta_na_despensa"


def test_sem_despensa_lida_tudo_e_item_a_comprar():
    estado = _lasanha({"ingrediente": "Arroz", "quantidade": "1", "unidade": "kg"}, estado=estado_base().model_copy(update={"despensa": None}))

    assert item(estado, LASANHA, "Arroz")["situacao"] == "nao_esta_na_despensa"


def test_item_da_despensa_com_pendencia_nao_entra_em_conta(planilha_real):
    """CA-02c: a cobertura de chocolate está sem gramatura; não entra em conta até ela responder."""
    com_pendencia = estado_base().com_despensa(montar_despensa(ler_planilha(planilha_real)))

    achado = _item({"ingrediente": "Cobertura de chocolate", "quantidade": "200", "unidade": "g"}, estado=com_pendencia)

    assert achado["situacao"] == "nao_da_para_comparar"
    assert achado["em_estoque"] is None
    assert "pendência" in achado["observacao"]


# --- medidas caseiras (CA-16c, RNF-04) -----------------------------------------------------


def test_medida_caseira_e_convertida_e_aparece_como_aproximacao():
    achado = _item({"ingrediente": "Arroz branco tipo 1", "quantidade": "2", "unidade": "xícaras"})

    assert achado["necessario"] == "2 xícaras"
    assert achado["necessario_na_base"] == "0,384 kg"
    assert "≈" in achado["conversao"]
    assert "aproxima" in achado["conversao"]
    assert (achado["em_estoque"], achado["falta"], achado["situacao"]) == ("5 kg", None, "tem_o_bastante")


def test_a_gosto_vira_a_quantidade_padrao_da_tabela():
    achado = _item({"ingrediente": "Sal", "unidade": "a gosto"})

    assert (achado["necessario"], achado["necessario_na_base"]) == ("a gosto", "0,002 kg")
    assert achado["situacao"] == "tem_o_bastante"
    assert achado["conversao"]


def test_unidade_da_receita_vira_peso_pela_tabela():
    achado = _item({"ingrediente": "Cebola", "quantidade": "2", "unidade": "un"})

    assert (achado["necessario"], achado["necessario_na_base"]) == ("2 un", "0,3 kg")
    assert achado["conversao"]


@pytest.mark.parametrize(
    "ingrediente",
    [
        {"ingrediente": "Couve", "quantidade": "1", "unidade": "punhado"},
        {"ingrediente": "Peito de frango", "quantidade": "2", "unidade": "un"},
    ],
    ids=["medida_fora_da_tabela", "unidade_sem_peso_medio"],
)
def test_medida_sem_entrada_na_tabela_manda_perguntar_a_ela(ingrediente):
    """CA-16c: o que a tabela não tem não é chutado."""
    achado = _item(ingrediente)

    assert achado["situacao"] == "nao_da_para_comparar"
    assert (achado["necessario_na_base"], achado["falta"], achado["conversao"]) == (None, None, None)
    assert achado["em_estoque"] is not None
    assert "pergunte" in achado["observacao"]


def test_item_a_comprar_em_medida_caseira_fica_como_a_receita_escreve_ate_ter_embalagem():
    achado = _item({"ingrediente": "Creme de leite", "quantidade": "1", "unidade": "xícara"})

    assert (achado["situacao"], achado["falta"], achado["necessario_na_base"]) == ("nao_esta_na_despensa", "1 xícara", None)


# --- correspondência com a despensa (CA-11b) -----------------------------------------------


def test_correspondencia_proposta_nao_entra_em_conta_antes_de_ela_confirmar():
    estado = _lasanha(QUEIJO_PROPOSTO)
    achado = item(estado, LASANHA, "Queijo")

    assert (achado["situacao"], achado["correspondencia"]) == ("confirmar_correspondencia", "a_confirmar")
    assert (achado["item_da_despensa"], achado["em_estoque"], achado["falta"]) == ("Queijo mussarela", "0,5 kg", None)
    assert "confirme" in achado["observacao"]
    assert lista(estado, LASANHA)["orcamento"]["falta_fechar"] == ["Queijo"]


def test_correspondencia_confirmada_por_ela_passa_a_contar():
    estado = _corresponder(_lasanha(QUEIJO_PROPOSTO), LASANHA, "queijo", "queijo mussarela")
    achado = item(estado, LASANHA, "Queijo")

    assert (achado["situacao"], achado["correspondencia"]) == ("tem_o_bastante", "confirmada_por_ela")
    assert achado["item_da_despensa"] == "Queijo mussarela"


def test_ela_pode_dizer_outro_item_da_despensa():
    estado = _corresponder(_lasanha(QUEIJO_PROPOSTO), LASANHA, "Queijo", "Queijo parmesão ralado")
    achado = item(estado, LASANHA, "Queijo")

    assert (achado["item_da_despensa"], achado["em_estoque"], achado["situacao"]) == ("Queijo parmesão ralado", "0,2 kg", "tem_o_bastante")


@pytest.mark.parametrize("resposta", [None, "", "  "])
def test_ela_pode_dizer_que_o_ingrediente_e_para_comprar(resposta):
    estado = _corresponder(_lasanha(QUEIJO_PROPOSTO), LASANHA, "Queijo", resposta)
    achado = item(estado, LASANHA, "Queijo")

    assert (achado["situacao"], achado["item_da_despensa"], achado["falta"]) == ("nao_esta_na_despensa", None, "0,2 kg")


def test_correspondencia_so_aceita_nome_que_existe_na_despensa():
    with pytest.raises(EntradaInvalida, match="despensa"):
        _corresponder(_lasanha(QUEIJO_PROPOSTO), LASANHA, "Queijo", "Queijo prato")


def test_correspondencia_de_ingrediente_que_nao_esta_na_lista_e_recusada():
    with pytest.raises(EntradaInvalida, match="lista"):
        _corresponder(_lasanha(QUEIJO_PROPOSTO), LASANHA, "Presunto", "Bacon")


def test_reenviar_a_lista_mantem_a_correspondencia_confirmada_e_o_preco_do_que_continua():
    estado = _corresponder(_lasanha(QUEIJO_PROPOSTO, MASSA), LASANHA, "Queijo", "Queijo mussarela")
    estado = com_precos(estado, LASANHA, {"ingrediente": "Massa para lasanha", "embalagem": "500 g", "preco": "7,50"})

    pratos, _ = orcamento.montar_lista(estado.quadro, candidata(estado, LASANHA), [{**QUEIJO_PROPOSTO, "quantidade": "300"}, MASSA])
    reenviado = estado.com_pratos(pratos)

    assert item(reenviado, LASANHA, "Queijo")["correspondencia"] == "confirmada_por_ela"
    assert item(reenviado, LASANHA, "Massa para lasanha")["compra"]["preco_confirmado"] == "R$ 7,50"


def test_reenviar_a_lista_sem_um_ingrediente_leva_a_compra_dele_junto():
    estado = com_precos(_lasanha(QUEIJO_PROPOSTO, MASSA), LASANHA, {"ingrediente": "Massa para lasanha", "embalagem": "500 g", "preco": "7,50"})

    pratos, _ = orcamento.montar_lista(estado.quadro, candidata(estado, LASANHA), [QUEIJO_PROPOSTO])

    assert pratos[0].compras == ()


def test_montar_a_lista_devolve_o_aviso_do_item_proposto_que_nao_existe():
    estado = _lasanha(MASSA)

    _, avisos = orcamento.montar_lista(
        estado.quadro, candidata(estado, LASANHA), [{**QUEIJO_PROPOSTO, "item_da_despensa": "Queijo prato"}],
    )

    assert "Queijo prato" in avisos[0]


# --- preço estimado e confirmado (CA-12) ---------------------------------------------------


def test_preco_estimado_e_rotulado_e_nao_entra_no_orcamento():
    estado = _estimar(_lasanha(MASSA), LASANHA, ESTIMATIVA_DA_MASSA)
    descrita = lista(estado, LASANHA)
    compra = descrita["itens"][0]["compra"]

    assert compra == {
        "embalagem": "0,5 kg",
        "embalagens": 1,
        "situacao": "estimado",
        "preco_estimado": "R$ 6,90",
        "fonte": FONTE,
        "preco_confirmado": None,
        "custo_estimado": "R$ 6,90",
        "custo": None,
        "conta": "1 embalagem de 0,5 kg × R$ 6,90 = R$ 6,90 (estimativa, falta ela confirmar)",
        "sobra": "0 kg",
    }
    assert descrita["orcamento"]["custo"] == "R$ 0,00"
    assert descrita["orcamento"]["custo_com_estimativas"] == "R$ 6,90"
    assert descrita["orcamento"]["conta_fechada"] is False
    assert descrita["orcamento"]["falta_fechar"] == ["Massa para lasanha"]


def test_so_o_preco_confirmado_por_ela_entra_no_orcamento():
    estado = _estimar(_lasanha(MASSA), LASANHA, ESTIMATIVA_DA_MASSA)
    estado = com_precos(estado, LASANHA, {"ingrediente": "Massa para lasanha", "preco": "7,50"})
    descrita = lista(estado, LASANHA)
    compra = descrita["itens"][0]["compra"]

    assert (compra["situacao"], compra["preco_estimado"], compra["preco_confirmado"]) == ("confirmado", "R$ 6,90", "R$ 7,50")
    assert compra["custo"] == "R$ 7,50"
    assert compra["conta"] == "1 embalagem de 0,5 kg × R$ 7,50 = R$ 7,50"
    assert descrita["orcamento"] == {
        "inicial": "R$ 80,00",
        "comprometido_com_outros_pratos": "R$ 0,00",
        "saldo_antes": "R$ 80,00",
        "custo": "R$ 7,50",
        "custo_com_estimativas": "R$ 7,50",
        "conta_fechada": True,
        "falta_fechar": [],
        "cabe": True,
        "saldo_depois": "R$ 72,50",
        "passa_em": None,
        "conta": "R$ 80,00 − R$ 7,50 = R$ 72,50",
    }


def test_embalagem_fechada_abate_a_embalagem_inteira_e_a_sobra_aparece():
    """CA-12b: faltam 300 g, o mercado vende 500 g: paga a embalagem inteira e sobram 200 g."""
    estado = com_precos(_lasanha(MUSSARELA_800G), LASANHA, {"ingrediente": "Queijo mussarela", "embalagem": "500 g", "preco": "22,00"})
    achado = item(estado, LASANHA, "Queijo mussarela")

    assert (achado["em_estoque"], achado["falta"], achado["situacao"]) == ("0,5 kg", "0,3 kg", "falta_parte")
    assert (achado["compra"]["embalagens"], achado["compra"]["custo"], achado["compra"]["sobra"]) == (1, "R$ 22,00", "0,2 kg")
    assert lista(estado, LASANHA)["orcamento"]["custo"] == "R$ 22,00"


def test_quando_uma_embalagem_nao_basta_a_tool_conta_quantas():
    estado = com_precos(_lasanha(MASSA), LASANHA, {"ingrediente": "Massa para lasanha", "embalagem": "200 g", "preco": "3,80"})
    compra = item(estado, LASANHA, "Massa para lasanha")["compra"]

    assert (compra["embalagens"], compra["custo"], compra["sobra"]) == (3, "R$ 11,40", "0,1 kg")
    assert compra["conta"] == "3 embalagens de 0,2 kg × R$ 3,80 = R$ 11,40"


def test_a_sobra_de_uma_embalagem_fica_disponivel_para_o_prato_seguinte():
    """CA-12b: a sobra entra no estoque, para item da despensa e para item que não estava nela."""
    estado = _lasanha(MUSSARELA_800G, MASSA)
    estado = com_precos(
        estado, LASANHA,
        {"ingrediente": "Queijo mussarela", "embalagem": "500 g", "preco": "22,00"},
        {"ingrediente": "Massa para lasanha", "embalagem": "1 kg", "preco": "12,00"},
    )
    estado = com_prato(no_cardapio(estado, LASANHA), GALINHADA, [
        {"ingrediente": "Queijo mussarela", "quantidade": "300", "unidade": "g"},
        {"ingrediente": "massa para lasanha", "quantidade": "300", "unidade": "g"},
    ])
    queijo, massa = lista(estado, GALINHADA)["itens"]

    assert (queijo["em_estoque"], queijo["falta"], queijo["situacao"]) == ("0,2 kg", "0,1 kg", "falta_parte")
    assert (massa["em_estoque"], massa["falta"], massa["situacao"]) == ("0,5 kg", None, "tem_o_bastante")
    assert "sobra" in massa["observacao"]


def test_medida_caseira_de_item_a_comprar_e_convertida_para_a_base_da_embalagem():
    estado = _lasanha({"ingrediente": "Creme de leite", "quantidade": "1", "unidade": "xícara"})
    estado = com_precos(estado, LASANHA, {"ingrediente": "Creme de leite", "embalagem": "200 g", "preco": "4,50"})
    achado = item(estado, LASANHA, "Creme de leite")

    assert (achado["necessario_na_base"], achado["falta"]) == ("0,24 kg", "0,24 kg")
    assert "≈" in achado["conversao"]
    assert (achado["compra"]["embalagens"], achado["compra"]["custo"], achado["compra"]["sobra"]) == (2, "R$ 9,00", "0,16 kg")


def test_item_vendido_por_unidade():
    estado = _lasanha({"ingrediente": "Milho verde em lata", "quantidade": "2", "unidade": "un"})
    estado = com_precos(estado, LASANHA, {"ingrediente": "Milho verde em lata", "embalagem": "1 un", "preco": "4,25"})

    assert item(estado, LASANHA, "Milho verde em lata")["compra"]["custo"] == "R$ 8,50"


@pytest.mark.parametrize(
    ("ingredientes", "compra", "trecho"),
    [
        ([MASSA], {"ingrediente": "Presunto", "embalagem": "200 g", "preco": "8,00"}, "lista"),
        ([MASSA, FRANGO_1KG], {"ingrediente": "Peito de frango", "embalagem": "1 kg", "preco": "14,00"}, "não precisa"),
        ([QUEIJO_PROPOSTO], {"ingrediente": "Queijo", "embalagem": "500 g", "preco": "22,00"}, "confirm"),
        ([MUSSARELA_800G], {"ingrediente": "Queijo mussarela", "embalagem": "500 ml", "preco": "22,00"}, "kg"),
        ([MASSA], {"ingrediente": "Massa para lasanha", "embalagem": "1 un", "preco": "7,00"}, "pergunte"),
        (
            [{"ingrediente": "Champignon", "quantidade": "1", "unidade": "xícara"}],
            {"ingrediente": "Champignon", "embalagem": "200 g", "preco": "14,00"},
            "pergunte",
        ),
    ],
    ids=[
        "fora_da_lista", "tem_o_bastante", "correspondencia_pendente", "base_diferente_da_despensa",
        "peso_em_embalagem_por_unidade", "medida_sem_conversao",
    ],
)
def test_compra_que_nao_fecha_com_a_lista_e_recusada(ingredientes, compra, trecho):
    estado = _lasanha(*ingredientes)

    with pytest.raises(EntradaInvalida, match=trecho):
        com_precos(estado, LASANHA, compra)
    with pytest.raises(EntradaInvalida, match=trecho):
        _estimar(estado, LASANHA, {**compra, "fonte": FONTE})


def test_compra_sem_lista_montada_e_recusada():
    """CA-09: sem a trava aberta não há lista, e sem lista não há preço nem compra."""
    estado = _lasanha(MASSA)
    sem_lista = estado.com_pratos(registrar_requisitos(estado.pratos, candidata(estado, LASANHA), estado.cozinha, [{"grupo": "utensilios", "item": "forno"}]))

    with pytest.raises(EntradaInvalida, match="montar_lista_de_compras"):
        _estimar(sem_lista, LASANHA, ESTIMATIVA_DA_MASSA)
    with pytest.raises(EntradaInvalida, match="montar_lista_de_compras"):
        com_precos(sem_lista, LASANHA, {"ingrediente": "Massa para lasanha", "embalagem": "500 g", "preco": "7,50"})
    with pytest.raises(EntradaInvalida, match="montar_lista_de_compras"):
        _corresponder(sem_lista, LASANHA, "Massa para lasanha", "Farinha de trigo")


# --- orçamento único e cumulativo (CA-13) --------------------------------------------------


def test_compra_que_estoura_o_orcamento_e_recusada():
    """Teste nomeado do RNF-09: estouro de orçamento. Saldo de R$ 20,00, compra de R$ 32,00."""
    estado = estrogonofe_com_precos(galinhada_no_cardapio())
    conta = lista(estado, ESTROGONOFE)["orcamento"]

    assert (conta["comprometido_com_outros_pratos"], conta["saldo_antes"], conta["custo"]) == ("R$ 60,00", "R$ 20,00", "R$ 32,00")
    assert (conta["cabe"], conta["passa_em"], conta["saldo_depois"]) == (False, "R$ 12,00", None)
    with pytest.raises(ForaDoOrcamento, match=r"R\$ 12,00"):
        no_cardapio(estado, ESTROGONOFE)
    assert estado.cardapio == (GALINHADA["url"],)


def test_compra_que_usa_o_saldo_inteiro_cabe():
    estado = com_prato(galinhada_no_cardapio(), ESTROGONOFE, [FRANGO_1KG, CREME])
    estado = com_precos(estado, ESTROGONOFE, {"ingrediente": "Creme de leite", "embalagem": "200 g", "preco": "10,00"})

    incluido = no_cardapio(estado, ESTROGONOFE)

    assert incluido.cardapio == (GALINHADA["url"], ESTROGONOFE["url"])
    assert lista(incluido, ESTROGONOFE)["orcamento"]["saldo_depois"] == "R$ 0,00"
    assert relato.descrever_orcamento(incluido.quadro)["saldo"] == "R$ 0,00"


def test_cada_prato_do_cardapio_abate_o_saldo():
    estado = estrogonofe_com_precos()
    antes = relato.descrever_orcamento(estado.quadro)

    depois = relato.descrever_orcamento(no_cardapio(estado, ESTROGONOFE).quadro)

    assert (antes["gasto"], antes["saldo"], antes["pratos"]) == ("R$ 0,00", "R$ 80,00", [])
    assert (depois["inicial"], depois["gasto"], depois["saldo"]) == ("R$ 80,00", "R$ 32,00", "R$ 48,00")
    assert depois["conta"] == "R$ 80,00 − R$ 32,00 = R$ 48,00"
    assert depois["pratos"] == [{
        "prato": "Estrogonofe de frango",
        "custo": "R$ 32,00",
        "compras": [
            {"ingrediente": "Creme de leite", "conta": "2 embalagens de 0,2 kg × R$ 9,00 = R$ 18,00", "custo": "R$ 18,00"},
            {"ingrediente": "Champignon em conserva", "conta": "1 embalagem de 0,2 kg × R$ 14,00 = R$ 14,00", "custo": "R$ 14,00"},
        ],
    }]


def test_pela_estimativa_ja_da_para_avisar_que_nao_cabe():
    estado = com_prato(galinhada_no_cardapio(), ESTROGONOFE, [FRANGO_1KG, CREME])
    estado = _estimar(estado, ESTROGONOFE, {**PRECO_DO_CREME, "preco": "11,00", "fonte": FONTE})
    conta = lista(estado, ESTROGONOFE)["orcamento"]

    assert (conta["custo"], conta["custo_com_estimativas"], conta["conta_fechada"]) == ("R$ 0,00", "R$ 22,00", False)
    assert (conta["cabe"], conta["passa_em"]) == (False, "R$ 2,00")


def test_sem_preco_nenhum_nao_da_para_dizer_se_cabe():
    conta = lista(com_prato(estado_base(), ESTROGONOFE, [FRANGO_1KG, CREME]), ESTROGONOFE)["orcamento"]

    assert (conta["custo_com_estimativas"], conta["cabe"], conta["saldo_depois"]) == (None, None, None)


def test_prato_com_preco_so_estimado_nao_entra_no_cardapio():
    estado = _estimar(com_prato(estado_base(), ESTROGONOFE, [FRANGO_1KG, CREME]), ESTROGONOFE, {**PRECO_DO_CREME, "fonte": FONTE})

    with pytest.raises(ListaEmAberto, match="Creme de leite"):
        no_cardapio(estado, ESTROGONOFE)


def test_prato_com_correspondencia_por_confirmar_nao_entra_no_cardapio():
    with pytest.raises(ListaEmAberto, match="Queijo"):
        no_cardapio(_lasanha(QUEIJO_PROPOSTO), LASANHA)


def test_prato_sem_lista_montada_nao_entra_no_cardapio():
    estado = estrogonofe_com_precos()
    pratos = registrar_requisitos(estado.pratos, candidata(estado, ESTROGONOFE), estado.cozinha, [{"grupo": "utensilios", "item": "forno"}])

    with pytest.raises(TravaFechada):
        no_cardapio(estado.com_pratos(pratos), ESTROGONOFE)


def test_prato_sem_nada_a_comprar_entra_no_cardapio_sem_gastar():
    estado = no_cardapio(com_prato(estado_base(), GALINHADA, [FRANGO_1KG]), GALINHADA)

    assert estado.cardapio == (GALINHADA["url"],)
    assert relato.descrever_orcamento(estado.quadro)["saldo"] == "R$ 80,00"


def test_incluir_de_novo_nao_repete_o_prato():
    estado = galinhada_no_cardapio()

    assert no_cardapio(estado, GALINHADA).cardapio == (GALINHADA["url"],)


def test_prato_do_cardapio_mostra_a_conta_na_posicao_dele():
    estado = no_cardapio(estrogonofe_com_precos(galinhada_no_cardapio().model_copy(update={"orcamento_inicial": Decimal("100.00")})), ESTROGONOFE)
    da_galinhada, do_estrogonofe = (lista(estado, r) for r in (GALINHADA, ESTROGONOFE))

    assert (da_galinhada["no_cardapio"], do_estrogonofe["no_cardapio"]) == (True, True)
    assert (da_galinhada["orcamento"]["saldo_antes"], da_galinhada["orcamento"]["saldo_depois"]) == ("R$ 100,00", "R$ 40,00")
    assert (do_estrogonofe["orcamento"]["saldo_antes"], do_estrogonofe["orcamento"]["saldo_depois"]) == ("R$ 40,00", "R$ 8,00")
    assert da_galinhada["itens"][0]["em_estoque"] == "2 kg"
    assert do_estrogonofe["itens"][0]["em_estoque"] == "1 kg"


# --- estoque cumulativo (CA-14) ------------------------------------------------------------


def test_estoque_comprometido_com_um_prato_aceito_nao_conta_para_o_seguinte():
    """Teste nomeado do RNF-09: a galinhada já usa 1 kg dos 2 kg de peito de frango."""
    estado = com_prato(galinhada_no_cardapio(), ESTROGONOFE, [{**FRANGO_1KG, "quantidade": "1,5"}])
    achado = item(estado, ESTROGONOFE, "Peito de frango")

    assert (achado["necessario"], achado["em_estoque"], achado["falta"]) == ("1,5 kg", "1 kg", "0,5 kg")
    assert achado["situacao"] == "falta_parte"
    assert "Galinhada" in achado["observacao"]


def test_prato_que_ainda_nao_esta_no_cardapio_nao_compromete_o_estoque():
    estado = com_precos(com_prato(estado_base(), GALINHADA, INGREDIENTES_DA_GALINHADA), GALINHADA, PRECO_DA_LINGUICA)
    estado = com_prato(estado, ESTROGONOFE, [{**FRANGO_1KG, "quantidade": "1,5"}])

    assert item(estado, ESTROGONOFE, "Peito de frango")["em_estoque"] == "2 kg"


def test_estoque_mostra_so_o_que_mudou_em_relacao_a_despensa():
    estoque = relato.descrever_estoque(galinhada_no_cardapio().quadro)

    assert estoque == [{
        "item": "Peito de frango",
        "na_despensa": "2 kg",
        "comprometido": "1 kg",
        "comprado": None,
        "disponivel": "1 kg",
    }]
    assert relato.descrever_estoque(estado_base().quadro) == []


# --- voltar atrás devolve saldo e estoque (CA-10b, CA-22, ADR 0003) ------------------------


def test_retirar_um_prato_aceito_devolve_o_saldo_e_o_estoque():
    """ADR 0003, "Como verificar": saldo e estoque voltam aos valores anteriores, sem estorno."""
    estado = com_prato(galinhada_no_cardapio(), ESTROGONOFE, [{**FRANGO_1KG, "quantidade": "1,5"}])

    reavaliado, retiradas = reavaliar(_rejeitar(estado, GALINHADA))

    assert retiradas == ("Galinhada",)
    assert reavaliado.cardapio == ()
    assert relato.descrever_orcamento(reavaliado.quadro)["saldo"] == "R$ 80,00"
    assert item(reavaliado, ESTROGONOFE, "Peito de frango")["em_estoque"] == "2 kg"
    assert relato.descrever_estoque(reavaliado.quadro) == []


def test_prato_que_dependia_da_sobra_de_outro_sai_do_cardapio_junto():
    estado = com_precos(_lasanha(MASSA), LASANHA, {"ingrediente": "Massa para lasanha", "embalagem": "1 kg", "preco": "12,00"})
    estado = com_prato(no_cardapio(estado, LASANHA), GALINHADA, [{**MASSA, "quantidade": "300"}])
    estado = no_cardapio(estado, GALINHADA)

    reavaliado, retiradas = reavaliar(_rejeitar(estado, LASANHA))

    assert retiradas == ("Lasanha à bolonhesa",)
    assert reavaliado.cardapio == ()
    assert orcamento.fora_do_cardapio(estado.quadro, reavaliado.quadro) == ("Lasanha à bolonhesa", "Galinhada")
    assert reavaliado.pratos[1].lista_de_compras is not None
    assert item(reavaliado, GALINHADA, "Massa para lasanha")["situacao"] == "nao_esta_na_despensa"


def test_preco_corrigido_que_estoura_tira_do_cardapio_so_o_prato_que_nao_cabe_mais():
    estado = com_prato(galinhada_no_cardapio(), ESTROGONOFE, [FRANGO_1KG, CREME])
    estado = no_cardapio(com_precos(estado, ESTROGONOFE, {**PRECO_DO_CREME, "preco": "10,00"}), ESTROGONOFE)

    corrigido, _ = reavaliar(com_precos(estado, ESTROGONOFE, {"ingrediente": "Creme de leite", "preco": "11,00"}))

    assert corrigido.cardapio == (GALINHADA["url"],)
    assert relato.descrever_orcamento(corrigido.quadro)["saldo"] == "R$ 20,00"
    assert orcamento.fora_do_cardapio(estado.quadro, corrigido.quadro) == ("Estrogonofe de frango",)


def test_reavaliar_nao_mexe_em_cardapio_que_fecha():
    estado = galinhada_no_cardapio()

    assert reavaliar(estado) == (estado, ())


# --- a invariante sobre o cardápio (RNF-05a, CA-13) ----------------------------------------


def test_cardapio_que_fecha_nao_viola_nada():
    assert orcamento.violacoes(galinhada_no_cardapio().quadro) == ()
    assert orcamento.violacoes(Estado().quadro) == ()


def test_prato_no_cardapio_sem_lista_de_compras_e_violacao():
    estado = galinhada_no_cardapio()
    pratos = registrar_requisitos(estado.pratos, candidata(estado, GALINHADA), estado.cozinha, [{"grupo": "utensilios", "item": "forno"}])

    (violacao,) = orcamento.violacoes(estado.com_pratos(pratos).quadro)

    assert "Galinhada" in violacao
    assert "lista" in violacao


def test_cardapio_que_estoura_o_orcamento_e_violacao():
    estado = estrogonofe_com_precos(galinhada_no_cardapio())

    (violacao,) = orcamento.violacoes(estado.com_cardapio((GALINHADA["url"], ESTROGONOFE["url"])).quadro)

    assert "Estrogonofe de frango" in violacao
    assert "orçamento" in violacao


def test_cardapio_com_preco_por_confirmar_e_violacao():
    estado = _estimar(com_prato(estado_base(), ESTROGONOFE, [CREME]), ESTROGONOFE, {**PRECO_DO_CREME, "fonte": FONTE})

    (violacao,) = orcamento.violacoes(estado.com_cardapio((ESTROGONOFE["url"],)).quadro)

    assert "Creme de leite" in violacao


def test_cardapio_com_receita_que_nao_existe_e_violacao():
    assert orcamento.violacoes(estado_base().com_cardapio(("https://receitas.example/sumiu",)).quadro)


# --- o que a tool diz para fazer em seguida ------------------------------------------------


@pytest.mark.parametrize(
    ("montar", "trecho"),
    [
        (lambda: _lasanha(QUEIJO_PROPOSTO), "confirmar_correspondencia"),
        (lambda: _lasanha({"ingrediente": "Couve", "quantidade": "1", "unidade": "punhado"}), "quantidade"),
        (lambda: _lasanha(MASSA), "estimar_compras"),
        (lambda: _estimar(_lasanha(MASSA), LASANHA, ESTIMATIVA_DA_MASSA), "confirmar_compras"),
        (lambda: com_precos(_lasanha(MASSA), LASANHA, {"ingrediente": "Massa para lasanha", "embalagem": "500 g", "preco": "7,50"}), "incluir_no_cardapio"),
        (lambda: estrogonofe_com_precos(galinhada_no_cardapio()), "não cabe"),
        (lambda: galinhada_no_cardapio(), "cardápio"),
    ],
    ids=["correspondencia", "medida", "sem_preco", "estimado", "fechado", "estoura", "no_cardapio"],
)
def test_proximo_passo_da_lista(montar, trecho):
    estado = montar()
    receita = next(r for r in (ESTROGONOFE, LASANHA, GALINHADA) if any(c.url == r["url"] for c in estado.candidatas[-1:]))

    assert trecho in lista(estado, receita)["proximo_passo"]


def test_situacao_dos_pratos_diz_quem_esta_no_cardapio():
    estado = estrogonofe_com_precos(galinhada_no_cardapio())
    galinhada, estrogonofe = relato.descrever_pratos(estado.quadro)

    assert (galinhada["situacao"], galinhada["no_cardapio"]) == ("aceito", True)
    assert (estrogonofe["situacao"], estrogonofe["no_cardapio"]) == ("viavel", False)
    assert "não cabe" in estrogonofe["proximo_passo"]


def test_precos_confirmados_do_estrogonofe_usam_os_valores_dela():
    estado = estrogonofe_com_precos()
    creme, champignon = (item(estado, ESTROGONOFE, p["ingrediente"])["compra"] for p in (PRECO_DO_CREME, PRECO_DO_CHAMPIGNON))

    assert (creme["embalagens"], creme["custo"]) == (2, "R$ 18,00")
    assert (champignon["embalagens"], champignon["custo"]) == (1, "R$ 14,00")

"""CMV do lote e por porção, parcela a parcela (CA-15, CA-16, CA-16b, CA-16c, CA-12b, CA-19).

Cada teste traz a conta escrita, com os números da planilha real, para ser refeita no papel.
"""

from decimal import Decimal

import pytest
from apoio_compras import candidata, com_prato, estado_base
from apoio_preco import (
    ARROZ_DOCE,
    CARNE,
    DOCE,
    INGREDIENTES_DA_CARNE,
    INGREDIENTES_DA_PIZZA,
    INGREDIENTES_DO_ARROZ_DOCE,
    INGREDIENTES_DO_DOCE,
    INGREDIENTES_DO_QUEIJO,
    PIZZA,
    PRECO_DA_PIZZA,
    PRECO_DO_QUEIJO,
    QUEIJO,
    calculo,
    carne_pronta,
    com_rendimento,
    no_cardapio_com,
    pronto,
)

from cardapio import cmv, orcamento, preco
from cardapio.erros import EntradaInvalida
from cardapio.preco import ForaDoCardapio, RendimentoPorConfirmar

ALHO = {"ingrediente": "Alho", "quantidade": "2", "unidade": "dentes"}


def _lote(estado, receita) -> Decimal:
    return cmv.custo_de(estado.quadro, candidata(estado, receita)).lote


# --- o caso de referência e as duas contas à mão ---------------------------------------------


def test_cmv_do_caso_de_referencia_sai_da_planilha_parcela_a_parcela():
    conta = calculo(carne_pronta(), CARNE)["cmv"]

    # 1,5 kg × (42,00 ÷ 1,5 kg) = 42,00; 2 kg × (18,00 ÷ 3 kg) = 12,00; 54,00 ÷ 6 porções = 9,00.
    assert conta["parcelas"] == [
        {
            "ingrediente": "Carne moída (patinho)",
            "origem": "despensa",
            "quantidade": "1,5 kg",
            "custo_unitario": "R$ 28,00 por kg",
            "conta_do_custo_unitario": "R$ 42,00 ÷ 1,5 kg = R$ 28,00 por kg",
            "subtotal": "R$ 42,00",
            "conta": "1,5 kg × R$ 28,00 = R$ 42,00",
            "aproximacao": None,
        },
        {
            "ingrediente": "Batata",
            "origem": "despensa",
            "quantidade": "2 kg",
            "custo_unitario": "R$ 6,00 por kg",
            "conta_do_custo_unitario": "R$ 18,00 ÷ 3 kg = R$ 6,00 por kg",
            "subtotal": "R$ 12,00",
            "conta": "2 kg × R$ 6,00 = R$ 12,00",
            "aproximacao": None,
        },
    ]
    assert (conta["cmv_do_lote"], conta["conta_do_lote"]) == ("R$ 54,00", "R$ 42,00 + R$ 12,00 = R$ 54,00")
    assert (conta["rendimento"], conta["cmv_por_porcao"]) == (6, "R$ 9,00")
    assert conta["conta_por_porcao"] == "R$ 54,00 ÷ 6 porções = R$ 9,00"
    assert conta["nota_de_arredondamento"] is None


def test_cmv_repete_as_duas_contas_a_mao_da_despensa_embalagem_com_peso_e_unidade_sem_peso():
    estado = pronto(DOCE, INGREDIENTES_DO_DOCE)
    conta = calculo(estado, DOCE)["cmv"]
    chantilly, ovos = conta["parcelas"]

    # Chantilly: 1 un 500g por R$ 23,67 → R$ 47,34 por kg. 0,2 kg × 47,34 = 9,468, que aparece como R$ 9,47.
    assert chantilly["conta_do_custo_unitario"] == "R$ 23,67 ÷ 0,5 kg = R$ 47,34 por kg"
    assert (chantilly["conta"], chantilly["subtotal"]) == ("0,2 kg × R$ 47,34 = R$ 9,47", "R$ 9,47")
    # Ovos: 30 un por R$ 24,00 → R$ 0,80 por ovo. 4 × 0,80 = R$ 3,20.
    assert ovos["conta_do_custo_unitario"] == "R$ 24,00 ÷ 30 un = R$ 0,80 por un"
    assert (ovos["conta"], ovos["subtotal"]) == ("4 un × R$ 0,80 = R$ 3,20", "R$ 3,20")
    # Lote: 9,468 + 3,20 = 12,668. Por porção: 12,668 ÷ 4 = 3,167.
    assert _lote(estado, DOCE) == Decimal("12.668")
    assert (conta["cmv_do_lote"], conta["cmv_por_porcao"]) == ("R$ 12,67", "R$ 3,17")
    assert conta["conta_por_porcao"] == "R$ 12,668 ÷ 4 porções = R$ 3,17"


# --- arredondamento só na exibição (RNF-01b) -------------------------------------------------


def test_o_lote_soma_as_parcelas_exatas_e_avisa_quando_a_tela_nao_fecha_por_um_centavo():
    estado = pronto(ARROZ_DOCE, INGREDIENTES_DO_ARROZ_DOCE)
    conta = calculo(estado, ARROZ_DOCE)["cmv"]

    # 0,25 × 47,34 = 11,835 → R$ 11,84; 0,25 × 4,98 = 1,245 → R$ 1,25. Exato: 13,08. Na tela: 11,84 + 1,25 = 13,09.
    assert [p["subtotal"] for p in conta["parcelas"]] == ["R$ 11,84", "R$ 1,25"]
    assert _lote(estado, ARROZ_DOCE) == Decimal("13.08")
    assert conta["cmv_do_lote"] == "R$ 13,08"
    assert conta["conta_do_lote"] == "R$ 11,835 + R$ 1,245 = R$ 13,08"
    assert "R$ 13,09" in conta["nota_de_arredondamento"] and "arredondamento" in conta["nota_de_arredondamento"]
    assert (conta["cmv_por_porcao"], conta["conta_por_porcao"]) == ("R$ 6,54", "R$ 13,08 ÷ 2 porções = R$ 6,54")


# --- origem mista: estoque primeiro, depois a compra (CA-12b, CA-16) --------------------------


def test_ingrediente_com_parte_do_estoque_e_parte_comprada_tem_uma_parcela_por_origem():
    estado = pronto(QUEIJO, INGREDIENTES_DO_QUEIJO, PRECO_DO_QUEIJO)
    conta = calculo(estado, QUEIJO)["cmv"]
    do_estoque, da_compra = conta["parcelas"]

    # 0,5 kg do estoque × R$ 40,00 = 20,00; 0,3 kg do pacote novo × (22,00 ÷ 0,5 kg = 44,00) = 13,20; lote 33,20.
    assert (do_estoque["origem"], do_estoque["quantidade"], do_estoque["subtotal"]) == ("despensa", "0,5 kg", "R$ 20,00")
    assert (da_compra["origem"], da_compra["quantidade"], da_compra["subtotal"]) == ("compra deste prato", "0,3 kg", "R$ 13,20")
    assert da_compra["conta_do_custo_unitario"] == "R$ 22,00 ÷ 0,5 kg = R$ 44,00 por kg"
    assert conta["cmv_do_lote"] == "R$ 33,20"


def test_o_orcamento_abate_a_embalagem_inteira_e_o_cmv_conta_so_o_que_o_prato_usa():
    estado = pronto(QUEIJO, INGREDIENTES_DO_QUEIJO, PRECO_DO_QUEIJO)

    # Pacote de 500 g por R$ 22,00: o saldo cai R$ 22,00; no CMV entram só 0,3 kg dele, R$ 13,20.
    assert orcamento.saldo(estado.quadro) == Decimal("58.00")
    assert _lote(estado, QUEIJO) == Decimal("33.20")


def test_a_sobra_da_compra_de_um_prato_entra_no_seguinte_pelo_preco_que_ela_pagou():
    estado = no_cardapio_com(estado_base(), QUEIJO, INGREDIENTES_DO_QUEIJO, PRECO_DO_QUEIJO)
    estado = pronto(PIZZA, INGREDIENTES_DA_PIZZA, PRECO_DA_PIZZA, estado=estado)
    sobra, compra = calculo(estado, PIZZA)["cmv"]["parcelas"]

    # 0,2 kg que sobraram do pacote do queijo na chapa × 44,00 = 8,80; 0,1 kg do pacote novo × 48,00 = 4,80; lote 13,60.
    assert (sobra["origem"], sobra["quantidade"], sobra["subtotal"]) == ("sobra da compra de Queijo na chapa", "0,2 kg", "R$ 8,80")
    assert (compra["origem"], compra["quantidade"], compra["subtotal"]) == ("compra deste prato", "0,1 kg", "R$ 4,80")
    assert _lote(estado, PIZZA) == Decimal("13.60")
    # O prato anterior continua com a conta dele: a ordem do cardápio decide quem usa o quê.
    assert _lote(estado, QUEIJO) == Decimal("33.20")


def test_o_segundo_prato_usa_o_que_o_primeiro_deixou_no_estoque_da_despensa():
    estado = no_cardapio_com(estado_base(), DOCE, INGREDIENTES_DO_DOCE)
    estado = pronto(ARROZ_DOCE, INGREDIENTES_DO_ARROZ_DOCE, estado=estado)

    # O doce usou 0,2 kg dos 0,5 kg de chantilly; os 0,25 kg do arroz doce ainda saem da despensa, a R$ 47,34.
    assert [p["origem"] for p in calculo(estado, ARROZ_DOCE)["cmv"]["parcelas"]] == ["despensa", "despensa"]
    assert _lote(estado, ARROZ_DOCE) == Decimal("13.08")


# --- medida caseira e perdas (CA-16c, CA-16d) -------------------------------------------------


def test_medida_caseira_entra_no_cmv_com_a_conversao_marcada_como_aproximacao():
    estado = pronto(CARNE, [*INGREDIENTES_DA_CARNE, ALHO])
    alho = calculo(estado, CARNE)["cmv"]["parcelas"][-1]

    # 2 dentes × 5 g = 0,01 kg; 0,01 kg × (6,00 ÷ 0,3 kg = 20,00) = R$ 0,20.
    assert (alho["quantidade"], alho["subtotal"]) == ("0,01 kg", "R$ 0,20")
    assert "aproxima" in alho["aproximacao"]
    assert _lote(estado, CARNE) == Decimal("54.20")


def test_o_calculo_avisa_que_perdas_e_outros_custos_nao_estao_na_conta():
    observacoes = " ".join(calculo(carne_pronta(), CARNE)["observacoes"])

    assert "perdas" in observacoes
    assert "embalagem" in observacoes and "gás" in observacoes


# --- só prato aceito, com o rendimento confirmado (CA-15, CA-16b) -----------------------------


def test_prato_fora_do_cardapio_nao_tem_cmv():
    estado = com_prato(estado_base(), CARNE, INGREDIENTES_DA_CARNE)

    with pytest.raises(ForaDoCardapio, match="incluir_no_cardapio"):
        preco.calcular(estado.quadro, candidata(estado, CARNE))


def test_sem_o_rendimento_confirmado_por_ela_nao_ha_cmv_por_porcao():
    estado = no_cardapio_com(estado_base(), CARNE, INGREDIENTES_DA_CARNE)

    with pytest.raises(RendimentoPorConfirmar, match="6 porções"):
        preco.calcular(estado.quadro, candidata(estado, CARNE))


def test_o_rendimento_que_ela_corrige_e_o_que_divide_o_lote():
    estado = com_rendimento(no_cardapio_com(estado_base(), CARNE, INGREDIENTES_DA_CARNE), CARNE, "8")
    conta = calculo(estado, CARNE)["cmv"]

    # 54,00 ÷ 8 porções = 6,75.
    assert (conta["rendimento"], conta["cmv_por_porcao"]) == (8, "R$ 6,75")


@pytest.mark.parametrize("porcoes", [0, -2, "meia dúzia", "2,5", None, True])
def test_rendimento_invalido_e_recusado(porcoes):
    estado = no_cardapio_com(estado_base(), CARNE, INGREDIENTES_DA_CARNE)

    with pytest.raises(EntradaInvalida, match="porções"):
        preco.confirmar_rendimento(estado.quadro, candidata(estado, CARNE), porcoes)

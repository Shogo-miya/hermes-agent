"""Tabela de medidas caseiras: xícara, colher, dente, "a gosto" viram kg, L ou un (CA-16c, RNF-04)."""

from decimal import Decimal

import pytest

from cardapio import medidas
from cardapio.medidas import converter


def _converter(quantidade, unidade, ingrediente, base):
    return converter(None if quantidade is None else Decimal(quantidade), unidade, ingrediente, base)


@pytest.mark.parametrize(
    ("quantidade", "unidade", "ingrediente", "base", "esperado"),
    [
        ("500", "g", "Arroz branco tipo 1", "kg", "0.5"),
        ("2", "kg", "Batata", "kg", "2"),
        ("250", "ml", "Leite integral", "L", "0.25"),
        ("3", "un", "Ovos", "un", "3"),
    ],
    ids=["gramas", "quilos", "mililitros", "unidades"],
)
def test_unidade_de_peso_volume_ou_contagem_e_exata(quantidade, unidade, ingrediente, base, esperado):
    conversao = _converter(quantidade, unidade, ingrediente, base)

    assert conversao.quantidade == Decimal(esperado)
    assert conversao.base == base
    assert conversao.aproximada is False
    assert conversao.conta is None


@pytest.mark.parametrize(
    ("quantidade", "unidade", "ingrediente", "base", "esperado"),
    [
        # 2 × 240 ml × 0,8 kg por litro.
        ("2", "xícara", "Arroz branco tipo 1", "kg", "0.384"),
        # 1 × 240 ml × 0,5 kg por litro.
        ("1", "xícara", "Farinha de trigo", "kg", "0.12"),
        ("2", "colher de sopa", "Óleo de soja", "L", "0.03"),
        # 1 × 5 ml × 1,2 kg por litro.
        ("1", "colher de chá", "Sal", "kg", "0.006"),
        ("3", "dente", "Alho", "kg", "0.015"),
        ("2", "un", "Cebola", "kg", "0.3"),
        ("1", "copo", "Leite integral", "L", "0.2"),
        # 200 ml de um ingrediente vendido por peso, e gramas de um vendido por volume.
        ("200", "ml", "Creme de leite", "kg", "0.2"),
        ("92", "g", "Óleo de soja", "L", "0.1"),
    ],
    ids=[
        "xicara_de_arroz", "xicara_de_farinha", "colher_de_oleo", "colher_de_sal", "dente_de_alho",
        "cebola_por_unidade", "copo_de_leite", "mililitro_para_quilo", "grama_para_litro",
    ],
)
def test_medida_caseira_vira_a_unidade_base_como_aproximacao(quantidade, unidade, ingrediente, base, esperado):
    conversao = _converter(quantidade, unidade, ingrediente, base)

    assert conversao.quantidade == Decimal(esperado)
    assert conversao.base == base
    assert conversao.aproximada is True
    assert "≈" in conversao.conta


def test_a_conta_da_conversao_mostra_de_onde_saiu_o_numero():
    """RNF-01c e RNF-04: a tool entrega a conta pronta, e ela diz que é aproximação."""
    conversao = _converter("2", "xícaras", "Arroz branco tipo 1", "kg")

    assert "2 xícaras" in conversao.conta
    assert "0,384 kg" in conversao.conta
    assert "240 ml" in conversao.conta
    assert "aproxima" in conversao.conta


@pytest.mark.parametrize(
    ("ingrediente", "base", "esperado"),
    [("Sal", "kg", "0.002"), ("Óleo de soja", "L", "0.005")],
    ids=["seco", "liquido"],
)
def test_a_gosto_vira_uma_quantidade_padrao_pequena(ingrediente, base, esperado):
    conversao = _converter(None, "a gosto", ingrediente, base)

    assert conversao.quantidade == Decimal(esperado)
    assert conversao.aproximada is True
    assert "a gosto" in conversao.conta


def test_pitada_e_fio_tem_entrada_na_tabela():
    assert _converter("2", "pitada", "Sal", "kg").quantidade == Decimal("0.002")
    assert _converter(None, "fio", "Azeite de oliva extra virgem", "L").quantidade == Decimal("0.01")


@pytest.mark.parametrize(
    "unidade",
    ["Xícaras", "xicara", "xícara (chá)", "xícaras de chá", "  XÍCARA  "],
)
def test_a_medida_e_reconhecida_no_plural_sem_acento_e_com_o_tipo_da_xicara(unidade):
    assert _converter("1", unidade, "Açúcar", "kg").quantidade == Decimal("0.18")


def test_colheres_no_plural():
    assert _converter("2", "colheres de sopa", "Manteiga", "kg").quantidade == Decimal("0.0255")


@pytest.mark.parametrize("unidade", ["colher", "colheres", "Colheres"])
def test_colher_sem_tipo_e_tratada_como_colher_de_sopa(unidade):
    """A receita escreve "3 colheres de óleo": sem o tipo, vale a de sopa, e a conta diz isso a ela."""
    achado = _converter("3", unidade, "Óleo de soja", "L")
    assert achado.quantidade == Decimal("0.045")
    assert achado.aproximada
    assert "1 colher de sopa = 15 ml" in achado.conta


@pytest.mark.parametrize(
    ("quantidade", "unidade", "ingrediente", "base"),
    [
        ("1", "punhado", "Arroz branco tipo 1", "kg"),
        ("1", "xícara", "Champignon em conserva", "kg"),
        ("2", "un", "Peito de frango", "kg"),
        ("1", "xícara", "Ovos", "un"),
        ("1", "lata", "Milho verde", "kg"),
        (None, "xícara", "Arroz branco tipo 1", "kg"),
        (None, "a gosto", "Ovos", "un"),
    ],
    ids=[
        "medida_desconhecida", "ingrediente_sem_peso_por_litro", "unidade_sem_peso_medio",
        "volume_para_contagem", "lata", "xicara_sem_numero", "a_gosto_em_unidades",
    ],
)
def test_medida_sem_entrada_na_tabela_nao_e_chutada(quantidade, unidade, ingrediente, base):
    """CA-16c: sem entrada na tabela, a tool não converte, e o agente pergunta a quantidade a ela."""
    assert _converter(quantidade, unidade, ingrediente, base) is None


def test_sal_nao_se_confunde_com_salsinha():
    """O ingrediente é reconhecido pela palavra inteira: 240 ml × 0,25 kg por litro, não × 1,2."""
    assert _converter("1", "xícara", "Salsinha (cheiro-verde)", "kg").quantidade == Decimal("0.06")


def test_o_nome_mais_especifico_vence():
    em_po = _converter("1", "xícara", "Leite ninho em pó", "kg")
    farinha_de_mandioca = _converter("1", "xícara", "Farinha de mandioca", "kg")

    assert em_po.quantidade == Decimal("0.12")
    assert farinha_de_mandioca.quantidade == Decimal("0.144")


def test_a_tabela_so_tem_valores_positivos():
    tabelas = (medidas.VOLUMES_EM_LITROS, medidas.KG_POR_LITRO, medidas.KG_POR_PECA)

    assert all(valor > 0 for tabela in tabelas for valor in tabela.values())
    assert all(valor > 0 for por_base in medidas.QUANTIDADES_PEQUENAS.values() for valor in por_base.values())
    assert "a gosto" in medidas.QUANTIDADES_PEQUENAS

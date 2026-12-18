"""O que a receita pede contra o que há na despensa: necessário, estoque e falta, sem preço (CA-11, fatia 4)."""

import pytest

from cardapio.compras import Necessidade, comparar_com_a_despensa, interpretar_ingredientes
from cardapio.despensa import informar_embalagem, montar_despensa
from cardapio.erros import EntradaInvalida
from cardapio.planilha import ler_planilha


@pytest.fixture
def despensa(planilha_real):
    lida = montar_despensa(ler_planilha(planilha_real))
    return informar_embalagem(lida, "Ovos", usa_por_unidade=True)


def _comparar(despensa, *ingredientes):
    return comparar_com_a_despensa(interpretar_ingredientes(list(ingredientes)), despensa)


def test_ingrediente_que_a_despensa_tem_de_sobra(despensa):
    (item,) = _comparar(despensa, {"ingrediente": "arroz branco tipo 1", "quantidade": "500", "unidade": "g"})

    assert item == {
        "ingrediente": "arroz branco tipo 1",
        "necessario": "0,5 kg",
        "item_da_despensa": "Arroz branco tipo 1",
        "em_estoque": "5 kg",
        "falta": None,
        "situacao": "tem_o_bastante",
        "observacao": None,
    }


def test_ingrediente_que_a_despensa_tem_em_parte(despensa):
    (item,) = _comparar(despensa, {"ingrediente": "Arroz branco tipo 1", "quantidade": "6,5", "unidade": "kg"})

    assert (item["necessario"], item["em_estoque"], item["falta"]) == ("6,5 kg", "5 kg", "1,5 kg")
    assert item["situacao"] == "falta_parte"


def test_ingrediente_contado_por_unidade(despensa):
    (item,) = _comparar(despensa, {"ingrediente": "Ovos", "quantidade": 36, "unidade": "un"})

    assert (item["necessario"], item["em_estoque"], item["falta"]) == ("36 un", "30 un", "6 un")


def test_ingrediente_que_nao_esta_na_despensa_falta_inteiro(despensa):
    (item,) = _comparar(despensa, {"ingrediente": "Massa para lasanha", "quantidade": "500", "unidade": "g"})

    assert item["item_da_despensa"] is None
    assert item["em_estoque"] is None
    assert item["falta"] == "0,5 kg"
    assert item["situacao"] == "nao_esta_na_despensa"


def test_medida_caseira_nao_e_convertida_nem_comparada(despensa):
    """CA-16c: a tabela de conversão é da fatia 5. Até lá a medida fica como a receita escreve, sem chute."""
    (item,) = _comparar(despensa, {"ingrediente": "Arroz branco tipo 1", "quantidade": "2", "unidade": "xícaras"})

    assert item["necessario"] == "2 xícaras"
    assert item["em_estoque"] == "5 kg"
    assert item["falta"] is None
    assert item["situacao"] == "nao_da_para_comparar"
    assert "medida" in item["observacao"]


def test_a_gosto_entra_sem_quantidade(despensa):
    (item,) = _comparar(despensa, {"ingrediente": "Sal", "unidade": "a gosto"})

    assert item["necessario"] == "a gosto"
    assert item["situacao"] == "nao_da_para_comparar"


def test_unidade_da_receita_diferente_da_despensa_nao_e_comparada(despensa):
    (item,) = _comparar(despensa, {"ingrediente": "Arroz branco tipo 1", "quantidade": "2", "unidade": "un"})

    assert item["situacao"] == "nao_da_para_comparar"
    assert item["falta"] is None
    assert "kg" in item["observacao"]


def test_item_da_despensa_com_pendencia_nao_e_comparado(despensa):
    """CA-02c: a cobertura de chocolate está sem gramatura; não entra em conta até ela responder."""
    (item,) = _comparar(despensa, {"ingrediente": "Cobertura de chocolate", "quantidade": "200", "unidade": "g"})

    assert item["situacao"] == "nao_da_para_comparar"
    assert item["em_estoque"] is None
    assert "pendência" in item["observacao"]


def test_sem_despensa_lida_tudo_falta_comparar():
    itens = comparar_com_a_despensa(interpretar_ingredientes([{"ingrediente": "Arroz", "quantidade": "1", "unidade": "kg"}]), None)

    assert itens[0]["situacao"] == "nao_esta_na_despensa"


def test_a_lista_nao_tem_preco_nem_custo(despensa):
    """Fatia 4: o custo do que falta só existe depois de ela confirmar o preço (CA-12, fatia 5)."""
    (item,) = _comparar(despensa, {"ingrediente": "Massa para lasanha", "quantidade": "500", "unidade": "g"})

    assert not any("preco" in campo or "custo" in campo for campo in item)


def test_necessidade_guarda_a_quantidade_como_decimal_e_a_unidade_como_veio():
    (necessidade,) = interpretar_ingredientes([{"ingrediente": " Carne  moída ", "quantidade": "0,5", "unidade": "KG"}])

    assert necessidade == Necessidade(ingrediente="Carne moída", quantidade="0.5", unidade="kg")


@pytest.mark.parametrize(
    ("ingredientes", "trecho"),
    [
        ("arroz", "lista"),
        ([], "nenhum"),
        (["arroz"], "ingrediente, quantidade e unidade"),
        ([{"ingrediente": "", "quantidade": "1", "unidade": "kg"}], "nome"),
        ([{"ingrediente": "Arroz", "quantidade": "1", "unidade": "kg", "preco": "5,00"}], "preco"),
        ([{"ingrediente": "Arroz", "quantidade": "-1", "unidade": "kg"}], "maior que zero"),
        ([{"ingrediente": "Arroz", "quantidade": "muito", "unidade": "kg"}], "número"),
        ([{"ingrediente": "Arroz", "unidade": "kg"}], "quantidade"),
        ([{"ingrediente": "Arroz", "quantidade": "1"}], "unidade"),
        ([{"ingrediente": "Arroz", "quantidade": "1", "unidade": "kg"}, {"ingrediente": "arroz", "quantidade": "2", "unidade": "kg"}], "mais de uma vez"),
    ],
    ids=[
        "nao_e_lista", "vazia", "sem_campos", "sem_nome", "com_preco", "negativa",
        "nao_numerica", "sem_quantidade", "sem_unidade", "repetido",
    ],
)
def test_ingredientes_invalidos_sao_recusados_por_inteiro(ingredientes, trecho):
    with pytest.raises(EntradaInvalida, match=trecho):
        interpretar_ingredientes(ingredientes)

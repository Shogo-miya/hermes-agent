"""O que entra na lista de compras: ingredientes, correspondência com a despensa e compras (CA-11b, CA-12, CA-12b)."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from cardapio.compras import (
    Compra,
    Necessidade,
    ajustar_a_despensa,
    interpretar_embalagem,
    interpretar_ingredientes,
    registrar_confirmacoes,
    registrar_estimativas,
)
from cardapio.erros import EntradaInvalida
from roteiros.checagens import despensa_conferida

FONTE = "https://mercado.example/massa-para-lasanha"
ESTIMATIVA = {"ingrediente": "Massa para lasanha", "embalagem": "500 g", "preco": "6,90", "fonte": FONTE}


@pytest.fixture(scope="module")
def despensa():
    return despensa_conferida()


def _ajustar(despensa, *ingredientes, anteriores=()):
    return ajustar_a_despensa(interpretar_ingredientes(list(ingredientes)), despensa, anteriores)


# --- ingredientes da receita ---------------------------------------------------------------


def test_necessidade_guarda_a_quantidade_como_decimal_e_a_unidade_como_veio():
    (necessidade,) = interpretar_ingredientes([{"ingrediente": " Carne  moída ", "quantidade": "0,5", "unidade": "KG"}])

    assert necessidade == Necessidade(ingrediente="Carne moída", quantidade="0.5", unidade="kg")
    assert necessidade.item_da_despensa is None
    assert necessidade.correspondencia_confirmada is False


def test_a_gosto_entra_sem_quantidade():
    (necessidade,) = interpretar_ingredientes([{"ingrediente": "Sal", "unidade": "a gosto"}])

    assert (necessidade.quantidade, necessidade.unidade) == (None, "a gosto")


def test_o_ingrediente_pode_trazer_o_item_da_despensa_proposto():
    (necessidade,) = interpretar_ingredientes(
        [{"ingrediente": "queijo", "quantidade": "200", "unidade": "g", "item_da_despensa": " Queijo  mussarela "}]
    )

    assert necessidade.item_da_despensa == "Queijo mussarela"
    assert necessidade.correspondencia_confirmada is False


@pytest.mark.parametrize(
    ("ingredientes", "trecho"),
    [
        ("arroz", "lista"),
        ([], "nenhum"),
        (["arroz"], "ingrediente, quantidade e unidade"),
        ([{"ingrediente": "", "quantidade": "1", "unidade": "kg"}], "nome"),
        ([{"ingrediente": "Arroz", "quantidade": "1", "unidade": "kg", "preco": "5,00"}], "preco"),
        ([{"ingrediente": "Arroz", "quantidade": "1", "unidade": "kg", "correspondencia_confirmada": True}], "correspondencia_confirmada"),
        ([{"ingrediente": "Arroz", "quantidade": "-1", "unidade": "kg"}], "maior que zero"),
        ([{"ingrediente": "Arroz", "quantidade": "muito", "unidade": "kg"}], "número"),
        ([{"ingrediente": "Arroz", "unidade": "kg"}], "quantidade"),
        ([{"ingrediente": "Arroz", "quantidade": "1"}], "unidade"),
        ([{"ingrediente": "Arroz", "quantidade": "1", "unidade": "kg", "item_da_despensa": 3}], "item_da_despensa"),
        ([{"ingrediente": "Arroz", "quantidade": "1", "unidade": "kg"}, {"ingrediente": "arroz", "quantidade": "2", "unidade": "kg"}], "mais de uma vez"),
    ],
    ids=[
        "nao_e_lista", "vazia", "sem_campos", "sem_nome", "com_preco", "confirmacao_pela_lista", "negativa",
        "nao_numerica", "sem_quantidade", "sem_unidade", "item_que_nao_e_texto", "repetido",
    ],
)
def test_ingredientes_invalidos_sao_recusados_por_inteiro(ingredientes, trecho):
    with pytest.raises(EntradaInvalida, match=trecho):
        interpretar_ingredientes(ingredientes)


# --- correspondência com a despensa (CA-11b) -----------------------------------------------


def test_nome_igual_ao_da_despensa_passa_direto(despensa):
    (necessidade,), avisos = _ajustar(despensa, {"ingrediente": "queijo mussarela", "quantidade": "200", "unidade": "g"})

    assert necessidade.item_da_despensa is None
    assert avisos == ()


def test_item_proposto_fica_com_o_nome_da_despensa_e_sem_confirmacao(despensa):
    (necessidade,), avisos = _ajustar(
        despensa, {"ingrediente": "queijo", "quantidade": "200", "unidade": "g", "item_da_despensa": "queijo mussarela"},
    )

    assert necessidade.item_da_despensa == "Queijo mussarela"
    assert necessidade.correspondencia_confirmada is False
    assert avisos == ()


def test_item_proposto_que_nao_existe_na_despensa_vira_item_a_comprar(despensa):
    """CA-11b: a tool só aceita nomes da planilha; nome desconhecido é item a comprar."""
    (necessidade,), avisos = _ajustar(
        despensa, {"ingrediente": "queijo", "quantidade": "200", "unidade": "g", "item_da_despensa": "Queijo prato"},
    )

    assert necessidade.item_da_despensa is None
    assert len(avisos) == 1
    assert "Queijo prato" in avisos[0]
    assert "comprar" in avisos[0]


def test_sem_despensa_lida_o_item_proposto_vira_item_a_comprar():
    (necessidade,), avisos = _ajustar(
        None, {"ingrediente": "queijo", "quantidade": "200", "unidade": "g", "item_da_despensa": "Queijo mussarela"},
    )

    assert necessidade.item_da_despensa is None
    assert avisos


def test_reenviar_a_lista_mantem_a_correspondencia_que_ela_ja_confirmou(despensa):
    confirmada = Necessidade(
        ingrediente="queijo", quantidade="200", unidade="g", item_da_despensa="Queijo mussarela", correspondencia_confirmada=True,
    )
    proposta = {"ingrediente": "Queijo", "quantidade": "300", "unidade": "g", "item_da_despensa": "Queijo mussarela"}

    (necessidade,), _ = _ajustar(despensa, proposta, anteriores=(confirmada,))

    assert necessidade.quantidade == Decimal("300")
    assert necessidade.correspondencia_confirmada is True


def test_reenviar_com_outro_item_proposto_pede_confirmacao_de_novo(despensa):
    confirmada = Necessidade(
        ingrediente="queijo", quantidade="200", unidade="g", item_da_despensa="Queijo mussarela", correspondencia_confirmada=True,
    )
    proposta = {"ingrediente": "queijo", "quantidade": "200", "unidade": "g", "item_da_despensa": "Queijo parmesão ralado"}

    (necessidade,), _ = _ajustar(despensa, proposta, anteriores=(confirmada,))

    assert necessidade.item_da_despensa == "Queijo parmesão ralado"
    assert necessidade.correspondencia_confirmada is False


def test_correspondencia_confirmada_sem_item_e_fora_do_schema():
    with pytest.raises(ValidationError):
        Necessidade(ingrediente="queijo", quantidade="200", unidade="g", correspondencia_confirmada=True)


# --- embalagem e preço (CA-12, CA-12b) -----------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "tamanho", "base"),
    [("500 g", "0.5", "kg"), ("1 kg", "1", "kg"), ("200ml", "0.2", "L"), ("1,5 L", "1.5", "L"), ("12 un", "12", "un"), ("1 UN", "1", "un")],
)
def test_embalagem_como_o_mercado_vende(texto, tamanho, base):
    assert interpretar_embalagem(texto) == (Decimal(tamanho), base)


@pytest.mark.parametrize("texto", ["uma caixa", "", None, "0 g", "-1 kg", "500", "caixa 200 g extra"])
def test_embalagem_que_nao_da_para_entender_e_recusada(texto):
    with pytest.raises(EntradaInvalida, match="embalagem"):
        interpretar_embalagem(texto)


def test_estimativa_guarda_a_embalagem_o_preco_e_a_fonte():
    (compra,) = registrar_estimativas((), [ESTIMATIVA])

    assert compra == Compra(
        ingrediente="Massa para lasanha", embalagem="0.5", unidade_base="kg", preco_estimado="6.90", fonte=FONTE,
    )
    assert compra.preco_confirmado is None


def test_preco_em_ponto_flutuante_vira_centavos():
    """RNF-01b: o JSON da chamada pode trazer número; ele não segue como ponto flutuante."""
    (compra,) = registrar_estimativas((), [{**ESTIMATIVA, "preco": 6.9}])

    assert compra.preco_estimado == Decimal("6.90")


@pytest.mark.parametrize(
    ("estimativa", "trecho"),
    [
        ({**ESTIMATIVA, "preco": "0"}, "maior que zero"),
        ({**ESTIMATIVA, "preco": "-3"}, "maior que zero"),
        ({**ESTIMATIVA, "preco": "barato"}, "número"),
        ({k: v for k, v in ESTIMATIVA.items() if k != "preco"}, "preço"),
        ({**ESTIMATIVA, "embalagem": "uma caixa"}, "embalagem"),
        ({**ESTIMATIVA, "fonte": " "}, "fonte"),
        ({k: v for k, v in ESTIMATIVA.items() if k != "fonte"}, "fonte"),
        ({**ESTIMATIVA, "ingrediente": ""}, "ingrediente"),
        ({**ESTIMATIVA, "preco_confirmado": "6,90"}, "preco_confirmado"),
        ("massa", "ingrediente, embalagem, preco e fonte"),
    ],
    ids=[
        "preco_zero", "preco_negativo", "preco_nao_numerico", "sem_preco", "embalagem_invalida",
        "fonte_em_branco", "sem_fonte", "sem_ingrediente", "campo_de_confirmacao", "nao_e_objeto",
    ],
)
def test_estimativa_invalida_e_recusada(estimativa, trecho):
    with pytest.raises(EntradaInvalida, match=trecho):
        registrar_estimativas((), [estimativa])


def test_estimativas_precisam_vir_em_lista_e_sem_repetir_ingrediente():
    with pytest.raises(EntradaInvalida, match="lista"):
        registrar_estimativas((), ESTIMATIVA)
    with pytest.raises(EntradaInvalida, match="nenhum"):
        registrar_estimativas((), [])
    with pytest.raises(EntradaInvalida, match="mais de uma vez"):
        registrar_estimativas((), [ESTIMATIVA, {**ESTIMATIVA, "ingrediente": "massa para lasanha"}])


def test_estimar_de_novo_troca_a_estimativa_que_ela_ainda_nao_confirmou():
    compras = registrar_estimativas((), [ESTIMATIVA])

    (compra,) = registrar_estimativas(compras, [{**ESTIMATIVA, "embalagem": "1 kg", "preco": "12,00"}])

    assert (compra.embalagem, compra.preco_estimado) == (Decimal("1"), Decimal("12.00"))


def test_estimativa_nao_passa_por_cima_do_preco_que_ela_confirmou():
    compras = registrar_confirmacoes(registrar_estimativas((), [ESTIMATIVA]), [{"ingrediente": "Massa para lasanha", "preco": "7,50"}])

    with pytest.raises(EntradaInvalida, match="confirmou"):
        registrar_estimativas(compras, [ESTIMATIVA])


def test_confirmacao_guarda_o_preco_dela_e_mantem_a_estimativa():
    compras = registrar_estimativas((), [ESTIMATIVA])

    (compra,) = registrar_confirmacoes(compras, [{"ingrediente": "massa para lasanha", "preco": "7,50"}])

    assert compra.preco_confirmado == Decimal("7.50")
    assert compra.preco_estimado == Decimal("6.90")
    assert (compra.embalagem, compra.unidade_base, compra.fonte) == (Decimal("0.5"), "kg", FONTE)


def test_ela_pode_corrigir_a_embalagem_ao_confirmar():
    compras = registrar_estimativas((), [ESTIMATIVA])

    (compra,) = registrar_confirmacoes(compras, [{"ingrediente": "Massa para lasanha", "preco": "3,80", "embalagem": "200 g"}])

    assert (compra.embalagem, compra.preco_confirmado) == (Decimal("0.2"), Decimal("3.80"))


def test_confirmacao_sem_estimativa_vale_quando_ela_diz_a_embalagem():
    """O preço pode vir só dela, sem busca: aí a compra não tem estimativa nem fonte."""
    (compra,) = registrar_confirmacoes((), [{"ingrediente": "Massa para lasanha", "preco": "7,50", "embalagem": "500 g"}])

    assert compra.preco_confirmado == Decimal("7.50")
    assert (compra.preco_estimado, compra.fonte) == (None, None)


def test_ela_pode_corrigir_o_preco_que_ja_tinha_confirmado():
    compras = registrar_confirmacoes((), [{"ingrediente": "Massa para lasanha", "preco": "7,50", "embalagem": "500 g"}])

    (compra,) = registrar_confirmacoes(compras, [{"ingrediente": "Massa para lasanha", "preco": "8,00"}])

    assert compra.preco_confirmado == Decimal("8.00")


@pytest.mark.parametrize(
    ("confirmacao", "trecho"),
    [
        ({"ingrediente": "Massa para lasanha", "preco": "7,50"}, "embalagem"),
        ({"ingrediente": "Massa para lasanha", "embalagem": "500 g"}, "preço"),
        ({"ingrediente": "Massa para lasanha", "preco": "0", "embalagem": "500 g"}, "maior que zero"),
        ({"ingrediente": "Massa para lasanha", "preco": "7,50", "embalagem": "500 g", "fonte": FONTE}, "fonte"),
    ],
    ids=["sem_embalagem_e_sem_estimativa", "sem_preco", "preco_zero", "campo_de_estimativa"],
)
def test_confirmacao_invalida_e_recusada(confirmacao, trecho):
    with pytest.raises(EntradaInvalida, match=trecho):
        registrar_confirmacoes((), [confirmacao])


def test_compra_sem_preco_nenhum_e_fora_do_schema():
    with pytest.raises(ValidationError):
        Compra(ingrediente="Massa para lasanha", embalagem="0.5", unidade_base="kg")


def test_compra_recusa_preco_em_ponto_flutuante():
    with pytest.raises(ValidationError):
        Compra(ingrediente="Massa para lasanha", embalagem="0.5", unidade_base="kg", preco_confirmado=7.5)

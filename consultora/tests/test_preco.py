"""Preço mínimo, cenários de margem e a escolha dela (CA-17, CA-18, CA-20, CA-21, RNF-01b, RNF-01d).

Regras que estes testes fixam, decididas pelo dono em 18/12/2026:
- o preço calculado sobe para o centavo seguinte (mínimo e cenários);
- a plataforma fica com 10% do preço, arredondado ao centavo; ela recebe o resto;
- o lucro é o que ela recebe menos o CMV da porção.
"""

from decimal import Decimal

import pytest
from apoio_compras import candidata, estado_base
from apoio_preco import (
    CARNE,
    DOCE,
    INGREDIENTES_DA_CARNE,
    INGREDIENTES_DO_DOCE,
    calculo,
    carne_pronta,
    com_rendimento,
    escolher,
    no_cardapio_com,
    pronto,
)

from cardapio import preco
from cardapio.erros import EntradaInvalida
from cardapio.estado import InvarianteViolada, gravar, reavaliar, violacoes
from cardapio.pratos import prato_de
from cardapio.preco import Precificacao, RendimentoPorConfirmar
from cardapio.receitas import avaliar_candidata


def _numeros(cenario) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    return cenario.preco, cenario.plataforma, cenario.recebe, cenario.lucro


# --- o caso de referência do CA-20 -----------------------------------------------------------


def test_caso_de_referencia_cmv_9_preco_minimo_10_e_a_15_ela_recebe_13_50_e_lucra_4_50():
    referencia = Precificacao(lote=Decimal("54.00"), rendimento=6)

    assert referencia.cmv_por_porcao == Decimal("9.00")
    # Mínimo: 9,00 ÷ 0,90 = 10,00. Plataforma 1,00; ela recebe 9,00; lucro 0,00.
    assert _numeros(referencia.minimo()) == (Decimal("10.00"), Decimal("1.00"), Decimal("9.00"), Decimal("0.00"))
    # Margem de 30%: 9,00 ÷ (0,90 − 0,30) = 15,00. Plataforma 1,50; ela recebe 13,50; lucro 4,50.
    assert _numeros(referencia.para_margem(Decimal("0.30"))) == (
        Decimal("15.00"), Decimal("1.50"), Decimal("13.50"), Decimal("4.50"),
    )


def test_o_caso_de_referencia_aparece_com_a_conta_de_cada_valor():
    resposta = calculo(carne_pronta(), CARNE)

    assert resposta["preco_minimo"] == {
        "margem": None,
        "preco": "R$ 10,00",
        "conta_do_preco": "R$ 9,00 ÷ 0,90 = R$ 10,00",
        "plataforma_fica": "R$ 1,00",
        "conta_da_plataforma": "10% de R$ 10,00 = R$ 1,00",
        "ela_recebe": "R$ 9,00",
        "conta_do_que_ela_recebe": "R$ 10,00 − R$ 1,00 = R$ 9,00",
        "lucro": "R$ 0,00",
        "conta_do_lucro": "R$ 9,00 − R$ 9,00 = R$ 0,00",
        "de_cada_10_reais": "R$ 0,00",
        "da_prejuizo": False,
        "alerta": None,
    }
    assert [c["margem"] for c in resposta["cenarios"]] == ["20%", "30%", "40%"]
    trinta = resposta["cenarios"][1]
    assert (trinta["preco"], trinta["plataforma_fica"], trinta["ela_recebe"], trinta["lucro"]) == (
        "R$ 15,00", "R$ 1,50", "R$ 13,50", "R$ 4,50",
    )
    assert trinta["conta_do_preco"] == "R$ 9,00 ÷ (0,90 − 0,30) = R$ 15,00"
    assert trinta["conta_do_lucro"] == "R$ 13,50 − R$ 9,00 = R$ 4,50"
    # "De cada R$ 10 que o cliente paga, R$ 3 ficam com a senhora" (CA-18).
    assert trinta["de_cada_10_reais"] == "R$ 3,00"


def test_os_tres_cenarios_padrao_do_caso_de_referencia():
    vinte, _, quarenta = calculo(carne_pronta(), CARNE)["cenarios"]

    # 20%: 9,00 ÷ 0,70 = 12,857… → 12,86. Plataforma 1,286 → 1,29; recebe 11,57; lucro 2,57.
    assert (vinte["preco"], vinte["plataforma_fica"], vinte["ela_recebe"], vinte["lucro"]) == (
        "R$ 12,86", "R$ 1,29", "R$ 11,57", "R$ 2,57",
    )
    assert vinte["conta_do_preco"] == "R$ 9,00 ÷ (0,90 − 0,20) = R$ 12,8571, arredondado para cima: R$ 12,86"
    # 40%: 9,00 ÷ 0,50 = 18,00. Plataforma 1,80; recebe 16,20; lucro 7,20.
    assert (quarenta["preco"], quarenta["plataforma_fica"], quarenta["ela_recebe"], quarenta["lucro"]) == (
        "R$ 18,00", "R$ 1,80", "R$ 16,20", "R$ 7,20",
    )


# --- arredondamento do preço: sempre para cima ------------------------------------------------


def test_preco_minimo_e_cenario_sobem_para_o_centavo_seguinte():
    porcao = Precificacao(lote=Decimal("9.47"), rendimento=1)

    # 9,47 ÷ 0,90 = 10,5222… → 10,53. Plataforma 1,053 → 1,05; recebe 9,48; lucro 0,01.
    assert _numeros(porcao.minimo()) == (Decimal("10.53"), Decimal("1.05"), Decimal("9.48"), Decimal("0.01"))
    # 9,47 ÷ 0,60 = 15,7833… → 15,79. Plataforma 1,579 → 1,58; recebe 14,21; lucro 4,74.
    assert _numeros(porcao.para_margem(Decimal("0.30"))) == (
        Decimal("15.79"), Decimal("1.58"), Decimal("14.21"), Decimal("4.74"),
    )


def test_o_preco_sai_do_cmv_exato_e_nao_do_valor_arredondado_da_tela():
    estado = pronto(DOCE, INGREDIENTES_DO_DOCE)
    resposta = calculo(estado, DOCE)
    minimo, trinta = resposta["preco_minimo"], resposta["cenarios"][1]

    # CMV da porção: 12,668 ÷ 4 = 3,167 (na tela, R$ 3,17). Mínimo: 3,167 ÷ 0,90 = 3,5188… → 3,52.
    assert minimo["conta_do_preco"] == "R$ 3,167 ÷ 0,90 = R$ 3,5189, arredondado para cima: R$ 3,52"
    # Plataforma 0,352 → 0,35; recebe 3,17; lucro 3,17 − 3,167 = 0,003 → R$ 0,00.
    assert (minimo["plataforma_fica"], minimo["ela_recebe"], minimo["lucro"]) == ("R$ 0,35", "R$ 3,17", "R$ 0,00")
    assert minimo["conta_do_lucro"] == "R$ 3,17 − R$ 3,167 = R$ 0,00"
    # 30%: 3,167 ÷ 0,60 = 5,2783… → 5,28. Plataforma 0,528 → 0,53; recebe 4,75; lucro 1,583 → R$ 1,58.
    assert (trinta["preco"], trinta["plataforma_fica"], trinta["ela_recebe"], trinta["lucro"]) == (
        "R$ 5,28", "R$ 0,53", "R$ 4,75", "R$ 1,58",
    )


def test_ruido_de_dizima_nao_sobe_o_preco_um_centavo():
    # 9 ÷ 7 × 7 em decimal dá 9,000…002: sem cuidado, o teto levaria o mínimo a 10,01.
    lote = Decimal(9) / Decimal(7) * Decimal(7)

    assert lote != Decimal(9)
    assert Precificacao(lote=lote, rendimento=1).minimo().preco == Decimal("10.00")


# --- a taxa de 10% arredondada, e ela recebe o resto -----------------------------------------


def test_plataforma_e_o_que_ela_recebe_sempre_somam_o_preco():
    porcao = Precificacao(lote=Decimal("9.47"), rendimento=1)
    cenario = porcao.para_preco(Decimal("10.55"))

    # 10% de 10,55 = 1,055 → 1,06. Ela recebe 10,55 − 1,06 = 9,49. Lucro 9,49 − 9,47 = 0,02.
    assert _numeros(cenario) == (Decimal("10.55"), Decimal("1.06"), Decimal("9.49"), Decimal("0.02"))
    assert cenario.plataforma + cenario.recebe == cenario.preco


def test_preco_minimo_sobe_um_centavo_quando_a_taxa_arredondada_deixaria_prejuizo():
    porcao = Precificacao(lote=Decimal("9.495"), rendimento=1)
    minimo = porcao.minimo()

    # 9,495 ÷ 0,90 = 10,55 exato. Mas a 10,55 a plataforma fica com 1,06 e ela recebe 9,49, menos que 9,495.
    assert porcao.para_preco(Decimal("10.55")).lucro == Decimal("-0.005")
    # A 10,56: plataforma 1,056 → 1,06; ela recebe 9,50; lucro 0,005.
    assert _numeros(minimo) == (Decimal("10.56"), Decimal("1.06"), Decimal("9.50"), Decimal("0.005"))


# --- o que ela pede e o que é recusado (RNF-01d) ----------------------------------------------


def test_ela_pode_pedir_outras_margens_e_um_preco_que_tem_em_mente():
    resposta = calculo(carne_pronta(), CARNE, margens=["25", "50%"], precos=["18,90"])
    vinte_e_cinco, cinquenta, livre = resposta["cenarios"]

    # 25%: 9,00 ÷ 0,65 = 13,846… → 13,85. 50%: 9,00 ÷ 0,40 = 22,50.
    assert (vinte_e_cinco["margem"], vinte_e_cinco["preco"]) == ("25%", "R$ 13,85")
    assert (cinquenta["margem"], cinquenta["preco"]) == ("50%", "R$ 22,50")
    # A R$ 18,90: plataforma 1,89; ela recebe 17,01; lucro 8,01; de cada R$ 10, 8,01 ÷ 18,90 × 10 = 4,238… → R$ 4,24.
    assert (livre["margem"], livre["preco"], livre["ela_recebe"], livre["lucro"]) == (None, "R$ 18,90", "R$ 17,01", "R$ 8,01")
    assert livre["de_cada_10_reais"] == "R$ 4,24"


@pytest.mark.parametrize("margem", ["90", "95%", "120"])
def test_margem_de_90_por_cento_ou_mais_e_recusada_com_explicacao(margem):
    with pytest.raises(EntradaInvalida, match="10%"):
        preco.interpretar_margens([margem])


@pytest.mark.parametrize("margem", ["0", "-10", "trinta", None, True])
def test_margem_invalida_e_recusada(margem):
    with pytest.raises(EntradaInvalida, match="margem"):
        preco.interpretar_margens([margem])


def test_margens_precisam_vir_em_lista_curta():
    with pytest.raises(EntradaInvalida, match="lista"):
        preco.interpretar_margens("30")
    with pytest.raises(EntradaInvalida, match="3"):
        preco.interpretar_margens(["10", "20", "30", "40"])


@pytest.mark.parametrize("valor", ["0", "-5", "quinze", None])
def test_preco_invalido_e_recusado(valor):
    with pytest.raises(EntradaInvalida, match="preço"):
        preco.interpretar_precos([valor])


def test_preco_abaixo_do_minimo_aparece_com_o_prejuizo_e_um_alerta():
    livre = calculo(carne_pronta(), CARNE, margens=[], precos=["9,50"])["cenarios"][0]

    # A R$ 9,50: plataforma 0,95; ela recebe 8,55; 8,55 − 9,00 = −0,45.
    assert (livre["ela_recebe"], livre["lucro"], livre["da_prejuizo"]) == ("R$ 8,55", "R$ -0,45", True)
    assert "R$ 0,45" in livre["alerta"] and "R$ 10,00" in livre["alerta"]
    assert livre["de_cada_10_reais"] is None


# --- a escolha é dela e fica gravada (CA-21) --------------------------------------------------


def test_o_preco_que_ela_escolhe_fica_no_prato_e_volta_com_a_conta():
    estado = escolher(carne_pronta(), CARNE, "15,00")
    escolhido = calculo(estado, CARNE)["preco_escolhido"]

    assert prato_de(estado.pratos, candidata(estado, CARNE)).preco_escolhido == Decimal("15.00")
    assert (escolhido["preco"], escolhido["ela_recebe"], escolhido["lucro"]) == ("R$ 15,00", "R$ 13,50", "R$ 4,50")


def test_antes_de_ela_escolher_nao_ha_preco_escolhido():
    assert calculo(carne_pronta(), CARNE)["preco_escolhido"] is None


def test_ela_pode_escolher_um_preco_que_nao_estava_nos_cenarios_e_trocar_depois():
    estado = escolher(escolher(carne_pronta(), CARNE, "15,00"), CARNE, "R$ 16,90")

    assert prato_de(estado.pratos, candidata(estado, CARNE)).preco_escolhido == Decimal("16.90")


def test_escolha_abaixo_do_minimo_e_gravada_com_o_alerta_porque_a_decisao_e_dela():
    estado = escolher(carne_pronta(), CARNE, "9,50")

    assert calculo(estado, CARNE)["preco_escolhido"]["da_prejuizo"] is True


@pytest.mark.parametrize("valor", ["0", "-1", "barato", None])
def test_escolha_de_preco_invalido_e_recusada(valor):
    with pytest.raises(EntradaInvalida, match="preço"):
        escolher(carne_pronta(), CARNE, valor)


def test_nao_se_escolhe_preco_sem_o_rendimento_confirmado():
    estado = no_cardapio_com(estado_base(), CARNE, INGREDIENTES_DA_CARNE)

    with pytest.raises(RendimentoPorConfirmar):
        escolher(estado, CARNE, "15,00")


# --- o preço e a invariante (RNF-05a) ---------------------------------------------------------


def test_prato_que_sai_do_cardapio_perde_o_preco_escolhido():
    estado = escolher(carne_pronta(), CARNE, "15,00")
    candidatas, _ = avaliar_candidata(estado.candidatas, CARNE["url"], "rejeitada", "enjoou")

    reavaliado, _ = reavaliar(estado.com_candidatas(candidatas))

    assert reavaliado.cardapio == ()
    assert prato_de(reavaliado.pratos, candidata(reavaliado, CARNE)).preco_escolhido is None


def test_preco_escolhido_em_prato_fora_do_cardapio_viola_a_invariante_e_nao_e_gravado(tmp_path):
    estado = escolher(carne_pronta(), CARNE, "15,00").com_cardapio(())

    assert any("preço" in v for v in violacoes(estado))
    with pytest.raises(InvarianteViolada):
        gravar(tmp_path / "estado.json", estado)
    assert not (tmp_path / "estado.json").exists()


def test_correcao_do_rendimento_depois_da_escolha_mantem_o_preco_e_refaz_o_lucro():
    estado = com_rendimento(escolher(carne_pronta(), CARNE, "15,00"), CARNE, 8)
    escolhido = calculo(estado, CARNE)["preco_escolhido"]

    # 54,00 ÷ 8 = 6,75. A R$ 15,00 ela recebe 13,50; lucro 13,50 − 6,75 = 6,75.
    assert (escolhido["preco"], escolhido["lucro"]) == ("R$ 15,00", "R$ 6,75")

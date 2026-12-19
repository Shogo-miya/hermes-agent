"""O que uma correção dela mudou no cardápio: saldo, estoque e preços afetados (fatia 7: CA-10b, CA-22).

As contas são feitas à mão sobre a planilha real, com os pratos de `apoio_preco.py`:
- Queijo na chapa: 800 g de mussarela; ela tem 0,5 kg (R$ 40,00/kg) e compra 1 pacote de 500 g por R$ 22,00.
  Orçamento: R$ 22,00. CMV do lote: 0,5 × 40,00 + 0,3 × 44,00 = R$ 33,20.
- Pizza de frigideira, depois dele: 300 g; 0,2 kg da sobra (R$ 44,00/kg) e 0,1 kg de outro pacote, de R$ 24,00
  (R$ 48,00/kg). Orçamento: R$ 24,00. CMV do lote: 8,80 + 4,80 = R$ 13,60. Saldo: 80 − 22 − 24 = R$ 34,00.
- Sem o queijo na chapa, a pizza usa 0,3 kg do estoque dela e não compra nada: orçamento R$ 0,00,
  CMV do lote 0,3 × 40,00 = R$ 12,00, saldo R$ 80,00.
"""

from decimal import Decimal

from apoio_compras import GALINHADA, candidata, estado_base, galinhada_no_cardapio
from apoio_preco import (
    CARNE,
    INGREDIENTES_DA_PIZZA,
    INGREDIENTES_DO_QUEIJO,
    PIZZA,
    PRECO_DA_PIZZA,
    PRECO_DO_QUEIJO,
    QUEIJO,
    carne_pronta,
    com_rendimento,
    escolher,
    no_cardapio_com,
)

from cardapio import mudancas, relato_de_mudancas
from cardapio.despensa import corrigir_item
from cardapio.estado import Estado, reavaliar
from cardapio.receitas import chave_da_url


def _queijo_e_pizza() -> Estado:
    """Os dois no cardápio; a pizza com 2 porções confirmadas e R$ 10,00 escolhidos."""
    estado = no_cardapio_com(estado_base(), QUEIJO, INGREDIENTES_DO_QUEIJO, PRECO_DO_QUEIJO)
    estado = no_cardapio_com(estado, PIZZA, INGREDIENTES_DA_PIZZA, PRECO_DA_PIZZA)
    return escolher(com_rendimento(estado, PIZZA), PIZZA, "10,00")


def _sem(estado: Estado, receita: dict) -> Estado:
    """O estado depois de ela tirar o prato do cardápio, já reavaliado."""
    chave = chave_da_url(receita["url"])
    retirado = estado.com_cardapio(tuple(u for u in estado.cardapio if chave_da_url(u) != chave))
    return reavaliar(retirado)[0]


def _descrito(antes: Estado, depois: Estado) -> dict | None:
    return relato_de_mudancas.descrever(mudancas.comparar(antes.quadro, depois.quadro))


def test_nada_mudou_quando_o_cardapio_e_as_contas_ficaram_iguais():
    estado = _queijo_e_pizza()

    comparado = mudancas.comparar(estado.quadro, estado.quadro)

    assert comparado.houve is False
    assert relato_de_mudancas.descrever(comparado) is None


def test_prato_que_sai_devolve_ao_orcamento_o_que_tinha_gasto():
    """CA-10b: 'o valor volta ao orçamento'. A galinhada gastou R$ 60,00 em linguiça; saldo de R$ 20,00 para R$ 80,00."""
    antes = galinhada_no_cardapio()

    comparado = mudancas.comparar(antes.quadro, _sem(antes, GALINHADA).quadro)

    assert [(s.prato, s.devolvido) for s in comparado.saidas] == [("Galinhada", Decimal("60.00"))]
    assert (comparado.saldo_antes, comparado.saldo_depois) == (Decimal("20.00"), Decimal("80.00"))
    assert comparado.afetados == ()


def test_prato_que_sai_libera_o_estoque_que_estava_comprometido():
    """CA-22: o estoque é recalculado. A galinhada segurava 1 kg dos 2 kg de peito de frango."""
    antes = galinhada_no_cardapio()

    descrito = _descrito(antes, _sem(antes, GALINHADA))

    assert descrito["estoque"] == [{"item": "Peito de frango", "disponivel_antes": "1 kg", "disponivel_depois": "2 kg"}]


def test_prato_que_fica_tem_a_compra_e_o_cmv_refeitos_sem_o_que_saiu():
    """A pizza usava a sobra do pacote do queijo na chapa. Sem ele, usa o estoque dela e não compra nada."""
    antes = _queijo_e_pizza()

    comparado = mudancas.comparar(antes.quadro, _sem(antes, QUEIJO).quadro)

    assert [(s.prato, s.devolvido) for s in comparado.saidas] == [("Queijo na chapa", Decimal("22.00"))]
    assert (comparado.saldo_antes, comparado.saldo_depois) == (Decimal("34.00"), Decimal("80.00"))
    (pizza,) = comparado.afetados
    assert pizza.candidata.nome == "Pizza de frigideira"
    assert (pizza.compra_antes, pizza.compra_depois) == (Decimal("24.00"), Decimal("0"))
    assert (pizza.cmv_antes, pizza.cmv_depois) == (Decimal("13.60"), Decimal("12.00"))


def test_o_aviso_traz_cada_valor_pronto_para_ela_antes_e_depois():
    """CA-19b: o agente repassa. Pizza: CMV por porção 6,80 → 6,00; a R$ 10,00 ela recebe 9,00; lucro 2,20 → 3,00."""
    antes = _queijo_e_pizza()

    descrito = _descrito(antes, _sem(antes, QUEIJO))

    assert descrito["saiu_do_cardapio"] == [{"prato": "Queijo na chapa", "devolvido_ao_orcamento": "R$ 22,00"}]
    assert (descrito["saldo_antes"], descrito["saldo_depois"]) == ("R$ 34,00", "R$ 80,00")
    assert descrito["pratos_afetados"] == [{
        "prato": "Pizza de frigideira",
        "compra_antes": "R$ 24,00", "compra_depois": "R$ 0,00",
        "cmv_do_lote_antes": "R$ 13,60", "cmv_do_lote_depois": "R$ 12,00",
        "cmv_por_porcao_antes": "R$ 6,80", "cmv_por_porcao_depois": "R$ 6,00",
        "preco_escolhido": "R$ 10,00",
        "lucro_por_porcao_antes": "R$ 2,20", "lucro_por_porcao_depois": "R$ 3,00",
        "alerta": None,
    }]
    assert descrito["estoque"] == [{"item": "Queijo mussarela", "disponivel_antes": "0,4 kg", "disponivel_depois": "0,2 kg"}]
    assert "Conte a ela" in descrito["avise"]


def test_prato_afetado_sem_rendimento_confirmado_nao_tem_numero_por_porcao():
    """CA-16b: sem as porções que ela confirmou não existe custo por porção, nem no aviso."""
    antes = no_cardapio_com(estado_base(), QUEIJO, INGREDIENTES_DO_QUEIJO, PRECO_DO_QUEIJO)
    antes = no_cardapio_com(antes, PIZZA, INGREDIENTES_DA_PIZZA, PRECO_DA_PIZZA)

    (pizza,) = _descrito(antes, _sem(antes, QUEIJO))["pratos_afetados"]

    assert (pizza["cmv_do_lote_antes"], pizza["cmv_do_lote_depois"]) == ("R$ 13,60", "R$ 12,00")
    assert pizza["cmv_por_porcao_antes"] is None and pizza["cmv_por_porcao_depois"] is None
    assert pizza["preco_escolhido"] is None and pizza["lucro_por_porcao_depois"] is None


def test_custo_que_sobe_com_a_despensa_corrigida_avisa_do_preco_que_passou_a_dar_prejuizo():
    """CA-22: 'preços afetados'. Carne com batata a R$ 10,00, o mínimo. A batata passa de R$ 6,00 para R$ 9,00 o kg:
    lote 42,00 + 2 × 9,00 = R$ 60,00; ÷ 6 = R$ 10,00 por porção; a R$ 10,00 ela recebe R$ 9,00 e perde R$ 1,00."""
    antes = escolher(carne_pronta(), CARNE, "10,00")
    despensa = corrigir_item(antes.despensa, "Batata", "3", "3", "kg", "27,00")
    depois = reavaliar(antes.com_despensa(despensa))[0]

    descrito = _descrito(antes, depois)

    assert descrito["saiu_do_cardapio"] == []
    assert (descrito["saldo_antes"], descrito["saldo_depois"]) == ("R$ 80,00", "R$ 80,00")
    (carne,) = descrito["pratos_afetados"]
    assert (carne["cmv_do_lote_antes"], carne["cmv_do_lote_depois"]) == ("R$ 54,00", "R$ 60,00")
    assert (carne["cmv_por_porcao_antes"], carne["cmv_por_porcao_depois"]) == ("R$ 9,00", "R$ 10,00")
    assert (carne["lucro_por_porcao_antes"], carne["lucro_por_porcao_depois"]) == ("R$ 0,00", "R$ -1,00")
    assert "perde R$ 1,00" in carne["alerta"]


def test_prato_que_saiu_nao_aparece_entre_os_afetados():
    antes = _queijo_e_pizza()

    comparado = mudancas.comparar(antes.quadro, _sem(antes, PIZZA).quadro)

    assert [s.prato for s in comparado.saidas] == ["Pizza de frigideira"]
    assert comparado.afetados == ()
    assert candidata(antes, QUEIJO).nome not in [s.prato for s in comparado.saidas]

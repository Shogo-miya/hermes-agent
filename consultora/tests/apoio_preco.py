"""Apoio dos testes da fatia 6: pratos no cardápio com a conta do CMV escrita à mão, sobre a planilha real.

Custos unitários que estas contas usam, todos da planilha (preço pago ÷ quantidade comprada):
carne moída R$ 42,00 ÷ 1,5 kg = R$ 28,00/kg; batata R$ 18,00 ÷ 3 kg = R$ 6,00/kg;
chantilly R$ 23,67 ÷ 0,5 kg = R$ 47,34/kg; ovos R$ 24,00 ÷ 30 un = R$ 0,80/un;
arroz R$ 24,90 ÷ 5 kg = R$ 4,98/kg; mussarela R$ 20,00 ÷ 0,5 kg = R$ 40,00/kg; alho R$ 6,00 ÷ 0,3 kg = R$ 20,00/kg.
"""

from __future__ import annotations

from apoio_compras import candidata, com_precos, com_prato, estado_base, no_cardapio

from cardapio import preco, relato_de_preco
from cardapio.estado import Estado

# Caso de referência do CA-20. 1,5 kg × 28,00 = 42,00; 2 kg × 6,00 = 12,00; lote R$ 54,00; ÷ 6 = R$ 9,00.
CARNE = {"nome": "Carne moída com batata", "url": "https://receitas.example/carne-com-batata", "rendimento_porcoes": 6}
INGREDIENTES_DA_CARNE = [
    {"ingrediente": "Carne moída (patinho)", "quantidade": "1,5", "unidade": "kg"},
    {"ingrediente": "Batata", "quantidade": "2", "unidade": "kg"},
]
# As duas contas à mão de `test_despensa.py`. 0,2 kg × 47,34 = 9,468; 4 un × 0,80 = 3,20; lote 12,668; ÷ 4 = 3,167.
DOCE = {"nome": "Creme de chantilly", "url": "https://receitas.example/creme-de-chantilly", "rendimento_porcoes": 4}
INGREDIENTES_DO_DOCE = [
    {"ingrediente": "Chantilly", "quantidade": "200", "unidade": "g"},
    {"ingrediente": "Ovos", "quantidade": "4", "unidade": "un"},
]
# Parcelas que arredondam para cima: 0,25 kg × 47,34 = 11,835; 0,25 kg × 4,98 = 1,245; lote 13,08 (na tela, 11,84 + 1,25 = 13,09).
ARROZ_DOCE = {"nome": "Arroz doce", "url": "https://receitas.example/arroz-doce", "rendimento_porcoes": 2}
INGREDIENTES_DO_ARROZ_DOCE = [
    {"ingrediente": "Chantilly", "quantidade": "250", "unidade": "g"},
    {"ingrediente": "Arroz branco tipo 1", "quantidade": "250", "unidade": "g"},
]
# Origem mista. Ela tem 0,5 kg de mussarela (R$ 40,00/kg); faltam 0,3 kg; compra 1 pacote de 500 g por R$ 22,00 (R$ 44,00/kg).
# 0,5 × 40,00 = 20,00; 0,3 × 44,00 = 13,20; lote R$ 33,20. O orçamento abate os R$ 22,00 do pacote inteiro (CA-12b).
QUEIJO = {"nome": "Queijo na chapa", "url": "https://receitas.example/queijo-na-chapa", "rendimento_porcoes": 4}
INGREDIENTES_DO_QUEIJO = [{"ingrediente": "Queijo mussarela", "quantidade": "800", "unidade": "g"}]
PRECO_DO_QUEIJO = {"ingrediente": "Queijo mussarela", "embalagem": "500 g", "preco": "22,00"}
# Depois do queijo na chapa: sobram 0,2 kg do pacote dele (R$ 44,00/kg); faltam 0,1 kg; outro pacote por R$ 24,00 (R$ 48,00/kg).
# 0,2 × 44,00 = 8,80; 0,1 × 48,00 = 4,80; lote R$ 13,60.
PIZZA = {"nome": "Pizza de frigideira", "url": "https://receitas.example/pizza-de-frigideira", "rendimento_porcoes": 2}
INGREDIENTES_DA_PIZZA = [{"ingrediente": "Queijo mussarela", "quantidade": "300", "unidade": "g"}]
PRECO_DA_PIZZA = {"ingrediente": "Queijo mussarela", "embalagem": "500 g", "preco": "24,00"}


def no_cardapio_com(estado: Estado, receita: dict, ingredientes: list[dict], *precos: dict) -> Estado:
    estado = com_prato(estado, receita, ingredientes)
    return no_cardapio(com_precos(estado, receita, *precos) if precos else estado, receita)


def com_rendimento(estado: Estado, receita: dict, porcoes: object = None) -> Estado:
    """Ela confirma o rendimento: o da página, ou o número que disser."""
    porcoes = receita["rendimento_porcoes"] if porcoes is None else porcoes
    return estado.com_pratos(preco.confirmar_rendimento(estado.quadro, candidata(estado, receita), porcoes))


def pronto(receita: dict, ingredientes: list[dict], *precos: dict, estado: Estado | None = None) -> Estado:
    """O prato no cardápio com o rendimento confirmado: o que o cálculo de preço exige (CA-15, CA-16b)."""
    return com_rendimento(no_cardapio_com(estado or estado_base(), receita, ingredientes, *precos), receita)


def carne_pronta() -> Estado:
    return pronto(CARNE, INGREDIENTES_DA_CARNE)


def calculo(estado: Estado, receita: dict, **opcoes) -> dict:
    return relato_de_preco.descrever_preco(estado.quadro, candidata(estado, receita), **opcoes)


def escolher(estado: Estado, receita: dict, valor: object) -> Estado:
    return estado.com_pratos(preco.escolher_preco(estado.quadro, candidata(estado, receita), valor))

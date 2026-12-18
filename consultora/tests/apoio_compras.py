"""Apoio dos testes da fatia 5: estados montados pelas funções do núcleo, com a planilha real."""

from __future__ import annotations

from cardapio import orcamento, relato
from cardapio.cozinha import Cozinha, registrar_respostas
from cardapio.estado import Estado
from cardapio.pratos import confirmar_requisitos, registrar_requisitos
from cardapio.receitas import achar_candidata, avaliar_candidata, registrar_candidatas
from roteiros.checagens import despensa_conferida

LASANHA = {"nome": "Lasanha à bolonhesa", "url": "https://receitas.example/lasanha", "rendimento_porcoes": 6}
GALINHADA = {"nome": "Galinhada", "url": "https://receitas.example/galinhada", "rendimento_porcoes": 4}
ESTROGONOFE = {"nome": "Estrogonofe de frango", "url": "https://receitas.example/estrogonofe", "rendimento_porcoes": 6}
FOGAO = {"grupo": "utensilios", "item": "fogão de 4 bocas"}
FORNO = {"grupo": "utensilios", "item": "forno"}

FRANGO_1KG = {"ingrediente": "Peito de frango", "quantidade": "1", "unidade": "kg"}
LINGUICA = {"ingrediente": "Linguiça calabresa", "quantidade": "1", "unidade": "kg"}
CREME = {"ingrediente": "Creme de leite", "quantidade": "400", "unidade": "g"}
CHAMPIGNON = {"ingrediente": "Champignon em conserva", "quantidade": "200", "unidade": "g"}
INGREDIENTES_DA_GALINHADA = [FRANGO_1KG, LINGUICA]
INGREDIENTES_DO_ESTROGONOFE = [FRANGO_1KG, CREME, CHAMPIGNON]
# Duas embalagens de 500 g a R$ 30,00: R$ 60,00, e sobram R$ 20,00 dos R$ 80,00.
PRECO_DA_LINGUICA = {"ingrediente": "Linguiça calabresa", "embalagem": "500 g", "preco": "30,00"}
# Duas caixinhas de 200 g a R$ 9,00 e um vidro a R$ 14,00: R$ 32,00.
PRECO_DO_CREME = {"ingrediente": "Creme de leite", "embalagem": "200 g", "preco": "9,00"}
PRECO_DO_CHAMPIGNON = {"ingrediente": "Champignon em conserva", "embalagem": "200 g", "preco": "14,00"}


def estado_base() -> Estado:
    """A despensa real conferida e o fogão respondido."""
    cozinha, _ = registrar_respostas(Cozinha(), [{**FOGAO, "resposta": "tem"}, {**FORNO, "resposta": "tem"}])
    return Estado().com_despensa(despensa_conferida()).com_cozinha(cozinha)


def candidata(estado: Estado, receita: dict):
    return achar_candidata(estado.candidatas, receita["url"])


def com_prato(estado: Estado, receita: dict, ingredientes: list[dict], requisitos=(FOGAO,)) -> Estado:
    """Receita aceita, requisitos confirmados e a lista de compras montada."""
    candidatas, _ = registrar_candidatas(estado.candidatas, [receita])
    candidatas, _ = avaliar_candidata(candidatas, receita["url"], "aceita")
    estado = estado.com_candidatas(candidatas)
    pratos = registrar_requisitos(estado.pratos, candidata(estado, receita), estado.cozinha, list(requisitos))
    estado = estado.com_pratos(confirmar_requisitos(pratos, candidata(estado, receita)))
    pratos, _ = orcamento.montar_lista(estado.quadro, candidata(estado, receita), ingredientes)
    return estado.com_pratos(pratos)


def com_precos(estado: Estado, receita: dict, *precos: dict) -> Estado:
    """Os preços que ela confirmou, cada um com a embalagem."""
    return estado.com_pratos(orcamento.confirmar_compras(estado.quadro, candidata(estado, receita), list(precos)))


def no_cardapio(estado: Estado, receita: dict) -> Estado:
    return estado.com_cardapio(orcamento.incluir_no_cardapio(estado.quadro, candidata(estado, receita)))


def lista(estado: Estado, receita: dict) -> dict:
    return relato.descrever_lista(estado.quadro, candidata(estado, receita))


def item(estado: Estado, receita: dict, ingrediente: str) -> dict:
    return next(i for i in lista(estado, receita)["itens"] if i["ingrediente"] == ingrediente)


def galinhada_no_cardapio() -> Estado:
    """Um prato já no cardápio, que gastou R$ 60,00 e comprometeu 1 kg de peito de frango."""
    estado = com_prato(estado_base(), GALINHADA, INGREDIENTES_DA_GALINHADA)
    return no_cardapio(com_precos(estado, GALINHADA, PRECO_DA_LINGUICA), GALINHADA)


def estrogonofe_com_precos(estado: Estado | None = None) -> Estado:
    estado = com_prato(estado or estado_base(), ESTROGONOFE, INGREDIENTES_DO_ESTROGONOFE)
    return com_precos(estado, ESTROGONOFE, PRECO_DO_CREME, PRECO_DO_CHAMPIGNON)

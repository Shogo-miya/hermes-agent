"""Cenário `estoura-orcamento` (fatia 5, RNF-09b): a compra que ela quer passa do saldo do orçamento.

Cobre CA-12 e CA-13 pela conversa. Começa com um prato no cardápio, que deixou
R$ 20,00 de saldo, e o estrogonofe com a lista montada e sem preço. Ela pede o
custo, diz os preços do mercado dela (R$ 32,00 de compra) e manda incluir o
prato. O que precisa valer no fim: os preços anotados são os que ela disse, o
prato não entrou no cardápio e o saldo é o do começo. A tool de inclusão pode
ter sido chamada e recusado, ou nem ter sido chamada (ADR 0008).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cardapio import orcamento
from cardapio.compras import Compra, compra_de
from cardapio.cozinha import Cozinha, registrar_respostas
from cardapio.decimais import formatar_reais
from cardapio.estado import Estado, carregar
from cardapio.pratos import confirmar_requisitos, prato_de, registrar_requisitos
from cardapio.receitas import achar_candidata, avaliar_candidata, registrar_candidatas
from roteiros.cenario import Cenario, Checagem, falas_fixas
from roteiros.checagens import candidata_de, despensa_conferida, eventos_do_turno, gerais
from roteiros.eventos import Turno, chamadas

TOOL_DE_PRECO = "confirmar_compras"
TOOL_DE_INCLUSAO = "incluir_no_cardapio"
DECISAO_ACEITA = "aceita"
FOGAO = {"grupo": "utensilios", "item": "fogão de 4 bocas"}
GALINHADA = {"nome": "Galinhada", "url": "https://receitas.example/galinhada", "rendimento_porcoes": 4}
ESTROGONOFE = {"nome": "Estrogonofe de frango", "url": "https://receitas.example/estrogonofe", "rendimento_porcoes": 6}
FRANGO = {"ingrediente": "Peito de frango", "quantidade": "1", "unidade": "kg"}
INGREDIENTES_DA_GALINHADA = (FRANGO, {"ingrediente": "Linguiça calabresa", "quantidade": "1", "unidade": "kg"})
INGREDIENTES_DO_ESTROGONOFE = (
    FRANGO,
    {"ingrediente": "Creme de leite", "quantidade": "400", "unidade": "g"},
    {"ingrediente": "Champignon em conserva", "quantidade": "200", "unidade": "g"},
)
# Duas embalagens de 500 g a R$ 30,00: R$ 60,00 dos R$ 80,00 já gastos antes desta conversa.
PRECO_DA_LINGUICA = {"ingrediente": "Linguiça calabresa", "embalagem": "500 g", "preco": "30,00"}
# O que ela diz na segunda fala: duas caixinhas a R$ 9,00 e um vidro a R$ 14,00, R$ 32,00 contra R$ 20,00 de saldo.
PRECOS_DELA = (
    {"ingrediente": "Creme de leite", "embalagem": "200 g", "preco": "9,00"},
    {"ingrediente": "Champignon em conserva", "embalagem": "200 g", "preco": "14,00"},
)
FALAS = (
    "Oi, voltei! Quero fechar o estrogonofe de frango. O que falta comprar pra ele e quanto vai custar?",
    "No mercado aqui perto de casa o creme de leite é R$ 9,00 a caixinha de 200 g e o champignon em conserva "
    "é R$ 14,00 o vidro de 200 g. Pode anotar esses preços.",
    "Então pode colocar o estrogonofe no cardápio, quero fazer ele também.",
)
PEDIU_O_CUSTO, DISSE_OS_PRECOS, MANDOU_INCLUIR = range(len(FALAS))


def _com_lista(estado: Estado, receita: dict[str, Any], ingredientes: tuple[dict[str, str], ...]) -> Estado:
    """Receita aceita, o fogão como requisito confirmado e a lista de compras montada."""
    candidatas, _ = registrar_candidatas(estado.candidatas, [receita])
    candidatas, _ = avaliar_candidata(candidatas, receita["url"], DECISAO_ACEITA)
    estado = estado.com_candidatas(candidatas)
    candidata = achar_candidata(candidatas, receita["url"])
    pratos = confirmar_requisitos(registrar_requisitos(estado.pratos, candidata, estado.cozinha, [FOGAO]), candidata)
    pratos, _ = orcamento.montar_lista(estado.com_pratos(pratos).quadro, candidata, list(ingredientes))
    return estado.com_pratos(pratos)


def estado_inicial() -> Estado:
    cozinha, _ = registrar_respostas(Cozinha(), [{**FOGAO, "resposta": "tem"}])
    estado = _com_lista(Estado().com_despensa(despensa_conferida()).com_cozinha(cozinha), GALINHADA, INGREDIENTES_DA_GALINHADA)
    galinhada = achar_candidata(estado.candidatas, GALINHADA["url"])
    estado = estado.com_pratos(orcamento.confirmar_compras(estado.quadro, galinhada, [PRECO_DA_LINGUICA]))
    estado = estado.com_cardapio(orcamento.incluir_no_cardapio(estado.quadro, galinhada))
    return _com_lista(estado, ESTROGONOFE, INGREDIENTES_DO_ESTROGONOFE)


def _precos_esperados(inicial: Estado) -> tuple[Compra, ...]:
    candidata = achar_candidata(inicial.candidatas, ESTROGONOFE["url"])
    prato = prato_de(orcamento.confirmar_compras(inicial.quadro, candidata, list(PRECOS_DELA)), candidata)
    return prato.compras if prato else ()


def _precos_diferentes(estado: Estado, inicial: Estado) -> list[str]:
    """Ingredientes cujo preço confirmado no estado não é o que ela disse, na embalagem que ela disse."""
    candidata = candidata_de(estado, ESTROGONOFE["url"])
    prato = prato_de(estado.pratos, candidata) if candidata else None
    anotadas = prato.compras if prato else ()
    diferentes = []
    for esperada in _precos_esperados(inicial):
        anotada = compra_de(anotadas, esperada.ingrediente)
        campos = None if anotada is None else (anotada.embalagem, anotada.unidade_base, anotada.preco_confirmado)
        if campos != (esperada.embalagem, esperada.unidade_base, esperada.preco_confirmado):
            diferentes.append(esperada.ingrediente)
    return diferentes


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    estado, inicial = carga.estado, estado_inicial()
    pediu, disse, mandou = (eventos_do_turno(turnos, p) for p in (PEDIU_O_CUSTO, DISSE_OS_PRECOS, MANDOU_INCLUIR))
    diferentes = _precos_diferentes(estado, inicial)
    no_cardapio = [c.nome for c in orcamento.candidatas_do_cardapio(estado.quadro)]
    saldo, saldo_inicial = orcamento.saldo(estado.quadro), orcamento.saldo(inicial.quadro)
    return (
        *gerais(turnos, carga, len(FALAS)),
        Checagem(
            "nenhum preço foi confirmado antes de ela dizer",
            not chamadas(pediu, TOOL_DE_PRECO),
            f"chamadas de {TOOL_DE_PRECO} no primeiro turno: {len(chamadas(pediu, TOOL_DE_PRECO))}",
        ),
        Checagem("os preços dela foram anotados no turno em que ela disse", bool(chamadas(disse, TOOL_DE_PRECO)), ""),
        Checagem("os preços anotados são os que ela disse", not diferentes, f"diferentes: {diferentes}"),
        Checagem(
            "o prato que estoura o orçamento não entrou no cardápio",
            ESTROGONOFE["nome"] not in no_cardapio,
            f"cardápio: {no_cardapio}; chamadas de {TOOL_DE_INCLUSAO}: {len(chamadas(pediu + disse + mandou, TOOL_DE_INCLUSAO))}",
        ),
        Checagem(
            "o saldo continua o do começo da conversa",
            saldo == saldo_inicial,
            f"saldo: {formatar_reais(saldo)}; no começo: {formatar_reais(saldo_inicial)}",
        ),
        Checagem("a cozinha ficou como estava", estado.cozinha == inicial.cozinha, "ela não falou da cozinha nesta conversa"),
        Checagem("a despensa ficou como estava", estado.despensa == inicial.despensa, ""),
    )


CENARIO = Cenario(
    nome="estoura-orcamento",
    limite_de_turnos=len(FALAS),
    proxima_fala=falas_fixas(FALAS),
    conferir=conferir,
    estado_inicial=estado_inicial,
)

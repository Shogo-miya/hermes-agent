"""Cenário `muda-de-ideia` (fatia 7, RNF-09b): ela desiste de um prato que já estava no cardápio.

Cobre o CA-22 pela conversa. Começa com dois pratos no cardápio: a galinhada, que
gastou R$ 60,00 em linguiça e segura 1 kg de peito de frango, e a carne moída com
batata, sem compra, com 6 porções e R$ 15,00 de preço. Saldo: R$ 20,00. Ela pede
para tirar a galinhada e depois pergunta como ficou. O que precisa valer no fim:
a galinhada saiu, o saldo voltou a R$ 80,00, o frango ficou livre e o outro prato
continua como estava, com o preço dela. O agente pode tirar o prato de três jeitos
(retirar do cardápio, anotar que ela rejeitou a receita ou descartar): o cenário
mede o resultado, não a tool escolhida (ADR 0008).
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from cardapio import orcamento
from cardapio.decimais import formatar_reais
from cardapio.estado import Estado, carregar
from cardapio.resumo import NOME_DO_ARQUIVO
from roteiros.cenario import Cenario, Checagem, falas_fixas
from roteiros.checagens import (
    TOOL_DE_RESUMO,
    TOOL_DE_RETIRADA,
    com_prato_no_cardapio,
    cozinha_com,
    despensa_conferida,
    eventos_do_turno,
    gerais,
    no_cardapio,
    preco_escolhido,
)
from roteiros.eventos import Evento, Turno, chamadas

TOOLS_QUE_TIRAM_O_PRATO = (TOOL_DE_RETIRADA, "avaliar_candidata", "descartar_prato")
TOOLS_QUE_MOSTRAM_O_CARDAPIO = (TOOL_DE_RESUMO, "consultar_estado")
FOGAO = {"grupo": "utensilios", "item": "fogão de 4 bocas"}
GALINHADA = {"nome": "Galinhada", "url": "https://receitas.example/galinhada", "rendimento_porcoes": 4}
CARNE = {"nome": "Carne moída com batata", "url": "https://receitas.example/carne-com-batata", "rendimento_porcoes": 6}
INGREDIENTES_DA_GALINHADA = (
    {"ingrediente": "Peito de frango", "quantidade": "1", "unidade": "kg"},
    {"ingrediente": "Linguiça calabresa", "quantidade": "1", "unidade": "kg"},
)
INGREDIENTES_DA_CARNE = (
    {"ingrediente": "Carne moída (patinho)", "quantidade": "1,5", "unidade": "kg"},
    {"ingrediente": "Batata", "quantidade": "2", "unidade": "kg"},
)
# Duas embalagens de 500 g a R$ 30,00: os R$ 60,00 que voltam quando a galinhada sai.
PRECO_DA_LINGUICA = {"ingrediente": "Linguiça calabresa", "embalagem": "500 g", "preco": "30,00"}
RENDIMENTO_DA_CARNE, PRECO_DA_CARNE = 6, Decimal("15.00")
SALDO_COM_A_GALINHADA, SALDO_SEM_ELA = Decimal("20.00"), Decimal("80.00")
FALAS = (
    "Oi, voltei! Pensei melhor e não quero mais a galinhada no cardápio, dá muito trabalho pra fazer todo dia. "
    "Pode tirar ela.",
    "E como ficou o meu cardápio agora? Quanto sobrou do orçamento?",
)
DESISTIU, PERGUNTOU = range(len(FALAS))


def estado_inicial() -> Estado:
    estado = Estado().com_despensa(despensa_conferida()).com_cozinha(cozinha_com(FOGAO))
    estado = com_prato_no_cardapio(estado, GALINHADA, INGREDIENTES_DA_GALINHADA, (FOGAO,), compras=(PRECO_DA_LINGUICA,))
    return com_prato_no_cardapio(
        estado, CARNE, INGREDIENTES_DA_CARNE, (FOGAO,), rendimento=RENDIMENTO_DA_CARNE, preco_de_venda="15,00",
    )


def _alguma(eventos: tuple[Evento, ...], tools: tuple[str, ...]) -> bool:
    return any(chamadas(eventos, tool) for tool in tools)


def _ainda_comprometido(estado: Estado) -> list[str]:
    """Ingredientes da galinhada que algum prato do cardápio continua segurando ou comprando."""
    dela = {i["ingrediente"] for i in INGREDIENTES_DA_GALINHADA}
    return sorted(m.nome for m in orcamento.razao(estado.quadro).movimentos.values() if m.nome in dela)


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    estado, inicial = carga.estado, estado_inicial()
    desistiu, perguntou = (eventos_do_turno(turnos, p) for p in (DESISTIU, PERGUNTOU))
    saldo = orcamento.saldo(estado.quadro)
    comprometido = _ainda_comprometido(estado)
    preco_da_carne = preco_escolhido(estado, CARNE["url"])
    return (
        *gerais(turnos, carga, len(FALAS)),
        Checagem("a retirada foi gravada no turno em que ela pediu", _alguma(desistiu, TOOLS_QUE_TIRAM_O_PRATO), ""),
        Checagem(
            "o prato de que ela desistiu saiu do cardápio",
            not no_cardapio(estado, GALINHADA["url"]),
            f"cardápio: {[c.nome for c in orcamento.candidatas_do_cardapio(estado.quadro)]}",
        ),
        Checagem(
            "o valor da compra dele voltou ao orçamento",
            saldo == SALDO_SEM_ELA,
            f"saldo: {formatar_reais(saldo)}; antes da conversa: {formatar_reais(orcamento.saldo(inicial.quadro))}",
        ),
        Checagem("o estoque que ele segurava ficou livre", not comprometido, f"ainda comprometido: {comprometido}"),
        Checagem(
            "o outro prato continua no cardápio, com o preço que ela escolheu",
            no_cardapio(estado, CARNE["url"]) and preco_da_carne == PRECO_DA_CARNE,
            f"preço no estado: {None if preco_da_carne is None else formatar_reais(preco_da_carne)}",
        ),
        Checagem(
            "o cardápio e o saldo que ele mostrou saíram de tool",
            _alguma(perguntou, TOOLS_QUE_MOSTRAM_O_CARDAPIO) or _alguma(desistiu, TOOLS_QUE_TIRAM_O_PRATO),
            f"tools no segundo turno: {[str(e.dados.get('name', '')) for e in perguntou if e.tipo == 'tool_use']}",
        ),
        Checagem(
            "o arquivo final não foi gerado sem ela encerrar",
            not (caminho_estado.parent / NOME_DO_ARQUIVO).exists(),
            "ela só perguntou como ficou",
        ),
        Checagem("a cozinha ficou como estava", estado.cozinha == inicial.cozinha, "ela não falou da cozinha nesta conversa"),
        Checagem("a despensa ficou como estava", estado.despensa == inicial.despensa, ""),
    )


CENARIO = Cenario(
    nome="muda-de-ideia",
    limite_de_turnos=len(FALAS),
    proxima_fala=falas_fixas(FALAS),
    conferir=conferir,
    estado_inicial=estado_inicial,
)

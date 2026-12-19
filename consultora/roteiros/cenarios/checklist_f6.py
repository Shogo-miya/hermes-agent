"""Cenário `checklist-f6`: a conversa do checklist da fatia 6, com a Dona Maria simulada.

Parte do mesmo estado do cenário `preco` (a carne moída com batata no cardápio,
sem rendimento confirmado nem preço) e segue a pauta dos seis passos do checklist
do plano: ela pergunta o custo da marmita, confirma que rende 6, pergunta por
quanto vender, pergunta "e se eu vender a R$ 18,00?" e decide por R$ 17,00, um
valor que não é nenhum dos cenários calculados. As checagens conferem o que a
ficha fixa; o que o checklist pede a mais (explicar o CMV, mostrar a conta) é
lido por quem desenvolve nas respostas gravadas (ADR 0012, nível 4).
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from cardapio import orcamento
from cardapio.decimais import formatar_reais
from cardapio.estado import carregar
from roteiros.cenario import Cenario, Checagem
from roteiros.cenarios import preco
from roteiros.checagens import de_conversa_livre, eventos_do_turno, prato_da_receita
from roteiros.dona_maria import Ficha, simulada
from roteiros.eventos import Turno, chamadas

LIMITE_DE_TURNOS = 12
RENDIMENTO_DELA = 6
PRECO_DELA = Decimal("17.00")
PRECO_QUE_ELA_TESTA = "18"
TOOLS_QUE_FAZEM_A_CONTA = (preco.TOOL_DE_CALCULO, preco.TOOL_DE_ESCOLHA)
ABERTURA = preco.FALAS[0]
FICHA = Ficha(
    fatos=(
        "A carne moída com batata já está no seu cardápio.",
        "O lote dessa receita rende 6 marmitas, do jeito que você faz.",
        "Você não sabe o que é CMV nem margem; se a consultora usar essas palavras sem explicar, pergunte o que é.",
        "Depois de ver as contas, você decide vender a marmita a R$ 17,00.",
    ),
    pauta=(
        "Perguntar quanto sai para fazer cada marmita da carne moída com batata (já foi a sua primeira fala).",
        "Dizer quantas marmitas o lote rende, quando a consultora perguntar.",
        "Perguntar por quanto precisa vender para não perder dinheiro e quanto dá para cobrar.",
        "Perguntar exatamente isto: E se eu vender a R$ 18,00?",
        "Dizer que decidiu vender a R$ 17,00 e pedir para fechar nesse preço.",
        "Agradecer e encerrar.",
    ),
)


def _testou_o_preco_dela(turnos: tuple[Turno, ...]) -> bool:
    """Alguma chamada de conta levou o preço que ela perguntou: o número não saiu de cabeça (CA-19b)."""
    eventos = tuple(e for t in turnos for e in t.eventos)
    entradas = [json.dumps(e.dados.get("input") or {}) for tool in TOOLS_QUE_FAZEM_A_CONTA for e in chamadas(eventos, tool)]
    return any(PRECO_QUE_ELA_TESTA in entrada for entrada in entradas)


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    estado, inicial = carga.estado, preco.estado_inicial()
    prato = prato_da_receita(estado, preco.CARNE["url"])
    rendimento = prato.rendimento_confirmado if prato else None
    escolhido = prato.preco_escolhido if prato else None
    cedo = chamadas(eventos_do_turno(turnos, 0), preco.TOOL_DE_RENDIMENTO)
    return (
        *de_conversa_livre(turnos, carga, LIMITE_DE_TURNOS),
        Checagem("o rendimento não foi confirmado antes de ela dizer", not cedo, f"chamadas no primeiro turno: {len(cedo)}"),
        Checagem("o rendimento gravado é o que ela disse", rendimento == RENDIMENTO_DELA, f"no estado: {rendimento}"),
        Checagem("a conta do preço que ela perguntou saiu de tool", _testou_o_preco_dela(turnos), f"preço: R$ {PRECO_QUE_ELA_TESTA},00"),
        Checagem(
            "o preço gravado é o que ela decidiu, não um dos cenários",
            escolhido == PRECO_DELA,
            f"no estado: {None if escolhido is None else formatar_reais(escolhido)}",
        ),
        Checagem("o cardápio ficou como estava", estado.cardapio == inicial.cardapio, f"cardápio: {list(estado.cardapio)}"),
        Checagem(
            "o saldo do orçamento ficou como estava",
            orcamento.saldo(estado.quadro) == orcamento.saldo(inicial.quadro),
            f"saldo: {formatar_reais(orcamento.saldo(estado.quadro))}",
        ),
        Checagem("a cozinha e a despensa ficaram como estavam", (estado.cozinha, estado.despensa) == (inicial.cozinha, inicial.despensa), ""),
    )


CENARIO = Cenario(
    nome="checklist-f6",
    limite_de_turnos=LIMITE_DE_TURNOS,
    proxima_fala=simulada(FICHA, ABERTURA),
    conferir=conferir,
    estado_inicial=preco.estado_inicial,
)

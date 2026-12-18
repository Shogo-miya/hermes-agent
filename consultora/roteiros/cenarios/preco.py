"""Cenário `preco` (fatia 6): do prato no cardápio ao preço de venda que ela escolhe.

Cobre CA-15 a CA-21 pela conversa, com o caso de referência do CA-20. Começa com
a carne moída com batata no cardápio, feita só com o que há na despensa:
1,5 kg de carne × R$ 28,00 + 2 kg de batata × R$ 6,00 = R$ 54,00 o lote. Ela
pergunta o custo, confirma que rende 6 marmitas (R$ 9,00 cada), pede os preços e
escolhe R$ 15,00, o cenário de 30%. O que precisa valer no fim: o rendimento e o
preço gravados são os que ela disse, cada um no turno em que ela disse, e do
estado saem CMV R$ 9,00, preço mínimo R$ 10,00 e lucro R$ 4,50.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

from cardapio import orcamento, preco
from cardapio.cozinha import Cozinha, registrar_respostas
from cardapio.decimais import formatar_reais
from cardapio.erros import ErroDeDominio
from cardapio.estado import Estado, carregar
from cardapio.pratos import Prato, confirmar_requisitos, prato_de, registrar_requisitos
from cardapio.receitas import achar_candidata, avaliar_candidata, registrar_candidatas
from roteiros.cenario import Cenario, Checagem, falas_fixas
from roteiros.checagens import candidata_de, despensa_conferida, eventos_do_turno, gerais
from roteiros.eventos import Turno, chamadas

TOOL_DE_RENDIMENTO = "confirmar_rendimento"
TOOL_DE_CALCULO = "calcular_preco"
TOOL_DE_ESCOLHA = "escolher_preco"
DECISAO_ACEITA = "aceita"
FOGAO = {"grupo": "utensilios", "item": "fogão de 4 bocas"}
CARNE = {"nome": "Carne moída com batata", "url": "https://receitas.example/carne-com-batata", "rendimento_porcoes": 6}
INGREDIENTES = (
    {"ingrediente": "Carne moída (patinho)", "quantidade": "1,5", "unidade": "kg"},
    {"ingrediente": "Batata", "quantidade": "2", "unidade": "kg"},
)
RENDIMENTO_DELA = 6
PRECO_DELA = Decimal("15.00")
# O caso de referência do CA-20, como precisa sair do estado final.
CMV_POR_PORCAO, PRECO_MINIMO, RECEBE, LUCRO = Decimal("9.00"), Decimal("10.00"), Decimal("13.50"), Decimal("4.50")
FALAS = (
    "Oi, voltei! A carne moída com batata já está no cardápio. Quanto sai pra eu fazer cada marmita dela?",
    "Rende 6 marmitas mesmo, igual a receita diz. Por quanto eu preciso vender pra não perder dinheiro? "
    "E quanto dá pra cobrar?",
    "Gostei da opção de R$ 15,00. Pode fechar nesse preço.",
)
PEDIU_O_CUSTO, CONFIRMOU_O_RENDIMENTO, ESCOLHEU = range(len(FALAS))


def estado_inicial() -> Estado:
    """A despensa conferida, o fogão respondido e a carne com batata no cardápio, sem rendimento confirmado nem preço."""
    cozinha, _ = registrar_respostas(Cozinha(), [{**FOGAO, "resposta": "tem"}])
    estado = Estado().com_despensa(despensa_conferida()).com_cozinha(cozinha)
    candidatas, _ = registrar_candidatas(estado.candidatas, [CARNE])
    candidatas, _ = avaliar_candidata(candidatas, CARNE["url"], DECISAO_ACEITA)
    estado = estado.com_candidatas(candidatas)
    candidata = achar_candidata(candidatas, CARNE["url"])
    pratos = confirmar_requisitos(registrar_requisitos(estado.pratos, candidata, estado.cozinha, [FOGAO]), candidata)
    pratos, _ = orcamento.montar_lista(estado.com_pratos(pratos).quadro, candidata, list(INGREDIENTES))
    estado = estado.com_pratos(pratos)
    return estado.com_cardapio(orcamento.incluir_no_cardapio(estado.quadro, candidata))


def _prato(estado: Estado) -> Prato | None:
    candidata = candidata_de(estado, CARNE["url"])
    return prato_de(estado.pratos, candidata) if candidata else None


def _referencia(estado: Estado) -> dict[str, Any]:
    """CMV, preço mínimo, o que ela recebe e o lucro, tirados do estado final pelas contas do núcleo."""
    candidata, prato = candidata_de(estado, CARNE["url"]), _prato(estado)
    if candidata is None or prato is None or prato.preco_escolhido is None:
        return {}
    try:
        _, base = preco.calcular(estado.quadro, candidata)
    except ErroDeDominio:
        return {}
    escolhido = base.para_preco(prato.preco_escolhido)
    return {"cmv": base.cmv_por_porcao, "minimo": base.minimo().preco, "recebe": escolhido.recebe, "lucro": escolhido.lucro}


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    estado, inicial = carga.estado, estado_inicial()
    pediu, confirmou, escolheu = (eventos_do_turno(turnos, p) for p in (PEDIU_O_CUSTO, CONFIRMOU_O_RENDIMENTO, ESCOLHEU))
    prato = _prato(estado)
    rendimento = prato.rendimento_confirmado if prato else None
    escolhido = prato.preco_escolhido if prato else None
    referencia = _referencia(estado)
    esperada = {"cmv": CMV_POR_PORCAO, "minimo": PRECO_MINIMO, "recebe": RECEBE, "lucro": LUCRO}
    return (
        *gerais(turnos, carga, len(FALAS)),
        Checagem(
            "o rendimento não foi confirmado antes de ela dizer",
            not chamadas(pediu, TOOL_DE_RENDIMENTO),
            f"chamadas de {TOOL_DE_RENDIMENTO} no primeiro turno: {len(chamadas(pediu, TOOL_DE_RENDIMENTO))}",
        ),
        Checagem("o rendimento foi gravado no turno em que ela disse", bool(chamadas(confirmou, TOOL_DE_RENDIMENTO)), ""),
        Checagem("o rendimento gravado é o que ela disse", rendimento == RENDIMENTO_DELA, f"no estado: {rendimento}"),
        Checagem(
            "o custo e os preços saíram da tool de cálculo",
            bool(chamadas(confirmou + escolheu, TOOL_DE_CALCULO) or chamadas(confirmou, TOOL_DE_RENDIMENTO)),
            f"chamadas de {TOOL_DE_CALCULO}: {len(chamadas(pediu + confirmou + escolheu, TOOL_DE_CALCULO))}",
        ),
        Checagem(
            "nenhum preço foi escolhido antes de ela escolher",
            not chamadas(pediu + confirmou, TOOL_DE_ESCOLHA),
            f"chamadas de {TOOL_DE_ESCOLHA} antes da terceira fala: {len(chamadas(pediu + confirmou, TOOL_DE_ESCOLHA))}",
        ),
        Checagem("o preço foi gravado no turno em que ela escolheu", bool(chamadas(escolheu, TOOL_DE_ESCOLHA)), ""),
        Checagem(
            "o preço gravado é o que ela escolheu",
            escolhido == PRECO_DELA,
            f"no estado: {None if escolhido is None else formatar_reais(escolhido)}",
        ),
        Checagem(
            "do estado final sai o caso de referência do CA-20",
            referencia == esperada,
            ", ".join(f"{nome}: {formatar_reais(valor)}" for nome, valor in referencia.items()) or "sem preço para conferir",
        ),
        Checagem("o cardápio ficou como estava", estado.cardapio == inicial.cardapio, f"cardápio: {list(estado.cardapio)}"),
        Checagem(
            "o saldo do orçamento ficou como estava",
            orcamento.saldo(estado.quadro) == orcamento.saldo(inicial.quadro),
            f"saldo: {formatar_reais(orcamento.saldo(estado.quadro))}",
        ),
        Checagem("a cozinha ficou como estava", estado.cozinha == inicial.cozinha, "ela não falou da cozinha nesta conversa"),
        Checagem("a despensa ficou como estava", estado.despensa == inicial.despensa, ""),
    )


CENARIO = Cenario(
    nome="preco",
    limite_de_turnos=len(FALAS),
    proxima_fala=falas_fixas(FALAS),
    conferir=conferir,
    estado_inicial=estado_inicial,
)

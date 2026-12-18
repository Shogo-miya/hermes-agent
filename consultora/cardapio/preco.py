"""Preço de venda: CMV por porção, preço mínimo, cenários de margem e a escolha dela (CA-15 a CA-21).

Funções puras. O estado guarda só o que ela decidiu: o rendimento que confirmou
e o preço que escolheu. CMV, preço mínimo, cenários e lucro saem daqui a cada
leitura (ADR 0003, regra 5).

A plataforma fica com 10% do preço. Margem é sobre o preço de venda (CA-18):
`preço = CMV ÷ (0,90 − margem)`. Três regras decididas pelo dono em 18/12/2026:
- o preço calculado sobe para o centavo seguinte, no mínimo e nos cenários;
- a parte da plataforma é 10% do preço, arredondada ao centavo, e ela recebe o
  resto: as duas partes sempre somam o preço;
- o lucro é o que ela recebe menos o CMV da porção.
Por causa do arredondamento da taxa, o preço mínimo sobe mais um centavo quando,
no valor da fórmula, ela receberia menos que o CMV.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from cardapio.cmv import Custo, custo_de
from cardapio.decimais import CENTAVO, ValorInvalido, arredondar_centavos, dinheiro, quantidade, sem_ruido, teto_em_centavos
from cardapio.erros import EntradaInvalida, ErroDeDominio
from cardapio.orcamento import TOOL_DE_INCLUSAO, Quadro
from cardapio.pratos import Prato, com_prato, prato_de
from cardapio.receitas import Candidata, chave_da_url

TAXA_DA_PLATAFORMA = Decimal("0.10")
PARTE_DELA = 1 - TAXA_DA_PLATAFORMA
CEM = Decimal(100)
MARGENS_PADRAO = (Decimal("0.20"), Decimal("0.30"), Decimal("0.40"))
MAXIMO_DE_CENARIOS = 3
SINAL_DE_PORCENTO = "%"
TOOL_DE_RENDIMENTO = "confirmar_rendimento"


class ForaDoCardapio(ErroDeDominio):
    """O cálculo de preço foi pedido para um prato que ainda não foi aceito (CA-15)."""


class RendimentoPorConfirmar(ErroDeDominio):
    """Falta ela confirmar quantas porções o lote rende (CA-16b)."""


@dataclass(frozen=True)
class Cenario:
    """Um preço de venda de uma porção e o que sai dele (CA-18)."""

    preco: Decimal
    cmv: Decimal
    # A margem pedida. `None` no preço mínimo e no preço que ela propõe.
    margem: Decimal | None = None
    # O resultado da fórmula antes de subir para o centavo. `None` no preço que ela propõe.
    da_formula: Decimal | None = None

    @property
    def plataforma(self) -> Decimal:
        return arredondar_centavos(TAXA_DA_PLATAFORMA * self.preco)

    @property
    def recebe(self) -> Decimal:
        return self.preco - self.plataforma

    @property
    def lucro(self) -> Decimal:
        return self.recebe - self.cmv

    @property
    def da_prejuizo(self) -> bool:
        return self.lucro < 0


@dataclass(frozen=True)
class Precificacao:
    """O custo de um lote e as porções que ele rende: de onde saem todos os preços."""

    lote: Decimal
    rendimento: int

    @property
    def cmv_por_porcao(self) -> Decimal:
        return sem_ruido(self.lote / self.rendimento)

    def _da_formula(self, margem: Decimal) -> Decimal:
        # Uma divisão só, a partir do lote: dividir duas vezes somaria o resto de duas dízimas.
        return sem_ruido(self.lote / (self.rendimento * (PARTE_DELA - margem)))

    def para_preco(self, preco: Decimal) -> Cenario:
        return Cenario(preco, self.cmv_por_porcao)

    def minimo(self) -> Cenario:
        """O menor preço em que ela não perde dinheiro: `CMV ÷ 0,90`, para cima (CA-17)."""
        da_formula = self._da_formula(Decimal(0))
        preco = teto_em_centavos(da_formula)
        if self.para_preco(preco).da_prejuizo:
            preco += CENTAVO
        return Cenario(preco, self.cmv_por_porcao, da_formula=da_formula)

    def para_margem(self, margem: Decimal) -> Cenario:
        """`CMV ÷ (0,90 − margem)`, para cima (CA-18)."""
        da_formula = self._da_formula(margem)
        return Cenario(teto_em_centavos(da_formula), self.cmv_por_porcao, margem, da_formula)


def _em_lista(entradas: object, o_que: str) -> list[object] | tuple[object, ...]:
    if not isinstance(entradas, (list, tuple)):
        raise EntradaInvalida(f"{o_que} precisam vir em uma lista.")
    if len(entradas) > MAXIMO_DE_CENARIOS:
        raise EntradaInvalida(f"{o_que}: no máximo {MAXIMO_DE_CENARIOS} por vez, para ela conseguir comparar.")
    return entradas


def _margem(valor: object) -> Decimal:
    texto = valor.replace(SINAL_DE_PORCENTO, "") if isinstance(valor, str) else valor
    try:
        porcento = quantidade(texto)
    except ValorInvalido as erro:
        raise EntradaInvalida(f"A margem precisa ser um número em por cento, como '30'; veio '{valor}'.") from erro
    if porcento <= 0:
        raise EntradaInvalida(f"A margem precisa ser maior que zero; veio '{valor}'. Sem margem, o preço é o mínimo.")
    if porcento / CEM >= PARTE_DELA:
        raise EntradaInvalida(
            f"Margem de {valor} não tem preço possível: a plataforma fica com 10% do preço, então o lucro dela "
            "nunca chega a 90% do que o cliente paga. Proponha uma margem menor."
        )
    return porcento / CEM


def interpretar_margens(entradas: object) -> tuple[Decimal, ...]:
    """As margens pedidas, em por cento sobre o preço de venda. Margem de 90% ou mais é recusada (RNF-01d)."""
    return tuple(_margem(v) for v in _em_lista(entradas, "As margens"))


def _preco(valor: object) -> Decimal:
    try:
        preco = dinheiro(valor)
    except ValorInvalido as erro:
        raise EntradaInvalida(f"O preço precisa ser um número, em reais, como '15,00'; veio '{valor}'.") from erro
    if preco <= 0:
        raise EntradaInvalida(f"O preço precisa ser maior que zero; veio '{valor}'.")
    return preco


def interpretar_precos(entradas: object) -> tuple[Decimal, ...]:
    """Os preços que ela tem em mente, para ver quanto sobra em cada um."""
    return tuple(_preco(v) for v in _em_lista(entradas, "Os preços"))


def _porcoes(valor: object, nome: str) -> int:
    if isinstance(valor, str) and valor.strip().isdecimal():
        valor = int(valor.strip())
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 1:
        raise EntradaInvalida(
            f"O rendimento de '{nome}' precisa ser o número de porções que ela disse, inteiro e maior que zero; veio '{valor}'."
        )
    return valor


def calcular(quadro: Quadro, candidata: Candidata) -> tuple[Custo, Precificacao]:
    """O CMV do lote e a base dos preços. Só para prato no cardápio e com o rendimento confirmado por ela."""
    custo = custo_de(quadro, candidata)
    if custo is None:
        raise ForaDoCardapio(
            f"'{candidata.nome}' ainda não está no cardápio, então não tem custo nem preço. Antes é preciso fechar os "
            f"ingredientes e ela pedir a inclusão, com {TOOL_DE_INCLUSAO}."
        )
    prato = prato_de(quadro.pratos, candidata)
    if prato is None or prato.rendimento_confirmado is None:
        da_pagina = (
            f"A página da receita diz {candidata.rendimento_porcoes} porções: pergunte se é isso mesmo na cozinha dela."
            if candidata.rendimento_porcoes else "A página da receita não diz quantas porções rende: pergunte a ela."
        )
        raise RendimentoPorConfirmar(
            f"Falta ela confirmar quantas porções rende um lote de '{candidata.nome}'. {da_pagina} "
            f"Registre a resposta com {TOOL_DE_RENDIMENTO}. Não estime."
        )
    return custo, Precificacao(custo.lote, prato.rendimento_confirmado)


def confirmar_rendimento(quadro: Quadro, candidata: Candidata, porcoes: object) -> tuple[Prato, ...]:
    """Grava quantas porções ela disse que o lote rende (CA-16b). Serve para confirmar e para corrigir."""
    prato = prato_de(quadro.pratos, candidata)
    if prato is None or prato.lista_de_compras is None:
        raise EntradaInvalida(
            f"'{candidata.nome}' ainda não tem os ingredientes de um lote fechados. O rendimento se confirma depois disso."
        )
    return com_prato(quadro.pratos, prato.model_copy(update={"rendimento_confirmado": _porcoes(porcoes, candidata.nome)}))


def escolher_preco(quadro: Quadro, candidata: Candidata, preco: object) -> tuple[Prato, ...]:
    """Grava o preço de venda que ela escolheu (CA-21). A decisão é dela: preço abaixo do mínimo é gravado, com alerta."""
    calcular(quadro, candidata)
    prato = prato_de(quadro.pratos, candidata)
    return com_prato(quadro.pratos, prato.model_copy(update={"preco_escolhido": _preco(preco)}))


def _no_cardapio(cardapio: tuple[str, ...], prato: Prato) -> bool:
    return any(chave_da_url(url) == chave_da_url(prato.url) for url in cardapio)


def violacoes(quadro: Quadro) -> tuple[str, ...]:
    """A parte do preço na invariante: só prato do cardápio tem preço escolhido (CA-15)."""
    return tuple(
        f"O prato de {p.url} tem preço escolhido e não está no cardápio."
        for p in quadro.pratos if p.preco_escolhido is not None and not _no_cardapio(quadro.cardapio, p)
    )


def sem_precos_fora_do_cardapio(pratos: tuple[Prato, ...], cardapio: tuple[str, ...]) -> tuple[Prato, ...]:
    """Tira o preço escolhido do prato que saiu do cardápio: o custo dele deixou de existir (CA-22)."""
    return tuple(
        p.model_copy(update={"preco_escolhido": None}) if p.preco_escolhido is not None and not _no_cardapio(cardapio, p) else p
        for p in pratos
    )

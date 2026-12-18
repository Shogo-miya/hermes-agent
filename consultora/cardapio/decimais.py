"""Dinheiro e quantidades em decimal (RNF-01b).

Regra de arredondamento, única: centavos, meio para cima, aplicada só ao valor
exibido. As contas intermediárias guardam o decimal inteiro. O que entra da
planilha ou da resposta dela é limpo do ruído de ponto flutuante na entrada:
preço em centavos, quantidade em seis casas.

Uma exceção, decidida pelo dono em 18/12/2026: o preço de venda calculado sobe
para o centavo seguinte (`teto_em_centavos`), porque é um valor que ela cobra, e
arredondado para baixo o preço mínimo ficaria abaixo do mínimo (CA-17).
"""

from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Annotated

from pydantic import BeforeValidator

from cardapio.erros import EntradaInvalida

CENTAVO = Decimal("0.01")
MENOR_QUANTIDADE = Decimal("0.000001")
# Casas guardadas no resultado de uma divisão: tira o resto da dízima (9 ÷ 7 × 7 = 9,000…002) sem mexer em centavo nenhum.
PRECISAO_DE_CONTA = Decimal("1E-12")
# Casas mostradas quando um valor intermediário não é centavo inteiro e entra na conta seguinte.
CASAS_DO_VALOR_EXATO = Decimal("0.0001")
SIMBOLO_DA_MOEDA = "R$"


class ValorInvalido(EntradaInvalida):
    pass


def _recusa_ponto_flutuante(valor: object) -> object:
    if isinstance(valor, float):
        raise ValueError("número em ponto flutuante; use texto decimal")
    return valor


# Campo decimal do estado: no JSON vai como texto e nunca passa por float (ADR 0003).
Dec = Annotated[Decimal, BeforeValidator(_recusa_ponto_flutuante)]


def _para_decimal(valor: object) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str, Decimal)):
        raise ValorInvalido(f"'{valor}' não é um número.")
    texto = repr(valor) if isinstance(valor, float) else str(valor)
    texto = texto.replace(SIMBOLO_DA_MOEDA, "").strip()
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        numero = Decimal(texto)
    except InvalidOperation as erro:
        raise ValorInvalido(f"'{valor}' não é um número.") from erro
    if not numero.is_finite():
        raise ValorInvalido(f"'{valor}' não é um número.")
    return numero


def sem_zeros_a_direita(valor: Decimal) -> Decimal:
    inteiro = valor.to_integral_value()
    return inteiro.quantize(Decimal(1)) if valor == inteiro else valor.normalize()


def dinheiro(valor: object) -> Decimal:
    """Preço que entra (célula da planilha ou resposta dela), em centavos."""
    return arredondar_centavos(_para_decimal(valor))


def quantidade(valor: object) -> Decimal:
    """Quantidade que entra, sem ruído de ponto flutuante."""
    return sem_zeros_a_direita(_para_decimal(valor).quantize(MENOR_QUANTIDADE, rounding=ROUND_HALF_UP))


def arredondar_centavos(valor: Decimal) -> Decimal:
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def formatar_reais(valor: Decimal) -> str:
    milhares = f"{arredondar_centavos(valor):,.2f}"
    return f"{SIMBOLO_DA_MOEDA} " + milhares.replace(",", "#").replace(".", ",").replace("#", ".")


def formatar_numero(valor: Decimal) -> str:
    return f"{sem_zeros_a_direita(valor):f}".replace(".", ",")


def sem_ruido(valor: Decimal) -> Decimal:
    """O resultado de uma divisão sem o resto da dízima. Não é o arredondamento para exibir."""
    return valor.quantize(PRECISAO_DE_CONTA, rounding=ROUND_HALF_EVEN)


def teto_em_centavos(valor: Decimal) -> Decimal:
    """O menor valor em centavos inteiros que não fica abaixo de `valor`: é assim que um preço de venda arredonda."""
    return sem_ruido(valor).quantize(CENTAVO, rounding=ROUND_CEILING)


def formatar_reais_exato(valor: Decimal) -> str:
    """O valor como entra na conta seguinte: em centavos quando é centavo inteiro, senão com até quatro casas."""
    exato = sem_ruido(valor).quantize(CASAS_DO_VALOR_EXATO, rounding=ROUND_HALF_UP)
    if exato == arredondar_centavos(exato):
        return formatar_reais(exato)
    return f"{SIMBOLO_DA_MOEDA} " + f"{exato:,f}".rstrip("0").replace(",", "#").replace(".", ",").replace("#", ".")

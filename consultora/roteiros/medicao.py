"""Tokens, custo e latência de uma execução, lidos do `agent.log` do Hermes (RNF-10, ADR 0001).

O total de tokens que o Hermes devolve no fim do turno não separa o que veio do
cache; o `agent.log` traz uma linha por chamada ao modelo, com entrada, saída,
cache e latência. É a fonte usada aqui.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

ARQUIVO_DO_LOG = Path("logs") / "agent.log"
POR_MILHAO = Decimal(1_000_000)
ZERO = Decimal(0)

_CHAMADA = re.compile(
    r"API call #\d+: model=(?P<modelo>\S+) provider=\S+ in=(?P<entrada>\d+) out=(?P<saida>\d+) "
    r"total=\d+ latency=(?P<latencia>[\d.]+)s(?: cache=(?P<cache>\d+)/\d+)?"
)


@dataclass(frozen=True)
class Preco:
    """Dólares por milhão de tokens."""

    entrada: Decimal
    saida: Decimal
    cache: Decimal


# Tabela do ADR 0001. Modelo fora dela fica sem custo calculado, em vez de custo inventado.
PRECOS: dict[str, Preco] = {
    "gpt-6-luna": Preco(Decimal("0.10"), Decimal("0.50"), Decimal("0.01")),
    "nvidia/nemotron-3.5-lightning:free": Preco(ZERO, ZERO, ZERO),
}


@dataclass(frozen=True)
class Chamada:
    modelo: str
    entrada: int
    saida: int
    em_cache: int
    latencia: Decimal

    @property
    def custo(self) -> Decimal | None:
        preco = PRECOS.get(self.modelo)
        if preco is None:
            return None
        fora_do_cache = self.entrada - self.em_cache
        return (fora_do_cache * preco.entrada + self.em_cache * preco.cache + self.saida * preco.saida) / POR_MILHAO


@dataclass(frozen=True)
class Medicao:
    chamadas: tuple[Chamada, ...]

    @property
    def entrada(self) -> int:
        return sum(c.entrada for c in self.chamadas)

    @property
    def saida(self) -> int:
        return sum(c.saida for c in self.chamadas)

    @property
    def em_cache(self) -> int:
        return sum(c.em_cache for c in self.chamadas)

    @property
    def fora_do_cache(self) -> int:
        return self.entrada - self.em_cache

    @property
    def latencia(self) -> Decimal:
        return sum((c.latencia for c in self.chamadas), ZERO)

    @property
    def maior_latencia(self) -> Decimal:
        return max((c.latencia for c in self.chamadas), default=ZERO)

    @property
    def modelos(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(c.modelo for c in self.chamadas))

    @property
    def custo(self) -> Decimal | None:
        """Em dólares. `None` quando alguma chamada foi a um modelo sem preço na tabela."""
        custos = [c.custo for c in self.chamadas]
        return None if any(custo is None for custo in custos) else sum(custos, ZERO)


def ler_chamadas(texto: str) -> tuple[Chamada, ...]:
    return tuple(
        Chamada(
            achado["modelo"], int(achado["entrada"]), int(achado["saida"]),
            int(achado["cache"] or 0), Decimal(achado["latencia"]),
        )
        for achado in _CHAMADA.finditer(texto)
    )


def medir(pasta_da_execucao: Path) -> Medicao | None:
    """A medição de uma execução. `None`: não há log, ou ele não tem chamada ao modelo."""
    log = pasta_da_execucao / ARQUIVO_DO_LOG
    if not log.exists():
        return None
    chamadas = ler_chamadas(log.read_text(encoding="utf-8", errors="replace"))
    return Medicao(chamadas) if chamadas else None

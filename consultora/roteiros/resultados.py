"""Tabela de resultados de uma rodada de roteiros, em Markdown: a evidência que vai para o README (RNF-09b)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from roteiros.cenario import Checagem, Execucao
from roteiros.medicao import Medicao, medir

CABECALHO = (
    "| Cenário | Resultado | Checagens | Turnos | Chamadas ao modelo | Tokens de entrada | Do cache "
    "| Custo | Tempo do modelo | Chamada mais lenta |\n"
    "|---|---|---|---|---|---|---|---|---|---|"
)
SEM_LOG = "sem log"
SEM_PRECO = "modelo sem preço na tabela"


@dataclass(frozen=True)
class Linha:
    cenario: str
    turnos: int
    checagens: tuple[Checagem, ...]
    medicao: Medicao | None

    @property
    def falhas(self) -> tuple[str, ...]:
        return tuple(c.nome for c in self.checagens if not c.passou)

    @property
    def passou(self) -> bool:
        return bool(self.checagens) and not self.falhas


def linha_da_execucao(execucao: Execucao) -> Linha:
    return Linha(execucao.cenario, len(execucao.turnos), execucao.checagens, medir(execucao.pasta))


def _milhar(numero: int) -> str:
    return f"{numero:,}".replace(",", ".")


def _virgula(numero: Decimal, casas: int) -> str:
    return f"{numero:.{casas}f}".replace(".", ",")


def formatar_custo(custo: Decimal | None) -> str:
    return SEM_PRECO if custo is None else f"US$ {_virgula(custo, 4)}"


def _medidas(medicao: Medicao | None) -> str:
    if medicao is None:
        return f"{SEM_LOG} | | | | | |"
    do_cache = round(100 * medicao.em_cache / medicao.entrada) if medicao.entrada else 0
    return (
        f"{len(medicao.chamadas)} | {_milhar(medicao.entrada)} | {do_cache}% | {formatar_custo(medicao.custo)} "
        f"| {_virgula(medicao.latencia, 1)} s | {_virgula(medicao.maior_latencia, 1)} s |"
    )


def _em_linha(linha: Linha) -> str:
    resultado = "passou" if linha.passou else "**falhou**: " + ", ".join(linha.falhas or ("sem checagem",))
    aprovadas = len(linha.checagens) - len(linha.falhas)
    return f"| {linha.cenario} | {resultado} | {aprovadas}/{len(linha.checagens)} | {linha.turnos} | {_medidas(linha.medicao)}"


def tabela(linhas: tuple[Linha, ...]) -> str:
    aprovadas = sum(linha.passou for linha in linhas)
    custos = [linha.medicao.custo for linha in linhas if linha.medicao is not None]
    total = sum((c for c in custos if c is not None), Decimal(0))
    rodape = f"{aprovadas} de {len(linhas)} execuções passaram. Custo somado das execuções com log: {formatar_custo(total)}."
    return "\n".join((CABECALHO, *(_em_linha(linha) for linha in linhas), "", rodape, ""))

"""Roda cenários de roteiro: python -m roteiros <cenário ou grupo>... [--repeticoes N].

Aceita vários nomes de uma vez. `rnf-09b` roda os cinco cenários mínimos da spec,
`simulada`, os que têm a Dona Maria simulada por modelo, e `todos`, todos os registrados.
A tabela da rodada fica em `var/roteiros/`. Só uma rodada por vez: a segunda é recusada.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime

import hermes_local
from roteiros.cenario import Cenario, Checagem, Execucao
from roteiros.cenarios import (
    checklist_f4,
    checklist_f6,
    checklist_f7,
    conversa_inteira,
    corrige_cozinha,
    despensa,
    encerra,
    estoura_orcamento,
    fumaca,
    muda_de_ideia,
    nao_tem_forno,
    pede_lista_cedo,
    preco,
    rejeita,
    retomada,
)
from roteiros.dona_maria import SimulacaoFalhou
from roteiros.executor import PASTA_DAS_EXECUCOES, executar
from roteiros.resultados import Linha, linha_da_execucao, tabela
from roteiros.rodada import RodadaEmAndamento, rodada_exclusiva

CENARIOS: dict[str, Cenario] = {
    c.nome: c
    for c in (
        fumaca.CENARIO, despensa.CENARIO, retomada.CENARIO, rejeita.CENARIO,
        nao_tem_forno.CENARIO, pede_lista_cedo.CENARIO, estoura_orcamento.CENARIO, preco.CENARIO,
        muda_de_ideia.CENARIO, corrige_cozinha.CENARIO, encerra.CENARIO,
        conversa_inteira.CENARIO, checklist_f4.CENARIO, checklist_f6.CENARIO, checklist_f7.CENARIO,
    )
}
# Os cinco cenários mínimos do RNF-09b, na ordem em que a spec os lista.
GRUPOS_DE_CENARIOS: dict[str, tuple[str, ...]] = {
    "rnf-09b": (
        nao_tem_forno.CENARIO.nome, pede_lista_cedo.CENARIO.nome, muda_de_ideia.CENARIO.nome,
        estoura_orcamento.CENARIO.nome, corrige_cozinha.CENARIO.nome,
    ),
    # Os que têm a Dona Maria simulada por modelo no lugar das falas fixas (ADR 0008).
    "simulada": (
        conversa_inteira.CENARIO.nome, checklist_f4.CENARIO.nome, checklist_f6.CENARIO.nome, checklist_f7.CENARIO.nome,
    ),
    "todos": tuple(CENARIOS),
}
FORMATO_DO_CARIMBO = "%Y%m%d-%H%M%S"
NAO_RODOU = "a execução não rodou até o fim"
ARQUIVO_DA_TRAVA = "rodada.lock"


def cenarios_pedidos(nomes: list[str]) -> tuple[str, ...]:
    """Abre os grupos e tira as repetições, mantendo a ordem em que foram pedidos."""
    abertos = [nome for pedido in nomes for nome in GRUPOS_DE_CENARIOS.get(pedido, (pedido,))]
    return tuple(dict.fromkeys(abertos))


def _relatar(execucao: Execucao) -> None:
    situacao = "PASSOU" if execucao.passou else "FALHOU"
    print(f"\n[{situacao}] {execucao.cenario}: {len(execucao.turnos)} turno(s), {execucao.duracao_ms / 1000:.1f} s")
    for checagem in execucao.checagens:
        marca = "ok  " if checagem.passou else "FALHA"
        print(f"  {marca} {checagem.nome}" + (f" ({checagem.detalhe})" if checagem.detalhe else ""))
    print(f"  eventos em {execucao.pasta}")


def _rodar_um(nome: str) -> Linha:
    """Uma execução. Falha de infraestrutura (o Hermes ou a Dona Maria simulada não responderam) reprova só esta, não a rodada."""
    try:
        execucao = executar(CENARIOS[nome], dict(os.environ))
    except (subprocess.TimeoutExpired, OSError, SimulacaoFalhou) as erro:
        print(f"\n[NÃO RODOU] {nome}: {erro}", file=sys.stderr)
        return Linha(nome, 0, (Checagem(NAO_RODOU, False, str(erro)),), None)
    _relatar(execucao)
    return linha_da_execucao(execucao)


def _rodar(nomes: tuple[str, ...], repeticoes: int) -> tuple[Linha, ...]:
    return tuple(_rodar_um(nome) for nome in nomes for _ in range(repeticoes))


def main() -> int:
    analisador = argparse.ArgumentParser(prog="roteiros", description=__doc__)
    analisador.add_argument("cenarios", nargs="+", choices=sorted({*CENARIOS, *GRUPOS_DE_CENARIOS}), metavar="cenario")
    analisador.add_argument("--repeticoes", type=int, default=1)
    argumentos = analisador.parse_args()
    if argumentos.repeticoes < 1:
        analisador.error("--repeticoes precisa ser pelo menos 1")
    try:
        with rodada_exclusiva(PASTA_DAS_EXECUCOES / ARQUIVO_DA_TRAVA):
            linhas = _rodar(cenarios_pedidos(argumentos.cenarios), argumentos.repeticoes)
    except (hermes_local.AmbienteIncompleto, RodadaEmAndamento) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    resultado = tabela(linhas)
    arquivo = PASTA_DAS_EXECUCOES / f"resultados-{datetime.now().strftime(FORMATO_DO_CARIMBO)}.md"
    arquivo.write_text(resultado, encoding="utf-8")
    print(f"\n{resultado}\nTabela gravada em {arquivo}")
    return 0 if all(linha.passou for linha in linhas) else 1


if __name__ == "__main__":
    raise SystemExit(main())

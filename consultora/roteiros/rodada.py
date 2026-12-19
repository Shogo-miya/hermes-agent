"""Uma rodada de roteiros por vez no mesmo `hermes_home/` (ADR 0008).

O gateway do Hermes é um só para todos os perfis, e cada execução o para no
começo e no fim: duas rodadas ao mesmo tempo se derrubam. A trava é do sistema
operacional sobre um arquivo aberto, então some sozinha quando o processo
termina, mesmo que ele caia.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO


class RodadaEmAndamento(RuntimeError):
    pass


def _travar(arquivo: IO[str]) -> None:
    """Trava sem esperar. Levanta `OSError` se outro processo (ou outra abertura) já tem a trava."""
    if os.name == "nt":
        import msvcrt

        arquivo.seek(0)
        msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


@contextmanager
def rodada_exclusiva(caminho: Path) -> Iterator[None]:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("a+", encoding="utf-8") as arquivo:
        try:
            _travar(arquivo)
        except OSError as erro:
            raise RodadaEmAndamento(
                f"Há outra rodada de roteiros em andamento neste hermes_home ({caminho}). "
                "Duas ao mesmo tempo se derrubam, porque o gateway do Hermes é um só. Espere a outra terminar."
            ) from erro
        yield

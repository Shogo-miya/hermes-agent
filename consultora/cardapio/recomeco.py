"""Começar do zero: o que ela perderia, para ela confirmar antes (CA-23c).

O arquivo de estado é arquivado por `cardapio.estado.arquivar`, não apagado
(ADR 0003, ADR 0004). Aqui fica só o que a tool mostra antes da confirmação.
"""

from __future__ import annotations

from typing import Any

from cardapio import orcamento
from cardapio.cozinha import GRUPOS
from cardapio.decimais import formatar_reais
from cardapio.estado import Estado


def o_que_sera_apagado(estado: Estado) -> dict[str, Any] | None:
    """O que está registrado e deixaria de valer. `None`: o estado já está vazio."""
    if estado == Estado():
        return None
    quadro = estado.quadro
    return {
        "despensa_conferida": estado.despensa is not None,
        "respostas_sobre_a_cozinha": sum(len(getattr(estado.cozinha, grupo)) for grupo in GRUPOS),
        "receitas": [c.nome for c in estado.candidatas],
        "pratos_no_cardapio": [c.nome for c in orcamento.candidatas_do_cardapio(quadro)],
        "saldo_do_orcamento": formatar_reais(orcamento.saldo(quadro)),
    }

"""O que uma gravação mudou nas contas do cardápio: saldo, estoque e custo dos pratos (CA-10b, CA-22).

Nada aqui desfaz coisa alguma: saldo, estoque e CMV são derivados (ADR 0003,
regra 5), então a correção dela já os refez. Este módulo só compara o antes com
o depois, para o agente poder avisar a ela o que mudou: quem saiu do cardápio e
quanto voltou ao orçamento, e, nos pratos que ficaram, a compra e o custo que
passaram a ser outros. Um prato do meio que sai muda o custo dos seguintes,
porque o CMV depende da ordem em que os pratos entraram.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from cardapio.cmv import custos_do_cardapio
from cardapio.compras import item_da_despensa
from cardapio.orcamento import Quadro, Razao, razao
from cardapio.pratos import prato_de
from cardapio.receitas import Candidata, chave_da_url

ZERO = Decimal(0)


@dataclass(frozen=True)
class Saida:
    """Um prato que estava no cardápio e não está mais, com o que ele tinha gasto do orçamento."""

    prato: str
    devolvido: Decimal


@dataclass(frozen=True)
class PratoAfetado:
    """Um prato que continua no cardápio com a compra ou o custo do lote diferentes."""

    candidata: Candidata
    compra_antes: Decimal
    compra_depois: Decimal
    cmv_antes: Decimal
    cmv_depois: Decimal
    # Como estão agora: sem o rendimento confirmado não há valor por porção (CA-16b).
    rendimento: int | None
    preco_escolhido: Decimal | None


@dataclass(frozen=True)
class EstoqueAlterado:
    item: str
    base: str
    antes: Decimal
    depois: Decimal


@dataclass(frozen=True)
class Mudancas:
    saldo_antes: Decimal
    saldo_depois: Decimal
    saidas: tuple[Saida, ...] = ()
    afetados: tuple[PratoAfetado, ...] = ()
    estoque: tuple[EstoqueAlterado, ...] = ()

    @property
    def houve(self) -> bool:
        return bool(self.saidas or self.afetados or self.estoque) or self.saldo_antes != self.saldo_depois


def _compras(percorrido: Razao) -> dict[str, Decimal]:
    return {chave_da_url(lancamento.candidata.url): lancamento.conta.custo for lancamento in percorrido.lancamentos}


def _custos(quadro: Quadro) -> dict[str, Decimal]:
    return {chave_da_url(custo.candidata.url): custo.lote for custo in custos_do_cardapio(quadro)}


def _afetados(antes: Quadro, depois: Quadro, percorrido_antes: Razao, percorrido_depois: Razao) -> tuple[PratoAfetado, ...]:
    compras_antes, cmv_antes, cmv_depois = _compras(percorrido_antes), _custos(antes), _custos(depois)
    afetados: tuple[PratoAfetado, ...] = ()
    for lancamento in percorrido_depois.lancamentos:
        chave = chave_da_url(lancamento.candidata.url)
        if chave not in compras_antes:
            continue
        compra, custo = lancamento.conta.custo, cmv_depois[chave]
        if compra == compras_antes[chave] and custo == cmv_antes[chave]:
            continue
        prato = prato_de(depois.pratos, lancamento.candidata)
        afetados += (PratoAfetado(
            lancamento.candidata, compras_antes[chave], compra, cmv_antes[chave], custo,
            prato.rendimento_confirmado if prato else None, prato.preco_escolhido if prato else None,
        ),)
    return afetados


def _disponiveis(quadro: Quadro, percorrido: Razao, chaves: Mapping[str, tuple[str, str]]) -> dict[str, Decimal]:
    """Quanto há de cada ingrediente depois do cardápio: o da despensa, mais o comprado, menos o usado."""
    disponiveis = {}
    for chave, (nome, _) in chaves.items():
        item = item_da_despensa(quadro.despensa, nome)
        movimento = percorrido.movimentos.get(chave)
        na_despensa = item.quantidade if item is not None and item.quantidade is not None else ZERO
        disponiveis[chave] = na_despensa + (movimento.comprado - movimento.usado if movimento else ZERO)
    return disponiveis


def _estoque(antes: Quadro, depois: Quadro, percorrido_antes: Razao, percorrido_depois: Razao) -> tuple[EstoqueAlterado, ...]:
    chaves = {
        chave: (movimento.nome, movimento.base)
        for percorrido in (percorrido_antes, percorrido_depois) for chave, movimento in percorrido.movimentos.items()
    }
    havia = _disponiveis(antes, percorrido_antes, chaves)
    ha = _disponiveis(depois, percorrido_depois, chaves)
    return tuple(
        EstoqueAlterado(nome, base, havia[chave], ha[chave]) for chave, (nome, base) in chaves.items() if havia[chave] != ha[chave]
    )


def comparar(antes: Quadro, depois: Quadro) -> Mudancas:
    """O que mudou nas contas entre dois estados que respeitam a invariante."""
    percorrido_antes, percorrido_depois = razao(antes), razao(depois)
    ficaram = {chave_da_url(url) for url in depois.cardapio}
    saidas = tuple(
        Saida(lancamento.candidata.nome, lancamento.conta.custo)
        for lancamento in percorrido_antes.lancamentos if chave_da_url(lancamento.candidata.url) not in ficaram
    )
    return Mudancas(
        antes.orcamento_inicial - percorrido_antes.gasto,
        depois.orcamento_inicial - percorrido_depois.gasto,
        saidas,
        _afetados(antes, depois, percorrido_antes, percorrido_depois),
        _estoque(antes, depois, percorrido_antes, percorrido_depois),
    )

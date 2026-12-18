"""CMV de um lote: quantidade usada × custo unitário, parcela a parcela (CA-16, CA-12b, RNF-01c).

Funções puras, e nada aqui é guardado: o CMV sai do cardápio, das compras e da
despensa a cada leitura (ADR 0003, regra 5).

O custo unitário de cada parcela é o da origem de onde a quantidade saiu,
decidido pelo dono em 18/12/2026:
- primeiro o que ela já tinha, ao custo da planilha (preço pago ÷ quantidade comprada);
- depois a sobra da compra de um prato anterior do cardápio, ao preço daquela compra;
- por fim a compra deste prato, ao preço confirmado ÷ tamanho da embalagem.
No CMV entra só a quantidade que o prato usa; a embalagem inteira é assunto do
orçamento (CA-12b). A ordem dos pratos no cardápio decide quem usa o quê, como
já decide o saldo. Não há fator de perda (CA-16d).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from enum import Enum

from cardapio.decimais import sem_ruido
from cardapio.erros import ErroDeDominio
from cardapio.fechamento import ItemAvaliado
from cardapio.medidas import Conversao
from cardapio.orcamento import Quadro, razao
from cardapio.receitas import Candidata, chave_da_url
from cardapio.unidades import Base

ZERO = Decimal(0)


class Origem(str, Enum):
    DESPENSA = "despensa"
    COMPRA = "compra"


class ContaQueNaoFecha(ErroDeDominio):
    """Um prato do cardápio usa mais do que há: a invariante do estado deveria ter impedido."""


@dataclass(frozen=True)
class Lote:
    """Uma quantidade de um ingrediente com o que ela pagou por ela: o estoque da planilha ou uma compra."""

    origem: Origem
    restante: Decimal
    # O custo unitário é `pago ÷ por`: o preço pago pela quantidade comprada, ou o preço de uma embalagem pelo tamanho dela.
    pago: Decimal
    por: Decimal
    # O prato que comprou, quando a origem é uma compra.
    comprado_para: str | None = None

    @property
    def custo_unitario(self) -> Decimal:
        return sem_ruido(self.pago / self.por)


@dataclass(frozen=True)
class Parcela:
    """A parte de um ingrediente que saiu de um lote só (CA-19)."""

    ingrediente: str
    quantidade: Decimal
    base: Base
    lote: Lote
    conversao: Conversao

    @property
    def subtotal(self) -> Decimal:
        """Quantidade usada × custo unitário, sem arredondar para centavos (RNF-01b)."""
        return sem_ruido(self.quantidade * self.lote.pago / self.lote.por)


@dataclass(frozen=True)
class Custo:
    """O CMV de um lote de um prato do cardápio, com as parcelas."""

    candidata: Candidata
    parcelas: tuple[Parcela, ...]

    @property
    def lote(self) -> Decimal:
        return sum((p.subtotal for p in self.parcelas), ZERO)


def _da_despensa(item: ItemAvaliado) -> tuple[Lote, ...]:
    na_despensa = item.item
    if na_despensa is None or not na_despensa.quantidade or na_despensa.preco_pago is None or not na_despensa.quantidade_comprada:
        return ()
    return (Lote(Origem.DESPENSA, na_despensa.quantidade, na_despensa.preco_pago, na_despensa.quantidade_comprada),)


def _com_a_compra(lotes: tuple[Lote, ...], item: ItemAvaliado, prato: str) -> tuple[Lote, ...]:
    if item.custo is None or item.compra is None:
        return lotes
    return (*lotes, Lote(Origem.COMPRA, item.comprado, item.compra.preco_confirmado, item.compra.embalagem, prato))


def _consumir(lotes: tuple[Lote, ...], item: ItemAvaliado, prato: str) -> tuple[tuple[Lote, ...], tuple[Parcela, ...]]:
    """Tira do mais antigo para o mais novo o que o prato usa. Devolve (o que sobra, as parcelas)."""
    falta = item.conversao.quantidade
    restam: tuple[Lote, ...] = ()
    parcelas: tuple[Parcela, ...] = ()
    for lote in lotes:
        usado = min(lote.restante, falta)
        falta -= usado
        if usado:
            parcelas += (Parcela(item.necessidade.ingrediente, usado, item.base, lote, item.conversao),)
        if lote.restante > usado:
            restam += (replace(lote, restante=lote.restante - usado),)
    if falta:
        raise ContaQueNaoFecha(
            f"'{prato}' usa mais '{item.necessidade.ingrediente}' do que há no estoque e nas compras. "
            "Monte a lista de compras do prato de novo."
        )
    return restam, parcelas


def custos_do_cardapio(quadro: Quadro) -> tuple[Custo, ...]:
    """O CMV do lote de cada prato do cardápio, na ordem em que entraram."""
    lotes: dict[str, tuple[Lote, ...]] = {}
    custos: tuple[Custo, ...] = ()
    for lancamento in razao(quadro).lancamentos:
        nome = lancamento.candidata.nome
        parcelas: tuple[Parcela, ...] = ()
        for item in lancamento.conta.itens:
            disponiveis = lotes[item.chave] if item.chave in lotes else _da_despensa(item)
            lotes[item.chave], novas = _consumir(_com_a_compra(disponiveis, item, nome), item, nome)
            parcelas += novas
        custos += (Custo(lancamento.candidata, parcelas),)
    return custos


def custo_de(quadro: Quadro, candidata: Candidata) -> Custo | None:
    """O CMV do lote do prato. `None`: ele não está no cardápio (CA-15)."""
    chave = chave_da_url(candidata.url)
    return next((c for c in custos_do_cardapio(quadro) if chave_da_url(c.candidata.url) == chave), None)

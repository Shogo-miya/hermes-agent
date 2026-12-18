"""A conta de um prato: por ingrediente, quanto a receita pede, quanto há, quanto falta e o que comprar.

Funções puras e sem estado: recebem o prato, a despensa e o que os pratos já no
cardápio usaram e compraram, e devolvem a conta pronta, com as parcelas (RNF-01c).
Nada aqui é guardado: estoque, falta, número de embalagens e custo são derivados
toda vez (ADR 0003, regra 5).

- Medida caseira passa pela tabela de `cardapio.medidas` e sai como aproximação;
  sem entrada na tabela, o item fica em aberto e o agente pergunta a ela (CA-16c).
- Correspondência proposta e não confirmada não entra em conta (CA-11b).
- A compra é em embalagens inteiras; a sobra fica disponível para os pratos seguintes (CA-12b).
- Só preço confirmado por ela vira custo (CA-12).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from decimal import ROUND_CEILING, Decimal

from cardapio.compras import Compra, Necessidade, SituacaoDoItem, compra_de, item_da_despensa
from cardapio.cozinha import chave_do_item
from cardapio.decimais import formatar_numero
from cardapio.despensa import Despensa, ItemDespensa
from cardapio.medidas import Conversao, converter
from cardapio.pratos import Prato
from cardapio.unidades import Base

ZERO = Decimal(0)
EXATA = "exata"
CONFIRMADA = "confirmada_por_ela"
A_CONFIRMAR = "a_confirmar"
COMPRA_PEDE = (SituacaoDoItem.FALTA_PARTE, SituacaoDoItem.NAO_ESTA_NA_DESPENSA)


@dataclass(frozen=True)
class Movimento:
    """O que os pratos do cardápio já fizeram com um ingrediente: quanto usaram e quanto compraram."""

    nome: str
    base: Base
    usado: Decimal = ZERO
    comprado: Decimal = ZERO
    pratos: tuple[str, ...] = ()


@dataclass(frozen=True)
class ItemAvaliado:
    """Um ingrediente do prato depois da conta. Campo sem valor é `None`."""

    necessidade: Necessidade
    situacao: SituacaoDoItem
    chave: str
    item: ItemDespensa | None = None
    correspondencia: str | None = None
    base: Base | None = None
    conversao: Conversao | None = None
    disponivel: Decimal | None = None
    falta: Decimal | None = None
    compra: Compra | None = None
    embalagens: int = 0
    observacao: str | None = None

    @property
    def precisa_comprar(self) -> bool:
        return self.situacao in COMPRA_PEDE

    @property
    def custo(self) -> Decimal | None:
        """Embalagens inteiras × preço confirmado por ela. `None` sem preço confirmado."""
        if not self.embalagens or self.compra is None or self.compra.preco_confirmado is None:
            return None
        return self.embalagens * self.compra.preco_confirmado

    @property
    def custo_previsto(self) -> Decimal | None:
        """O custo confirmado ou, na falta dele, o estimado."""
        if not self.embalagens or self.compra is None:
            return None
        return self.embalagens * (self.compra.preco_confirmado or self.compra.preco_estimado)

    @property
    def comprado(self) -> Decimal:
        return self.embalagens * self.compra.embalagem if self.compra and self.embalagens else ZERO

    @property
    def sobra(self) -> Decimal | None:
        return self.comprado - self.falta if self.embalagens and self.falta is not None else None

    @property
    def fechado(self) -> bool:
        """Tem o bastante, ou o que falta tem compra com preço confirmado por ela."""
        return self.situacao is SituacaoDoItem.TEM_O_BASTANTE or (self.precisa_comprar and self.custo is not None)


@dataclass(frozen=True)
class Conta:
    """A conta dos ingredientes de um prato."""

    itens: tuple[ItemAvaliado, ...]

    @property
    def em_aberto(self) -> tuple[ItemAvaliado, ...]:
        return tuple(i for i in self.itens if not i.fechado)

    @property
    def fechada(self) -> bool:
        return not self.em_aberto

    @property
    def custo(self) -> Decimal:
        """Só o que ela confirmou (CA-12)."""
        return sum((i.custo for i in self.itens if i.custo is not None), ZERO)

    @property
    def custo_previsto(self) -> Decimal | None:
        """Confirmados mais estimados. `None` enquanto houver item sem preço nenhum ou sem conta."""
        if any(not i.fechado and i.custo_previsto is None for i in self.itens):
            return None
        return sum((i.custo_previsto for i in self.itens if i.custo_previsto is not None), ZERO)


def medida(valor: Decimal, base: str) -> str:
    return f"{formatar_numero(valor)} {base}"


def como_a_receita_pede(necessidade: Necessidade) -> str:
    na_base = necessidade.na_base()
    if na_base is not None:
        return medida(*na_base)
    if necessidade.quantidade is None:
        return necessidade.unidade
    return medida(necessidade.quantidade, necessidade.unidade)


def _disponivel(item: ItemDespensa | None, movimento: Movimento | None) -> Decimal:
    da_despensa = item.quantidade if item is not None and item.quantidade is not None else ZERO
    return da_despensa + (movimento.comprado - movimento.usado if movimento else ZERO)


def _na_despensa(necessidade: Necessidade, despensa: Despensa | None) -> tuple[ItemDespensa | None, str | None]:
    """O item da despensa que responde por este ingrediente, e como a correspondência foi feita (CA-11b)."""
    if necessidade.item_da_despensa is not None:
        proposto = item_da_despensa(despensa, necessidade.item_da_despensa)
        if proposto is not None:
            return proposto, CONFIRMADA if necessidade.correspondencia_confirmada else A_CONFIRMAR
    exato = item_da_despensa(despensa, necessidade.ingrediente)
    return exato, EXATA if exato is not None else None


def _converter(necessidade: Necessidade, base: Base, item: ItemDespensa | None) -> Conversao | None:
    nomes = ((item.ingrediente,) if item is not None else ()) + (necessidade.ingrediente,)
    achadas = (converter(necessidade.quantidade, necessidade.unidade, nome, base) for nome in nomes)
    return next((c for c in achadas if c is not None), None)


def _sem_conversao(necessidade: Necessidade, base: Base) -> str:
    return (
        f"a tabela de medidas caseiras não converte '{como_a_receita_pede(necessidade)}' de {necessidade.ingrediente} "
        f"para {base}: pergunte a ela a quantidade em {base} e mande a lista de novo com esse valor. Não estime."
    )


def _base_do_item_a_comprar(necessidade: Necessidade, compra: Compra | None, movimento: Movimento | None) -> Base | None:
    if compra is not None:
        return compra.unidade_base
    if movimento is not None:
        return movimento.base
    na_base = necessidade.na_base()
    return na_base[1] if na_base is not None else None


def _comprometido(movimento: Movimento | None) -> str | None:
    if movimento is None or not movimento.usado:
        return None
    return f"parte do estoque já está comprometida com: {', '.join(movimento.pratos)}"


def _com_falta(item: ItemAvaliado, compra: Compra | None, movimento: Movimento | None) -> ItemAvaliado:
    """Quando falta: quantas embalagens inteiras cobrem o que falta (CA-12b)."""
    situacao = SituacaoDoItem.FALTA_PARTE if item.item is not None or item.disponivel else SituacaoDoItem.NAO_ESTA_NA_DESPENSA
    com_falta = replace(item, situacao=situacao, observacao=_comprometido(movimento))
    if compra is None:
        return com_falta
    if compra.unidade_base != item.base:
        aviso = f"a embalagem de '{compra.ingrediente}' precisa estar em {item.base}, como o estoque; veio em {compra.unidade_base}"
        return replace(com_falta, observacao=aviso)
    embalagens = int((item.falta / compra.embalagem).to_integral_value(rounding=ROUND_CEILING))
    return replace(com_falta, compra=compra, embalagens=embalagens)


def _avaliar(necessidade: Necessidade, despensa: Despensa | None, compras: tuple[Compra, ...], movimentos: Mapping[str, Movimento]) -> ItemAvaliado:
    item, correspondencia = _na_despensa(necessidade, despensa)
    chave = chave_do_item(item.ingrediente if item is not None else necessidade.ingrediente)
    movimento = movimentos.get(chave)
    compra = compra_de(compras, necessidade.ingrediente)
    avaliado = ItemAvaliado(necessidade, SituacaoDoItem.NAO_DA_PARA_COMPARAR, chave, item, correspondencia)
    if item is not None and (not item.utilizavel or item.quantidade is None or item.unidade_base is None):
        return replace(avaliado, observacao="o item da despensa tem pendência: resolva com ela antes de contar com ele")
    base = item.unidade_base if item is not None else _base_do_item_a_comprar(necessidade, compra, movimento)
    if base is None:
        return replace(avaliado, situacao=SituacaoDoItem.NAO_ESTA_NA_DESPENSA)
    disponivel = _disponivel(item, movimento)
    avaliado = replace(avaliado, base=base, disponivel=disponivel if item is not None or disponivel else None)
    if correspondencia == A_CONFIRMAR:
        pergunta = (
            f"confirme com ela se '{necessidade.ingrediente}' da receita pode ser o item '{item.ingrediente}' da despensa; "
            "antes disso ele não entra em conta"
        )
        return replace(avaliado, situacao=SituacaoDoItem.CONFIRMAR_CORRESPONDENCIA, observacao=pergunta)
    conversao = _converter(necessidade, base, item)
    if conversao is None:
        return replace(avaliado, observacao=_sem_conversao(necessidade, base))
    falta = max(conversao.quantidade - disponivel, ZERO)
    avaliado = replace(avaliado, conversao=conversao, falta=falta or None)
    if falta:
        return _com_falta(avaliado, compra, movimento)
    sobra = "sobra da compra de outro prato do cardápio" if item is None else _comprometido(movimento)
    return replace(avaliado, situacao=SituacaoDoItem.TEM_O_BASTANTE, observacao=sobra)


def fazer_a_conta(prato: Prato, despensa: Despensa | None, movimentos: Mapping[str, Movimento]) -> Conta:
    """A conta dos ingredientes do prato contra o que está disponível (CA-11 a CA-14)."""
    return Conta(tuple(_avaliar(n, despensa, prato.compras, movimentos) for n in prato.lista_de_compras or ()))


def lancar(conta: Conta, nome_do_prato: str, movimentos: Mapping[str, Movimento]) -> dict[str, Movimento]:
    """O que o prato usa e compra, somado ao que os anteriores já fizeram (CA-14)."""
    novos = dict(movimentos)
    for item in conta.itens:
        if item.conversao is None or item.base is None:
            continue
        nome = item.item.ingrediente if item.item is not None else item.necessidade.ingrediente
        anterior = novos.get(item.chave, Movimento(nome, item.base))
        novos[item.chave] = replace(
            anterior,
            usado=anterior.usado + item.conversao.quantidade,
            comprado=anterior.comprado + item.comprado,
            pratos=(*anterior.pratos, nome_do_prato),
        )
    return novos

"""Cardápio, saldo do orçamento e estoque: tudo derivado dos pratos e das compras (CA-11 a CA-14).

O estado guarda só decisões e fatos: a lista de cada prato, a correspondência que
ela confirmou, o preço que ela confirmou e a ordem em que os pratos entraram no
cardápio. Saldo, estoque disponível, sobra de embalagem e número de embalagens
saem daqui a cada leitura, percorrendo o cardápio na ordem (ADR 0003, regra 5).
Por isso retirar um prato devolve o valor e os ingredientes sem lógica de estorno.

Um prato só entra no cardápio com a trava do CA-09 aberta, a conta dos
ingredientes fechada e a compra cabendo no saldo (CA-13, CA-15). As mesmas
regras formam a parte do cardápio na invariante do estado (RNF-05a).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from decimal import Decimal

from cardapio import compras as nucleo_de_compras
from cardapio.compras import Compra, SituacaoDoItem, ajustar_a_despensa, interpretar_ingredientes, necessidade_de
from cardapio.cozinha import Cozinha, chave_do_item
from cardapio.decimais import formatar_reais
from cardapio.despensa import Despensa, ItemDesconhecido
from cardapio.erros import EntradaInvalida, ErroDeDominio
from cardapio.fechamento import Conta, ItemAvaliado, Movimento, fazer_a_conta, lancar
from cardapio.pratos import (
    Prato,
    TravaFechada,
    avaliar_trava,
    candidata_de,
    com_lista_de_compras,
    com_prato,
    prato_de,
)
from cardapio.receitas import Candidata, chave_da_url

ZERO = Decimal(0)
TOOL_DA_LISTA = "montar_lista_de_compras"
TOOL_DE_INCLUSAO = "incluir_no_cardapio"


@dataclass(frozen=True)
class Quadro:
    """O que as contas leem do estado."""

    pratos: tuple[Prato, ...]
    candidatas: tuple[Candidata, ...]
    cozinha: Cozinha
    despensa: Despensa | None
    # Endereço das receitas no cardápio, na ordem em que entraram.
    cardapio: tuple[str, ...]
    orcamento_inicial: Decimal


@dataclass(frozen=True)
class Lancamento:
    """Um prato do cardápio e a conta dele, na posição em que entrou."""

    candidata: Candidata
    conta: Conta


@dataclass(frozen=True)
class Razao:
    """O cardápio percorrido na ordem: o que cada prato gastou e o que sobrou de estoque."""

    lancamentos: tuple[Lancamento, ...]
    movimentos: Mapping[str, Movimento]
    gasto: Decimal


@dataclass(frozen=True)
class Fechamento:
    """A conta de um prato com o saldo que havia antes dele."""

    conta: Conta
    saldo_antes: Decimal
    comprometido: Decimal
    no_cardapio: bool

    @property
    def cabe(self) -> bool | None:
        """Pela conta fechada ou, antes dela, pela estimativa. `None`: ainda não dá para dizer."""
        previsto = self.conta.custo if self.conta.fechada else self.conta.custo_previsto
        return None if previsto is None else previsto <= self.saldo_antes

    @property
    def passa_em(self) -> Decimal | None:
        previsto = self.conta.custo if self.conta.fechada else self.conta.custo_previsto
        return previsto - self.saldo_antes if self.cabe is False and previsto is not None else None


class ListaEmAberto(ErroDeDominio):
    """O prato ainda tem ingrediente sem correspondência, sem quantidade ou sem preço confirmado."""


class ForaDoOrcamento(ErroDeDominio):
    """A compra do prato passa do saldo do orçamento (CA-13)."""


def _no_cardapio(quadro: Quadro, url: str) -> bool:
    return any(chave_da_url(u) == chave_da_url(url) for u in quadro.cardapio)


def _candidata(quadro: Quadro, url: str) -> Candidata | None:
    return next((c for c in quadro.candidatas if chave_da_url(c.url) == chave_da_url(url)), None)


def razao(quadro: Quadro) -> Razao:
    """Percorre o cardápio na ordem de entrada, somando gasto e movimento de estoque."""
    lancamentos: tuple[Lancamento, ...] = ()
    movimentos: Mapping[str, Movimento] = {}
    gasto = ZERO
    for url in quadro.cardapio:
        candidata = _candidata(quadro, url)
        prato = prato_de(quadro.pratos, candidata) if candidata else None
        if candidata is None or prato is None:
            continue
        conta = fazer_a_conta(prato, quadro.despensa, movimentos)
        movimentos = lancar(conta, candidata.nome, movimentos)
        gasto += conta.custo
        lancamentos += (Lancamento(candidata, conta),)
    return Razao(lancamentos, movimentos, gasto)


def saldo(quadro: Quadro) -> Decimal:
    """Orçamento inicial menos o que os pratos do cardápio gastam (CA-13)."""
    return quadro.orcamento_inicial - razao(quadro).gasto


def _antes_de(quadro: Quadro, url: str) -> Quadro:
    """O quadro só com os pratos que entraram no cardápio antes deste."""
    chaves = [chave_da_url(u) for u in quadro.cardapio]
    posicao = chaves.index(chave_da_url(url)) if chave_da_url(url) in chaves else len(chaves)
    return replace(quadro, cardapio=quadro.cardapio[:posicao])


def fechar(quadro: Quadro, candidata: Candidata) -> Fechamento | None:
    """A conta do prato na posição dele: depois dos que já estão no cardápio. `None` sem lista."""
    prato = prato_de(quadro.pratos, candidata)
    if prato is None or prato.lista_de_compras is None:
        return None
    anteriores = razao(_antes_de(quadro, candidata.url))
    conta = fazer_a_conta(prato, quadro.despensa, anteriores.movimentos)
    return Fechamento(conta, quadro.orcamento_inicial - anteriores.gasto, anteriores.gasto, _no_cardapio(quadro, candidata.url))


def _o_que_falta(item: ItemAvaliado) -> str:
    nome = item.necessidade.ingrediente
    if item.situacao is SituacaoDoItem.CONFIRMAR_CORRESPONDENCIA:
        return f"{nome} (falta ela confirmar a correspondência com a despensa)"
    if item.situacao is SituacaoDoItem.NAO_DA_PARA_COMPARAR:
        return f"{nome} (falta resolver com ela: {item.observacao})"
    if item.compra is None:
        return f"{nome} (falta levantar o preço)"
    return f"{nome} (falta ela confirmar o preço)"


def _exigir_que_feche(quadro: Quadro, candidata: Candidata) -> None:
    """As regras para um prato estar no cardápio. Levanta o erro que diz qual falhou (CA-13, CA-15)."""
    prato = prato_de(quadro.pratos, candidata)
    trava = avaliar_trava(prato, candidata, quadro.cozinha)
    if not trava.liberada or prato is None:
        raise TravaFechada(trava)
    fechamento = fechar(quadro, candidata)
    if fechamento is None:
        raise ListaEmAberto(
            f"A lista de compras de '{candidata.nome}' ainda não foi montada. Chame {TOOL_DA_LISTA} com os ingredientes da receita."
        )
    if not fechamento.conta.fechada:
        pendentes = "; ".join(_o_que_falta(i) for i in fechamento.conta.em_aberto)
        raise ListaEmAberto(f"Ainda não dá para incluir '{candidata.nome}' no cardápio. Falta fechar: {pendentes}.")
    if fechamento.conta.custo > fechamento.saldo_antes:
        raise ForaDoOrcamento(
            f"'{candidata.nome}' não cabe no orçamento: a compra custa {formatar_reais(fechamento.conta.custo)} e o saldo é "
            f"{formatar_reais(fechamento.saldo_antes)}. Passa em {formatar_reais(fechamento.passa_em or ZERO)}. "
            "Não recomende esta compra: conte a ela em quanto passa e veja com ela outro prato ou o que dá para trocar."
        )


def incluir_no_cardapio(quadro: Quadro, candidata: Candidata) -> tuple[str, ...]:
    """Põe o prato no cardápio. Com a trava fechada, a conta em aberto ou o saldo estourado, recusa (CA-13)."""
    if _no_cardapio(quadro, candidata.url):
        return quadro.cardapio
    _exigir_que_feche(quadro, candidata)
    return (*quadro.cardapio, candidata.url)


def retirar_do_cardapio(quadro: Quadro, candidata: Candidata) -> tuple[str, ...]:
    """Tira o prato do cardápio a pedido dela (CA-22). A lista e os preços confirmados ficam: ela pode pôr de volta."""
    if not _no_cardapio(quadro, candidata.url):
        raise EntradaInvalida(f"'{candidata.nome}' não está no cardápio: não há o que retirar.")
    chave = chave_da_url(candidata.url)
    return tuple(url for url in quadro.cardapio if chave_da_url(url) != chave)


def _percorrer(quadro: Quadro) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Refaz o cardápio prato a prato. Devolve (os que continuam fechando, por que cada outro não fecha)."""
    mantidos: tuple[str, ...] = ()
    motivos: tuple[str, ...] = ()
    for url in quadro.cardapio:
        candidata = _candidata(quadro, url)
        if candidata is None:
            motivos += (f"O cardápio tem uma receita que não está registrada ({url}).",)
            continue
        try:
            _exigir_que_feche(replace(quadro, cardapio=mantidos), candidata)
        except TravaFechada as erro:
            motivos += (f"'{candidata.nome}' está no cardápio sem lista de compras liberada. {erro}",)
        except ListaEmAberto as erro:
            motivos += (f"'{candidata.nome}' está no cardápio com a lista em aberto. {erro}",)
        except ForaDoOrcamento as erro:
            motivos += (f"'{candidata.nome}' está no cardápio e passa do orçamento. {erro}",)
        else:
            mantidos += (url,)
    return mantidos, motivos


def violacoes(quadro: Quadro) -> tuple[str, ...]:
    """A parte do cardápio na invariante: todo prato dele tem a trava aberta, a conta fechada e cabe no orçamento."""
    return _percorrer(quadro)[1]


def reavaliar(quadro: Quadro) -> tuple[str, ...]:
    """O cardápio sem os pratos que deixaram de fechar depois de uma correção dela (CA-10b, CA-22)."""
    return _percorrer(quadro)[0]


def fora_do_cardapio(antes: Quadro, depois: Quadro) -> tuple[str, ...]:
    """O nome dos pratos que estavam no cardápio e não estão mais, para o agente avisar a ela."""
    restam = {chave_da_url(u) for u in depois.cardapio}
    sairam = (u for u in antes.cardapio if chave_da_url(u) not in restam)
    return tuple(c.nome if (c := _candidata(antes, u)) else u for u in sairam)


def _prato_com_lista(quadro: Quadro, candidata: Candidata) -> Prato:
    prato = prato_de(quadro.pratos, candidata)
    if prato is None or prato.lista_de_compras is None:
        raise EntradaInvalida(
            f"A lista de compras de '{candidata.nome}' ainda não foi montada. Chame {TOOL_DA_LISTA} antes: "
            "é ela que diz se o prato já pode ter compra."
        )
    return prato


def montar_lista(quadro: Quadro, candidata: Candidata, ingredientes: object) -> tuple[tuple[Prato, ...], tuple[str, ...]]:
    """Guarda os ingredientes de um lote. Com a trava fechada, levanta `TravaFechada` sem ler os ingredientes (CA-09b).

    Devolve (pratos, avisos sobre itens propostos que não existem na despensa).
    """
    prato = prato_de(quadro.pratos, candidata)
    trava = avaliar_trava(prato, candidata, quadro.cozinha)
    if not trava.liberada or prato is None:
        raise TravaFechada(trava)
    necessidades, avisos = ajustar_a_despensa(interpretar_ingredientes(ingredientes), quadro.despensa, prato.lista_de_compras or ())
    return com_lista_de_compras(quadro.pratos, candidata, quadro.cozinha, necessidades), avisos


def confirmar_correspondencia(quadro: Quadro, candidata: Candidata, ingrediente: object, item_da_despensa: object) -> tuple[Prato, ...]:
    """Grava a resposta dela sobre a qual item da despensa um ingrediente corresponde (CA-11b).

    Sem item, o ingrediente passa a ser item a comprar. Só aceita nome que existe na despensa.
    """
    prato = _prato_com_lista(quadro, candidata)
    lista = prato.lista_de_compras or ()
    necessidade = necessidade_de(lista, ingrediente) if isinstance(ingrediente, str) else None
    if necessidade is None:
        raise EntradaInvalida(f"'{ingrediente}' não está na lista de compras de '{candidata.nome}'. Use o nome como aparece na lista.")
    nome = " ".join(item_da_despensa.split()) if isinstance(item_da_despensa, str) else ""
    item = nucleo_de_compras.item_da_despensa(quadro.despensa, nome) if nome else None
    if nome and item is None:
        raise ItemDesconhecido(f"Não há '{nome}' na despensa. A correspondência só aceita o nome como aparece na despensa.")
    outro_item = item is not None and chave_do_item(item.ingrediente) != chave_do_item(necessidade.ingrediente)
    nova = necessidade.model_copy(update={
        "item_da_despensa": item.ingrediente if outro_item else None, "correspondencia_confirmada": outro_item,
    })
    return com_prato(quadro.pratos, prato.model_copy(update={"lista_de_compras": tuple(nova if n is necessidade else n for n in lista)}))


def _conferir_compra(avaliado: ItemAvaliado, nome_do_prato: str) -> None:
    """A compra só vale para ingrediente que falta e cuja quantidade se compara com a embalagem (RNF-01d)."""
    nome = avaliado.necessidade.ingrediente
    if avaliado.situacao is SituacaoDoItem.CONFIRMAR_CORRESPONDENCIA:
        raise EntradaInvalida(f"Antes do preço de '{nome}': {avaliado.observacao}.")
    if avaliado.situacao is SituacaoDoItem.TEM_O_BASTANTE:
        raise EntradaInvalida(f"'{nome}' não precisa de compra em '{nome_do_prato}': o que ela tem dá para a receita.")
    if not avaliado.embalagens:
        raise EntradaInvalida(f"Não registrei a compra de '{nome}': {avaliado.observacao}.")


def _com_compras(
    quadro: Quadro, candidata: Candidata, entradas: object, registrar: Callable[[tuple[Compra, ...], object], tuple[Compra, ...]],
) -> tuple[Prato, ...]:
    prato = _prato_com_lista(quadro, candidata)
    lista = prato.lista_de_compras or ()
    antes = {c.ingrediente: c for c in prato.compras}
    novas: tuple[Compra, ...] = ()
    for compra in registrar(prato.compras, entradas):
        necessidade = necessidade_de(lista, compra.ingrediente)
        if necessidade is None:
            raise EntradaInvalida(
                f"'{compra.ingrediente}' não está na lista de compras de '{candidata.nome}'. Use o nome como aparece na lista."
            )
        novas += (compra.model_copy(update={"ingrediente": necessidade.ingrediente}),)
    pratos = com_prato(quadro.pratos, prato.model_copy(update={"compras": novas}))
    fechamento = fechar(replace(quadro, pratos=pratos), candidata)
    for avaliado in fechamento.conta.itens if fechamento else ():
        compra = nucleo_de_compras.compra_de(novas, avaliado.necessidade.ingrediente)
        if compra is not None and antes.get(compra.ingrediente) != compra:
            _conferir_compra(avaliado, candidata.nome)
    return pratos


def estimar_compras(quadro: Quadro, candidata: Candidata, entradas: object) -> tuple[Prato, ...]:
    """Guarda o preço de referência do que falta comprar, como estimativa (CA-12)."""
    return _com_compras(quadro, candidata, entradas, nucleo_de_compras.registrar_estimativas)


def confirmar_compras(quadro: Quadro, candidata: Candidata, entradas: object) -> tuple[Prato, ...]:
    """Guarda o preço que ela confirmou ou corrigiu. É o que passa a valer na conta (CA-12)."""
    return _com_compras(quadro, candidata, entradas, nucleo_de_compras.registrar_confirmacoes)


def candidatas_do_cardapio(quadro: Quadro) -> tuple[Candidata, ...]:
    return tuple(c for c in (_candidata(quadro, u) for u in quadro.cardapio) if c is not None)


def pratos_com_candidata(quadro: Quadro) -> tuple[tuple[Prato, Candidata], ...]:
    pares = ((p, candidata_de(quadro.candidatas, p)) for p in quadro.pratos)
    return tuple((p, c) for p, c in pares if c is not None)

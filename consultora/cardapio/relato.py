"""O que as tools mostram das contas: lista, orçamento, estoque e situação dos pratos (RNF-01c, CA-19b).

Todo valor sai pronto para exibir, com a conta que o compõe, para o modelo
repassar sem somar, multiplicar nem arredondar. O arredondamento para centavos
acontece só aqui, na exibição (RNF-01b). Estimativa e conversão de medida caseira
saem com o rótulo de aproximação (RNF-04).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from cardapio.compras import TOOL_DE_ESTIMATIVA, TOOL_DE_PRECO, SituacaoDoItem, item_da_despensa
from cardapio.decimais import formatar_reais
from cardapio.fechamento import ItemAvaliado, como_a_receita_pede, medida
from cardapio.orcamento import (
    TOOL_DA_LISTA,
    TOOL_DE_INCLUSAO,
    Fechamento,
    Quadro,
    candidatas_do_cardapio,
    fechar,
    pratos_com_candidata,
    razao,
)
from cardapio.pratos import SituacaoDoPrato, descrever_prato
from cardapio.receitas import Candidata, chave_da_url

TOOL_DE_CORRESPONDENCIA = "confirmar_correspondencia"
ESTIMADO = "estimado"
CONFIRMADO = "confirmado"
MENOS = "−"
VEZES = "×"


def _reais(valor: Decimal | None) -> str | None:
    return None if valor is None else formatar_reais(valor)


def _conta_da_compra(item: ItemAvaliado, preco: Decimal) -> str:
    palavra = "embalagem" if item.embalagens == 1 else "embalagens"
    tamanho = medida(item.compra.embalagem, item.compra.unidade_base)
    return f"{item.embalagens} {palavra} de {tamanho} {VEZES} {formatar_reais(preco)} = {formatar_reais(item.embalagens * preco)}"


def _descrever_compra(item: ItemAvaliado) -> dict[str, Any] | None:
    """A compra de um ingrediente que falta: embalagens inteiras, preço e sobra (CA-12, CA-12b)."""
    compra = item.compra
    if compra is None or not item.embalagens:
        return None
    confirmado = compra.preco_confirmado is not None
    estimado = None if compra.preco_estimado is None else item.embalagens * compra.preco_estimado
    conta = _conta_da_compra(item, compra.preco_confirmado or compra.preco_estimado)
    return {
        "embalagem": medida(compra.embalagem, compra.unidade_base),
        "embalagens": item.embalagens,
        "situacao": CONFIRMADO if confirmado else ESTIMADO,
        "preco_estimado": _reais(compra.preco_estimado),
        "fonte": compra.fonte,
        "preco_confirmado": _reais(compra.preco_confirmado),
        "custo_estimado": _reais(estimado),
        "custo": _reais(item.custo),
        "conta": conta if confirmado else f"{conta} (estimativa, falta ela confirmar)",
        "sobra": None if item.sobra is None else medida(item.sobra, compra.unidade_base),
    }


def _falta(item: ItemAvaliado) -> str | None:
    if item.falta is not None and item.base is not None:
        return medida(item.falta, item.base)
    sem_base = item.situacao is SituacaoDoItem.NAO_ESTA_NA_DESPENSA and item.conversao is None
    return como_a_receita_pede(item.necessidade) if sem_base else None


def descrever_item(item: ItemAvaliado) -> dict[str, Any]:
    """Um ingrediente da lista: o que a receita pede, quanto há, quanto falta e o que comprar (CA-11)."""
    conversao = item.conversao
    return {
        "ingrediente": item.necessidade.ingrediente,
        "necessario": como_a_receita_pede(item.necessidade),
        "necessario_na_base": None if conversao is None else medida(conversao.quantidade, conversao.base),
        "conversao": conversao.conta if conversao is not None and conversao.aproximada else None,
        "item_da_despensa": item.item.ingrediente if item.item is not None else None,
        "correspondencia": item.correspondencia,
        "em_estoque": None if item.disponivel is None or item.base is None else medida(item.disponivel, item.base),
        "falta": _falta(item),
        "situacao": item.situacao.value,
        "compra": _descrever_compra(item),
        "observacao": item.observacao,
    }


def _descrever_conta(quadro: Quadro, fechamento: Fechamento) -> dict[str, Any]:
    """A conta do prato contra o orçamento. Só o confirmado por ela é `custo` (CA-12, CA-13)."""
    conta = fechamento.conta
    depois = fechamento.saldo_antes - conta.custo if conta.fechada and fechamento.cabe else None
    return {
        "inicial": formatar_reais(quadro.orcamento_inicial),
        "comprometido_com_outros_pratos": formatar_reais(fechamento.comprometido),
        "saldo_antes": formatar_reais(fechamento.saldo_antes),
        "custo": formatar_reais(conta.custo),
        "custo_com_estimativas": _reais(conta.custo_previsto),
        "conta_fechada": conta.fechada,
        "falta_fechar": [i.necessidade.ingrediente for i in conta.em_aberto],
        "cabe": fechamento.cabe,
        "saldo_depois": _reais(depois),
        "passa_em": _reais(fechamento.passa_em),
        "conta": None if depois is None else (
            f"{formatar_reais(fechamento.saldo_antes)} {MENOS} {formatar_reais(conta.custo)} = {formatar_reais(depois)}"
        ),
    }


def _nomes(itens: list[ItemAvaliado]) -> str:
    return ", ".join(i.necessidade.ingrediente for i in itens)


def _passos_em_aberto(fechamento: Fechamento) -> list[str]:
    abertos = fechamento.conta.em_aberto
    a_confirmar = [i for i in abertos if i.situacao is SituacaoDoItem.CONFIRMAR_CORRESPONDENCIA]
    sem_conta = [i for i in abertos if i.situacao is SituacaoDoItem.NAO_DA_PARA_COMPARAR]
    sem_preco = [i for i in abertos if i.precisa_comprar and not i.embalagens]
    estimados = [i for i in abertos if i.precisa_comprar and i.embalagens]
    passos = []
    if a_confirmar:
        passos.append(
            f"Confirme com ela a que item da despensa corresponde: {_nomes(a_confirmar)}. "
            f"Registre a resposta dela com {TOOL_DE_CORRESPONDENCIA}."
        )
    if sem_conta:
        passos.append(
            f"Não dá para fazer a conta de: {_nomes(sem_conta)}. Veja a `observacao` de cada um: em geral falta "
            f"perguntar a ela a quantidade e mandar a lista de novo com {TOOL_DA_LISTA}."
        )
    if sem_preco:
        passos.append(
            f"Falta o preço de: {_nomes(sem_preco)}. Busque um preço de referência na web e registre com "
            f"{TOOL_DE_ESTIMATIVA}; se a busca não ajudar, pergunte o preço a ela e registre com {TOOL_DE_PRECO}."
        )
    if estimados:
        passos.append(
            f"O preço de {_nomes(estimados)} é estimativa: mostre a ela dizendo que é estimativa e registre o que "
            f"ela confirmar ou corrigir com {TOOL_DE_PRECO}."
        )
    return passos


def _proximo_passo(fechamento: Fechamento) -> str:
    if fechamento.no_cardapio:
        return "Este prato já está no cardápio: a compra dele já foi abatida do orçamento."
    nao_cabe = (
        f"Esta compra não cabe no orçamento: passa em {_reais(fechamento.passa_em)}. Não recomende a compra; "
        "conte a ela em quanto passa e veja com ela outro prato ou o que dá para trocar."
    )
    if not fechamento.conta.fechada:
        passos = _passos_em_aberto(fechamento)
        return " ".join(passos + ([f"Pela estimativa: {nao_cabe}"] if fechamento.cabe is False else []))
    if fechamento.cabe is False:
        return nao_cabe
    return (
        "A conta fechou e cabe no orçamento. Mostre a ela o custo e o saldo como vieram e, se ela quiser seguir, "
        f"inclua o prato com {TOOL_DE_INCLUSAO}."
    )


def descrever_lista(quadro: Quadro, candidata: Candidata) -> dict[str, Any]:
    """A lista de compras de um prato com a conta do orçamento e o que falta fazer."""
    fechamento = fechar(quadro, candidata)
    if fechamento is None:
        return {"itens": [], "orcamento": None, "no_cardapio": False, "proximo_passo": None}
    return {
        "itens": [descrever_item(i) for i in fechamento.conta.itens],
        "orcamento": _descrever_conta(quadro, fechamento),
        "no_cardapio": fechamento.no_cardapio,
        "proximo_passo": _proximo_passo(fechamento),
    }


def descrever_orcamento(quadro: Quadro) -> dict[str, Any]:
    """O orçamento inteiro: o que cada prato do cardápio gastou e o saldo (CA-13, CA-23)."""
    percorrido = razao(quadro)
    restante = quadro.orcamento_inicial - percorrido.gasto
    return {
        "inicial": formatar_reais(quadro.orcamento_inicial),
        "gasto": formatar_reais(percorrido.gasto),
        "saldo": formatar_reais(restante),
        "conta": f"{formatar_reais(quadro.orcamento_inicial)} {MENOS} {formatar_reais(percorrido.gasto)} = {formatar_reais(restante)}",
        "pratos": [
            {
                "prato": lancamento.candidata.nome,
                "custo": formatar_reais(lancamento.conta.custo),
                "compras": [
                    {
                        "ingrediente": i.necessidade.ingrediente,
                        "conta": _conta_da_compra(i, i.compra.preco_confirmado),
                        "custo": formatar_reais(i.custo),
                    }
                    for i in lancamento.conta.itens if i.custo is not None
                ],
            }
            for lancamento in percorrido.lancamentos
        ],
    }


def descrever_estoque(quadro: Quadro) -> list[dict[str, Any]]:
    """O estoque que mudou em relação à despensa: comprometido com o cardápio ou comprado (CA-12b, CA-14)."""
    linhas = []
    for movimento in razao(quadro).movimentos.values():
        item = item_da_despensa(quadro.despensa, movimento.nome)
        na_despensa = item.quantidade if item is not None else None
        disponivel = (na_despensa or Decimal(0)) + movimento.comprado - movimento.usado
        if item is None and disponivel <= 0:
            continue
        linhas.append({
            "item": movimento.nome,
            "na_despensa": None if na_despensa is None else medida(na_despensa, movimento.base),
            "comprometido": medida(movimento.usado, movimento.base) if movimento.usado else None,
            "comprado": medida(movimento.comprado, movimento.base) if movimento.comprado else None,
            "disponivel": medida(disponivel, movimento.base),
        })
    return linhas


def descrever_cardapio(quadro: Quadro) -> list[str]:
    return [c.nome for c in candidatas_do_cardapio(quadro)]


def descrever_prato_no_quadro(quadro: Quadro, candidata: Candidata) -> dict[str, Any] | None:
    """O prato com a situação derivada: `aceito` quando está no cardápio (CA-15)."""
    par = next((p for p, c in pratos_com_candidata(quadro) if chave_da_url(c.url) == chave_da_url(candidata.url)), None)
    if par is None:
        return None
    descrito = descrever_prato(par, candidata, quadro.cozinha)
    fechamento = fechar(quadro, candidata)
    no_cardapio = fechamento is not None and fechamento.no_cardapio
    return {
        **descrito,
        "situacao": SituacaoDoPrato.ACEITO.value if no_cardapio else descrito["situacao"],
        "no_cardapio": no_cardapio,
        "proximo_passo": descrito["proximo_passo"] if fechamento is None else _proximo_passo(fechamento),
    }


def descrever_pratos(quadro: Quadro) -> list[dict[str, Any]]:
    descritos = (descrever_prato_no_quadro(quadro, c) for _, c in pratos_com_candidata(quadro))
    return [d for d in descritos if d is not None]

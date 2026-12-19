"""O aviso do que uma correção dela mudou, com cada valor pronto para repassar (CA-10b, CA-22, CA-19b).

O arredondamento para centavos acontece só aqui, na exibição (RNF-01b). Valor por
porção só aparece para prato com o rendimento confirmado por ela (CA-16b).
"""

from __future__ import annotations

from typing import Any

from cardapio.decimais import formatar_reais
from cardapio.fechamento import medida
from cardapio.mudancas import Mudancas, PratoAfetado
from cardapio.preco import Precificacao

AVISE = (
    "Conte a ela o que mudou, com os valores como vieram: o prato que saiu do cardápio e quanto voltou ao orçamento, "
    "o saldo de antes e o de agora, e, nos pratos que ficaram, o custo e o lucro novos. Prato que saiu perdeu o preço "
    "de venda que ela tinha escolhido. Se houver `alerta`, diga: o preço que ela escolheu passou a dar prejuízo."
)


def _descrever_afetado(afetado: PratoAfetado) -> dict[str, Any]:
    descrito: dict[str, Any] = {
        "prato": afetado.candidata.nome,
        "compra_antes": formatar_reais(afetado.compra_antes),
        "compra_depois": formatar_reais(afetado.compra_depois),
        "cmv_do_lote_antes": formatar_reais(afetado.cmv_antes),
        "cmv_do_lote_depois": formatar_reais(afetado.cmv_depois),
        "cmv_por_porcao_antes": None, "cmv_por_porcao_depois": None,
        "preco_escolhido": None, "lucro_por_porcao_antes": None, "lucro_por_porcao_depois": None, "alerta": None,
    }
    if afetado.rendimento is None:
        return descrito
    antes, depois = Precificacao(afetado.cmv_antes, afetado.rendimento), Precificacao(afetado.cmv_depois, afetado.rendimento)
    descrito |= {
        "cmv_por_porcao_antes": formatar_reais(antes.cmv_por_porcao),
        "cmv_por_porcao_depois": formatar_reais(depois.cmv_por_porcao),
    }
    if afetado.preco_escolhido is None:
        return descrito
    agora = depois.para_preco(afetado.preco_escolhido)
    alerta = None if not agora.da_prejuizo else (
        f"A {formatar_reais(agora.preco)} ela perde {formatar_reais(-agora.lucro)} em cada porção de "
        f"'{afetado.candidata.nome}'. O preço mínimo para não perder dinheiro passou a ser "
        f"{formatar_reais(depois.minimo().preco)}. Conte isso a ela: a decisão do preço é dela."
    )
    return descrito | {
        "preco_escolhido": formatar_reais(afetado.preco_escolhido),
        "lucro_por_porcao_antes": formatar_reais(antes.para_preco(afetado.preco_escolhido).lucro),
        "lucro_por_porcao_depois": formatar_reais(agora.lucro),
        "alerta": alerta,
    }


def descrever(mudancas: Mudancas | None) -> dict[str, Any] | None:
    """O que mudou nas contas do cardápio. `None`: nada mudou, não há o que avisar."""
    if mudancas is None or not mudancas.houve:
        return None
    return {
        "saiu_do_cardapio": [
            {"prato": saida.prato, "devolvido_ao_orcamento": formatar_reais(saida.devolvido)} for saida in mudancas.saidas
        ],
        "saldo_antes": formatar_reais(mudancas.saldo_antes),
        "saldo_depois": formatar_reais(mudancas.saldo_depois),
        "pratos_afetados": [_descrever_afetado(afetado) for afetado in mudancas.afetados],
        "estoque": [
            {"item": e.item, "disponivel_antes": medida(e.antes, e.base), "disponivel_depois": medida(e.depois, e.base)}
            for e in mudancas.estoque
        ],
        "avise": AVISE,
    }

"""O que as tools mostram do CMV e do preço: cada valor pronto, com a conta que o compõe (RNF-01c, CA-19, CA-19b).

O arredondamento para centavos acontece só aqui, na exibição (RNF-01b). Um valor
intermediário que não é centavo inteiro entra na conta seguinte com as casas que
tem (`R$ 3,167 ÷ 0,90`), para a conta poder ser refeita à mão a partir do que a
tool devolve. Quando as parcelas, como aparecem, não somam o total exibido, a
nota de arredondamento diz por quê.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from cardapio.cmv import Custo, Origem, Parcela, custos_do_cardapio
from cardapio.decimais import (
    CENTAVO,
    arredondar_centavos,
    formatar_numero,
    formatar_reais,
    formatar_reais_exato,
    teto_em_centavos,
)
from cardapio.fechamento import medida
from cardapio.orcamento import Quadro
from cardapio.pratos import prato_de
from cardapio.preco import (
    CEM,
    MARGENS_PADRAO,
    PARTE_DELA,
    TAXA_DA_PLATAFORMA,
    TOOL_DE_RENDIMENTO,
    Cenario,
    Precificacao,
    calcular,
    interpretar_margens,
    interpretar_precos,
)
from cardapio.receitas import Candidata

MENOS = "−"
VEZES = "×"
DIVIDIDO = "÷"
DEZ_REAIS = Decimal(10)
SO_INGREDIENTES = (
    "Este custo é só dos ingredientes. Não entram embalagem, gás, energia, entrega, impostos nem o tempo dela: "
    "o preço escolhido precisa cobrir isso também. Diga isso a ela uma vez na conversa; se já disse, não repita. Não os calcule."
)
SEM_PERDAS = (
    "A conta usa a quantidade que a receita pede, sem perdas no preparo (casca, aparas, o que evapora). "
    "Avise a ela uma vez na conversa que as perdas existem e não estão na conta; se já avisou, não repita."
)
COM_APROXIMACAO = (
    "Há quantidade convertida de medida caseira (veja `aproximacao` na parcela): diga a ela que é aproximação."
)


def _fracao(valor: Decimal) -> str:
    """Uma taxa ou margem como entra na fórmula: 0,90, 0,30."""
    return f"{valor:.2f}".replace(".", ",") if valor == arredondar_centavos(valor) else formatar_numero(valor)


def _porcento(valor: Decimal) -> str:
    return f"{formatar_numero(valor * CEM)}%"


def _porcoes(rendimento: int) -> str:
    return "1 porção" if rendimento == 1 else f"{rendimento} porções"


def _origem(parcela: Parcela, prato: str) -> str:
    if parcela.lote.origem is Origem.DESPENSA:
        return Origem.DESPENSA.value
    comprado_para = parcela.lote.comprado_para
    return "compra deste prato" if comprado_para == prato else f"sobra da compra de {comprado_para}"


def _descrever_parcela(parcela: Parcela, prato: str) -> dict[str, Any]:
    lote, usado = parcela.lote, medida(parcela.quantidade, parcela.base)
    unitario = f"{formatar_reais(lote.custo_unitario)} por {parcela.base}"
    return {
        "ingrediente": parcela.ingrediente,
        "origem": _origem(parcela, prato),
        "quantidade": usado,
        "custo_unitario": unitario,
        "conta_do_custo_unitario": f"{formatar_reais(lote.pago)} {DIVIDIDO} {medida(lote.por, parcela.base)} = {unitario}",
        "subtotal": formatar_reais(parcela.subtotal),
        "conta": f"{usado} {VEZES} {formatar_reais_exato(lote.custo_unitario)} = {formatar_reais(parcela.subtotal)}",
        "aproximacao": parcela.conversao.conta if parcela.conversao.aproximada else None,
    }


def _nota_de_arredondamento(custo: Custo) -> str | None:
    na_tela = sum((arredondar_centavos(p.subtotal) for p in custo.parcelas), Decimal(0))
    certo = arredondar_centavos(custo.lote)
    if na_tela == certo:
        return None
    return (
        f"Somando as parcelas como aparecem, em centavos, dá {formatar_reais(na_tela)}. A diferença de "
        f"{formatar_reais(abs(na_tela - certo))} é arredondamento: o custo do lote é {formatar_reais(certo)}, "
        "a soma dos valores exatos que estão em `conta_do_lote`."
    )


def _descrever_cmv(custo: Custo, base: Precificacao) -> dict[str, Any]:
    """O CMV do lote, parcela a parcela, e por porção (CA-16, CA-16b, CA-19)."""
    parcelas = " + ".join(formatar_reais_exato(p.subtotal) for p in custo.parcelas)
    lote, por_porcao = formatar_reais(custo.lote), formatar_reais(base.cmv_por_porcao)
    return {
        "rendimento": base.rendimento,
        "parcelas": [_descrever_parcela(p, custo.candidata.nome) for p in custo.parcelas],
        "cmv_do_lote": lote,
        "conta_do_lote": f"{parcelas} = {lote}",
        "nota_de_arredondamento": _nota_de_arredondamento(custo),
        "cmv_por_porcao": por_porcao,
        "conta_por_porcao": f"{formatar_reais_exato(custo.lote)} {DIVIDIDO} {_porcoes(base.rendimento)} = {por_porcao}",
    }


def _conta_do_preco(cenario: Cenario) -> str | None:
    """Como o preço saiu da fórmula. `None` no preço que ela propôs."""
    if cenario.da_formula is None:
        return None
    divisor = _fracao(PARTE_DELA) if cenario.margem is None else f"({_fracao(PARTE_DELA)} {MENOS} {_fracao(cenario.margem)})"
    conta = f"{formatar_reais_exato(cenario.cmv)} {DIVIDIDO} {divisor} = {formatar_reais_exato(cenario.da_formula)}"
    teto = teto_em_centavos(cenario.da_formula)
    if teto != cenario.da_formula:
        conta += f", arredondado para cima: {formatar_reais(teto)}"
    if cenario.preco != teto:
        conta += (
            f"; sobe mais {formatar_reais(CENTAVO)}, para {formatar_reais(cenario.preco)}, porque a {formatar_reais(teto)} "
            "a parte da plataforma, arredondada, deixaria ela recebendo menos que o custo"
        )
    return conta


def _alerta(cenario: Cenario, minimo: Cenario) -> str | None:
    if not cenario.da_prejuizo:
        return None
    return (
        f"A {formatar_reais(cenario.preco)} ela perde {formatar_reais(-cenario.lucro)} em cada porção vendida. O preço "
        f"mínimo para não perder dinheiro é {formatar_reais(minimo.preco)}. Conte isso a ela: a decisão é dela."
    )


def _descrever_cenario(cenario: Cenario, minimo: Cenario) -> dict[str, Any]:
    """Um preço e o que sai dele: plataforma, o que ela recebe e o lucro, cada um com a conta (CA-17, CA-18)."""
    preco, plataforma, recebe = (formatar_reais(v) for v in (cenario.preco, cenario.plataforma, cenario.recebe))
    lucro = formatar_reais(cenario.lucro)
    de_cada_10 = None if cenario.da_prejuizo else formatar_reais(cenario.lucro / cenario.preco * DEZ_REAIS)
    return {
        "margem": None if cenario.margem is None else _porcento(cenario.margem),
        "preco": preco,
        "conta_do_preco": _conta_do_preco(cenario),
        "plataforma_fica": plataforma,
        "conta_da_plataforma": f"{_porcento(TAXA_DA_PLATAFORMA)} de {preco} = {plataforma}",
        "ela_recebe": recebe,
        "conta_do_que_ela_recebe": f"{preco} {MENOS} {plataforma} = {recebe}",
        "lucro": lucro,
        "conta_do_lucro": f"{recebe} {MENOS} {formatar_reais_exato(cenario.cmv)} = {lucro}",
        # Quanto do preço fica com ela, a cada R$ 10 que o cliente paga: é assim que a margem se explica (CA-18).
        "de_cada_10_reais": de_cada_10,
        "da_prejuizo": cenario.da_prejuizo,
        "alerta": _alerta(cenario, minimo),
    }


def _observacoes(custo: Custo) -> list[str]:
    aproximada = any(p.conversao.aproximada for p in custo.parcelas)
    return [SO_INGREDIENTES, SEM_PERDAS, *([COM_APROXIMACAO] if aproximada else [])]


def descrever_preco(
    quadro: Quadro, candidata: Candidata, margens: object = None, precos: object = None,
) -> dict[str, Any]:
    """O CMV passo a passo, o preço mínimo, os cenários e o preço que ela escolheu (CA-16 a CA-21).

    Sem `margens`, os cenários são os padrão. Levanta `ForaDoCardapio` ou
    `RendimentoPorConfirmar` quando o prato ainda não pode ter preço.
    """
    custo, base = calcular(quadro, candidata)
    pedidas = MARGENS_PADRAO if margens is None else interpretar_margens(margens)
    propostos = () if precos is None else interpretar_precos(precos)
    minimo = base.minimo()
    cenarios = [base.para_margem(m) for m in pedidas] + [base.para_preco(p) for p in propostos]
    prato = prato_de(quadro.pratos, candidata)
    escolhido = prato.preco_escolhido if prato else None
    return {
        "prato": candidata.nome,
        "cmv": _descrever_cmv(custo, base),
        "preco_minimo": _descrever_cenario(minimo, minimo),
        "cenarios": [_descrever_cenario(c, minimo) for c in cenarios],
        "preco_escolhido": None if escolhido is None else _descrever_cenario(base.para_preco(escolhido), minimo),
        "observacoes": _observacoes(custo),
    }


def _resumo(quadro: Quadro, custo: Custo) -> dict[str, Any]:
    prato = prato_de(quadro.pratos, custo.candidata)
    rendimento = prato.rendimento_confirmado if prato else None
    resumo: dict[str, Any] = {
        "prato": custo.candidata.nome, "cmv_do_lote": formatar_reais(custo.lote), "rendimento": rendimento,
        "cmv_por_porcao": None, "preco_minimo": None, "preco_escolhido": None, "lucro_por_porcao": None, "alerta": None,
        "falta": None,
    }
    if rendimento is None:
        return {**resumo, "falta": f"Ela confirmar quantas porções rende o lote ({TOOL_DE_RENDIMENTO})."}
    base = Precificacao(custo.lote, rendimento)
    minimo = base.minimo()
    resumo = {**resumo, "cmv_por_porcao": formatar_reais(base.cmv_por_porcao), "preco_minimo": formatar_reais(minimo.preco)}
    if prato.preco_escolhido is None:
        return {**resumo, "falta": "Ela escolher o preço de venda."}
    escolhido = base.para_preco(prato.preco_escolhido)
    return {
        **resumo, "preco_escolhido": formatar_reais(escolhido.preco), "lucro_por_porcao": formatar_reais(escolhido.lucro),
        "alerta": _alerta(escolhido, minimo),
    }


def descrever_precos(quadro: Quadro) -> list[dict[str, Any]]:
    """Cada prato do cardápio com o custo, o preço mínimo e o preço que ela escolheu (CA-23)."""
    return [_resumo(quadro, custo) for custo in custos_do_cardapio(quadro)]

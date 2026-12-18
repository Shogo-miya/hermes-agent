"""O que a receita pede contra o que há na despensa: necessário, estoque e falta (CA-11).

Nesta fatia a lista não tem preço: o custo do que falta só existe depois de ela
confirmar o valor (CA-12, fatia 5). O nome do ingrediente só casa com a despensa
quando é o mesmo; o que não casa conta como item a comprar (CA-11b). Medida
caseira (xícara, colher, "a gosto") fica como a receita escreve e não é
comparada: a tabela de conversão é da fatia 5, e aqui nada é chutado (CA-16c).
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from cardapio.cozinha import chave_do_item
from cardapio.decimais import Dec, ValorInvalido, formatar_numero, quantidade
from cardapio.despensa import Despensa, ItemDespensa
from cardapio.erros import EntradaInvalida
from cardapio.unidades import MEDIDAS, UNIDADE_CONTADA, Base

_CONFIG = ConfigDict(frozen=True, extra="forbid")

CAMPOS_DO_INGREDIENTE = ("ingrediente", "quantidade", "unidade")
TAMANHO_MAXIMO_DO_INGREDIENTE = 80
TAMANHO_MAXIMO_DA_UNIDADE = 40
UNIDADES_COMPARAVEIS = (*MEDIDAS, UNIDADE_CONTADA)


class SituacaoDoItem(str, Enum):
    TEM_O_BASTANTE = "tem_o_bastante"
    FALTA_PARTE = "falta_parte"
    NAO_ESTA_NA_DESPENSA = "nao_esta_na_despensa"
    NAO_DA_PARA_COMPARAR = "nao_da_para_comparar"


class Necessidade(BaseModel):
    """Um ingrediente da receita, na quantidade que ela pede para um lote (CA-16b)."""

    model_config = _CONFIG

    ingrediente: str = Field(min_length=1, max_length=TAMANHO_MAXIMO_DO_INGREDIENTE)
    # `None` só com medida caseira que não leva número: "a gosto".
    quantidade: Dec | None = None
    # `kg`, `g`, `l`, `ml` ou `un`; qualquer outro texto é a medida como a receita escreve.
    unidade: str = Field(min_length=1, max_length=TAMANHO_MAXIMO_DA_UNIDADE)

    def na_base(self) -> tuple[Decimal, Base] | None:
        """A quantidade em kg, L ou un. `None` quando a medida é caseira."""
        if self.quantidade is None or self.unidade not in UNIDADES_COMPARAVEIS:
            return None
        if self.unidade == UNIDADE_CONTADA:
            return self.quantidade, "un"
        base, fator = MEDIDAS[self.unidade]
        return self.quantidade * fator, base


def _texto(valor: object) -> str:
    return " ".join(valor.split()) if isinstance(valor, str) else ""


def _quantidade(valor: object, nome: str, comparavel: bool, onde: str) -> Decimal | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        if comparavel:
            raise EntradaInvalida(f"Falta a quantidade de '{nome}' ({onde}): o número que a receita pede.")
        return None
    try:
        numero = quantidade(valor)
    except ValorInvalido as erro:
        raise EntradaInvalida(f"A quantidade de '{nome}' precisa ser um número ({onde}); veio '{valor}'.") from erro
    if numero <= 0:
        raise EntradaInvalida(f"A quantidade de '{nome}' precisa ser maior que zero ({onde}); veio '{valor}'.")
    return numero


def _interpretar(entrada: object, posicao: int) -> Necessidade:
    onde = f"no ingrediente {posicao}"
    if not isinstance(entrada, Mapping):
        raise EntradaInvalida(f"Cada entrada precisa de ingrediente, quantidade e unidade; {onde} veio '{entrada}'.")
    sobrando = [campo for campo in entrada if campo not in CAMPOS_DO_INGREDIENTE]
    if sobrando:
        raise EntradaInvalida(
            f"Não conheço o campo '{sobrando[0]}' ({onde}). Use só {', '.join(CAMPOS_DO_INGREDIENTE)}: "
            "a lista desta etapa não leva preço nem custo."
        )
    nome = _texto(entrada.get("ingrediente"))
    if not nome or len(nome) > TAMANHO_MAXIMO_DO_INGREDIENTE:
        raise EntradaInvalida(f"Falta o nome do ingrediente, com até {TAMANHO_MAXIMO_DO_INGREDIENTE} letras ({onde}).")
    unidade = _texto(entrada.get("unidade")).casefold()
    if not unidade or len(unidade) > TAMANHO_MAXIMO_DA_UNIDADE:
        raise EntradaInvalida(
            f"Falta a unidade de '{nome}' ({onde}): kg, g, L, ml ou un, ou a medida como a receita escreve "
            "(xícara, colher de sopa, a gosto)."
        )
    valor = _quantidade(entrada.get("quantidade"), nome, unidade in UNIDADES_COMPARAVEIS, onde)
    return Necessidade(ingrediente=nome, quantidade=valor, unidade=unidade)


def interpretar_ingredientes(entradas: object) -> tuple[Necessidade, ...]:
    """Os ingredientes de um lote da receita, como a página traz. Uma entrada inválida recusa todas (RNF-01d)."""
    if not isinstance(entradas, (list, tuple)):
        raise EntradaInvalida("Os ingredientes precisam vir em uma lista, uma entrada por ingrediente da receita.")
    if not entradas:
        raise EntradaInvalida("Não veio nenhum ingrediente para montar a lista.")
    necessidades: tuple[Necessidade, ...] = ()
    vistos: set[str] = set()
    for posicao, entrada in enumerate(entradas, start=1):
        necessidade = _interpretar(entrada, posicao)
        if chave_do_item(necessidade.ingrediente) in vistos:
            raise EntradaInvalida(
                f"'{necessidade.ingrediente}' aparece mais de uma vez. Mande cada ingrediente uma vez só, com a quantidade somada pela receita."
            )
        vistos.add(chave_do_item(necessidade.ingrediente))
        necessidades += (necessidade,)
    return necessidades


def _item_da_despensa(despensa: Despensa | None, ingrediente: str) -> ItemDespensa | None:
    procurado = chave_do_item(ingrediente)
    return next((i for i in (despensa.itens if despensa else ()) if chave_do_item(i.ingrediente) == procurado), None)


def _medida(valor: Decimal, base: str) -> str:
    return f"{formatar_numero(valor)} {base}"


def _como_a_receita_pede(necessidade: Necessidade) -> str:
    na_base = necessidade.na_base()
    if na_base is not None:
        return _medida(*na_base)
    if necessidade.quantidade is None:
        return necessidade.unidade
    return _medida(necessidade.quantidade, necessidade.unidade)


def _comparar(necessidade: Necessidade, item: ItemDespensa | None) -> dict[str, Any]:
    na_base = necessidade.na_base()
    descricao: dict[str, Any] = {
        "ingrediente": necessidade.ingrediente,
        "necessario": _como_a_receita_pede(necessidade),
        "item_da_despensa": item.ingrediente if item else None,
        "em_estoque": None,
        "falta": None,
        "situacao": SituacaoDoItem.NAO_DA_PARA_COMPARAR.value,
        "observacao": None,
    }
    if item is None:
        return {
            **descricao,
            "falta": descricao["necessario"],
            "situacao": SituacaoDoItem.NAO_ESTA_NA_DESPENSA.value,
        }
    if not item.utilizavel or item.quantidade is None or item.unidade_base is None:
        return {**descricao, "observacao": "o item da despensa tem pendência: resolva com ela antes de contar com ele"}
    descricao["em_estoque"] = _medida(item.quantidade, item.unidade_base)
    if na_base is None:
        return {
            **descricao,
            "observacao": f"a receita pede em medida caseira ({descricao['necessario']}); a conversão ainda não existe, não estime",
        }
    necessario, base = na_base
    if base != item.unidade_base:
        return {
            **descricao,
            "observacao": f"a receita pede em {base} e a despensa está em {item.unidade_base}: pergunte a ela a quantidade em {item.unidade_base}",
        }
    falta = necessario - item.quantidade
    if falta <= 0:
        return {**descricao, "situacao": SituacaoDoItem.TEM_O_BASTANTE.value}
    return {**descricao, "falta": _medida(falta, base), "situacao": SituacaoDoItem.FALTA_PARTE.value}


def comparar_com_a_despensa(necessidades: tuple[Necessidade, ...], despensa: Despensa | None) -> list[dict[str, Any]]:
    """Por ingrediente: quanto a receita pede, quanto há e quanto falta (CA-11, RNF-01c). Sem preço."""
    return [_comparar(n, _item_da_despensa(despensa, n.ingrediente)) for n in necessidades]

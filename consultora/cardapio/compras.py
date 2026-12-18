"""O que entra na lista de compras de um prato: ingredientes, correspondência e compras (CA-11b, CA-12, CA-12b).

Funções puras sobre os dados de um prato. A conta (quanto há, quanto falta, quanto
custa, se cabe) fica em `cardapio.orcamento`, que lê estes dados e não guarda nada.

- O ingrediente da receita casa com a despensa pelo nome. Outro item da despensa
  só vale depois de ela confirmar (CA-11b); nome que não existe é item a comprar.
- A compra guarda a embalagem que o mercado vende e o preço dela: o estimado, com
  a fonte, e o confirmado por ela. Só o confirmado entra em conta (CA-12).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cardapio.cozinha import chave_do_item
from cardapio.decimais import Dec, ValorInvalido, dinheiro, quantidade, sem_zeros_a_direita
from cardapio.despensa import Despensa, ItemDespensa
from cardapio.erros import EntradaInvalida
from cardapio.unidades import MEDIDAS, UNIDADE_CONTADA, Base

_CONFIG = ConfigDict(frozen=True, extra="forbid")

CAMPOS_DO_INGREDIENTE = ("ingrediente", "quantidade", "unidade", "item_da_despensa")
CAMPOS_DA_ESTIMATIVA = ("ingrediente", "embalagem", "preco", "fonte")
CAMPOS_DA_CONFIRMACAO = ("ingrediente", "preco", "embalagem")
TAMANHO_MAXIMO_DO_INGREDIENTE = 80
TAMANHO_MAXIMO_DA_UNIDADE = 40
TAMANHO_MAXIMO_DA_FONTE = 300
UNIDADES_COMPARAVEIS = (*MEDIDAS, UNIDADE_CONTADA)
TOOL_DE_ESTIMATIVA = "estimar_compras"
TOOL_DE_PRECO = "confirmar_compras"
_EMBALAGEM = re.compile(rf"(\d+(?:[.,]\d+)?)\s*({'|'.join(sorted(UNIDADES_COMPARAVEIS, key=len, reverse=True))})")


class SituacaoDoItem(str, Enum):
    TEM_O_BASTANTE = "tem_o_bastante"
    FALTA_PARTE = "falta_parte"
    NAO_ESTA_NA_DESPENSA = "nao_esta_na_despensa"
    NAO_DA_PARA_COMPARAR = "nao_da_para_comparar"
    CONFIRMAR_CORRESPONDENCIA = "confirmar_correspondencia"


class Necessidade(BaseModel):
    """Um ingrediente da receita, na quantidade que ela pede para um lote (CA-16b)."""

    model_config = _CONFIG

    ingrediente: str = Field(min_length=1, max_length=TAMANHO_MAXIMO_DO_INGREDIENTE)
    # `None` só com medida caseira que não leva número: "a gosto".
    quantidade: Dec | None = None
    # `kg`, `g`, `l`, `ml` ou `un`; qualquer outro texto é a medida como a receita escreve.
    unidade: str = Field(min_length=1, max_length=TAMANHO_MAXIMO_DA_UNIDADE)
    # Item da despensa com outro nome que o modelo propôs para este ingrediente (CA-11b).
    item_da_despensa: str | None = None
    # Ela disse que é esse item mesmo. Sem isto, a proposta não entra em conta.
    correspondencia_confirmada: bool = False

    @model_validator(mode="after")
    def _coerente(self) -> Necessidade:
        if self.correspondencia_confirmada and self.item_da_despensa is None:
            raise ValueError("correspondência confirmada sem item da despensa")
        return self

    def na_base(self) -> tuple[Decimal, Base] | None:
        """A quantidade em kg, L ou un. `None` quando a medida é caseira."""
        if self.quantidade is None or self.unidade not in UNIDADES_COMPARAVEIS:
            return None
        if self.unidade == UNIDADE_CONTADA:
            return self.quantidade, "un"
        base, fator = MEDIDAS[self.unidade]
        return self.quantidade * fator, base


class Compra(BaseModel):
    """O que comprar de um ingrediente: a embalagem do mercado e o preço de uma (CA-12, CA-12b)."""

    model_config = _CONFIG

    ingrediente: str = Field(min_length=1, max_length=TAMANHO_MAXIMO_DO_INGREDIENTE)
    # Tamanho de uma embalagem, na unidade base. Quantas comprar é derivado do que falta.
    embalagem: Dec = Field(gt=0)
    unidade_base: Base
    # Preço de uma embalagem achado na web: é estimativa e não entra em conta (RNF-04).
    preco_estimado: Dec | None = Field(default=None, gt=0)
    fonte: str | None = None
    # Preço de uma embalagem dito por ela. É o único que abate o orçamento.
    preco_confirmado: Dec | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _com_preco(self) -> Compra:
        if self.preco_estimado is None and self.preco_confirmado is None:
            raise ValueError("compra sem preço estimado nem confirmado")
        return self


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


def _campos(entrada: object, campos: tuple[str, ...], onde: str, o_que: str, dica: str) -> Mapping[str, object]:
    lista = ", ".join(campos[:-1]) + f" e {campos[-1]}"
    if not isinstance(entrada, Mapping):
        raise EntradaInvalida(f"Cada {o_que} precisa de {lista}; {onde} veio '{entrada}'.")
    sobrando = [campo for campo in entrada if campo not in campos]
    if sobrando:
        raise EntradaInvalida(f"Não conheço o campo '{sobrando[0]}' ({onde}). Use só {lista}. {dica}")
    return entrada


def _nome(entrada: Mapping[str, object], onde: str) -> str:
    nome = _texto(entrada.get("ingrediente"))
    if not nome or len(nome) > TAMANHO_MAXIMO_DO_INGREDIENTE:
        raise EntradaInvalida(f"Falta o nome do ingrediente, com até {TAMANHO_MAXIMO_DO_INGREDIENTE} letras ({onde}).")
    return nome


def _item_proposto(valor: object, nome: str, onde: str) -> str | None:
    if valor is None:
        return None
    if not isinstance(valor, str) or len(_texto(valor)) > TAMANHO_MAXIMO_DO_INGREDIENTE:
        raise EntradaInvalida(f"`item_da_despensa` de '{nome}' precisa ser o nome de um item da despensa ({onde}).")
    return _texto(valor) or None


def _interpretar(entrada: object, posicao: int) -> Necessidade:
    onde = f"no ingrediente {posicao}"
    if not isinstance(entrada, Mapping):
        raise EntradaInvalida(f"Cada entrada precisa de ingrediente, quantidade e unidade; {onde} veio '{entrada}'.")
    dica = f"A lista não leva preço nem confirmação dela: o preço se registra com {TOOL_DE_ESTIMATIVA} e {TOOL_DE_PRECO}."
    entrada = _campos(entrada, CAMPOS_DO_INGREDIENTE, onde, "entrada", dica)
    nome = _nome(entrada, onde)
    unidade = _texto(entrada.get("unidade")).casefold()
    if not unidade or len(unidade) > TAMANHO_MAXIMO_DA_UNIDADE:
        raise EntradaInvalida(
            f"Falta a unidade de '{nome}' ({onde}): kg, g, L, ml ou un, ou a medida como a receita escreve "
            "(xícara, colher de sopa, a gosto)."
        )
    valor = _quantidade(entrada.get("quantidade"), nome, unidade in UNIDADES_COMPARAVEIS, onde)
    proposto = _item_proposto(entrada.get("item_da_despensa"), nome, onde)
    return Necessidade(ingrediente=nome, quantidade=valor, unidade=unidade, item_da_despensa=proposto)


def _em_lista(entradas: object, o_que: str) -> list[object] | tuple[object, ...]:
    if not isinstance(entradas, (list, tuple)):
        raise EntradaInvalida(f"{o_que} precisam vir em uma lista, uma entrada por ingrediente.")
    if not entradas:
        raise EntradaInvalida(f"Não veio nenhuma entrada: {o_que.lower()} precisam de pelo menos um ingrediente.")
    return entradas


def _sem_repetir(nome: str, vistos: set[str]) -> None:
    if chave_do_item(nome) in vistos:
        raise EntradaInvalida(f"'{nome}' aparece mais de uma vez. Mande cada ingrediente uma vez só.")
    vistos.add(chave_do_item(nome))


def interpretar_ingredientes(entradas: object) -> tuple[Necessidade, ...]:
    """Os ingredientes de um lote da receita, como a página traz. Uma entrada inválida recusa todas (RNF-01d)."""
    necessidades: tuple[Necessidade, ...] = ()
    vistos: set[str] = set()
    for posicao, entrada in enumerate(_em_lista(entradas, "Os ingredientes"), start=1):
        necessidade = _interpretar(entrada, posicao)
        _sem_repetir(necessidade.ingrediente, vistos)
        necessidades += (necessidade,)
    return necessidades


def item_da_despensa(despensa: Despensa | None, nome: str) -> ItemDespensa | None:
    procurado = chave_do_item(nome)
    return next((i for i in (despensa.itens if despensa else ()) if chave_do_item(i.ingrediente) == procurado), None)


def necessidade_de(necessidades: tuple[Necessidade, ...], ingrediente: str) -> Necessidade | None:
    procurado = chave_do_item(ingrediente)
    return next((n for n in necessidades if chave_do_item(n.ingrediente) == procurado), None)


def compra_de(compras: tuple[Compra, ...], ingrediente: str) -> Compra | None:
    procurado = chave_do_item(ingrediente)
    return next((c for c in compras if chave_do_item(c.ingrediente) == procurado), None)


def _ajustar(necessidade: Necessidade, despensa: Despensa | None, anterior: Necessidade | None) -> tuple[Necessidade, str | None]:
    proposto = necessidade.item_da_despensa
    if proposto is None and anterior is not None and anterior.correspondencia_confirmada:
        proposto = anterior.item_da_despensa
    if proposto is None:
        return necessidade, None
    item = item_da_despensa(despensa, proposto)
    sem_item = necessidade.model_copy(update={"item_da_despensa": None, "correspondencia_confirmada": False})
    if item is None:
        aviso = (
            f"'{proposto}' não existe na despensa, então '{necessidade.ingrediente}' ficou como item a comprar. "
            "Se era outro item, use o nome como aparece na despensa."
        )
        return sem_item, aviso
    if chave_do_item(item.ingrediente) == chave_do_item(necessidade.ingrediente):
        return sem_item, None
    ja_confirmada = (
        anterior is not None
        and anterior.correspondencia_confirmada
        and chave_do_item(anterior.item_da_despensa or "") == chave_do_item(item.ingrediente)
    )
    ajustada = necessidade.model_copy(update={"item_da_despensa": item.ingrediente, "correspondencia_confirmada": ja_confirmada})
    return ajustada, None


def ajustar_a_despensa(
    necessidades: tuple[Necessidade, ...], despensa: Despensa | None, anteriores: tuple[Necessidade, ...] = (),
) -> tuple[tuple[Necessidade, ...], tuple[str, ...]]:
    """Confere o item proposto para cada ingrediente contra a despensa (CA-11b).

    Nome que não existe vira item a comprar, com um aviso. A confirmação que ela já
    deu para o mesmo ingrediente e o mesmo item continua valendo. Devolve (necessidades, avisos).
    """
    ajustes = [_ajustar(n, despensa, necessidade_de(anteriores, n.ingrediente)) for n in necessidades]
    return tuple(n for n, _ in ajustes), tuple(aviso for _, aviso in ajustes if aviso)


def interpretar_embalagem(texto: object) -> tuple[Decimal, Base]:
    """A embalagem como o mercado vende: `500 g`, `1 kg`, `200 ml`, `1 L`, `12 un`."""
    achado = _EMBALAGEM.fullmatch(_texto(texto).casefold())
    if not achado:
        raise EntradaInvalida(
            f"Não entendi a embalagem '{texto}'. Preciso do tamanho de uma embalagem, como '500 g', '1 kg', "
            "'200 ml' ou '1 un' (lata, caixa ou pacote vendido por unidade)."
        )
    numero = quantidade(achado[1])
    if numero <= 0:
        raise EntradaInvalida(f"O tamanho da embalagem precisa ser maior que zero; veio '{texto}'.")
    if achado[2] == UNIDADE_CONTADA:
        return numero, "un"
    base, fator = MEDIDAS[achado[2]]
    return sem_zeros_a_direita(numero * fator), base


def _preco(valor: object, nome: str) -> Decimal:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        raise EntradaInvalida(f"Falta o preço de uma embalagem de '{nome}'.")
    try:
        preco = dinheiro(valor)
    except ValorInvalido as erro:
        raise EntradaInvalida(f"O preço de '{nome}' precisa ser um número, em reais; veio '{valor}'.") from erro
    if preco <= 0:
        raise EntradaInvalida(f"O preço de '{nome}' precisa ser maior que zero; veio '{valor}'.")
    return preco


def _trocar(compras: tuple[Compra, ...], nova: Compra) -> tuple[Compra, ...]:
    chave = chave_do_item(nova.ingrediente)
    if not any(chave_do_item(c.ingrediente) == chave for c in compras):
        return (*compras, nova)
    return tuple(nova if chave_do_item(c.ingrediente) == chave else c for c in compras)


def _estimativa(entrada: Mapping[str, object], nome: str, atual: Compra | None) -> Compra:
    if atual is not None and atual.preco_confirmado is not None:
        raise EntradaInvalida(
            f"Ela já confirmou o preço de '{nome}'. A estimativa não passa por cima do que ela disse; "
            f"se ela quiser mudar o valor, registre com {TOOL_DE_PRECO}."
        )
    tamanho, base = interpretar_embalagem(entrada.get("embalagem"))
    preco = _preco(entrada.get("preco"), nome)
    fonte = _texto(entrada.get("fonte"))
    if not fonte or len(fonte) > TAMANHO_MAXIMO_DA_FONTE:
        raise EntradaInvalida(
            f"Falta a fonte do preço de '{nome}': o endereço da página onde ele foi achado. "
            f"Sem fonte não há estimativa: pergunte o preço a ela e registre com {TOOL_DE_PRECO}."
        )
    return Compra(ingrediente=nome, embalagem=tamanho, unidade_base=base, preco_estimado=preco, fonte=fonte)


def _confirmacao(entrada: Mapping[str, object], nome: str, atual: Compra | None) -> Compra:
    preco = _preco(entrada.get("preco"), nome)
    informada = entrada.get("embalagem")
    if informada is None and atual is None:
        raise EntradaInvalida(
            f"Falta a embalagem de '{nome}': o tamanho que o mercado vende pelo preço que ela disse, como '500 g'."
        )
    if informada is None:
        return atual.model_copy(update={"preco_confirmado": preco})
    tamanho, base = interpretar_embalagem(informada)
    if atual is None:
        return Compra(ingrediente=nome, embalagem=tamanho, unidade_base=base, preco_confirmado=preco)
    return atual.model_copy(update={"embalagem": tamanho, "unidade_base": base, "preco_confirmado": preco})


def _registrar(
    compras: tuple[Compra, ...], entradas: object, campos: tuple[str, ...], dica: str,
    montar: Callable[[Mapping[str, object], str, Compra | None], Compra],
) -> tuple[Compra, ...]:
    vistos: set[str] = set()
    for posicao, entrada in enumerate(_em_lista(entradas, "As compras"), start=1):
        onde = f"na compra {posicao}"
        entrada = _campos(entrada, campos, onde, "compra", dica)
        nome = _nome(entrada, onde)
        _sem_repetir(nome, vistos)
        compras = _trocar(compras, montar(entrada, nome, compra_de(compras, nome)))
    return compras


def registrar_estimativas(compras: tuple[Compra, ...], entradas: object) -> tuple[Compra, ...]:
    """Guarda o preço de referência achado na web, com a fonte (CA-12). Uma entrada inválida recusa todas."""
    dica = f"O preço que ela confirma se registra com {TOOL_DE_PRECO}."
    return _registrar(compras, entradas, CAMPOS_DA_ESTIMATIVA, dica, _estimativa)


def registrar_confirmacoes(compras: tuple[Compra, ...], entradas: object) -> tuple[Compra, ...]:
    """Guarda o preço que ela confirmou ou corrigiu, e a embalagem quando ela disser outra (CA-12)."""
    dica = f"Aqui vai só o que ela disse; o preço achado na web se registra com {TOOL_DE_ESTIMATIVA}."
    return _registrar(compras, entradas, CAMPOS_DA_CONFIRMACAO, dica, _confirmacao)

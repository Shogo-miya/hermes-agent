"""Pratos: o que cada receita exige da cozinha e a trava da lista de compras (CA-07b a CA-09c).

Funções puras: recebem os pratos atuais e devolvem uma lista nova. Um prato é a
receita candidata vista pela cozinha dela: os requisitos da versão atual, se ela
os confirmou, e a lista de compras, que só existe com a trava aberta.

A trava (CA-09, RNF-00) abre quando ela quer o prato, os requisitos foram
levantados e confirmados por ela, e todos têm resposta "tem" no estado da
cozinha. "Não respondido" nunca vale como "tem" (RNF-05a). A situação do prato
(em avaliação, viável) não é guardada: sai dos requisitos e da cozinha toda vez,
para que uma resposta corrigida mude o prato sem lógica de estorno (ADR 0003).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cardapio.compras import Compra, Necessidade, compra_de, necessidade_de
from cardapio.cozinha import GRUPOS, TAMANHO_MAXIMO_DO_ITEM, Cozinha, Grupo, Resposta, chave_do_item
from cardapio.decimais import Dec
from cardapio.erros import EntradaInvalida, ErroDeDominio
from cardapio.receitas import Candidata, Situacao, chave_da_url

_CONFIG = ConfigDict(frozen=True, extra="forbid")

CAMPOS_DO_REQUISITO = ("grupo", "item")
TAMANHO_MAXIMO_DO_TEXTO = 300
TOOL_DE_REQUISITOS = "registrar_requisitos"
TOOL_DE_CONFIRMACAO = "confirmar_requisitos"
TOOL_DA_COZINHA = "registrar_cozinha"
TOOL_DE_AVALIACAO = "avaliar_candidata"
TOOL_DE_DESCARTE = "descartar_prato"
TOOL_DA_LISTA = "montar_lista_de_compras"


class SituacaoDoPrato(str, Enum):
    EM_AVALIACAO = "em_avaliacao"
    VIAVEL = "viavel"
    # Está no cardápio: ela quis, a cozinha dá conta, os ingredientes fecharam e a compra cabe (CA-15).
    ACEITO = "aceito"
    DESCARTADO = "descartado"


class Requisito(BaseModel):
    """Um equipamento, uma técnica ou uma condição que o prato exige, em um dos quatro grupos (CA-07b)."""

    model_config = _CONFIG

    grupo: Grupo
    item: str = Field(min_length=1, max_length=TAMANHO_MAXIMO_DO_ITEM)


class Prato(BaseModel):
    """Uma receita candidata e o que ela exige da cozinha. `url` é a da candidata."""

    model_config = _CONFIG

    url: str
    requisitos: tuple[Requisito, ...] = ()
    # Ela ouviu os requisitos desta versão e disse que conferem (CA-07c).
    requisitos_confirmados: bool = False
    # Como esta versão difere da página, quando o prato foi adaptado (CA-07d).
    adaptacao: str | None = None
    # Preenchido quando o prato foi descartado (CA-09c).
    motivo_do_descarte: str | None = None
    # O que um lote pede. `None`: a lista não está liberada (CA-09).
    lista_de_compras: tuple[Necessidade, ...] | None = None
    # O que comprar do que falta, com a embalagem e o preço. Só existe com a lista (CA-12).
    compras: tuple[Compra, ...] = ()
    # Porções de um lote, como ela confirmou: é o que divide o custo do lote (CA-16b). `None`: falta confirmar.
    rendimento_confirmado: int | None = Field(default=None, ge=1)
    # Preço de venda de uma porção, escolhido por ela (CA-21). Só existe com o prato no cardápio (CA-15).
    preco_escolhido: Dec | None = Field(default=None, gt=0)

    @property
    def descartado(self) -> bool:
        return self.motivo_do_descarte is not None

    @model_validator(mode="after")
    def _coerente(self) -> Prato:
        if self.requisitos_confirmados and not self.requisitos:
            raise ValueError("requisitos confirmados sem requisitos")
        if self.lista_de_compras is not None and (self.descartado or not self.requisitos_confirmados):
            raise ValueError("lista de compras em prato descartado ou sem requisitos confirmados")
        lista = self.lista_de_compras or ()
        if any(necessidade_de(lista, c.ingrediente) is None for c in self.compras):
            raise ValueError("compra de ingrediente que não está na lista de compras")
        if any(compra_de(self.compras, c.ingrediente) is not c for c in self.compras):
            raise ValueError("ingrediente com mais de uma compra")
        return self


@dataclass(frozen=True)
class Trava:
    """O resultado da checagem do CA-09 para um prato: por que a lista não sai, e o que falta."""

    motivos: tuple[str, ...] = ()
    falta_perguntar: tuple[Requisito, ...] = ()
    impeditivos: tuple[Requisito, ...] = ()

    @property
    def liberada(self) -> bool:
        return not self.motivos


class TravaFechada(ErroDeDominio):
    """A lista de compras foi pedida com a trava fechada (CA-09b)."""

    def __init__(self, trava: Trava) -> None:
        super().__init__(" ".join(trava.motivos))
        self.trava = trava


def prato_de(pratos: tuple[Prato, ...], candidata: Candidata) -> Prato | None:
    chave = chave_da_url(candidata.url)
    return next((p for p in pratos if chave_da_url(p.url) == chave), None)


def com_prato(pratos: tuple[Prato, ...], novo: Prato) -> tuple[Prato, ...]:
    chave = chave_da_url(novo.url)
    if not any(chave_da_url(p.url) == chave for p in pratos):
        return (*pratos, novo)
    return tuple(novo if chave_da_url(p.url) == chave else p for p in pratos)


def _nomes(requisitos: tuple[Requisito, ...]) -> str:
    return ", ".join(r.item for r in requisitos)


def _com_resposta(prato: Prato, cozinha: Cozinha, resposta: Resposta) -> tuple[Requisito, ...]:
    return tuple(r for r in prato.requisitos if cozinha.resposta(r.grupo, r.item) is resposta)


def avaliar_trava(prato: Prato | None, candidata: Candidata, cozinha: Cozinha) -> Trava:
    """A checagem do CA-09. É a única regra de liberação: a tool e a invariante usam esta função."""
    nome = candidata.nome
    if candidata.situacao is Situacao.REJEITADA:
        return Trava((f"Ela rejeitou '{nome}'. Receita rejeitada não tem lista de compras.",))
    if prato is None or not prato.requisitos and not prato.descartado:
        return Trava((
            f"Os requisitos de '{nome}' ainda não foram levantados. Leia o modo de preparo e registre com {TOOL_DE_REQUISITOS}.",
        ))
    if prato.descartado:
        return Trava((
            f"'{nome}' foi descartado ({prato.motivo_do_descarte}). Prato descartado não tem lista de compras; "
            f"para retomar, levante os requisitos de novo com {TOOL_DE_REQUISITOS}.",
        ))
    impeditivos = _com_resposta(prato, cozinha, Resposta.NAO_TEM)
    falta = _com_resposta(prato, cozinha, Resposta.NAO_RESPONDIDO)
    motivos: tuple[str, ...] = ()
    if impeditivos:
        motivos += (
            f"'{nome}' depende do que ela disse que não tem ou não domina: {_nomes(impeditivos)}. "
            f"Proponha uma adaptação (e refaça os requisitos com {TOOL_DE_REQUISITOS}) ou descarte com {TOOL_DE_DESCARTE}.",
        )
    if falta:
        motivos += (
            f"Falta perguntar a ela, para '{nome}': {_nomes(falta)}. Registre cada resposta com {TOOL_DA_COZINHA}.",
        )
    if not prato.requisitos_confirmados:
        motivos += (
            f"Ela ainda não confirmou os requisitos de '{nome}'. Leia a lista para ela em palavras simples e, "
            f"quando ela disser que confere, registre com {TOOL_DE_CONFIRMACAO}.",
        )
    if candidata.situacao is not Situacao.ACEITA:
        motivos += (
            f"Ela ainda não disse que quer seguir com '{nome}'. Pergunte e registre com {TOOL_DE_AVALIACAO}.",
        )
    return Trava(motivos, falta, impeditivos)


def _interpretar(entrada: object, posicao: int, cozinha: Cozinha) -> Requisito:
    onde = f"no requisito {posicao}"
    if not isinstance(entrada, Mapping):
        raise EntradaInvalida(f"Cada requisito precisa de grupo e item; {onde} veio '{entrada}'.")
    sobrando = [campo for campo in entrada if campo not in CAMPOS_DO_REQUISITO]
    if sobrando:
        raise EntradaInvalida(
            f"Não conheço o campo '{sobrando[0]}' ({onde}). O requisito leva só {' e '.join(CAMPOS_DO_REQUISITO)}: "
            f"é o que o prato exige, não o que ela tem. A resposta dela se registra com {TOOL_DA_COZINHA}."
        )
    grupo, item = entrada.get("grupo"), entrada.get("item")
    if grupo not in GRUPOS:
        opcoes = "; ".join(f"{g} ({nome})" for g, nome in GRUPOS.items())
        raise EntradaInvalida(f"Não conheço o grupo '{grupo}' ({onde}). Os grupos são: {opcoes}.")
    if not isinstance(item, str) or not item.strip():
        raise EntradaInvalida(f"Falta o nome do requisito ({onde}): o equipamento, a técnica ou a condição que o prato exige.")
    nome = " ".join(item.split()).lower()
    if len(nome) > TAMANHO_MAXIMO_DO_ITEM:
        raise EntradaInvalida(
            f"O nome do requisito precisa ser curto, até {TAMANHO_MAXIMO_DO_ITEM} letras ({onde}): "
            "só o equipamento, a técnica ou a condição, não a frase da receita."
        )
    registrado_em = cozinha.grupo_de(nome)
    if registrado_em not in (None, grupo):
        raise EntradaInvalida(
            f"'{nome}' já está registrado na cozinha no grupo {registrado_em} ({GRUPOS[registrado_em]}). "
            "Use esse grupo no requisito."
        )
    # O nome que já está na cozinha vale: é por ele que a resposta dela é achada.
    return Requisito(grupo=grupo, item=cozinha.nome_registrado(grupo, nome) or nome)


def _interpretar_requisitos(entradas: object, cozinha: Cozinha) -> tuple[Requisito, ...]:
    if not isinstance(entradas, (list, tuple)):
        raise EntradaInvalida("Os requisitos precisam vir em uma lista, uma entrada por equipamento, técnica ou condição.")
    if not entradas:
        raise EntradaInvalida(
            "Não veio nenhum requisito. Todo prato exige alguma coisa da cozinha: leia o modo de preparo de novo."
        )
    requisitos: tuple[Requisito, ...] = ()
    vistos: set[str] = set()
    for posicao, entrada in enumerate(entradas, start=1):
        requisito = _interpretar(entrada, posicao, cozinha)
        if chave_do_item(requisito.item) in vistos:
            raise EntradaInvalida(f"'{requisito.item}' aparece mais de uma vez. Mande cada requisito uma vez só.")
        vistos.add(chave_do_item(requisito.item))
        requisitos += (requisito,)
    return requisitos


def _texto_curto(valor: object, campo: str) -> str | None:
    texto = " ".join(valor.split()) if isinstance(valor, str) else ""
    if len(texto) > TAMANHO_MAXIMO_DO_TEXTO:
        raise EntradaInvalida(f"O texto de `{campo}` precisa ter até {TAMANHO_MAXIMO_DO_TEXTO} letras.")
    return texto or None


def _recusar_impeditivo_que_sumiu(anterior: Prato, novos: tuple[Requisito, ...], cozinha: Cozinha, nome: str) -> None:
    """Tirar da lista o que ela não tem muda o prato: precisa ser dito como adaptação (CA-07d)."""
    mantidos = {chave_do_item(r.item) for r in novos}
    sumiram = tuple(
        r for r in _com_resposta(anterior, cozinha, Resposta.NAO_TEM) if chave_do_item(r.item) not in mantidos
    )
    if sumiram:
        raise EntradaInvalida(
            f"'{nome}' exigia {_nomes(sumiram)}, que ela não tem. Para tirar isso dos requisitos, diga em `adaptacao` "
            "como o prato passa a ser feito sem ele, do jeito que foi combinado com ela."
        )


def registrar_requisitos(
    pratos: tuple[Prato, ...], candidata: Candidata, cozinha: Cozinha, requisitos: object, adaptacao: object = None,
) -> tuple[Prato, ...]:
    """Grava o que a versão atual do prato exige (CA-07b). Refazer desfaz a confirmação e a lista (CA-07d)."""
    if candidata.situacao is Situacao.REJEITADA:
        raise EntradaInvalida(
            f"Ela rejeitou '{candidata.nome}' ({candidata.motivo_da_rejeicao}). Receita rejeitada não vira prato."
        )
    novos = _interpretar_requisitos(requisitos, cozinha)
    como_adaptou = _texto_curto(adaptacao, "adaptacao")
    anterior = prato_de(pratos, candidata)
    if anterior is not None and como_adaptou is None:
        _recusar_impeditivo_que_sumiu(anterior, novos, cozinha, candidata.nome)
    mantida = anterior.adaptacao if anterior else None
    return com_prato(pratos, Prato(url=candidata.url, requisitos=novos, adaptacao=como_adaptou or mantida))


def confirmar_requisitos(pratos: tuple[Prato, ...], candidata: Candidata) -> tuple[Prato, ...]:
    """Ela ouviu os requisitos e disse que conferem (CA-07c)."""
    prato = prato_de(pratos, candidata)
    if prato is not None and prato.descartado:
        raise EntradaInvalida(
            f"'{candidata.nome}' foi descartado ({prato.motivo_do_descarte}). Para retomar, levante os requisitos "
            f"de novo com {TOOL_DE_REQUISITOS}."
        )
    if prato is None or not prato.requisitos:
        raise EntradaInvalida(
            f"Os requisitos de '{candidata.nome}' ainda não foram levantados. Registre com {TOOL_DE_REQUISITOS} "
            "e leia a lista para ela antes de confirmar."
        )
    return com_prato(pratos, prato.model_copy(update={"requisitos_confirmados": True}))


def descartar_prato(pratos: tuple[Prato, ...], candidata: Candidata, motivo: object) -> tuple[Prato, ...]:
    """Tira o prato do caminho das compras, com o motivo (CA-09c)."""
    por_que = _texto_curto(motivo, "motivo")
    if por_que is None:
        raise EntradaInvalida(f"Para descartar '{candidata.nome}' preciso do motivo, em poucas palavras.")
    anterior = prato_de(pratos, candidata) or Prato(url=candidata.url)
    return com_prato(pratos, anterior.model_copy(update={
        "motivo_do_descarte": por_que, "requisitos_confirmados": False, "lista_de_compras": None, "compras": (),
        "preco_escolhido": None,
    }))


def com_lista_de_compras(
    pratos: tuple[Prato, ...], candidata: Candidata, cozinha: Cozinha, necessidades: tuple[Necessidade, ...],
) -> tuple[Prato, ...]:
    """Guarda a lista de compras do prato. Com a trava fechada, levanta `TravaFechada` e não muda nada (CA-09b).

    A compra de um ingrediente que continua na lista é mantida; a do que saiu vai embora junto.
    """
    prato = prato_de(pratos, candidata)
    trava = avaliar_trava(prato, candidata, cozinha)
    if not trava.liberada or prato is None:
        raise TravaFechada(trava)
    compras = tuple(c for c in prato.compras if necessidade_de(necessidades, c.ingrediente) is not None)
    return com_prato(pratos, prato.model_copy(update={"lista_de_compras": necessidades, "compras": compras}))


def candidata_de(candidatas: tuple[Candidata, ...], prato: Prato) -> Candidata | None:
    chave = chave_da_url(prato.url)
    return next((c for c in candidatas if chave_da_url(c.url) == chave), None)


def _lista_sem_trava(prato: Prato, candidatas: tuple[Candidata, ...], cozinha: Cozinha) -> str | None:
    """Por que a lista deste prato não poderia existir, ou `None` se pode (RNF-05a)."""
    if prato.lista_de_compras is None:
        return None
    candidata = candidata_de(candidatas, prato)
    if candidata is None:
        return f"O prato de {prato.url} tem lista de compras e a receita não está registrada."
    trava = avaliar_trava(prato, candidata, cozinha)
    return None if trava.liberada else f"'{candidata.nome}' tem lista de compras com a trava fechada. " + " ".join(trava.motivos)


def violacoes(pratos: tuple[Prato, ...], candidatas: tuple[Candidata, ...], cozinha: Cozinha) -> tuple[str, ...]:
    """A invariante do RNF-05a: nenhum prato com lista de compras e requisito que não esteja atendido."""
    return tuple(v for v in (_lista_sem_trava(p, candidatas, cozinha) for p in pratos) if v is not None)


def retirar_listas_sem_trava(
    pratos: tuple[Prato, ...], candidatas: tuple[Candidata, ...], cozinha: Cozinha,
) -> tuple[tuple[Prato, ...], tuple[Prato, ...]]:
    """Retira a lista dos pratos que deixaram de cumprir a trava (CA-10b). Devolve (pratos, os que perderam a lista)."""
    afetados = tuple(p for p in pratos if _lista_sem_trava(p, candidatas, cozinha) is not None)
    if not afetados:
        return pratos, ()
    sem_lista = {"lista_de_compras": None, "compras": ()}
    return tuple(p.model_copy(update=sem_lista) if p in afetados else p for p in pratos), afetados


def _situacao(prato: Prato, trava: Trava) -> SituacaoDoPrato:
    if prato.descartado:
        return SituacaoDoPrato.DESCARTADO
    em_aberto = trava.impeditivos or trava.falta_perguntar or not prato.requisitos_confirmados or not prato.requisitos
    return SituacaoDoPrato.EM_AVALIACAO if em_aberto else SituacaoDoPrato.VIAVEL


def _proximo_passo(prato: Prato, trava: Trava) -> str:
    if trava.motivos:
        return " ".join(trava.motivos)
    if prato.lista_de_compras is None:
        return f"A cozinha dela dá conta deste prato. A lista de compras pode ser montada com {TOOL_DA_LISTA}."
    return "A lista de compras está liberada. Falta fechar os ingredientes: correspondência, preço e orçamento."


def _descrever_requisito(requisito: Requisito) -> dict[str, str]:
    return {"grupo": requisito.grupo, "item": requisito.item}


def descrever_prato(prato: Prato, candidata: Candidata, cozinha: Cozinha) -> dict[str, Any]:
    """O prato como a tool mostra: a situação e o que falta, derivados do estado (CA-08, RNF-01c)."""
    trava = avaliar_trava(prato, candidata, cozinha)
    return {
        "nome": candidata.nome,
        "url": candidata.url,
        "situacao": _situacao(prato, trava).value,
        "adaptacao": prato.adaptacao,
        "requisitos": [
            {**_descrever_requisito(r), "resposta": cozinha.resposta(r.grupo, r.item).value} for r in prato.requisitos
        ],
        "requisitos_confirmados": prato.requisitos_confirmados,
        "falta_perguntar": [_descrever_requisito(r) for r in trava.falta_perguntar],
        "impeditivos": [_descrever_requisito(r) for r in trava.impeditivos],
        "motivo_do_descarte": prato.motivo_do_descarte,
        "lista_de_compras_liberada": prato.lista_de_compras is not None,
        "proximo_passo": _proximo_passo(prato, trava),
    }


def descrever_pratos(pratos: tuple[Prato, ...], candidatas: tuple[Candidata, ...], cozinha: Cozinha) -> list[dict[str, Any]]:
    descritos = ((p, candidata_de(candidatas, p)) for p in pratos)
    return [descrever_prato(p, c, cozinha) for p, c in descritos if c is not None]

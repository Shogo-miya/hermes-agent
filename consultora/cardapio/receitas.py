"""Receitas candidatas: a fonte, o rendimento e o que ela achou (CA-04, CA-06, RNF-03).

Funções puras: recebem as candidatas atuais e devolvem uma lista nova. Toda
candidata tem o endereço da página de onde veio; sem ele a receita não é
registrada. Uma receita que ela rejeitou fica guardada com o motivo e não é
registrada de novo, nem pela mesma página nem pelo mesmo nome.

"Aceita" aqui quer dizer que ela gostou e quer seguir com a receita. Ainda não
é prato do cardápio: faltam a cozinha e os ingredientes (CA-15).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator

from cardapio.cozinha import GRUPOS, Cozinha, Resposta, chave_do_item
from cardapio.erros import EntradaInvalida

_CONFIG = ConfigDict(frozen=True, extra="forbid")

CAMPOS_DA_CANDIDATA = ("nome", "url", "rendimento_porcoes")
PROTOCOLOS_DE_PAGINA = ("http", "https")
PREFIXO_WWW = "www."
# Parâmetros que os sites de busca e de anúncio penduram no endereço e não mudam a página.
PREFIXO_DE_RASTREIO = "utm_"
PARAMETROS_DE_RASTREIO = frozenset({"fbclid", "gclid"})
TAMANHO_MAXIMO_DO_NOME = 120
TAMANHO_MAXIMO_DO_MOTIVO = 300
TOOL_DE_REGISTRO = "registrar_candidatas"


class Situacao(str, Enum):
    APRESENTADA = "apresentada"
    ACEITA = "aceita"
    REJEITADA = "rejeitada"


DECISOES = ", ".join(s.value for s in (Situacao.ACEITA, Situacao.REJEITADA, Situacao.APRESENTADA))


def _e_endereco_de_pagina(url: str) -> bool:
    partes = urlsplit(url)
    return partes.scheme.lower() in PROTOCOLOS_DE_PAGINA and bool(partes.hostname)


def chave_da_url(url: str) -> str:
    """O endereço como é comparado: sem protocolo, `www.`, barra final, âncora nem rastreio.

    O caminho é decodificado: `mo%C3%ADda` e `moída` são a mesma página.
    """
    partes = urlsplit(url.strip())
    site = (partes.hostname or "").removeprefix(PREFIXO_WWW)
    consulta = urlencode([
        (nome, valor) for nome, valor in parse_qsl(partes.query, keep_blank_values=True)
        if not nome.lower().startswith(PREFIXO_DE_RASTREIO) and nome.lower() not in PARAMETROS_DE_RASTREIO
    ])
    return f"{site}{unquote(partes.path).rstrip('/')}" + (f"?{consulta}" if consulta else "")


class Candidata(BaseModel):
    """Uma receita achada na web e mostrada a ela, com a fonte (CA-04)."""

    model_config = _CONFIG

    nome: str = Field(min_length=1, max_length=TAMANHO_MAXIMO_DO_NOME)
    url: str
    # Porções que a página diz que a receita rende. `None`: a página não informa (RNF-04).
    rendimento_porcoes: int | None = Field(default=None, ge=1)
    situacao: Situacao = Situacao.APRESENTADA
    motivo_da_rejeicao: str | None = None

    @model_validator(mode="after")
    def _coerente(self) -> Candidata:
        if not _e_endereco_de_pagina(self.url):
            raise ValueError("candidata sem endereço de página")
        if (self.situacao is Situacao.REJEITADA) != bool(self.motivo_da_rejeicao):
            raise ValueError("só a candidata rejeitada tem motivo, e toda rejeitada tem")
        return self


@dataclass(frozen=True)
class Avaliacao:
    """A decisão dela sobre uma candidata, com a situação de antes: é o que deixa o agente dizer o que mudou."""

    candidata: Candidata
    anterior: Situacao


def _texto(valor: object) -> str:
    return " ".join(valor.split()) if isinstance(valor, str) else ""


def _rendimento(valor: object, nome: str, onde: str) -> int | None:
    if valor is None:
        return None
    if isinstance(valor, str) and valor.strip().isdecimal():
        valor = int(valor.strip())
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 1:
        raise EntradaInvalida(
            f"O rendimento de '{nome}' precisa ser o número de porções que a página informa, inteiro e maior que zero "
            f"({onde}); veio '{valor}'. Se a página não diz quantas porções rende, deixe sem preencher: não estime."
        )
    return valor


def _interpretar(entrada: object, posicao: int) -> Candidata:
    onde = f"na candidata {posicao}"
    if not isinstance(entrada, Mapping):
        raise EntradaInvalida(f"Cada candidata precisa de nome e url; {onde} veio '{entrada}'.")
    sobrando = [campo for campo in entrada if campo not in CAMPOS_DA_CANDIDATA]
    if sobrando:
        raise EntradaInvalida(
            f"Não conheço o campo '{sobrando[0]}' ({onde}). Use só {', '.join(CAMPOS_DA_CANDIDATA)}: "
            "nesta etapa a receita não leva custo nem lista de compras."
        )
    nome, url = _texto(entrada.get("nome")), _texto(entrada.get("url"))
    if not nome or len(nome) > TAMANHO_MAXIMO_DO_NOME:
        raise EntradaInvalida(f"Falta o nome da receita, com até {TAMANHO_MAXIMO_DO_NOME} letras ({onde}).")
    if not _e_endereco_de_pagina(url):
        raise EntradaInvalida(
            f"Falta o endereço da página de onde veio '{nome}' ({onde}): ele começa com http:// ou https://. "
            "Receita sem fonte não é apresentada a ela."
        )
    return Candidata(nome=nome, url=url, rendimento_porcoes=_rendimento(entrada.get("rendimento_porcoes"), nome, onde))


def _recusar_se_rejeitada(candidatas: tuple[Candidata, ...], nova: Candidata) -> None:
    for existente in candidatas:
        if existente.situacao is not Situacao.REJEITADA:
            continue
        mesma_pagina = chave_da_url(existente.url) == chave_da_url(nova.url)
        if mesma_pagina or chave_do_item(existente.nome) == chave_do_item(nova.nome):
            raise EntradaInvalida(
                f"Ela já rejeitou '{existente.nome}' ({existente.url}). Motivo: {existente.motivo_da_rejeicao}. "
                "Não ofereça essa receita de novo; procure outra que não esbarre nesse motivo."
            )


def _com_registro(candidatas: tuple[Candidata, ...], nova: Candidata) -> tuple[tuple[Candidata, ...], Candidata]:
    """Acrescenta a candidata, ou atualiza nome e rendimento da que já veio da mesma página."""
    chave = chave_da_url(nova.url)
    existente = next((c for c in candidatas if chave_da_url(c.url) == chave), None)
    if existente is None:
        return (*candidatas, nova), nova
    atualizada = existente.model_copy(update={"nome": nova.nome, "rendimento_porcoes": nova.rendimento_porcoes})
    return tuple(atualizada if c is existente else c for c in candidatas), atualizada


def registrar_candidatas(
    candidatas: tuple[Candidata, ...], entradas: object,
) -> tuple[tuple[Candidata, ...], tuple[Candidata, ...]]:
    """Registra as receitas que serão mostradas a ela (CA-04). Uma entrada inválida recusa todas (RNF-01d)."""
    if not isinstance(entradas, (list, tuple)):
        raise EntradaInvalida("As candidatas precisam vir em uma lista, uma entrada por receita.")
    if not entradas:
        raise EntradaInvalida("Não veio nenhuma candidata para registrar.")
    registradas: tuple[Candidata, ...] = ()
    vistas: set[str] = set()
    for posicao, entrada in enumerate(entradas, start=1):
        nova = _interpretar(entrada, posicao)
        if chave_da_url(nova.url) in vistas:
            raise EntradaInvalida(f"A página {nova.url} aparece mais de uma vez na mesma chamada. Mande cada receita uma vez só.")
        vistas.add(chave_da_url(nova.url))
        _recusar_se_rejeitada(candidatas, nova)
        candidatas, registrada = _com_registro(candidatas, nova)
        registradas += (registrada,)
    return candidatas, registradas


def achar_candidata(candidatas: tuple[Candidata, ...], receita: object) -> Candidata:
    """A candidata de que ela está falando, pelo endereço da página ou pelo nome."""
    procurada = _texto(receita)
    if not procurada:
        raise EntradaInvalida("Diga de qual receita ela está falando: o nome ou o endereço da página.")
    if not candidatas:
        raise EntradaInvalida(
            f"Ainda não há receita registrada. Uma receita só existe aqui depois de buscada na web e registrada com {TOOL_DE_REGISTRO}."
        )
    por_endereco = [c for c in candidatas if chave_da_url(c.url) == chave_da_url(procurada)]
    achadas = por_endereco or [c for c in candidatas if chave_do_item(c.nome) == chave_do_item(procurada)]
    if not achadas:
        nomes = "; ".join(c.nome for c in candidatas)
        raise EntradaInvalida(f"Não achei a receita '{procurada}'. As registradas são: {nomes}.")
    if len(achadas) > 1:
        enderecos = "; ".join(c.url for c in achadas)
        raise EntradaInvalida(f"Há mais de uma receita chamada '{procurada}'. Diga qual pelo endereço da página: {enderecos}.")
    return achadas[0]


def _decisao(valor: object) -> Situacao:
    if not isinstance(valor, str) or valor not in [s.value for s in Situacao]:
        raise EntradaInvalida(f"Não entendi a decisão '{valor}'. Use: {DECISOES}.")
    return Situacao(valor)


def _motivo(situacao: Situacao, valor: object, nome: str) -> str | None:
    if situacao is not Situacao.REJEITADA:
        return None
    motivo = _texto(valor)
    if not motivo or len(motivo) > TAMANHO_MAXIMO_DO_MOTIVO:
        raise EntradaInvalida(
            f"Para rejeitar '{nome}' preciso do motivo que ela deu, em até {TAMANHO_MAXIMO_DO_MOTIVO} letras. "
            "Se ela não disse, pergunte: é o motivo que orienta as próximas buscas."
        )
    return motivo


def avaliar_candidata(
    candidatas: tuple[Candidata, ...], receita: object, decisao: object, motivo: object = None,
) -> tuple[tuple[Candidata, ...], Avaliacao]:
    """Grava o que ela achou de uma candidata, ou a mudança de ideia dela (CA-06)."""
    alvo = achar_candidata(candidatas, receita)
    situacao = _decisao(decisao)
    avaliada = alvo.model_copy(update={"situacao": situacao, "motivo_da_rejeicao": _motivo(situacao, motivo, alvo.nome)})
    return tuple(avaliada if c is alvo else c for c in candidatas), Avaliacao(avaliada, alvo.situacao)


def descrever_candidata(candidata: Candidata) -> dict[str, Any]:
    return candidata.model_dump(mode="json")


def o_que_evitar(candidatas: tuple[Candidata, ...], cozinha: Cozinha) -> dict[str, list[Any]]:
    """O que orienta as próximas buscas: os motivos de rejeição (CA-06) e o que a cozinha não tem (CA-10)."""
    return {
        "rejeitadas": [
            {"nome": c.nome, "motivo": c.motivo_da_rejeicao} for c in candidatas if c.situacao is Situacao.REJEITADA
        ],
        "nao_tem_na_cozinha": [
            item for grupo in GRUPOS for item, resposta in getattr(cozinha, grupo).items() if resposta is Resposta.NAO_TEM
        ],
    }

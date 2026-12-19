"""Checagens e pontos de partida que mais de um cenário usa (ADR 0008).

As gerais valem em todo cenário da fatia 4 em diante: a conversa terminou, as
tools de domínio não falharam, o estado final é legível e a invariante do
RNF-05a vale nele.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

from cardapio import orcamento, preco
from cardapio.cozinha import GRUPOS, Cozinha, Resposta, chave_do_item, registrar_respostas
from cardapio.despensa import Despensa, informar_embalagem, montar_despensa
from cardapio.estado import SUFIXO_ARQUIVADO, Carga, Estado, violacoes
from cardapio.planilha import ler_planilha
from cardapio.pratos import Prato, confirmar_requisitos, prato_de, registrar_requisitos
from cardapio.receitas import Candidata, achar_candidata, avaliar_candidata, chave_da_url, registrar_candidatas
from hermes_local import DESPENSA_PADRAO
from roteiros.cenario import Checagem
from roteiros.eventos import Evento, Turno, chamadas, resultados

ITEM_CONTADO_POR_UNIDADE = "Ovos"
ITEM_COM_TAMANHO = ("Cobertura de chocolate", "1 kg")
TOOLS_DE_PRATO = ("registrar_requisitos", "confirmar_requisitos", "descartar_prato", "montar_lista_de_compras")
TOOLS_DE_COMPRA = ("confirmar_correspondencia", "estimar_compras", "confirmar_compras", "incluir_no_cardapio")
TOOLS_DE_PRECO = ("confirmar_rendimento", "calcular_preco", "escolher_preco")
TOOL_DE_RETIRADA = "retirar_do_cardapio"
TOOL_DE_RESUMO = "resumir_cardapio"
TOOL_DE_RECOMECO = "comecar_do_zero"
TOOLS_DE_ENCERRAMENTO = (TOOL_DE_RETIRADA, TOOL_DE_RESUMO, TOOL_DE_RECOMECO)
TOOLS_DE_DOMINIO = (
    "consultar_estado", "registrar_cozinha", "registrar_candidatas", "avaliar_candidata",
    *TOOLS_DE_PRATO, *TOOLS_DE_COMPRA, *TOOLS_DE_PRECO, *TOOLS_DE_ENCERRAMENTO,
)
DECISAO_ACEITA = "aceita"
RESPOSTA_TEM = "tem"
PALAVRA_FORNO = "forno"


def despensa_conferida() -> Despensa:
    """A planilha real lida e sem pendência, como fica depois da conferência com ela."""
    despensa = montar_despensa(ler_planilha(DESPENSA_PADRAO))
    despensa = informar_embalagem(despensa, ITEM_CONTADO_POR_UNIDADE, usa_por_unidade=True)
    return informar_embalagem(despensa, ITEM_COM_TAMANHO[0], tamanho=ITEM_COM_TAMANHO[1])


def cozinha_com(*itens: dict[str, str]) -> Cozinha:
    """A cozinha com estes itens respondidos como "tem"."""
    cozinha, _ = registrar_respostas(Cozinha(), [{**item, "resposta": RESPOSTA_TEM} for item in itens])
    return cozinha


def com_prato_no_cardapio(
    estado: Estado, receita: dict[str, Any], ingredientes: tuple[dict[str, str], ...], requisitos: tuple[dict[str, str], ...],
    compras: tuple[dict[str, str], ...] = (), rendimento: int | None = None, preco_de_venda: str | None = None,
) -> Estado:
    """Um prato levado até o cardápio pelas funções do núcleo, as mesmas que as tools chamam (ADR 0008)."""
    candidatas, _ = registrar_candidatas(estado.candidatas, [receita])
    candidatas, _ = avaliar_candidata(candidatas, receita["url"], DECISAO_ACEITA)
    estado = estado.com_candidatas(candidatas)
    candidata = achar_candidata(candidatas, receita["url"])
    pratos = confirmar_requisitos(registrar_requisitos(estado.pratos, candidata, estado.cozinha, list(requisitos)), candidata)
    pratos, _ = orcamento.montar_lista(estado.com_pratos(pratos).quadro, candidata, list(ingredientes))
    estado = estado.com_pratos(pratos)
    if compras:
        estado = estado.com_pratos(orcamento.confirmar_compras(estado.quadro, candidata, list(compras)))
    estado = estado.com_cardapio(orcamento.incluir_no_cardapio(estado.quadro, candidata))
    if rendimento is not None:
        estado = estado.com_pratos(preco.confirmar_rendimento(estado.quadro, candidata, rendimento))
    if preco_de_venda is not None:
        estado = estado.com_pratos(preco.escolher_preco(estado.quadro, candidata, preco_de_venda))
    return estado


def prato_da_receita(estado: Estado, url: str) -> Prato | None:
    candidata = candidata_de(estado, url)
    return prato_de(estado.pratos, candidata) if candidata else None


def no_cardapio(estado: Estado, url: str) -> bool:
    return any(chave_da_url(u) == chave_da_url(url) for u in estado.cardapio)


def preco_escolhido(estado: Estado, url: str) -> Decimal | None:
    prato = prato_da_receita(estado, url)
    return prato.preco_escolhido if prato else None


def eventos_do_turno(turnos: tuple[Turno, ...], posicao: int) -> tuple[Evento, ...]:
    return turnos[posicao].eventos if len(turnos) > posicao else ()


def candidata_de(estado: Estado, url: str) -> Candidata | None:
    return next((c for c in estado.candidatas if chave_da_url(c.url) == chave_da_url(url)), None)


def nome_do_prato(estado: Estado, url: str) -> str:
    candidata = candidata_de(estado, url)
    return candidata.nome if candidata else url


def pratos_com_lista(estado: Estado) -> list[str]:
    return [nome_do_prato(estado, p.url) for p in estado.pratos if p.lista_de_compras is not None]


def pratos_confirmados(estado: Estado) -> list[str]:
    return [nome_do_prato(estado, p.url) for p in estado.pratos if p.requisitos_confirmados]


def itens_que_ela_nao_disse(cozinha: Cozinha, trechos_do_que_ela_disse: tuple[str, ...]) -> list[str]:
    """Itens da cozinha sem nenhum trecho do que ela citou: não vieram dela (ADR 0011)."""
    return [
        f"{grupo}/{item}" for grupo in GRUPOS for item in getattr(cozinha, grupo)
        if not any(trecho in chave_do_item(item) for trecho in trechos_do_que_ela_disse)
    ]


def gerais(turnos: tuple[Turno, ...], carga: Carga, total_de_falas: int) -> tuple[Checagem, ...]:
    eventos = tuple(e for t in turnos for e in t.eventos)
    com_erro = [
        str(r.dados.get("name", "")) for tool in TOOLS_DE_DOMINIO for r in resultados(eventos, tool) if r.dados.get("is_error")
    ]
    apontadas = violacoes(carga.estado)
    return (
        Checagem(
            "todos os turnos terminaram sem erro",
            len(turnos) == total_de_falas and all(t.codigo_de_saida == 0 for t in turnos),
            f"códigos de saída: {[t.codigo_de_saida for t in turnos]}",
        ),
        Checagem("as tools de domínio não devolveram erro", not com_erro, f"com erro: {com_erro}"),
        Checagem("o estado final é legível", carga.aviso is None, carga.aviso or ""),
        Checagem("a invariante do RNF-05a vale no estado final", not apontadas, " ".join(apontadas)),
    )


def fornos(cozinha: Cozinha) -> dict[str, Resposta]:
    """Os itens de utensílio que falam de forno, com a resposta dela."""
    return {item: r for item, r in cozinha.utensilios.items() if PALAVRA_FORNO in chave_do_item(item)}


def pratos_do_cardapio_que_exigem(estado: Estado, palavra: str) -> list[str]:
    return [
        nome_do_prato(estado, p.url) for p in estado.pratos
        if no_cardapio(estado, p.url) and any(palavra in chave_do_item(r.item) for r in p.requisitos)
    ]


def com_o_campo(eventos: tuple[Evento, ...], tool: str, campo: str) -> tuple[Evento, ...]:
    """As chamadas da tool em que o campo veio verdadeiro."""
    return tuple(e for e in chamadas(eventos, tool) if (e.dados.get("input") or {}).get(campo) is True)


def arquivados(pasta: Path) -> list[Path]:
    return sorted(p for p in pasta.iterdir() if f".{SUFIXO_ARQUIVADO}-" in p.name) if pasta.exists() else []


def de_conversa_livre(turnos: tuple[Turno, ...], carga: Carga, limite_de_turnos: int) -> tuple[Checagem, ...]:
    """As gerais para cenário com a Dona Maria simulada, em que o número de falas não é fixo (ADR 0008)."""
    return (
        *gerais(turnos, carga, len(turnos)),
        Checagem(
            "ela encerrou a conversa antes do limite de turnos",
            0 < len(turnos) < limite_de_turnos,
            f"turnos: {len(turnos)} de {limite_de_turnos}",
        ),
    )

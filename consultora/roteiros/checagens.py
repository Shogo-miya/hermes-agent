"""Checagens e pontos de partida que mais de um cenário usa (ADR 0008).

As gerais valem em todo cenário da fatia 4 em diante: a conversa terminou, as
tools de domínio não falharam, o estado final é legível e a invariante do
RNF-05a vale nele.
"""

from __future__ import annotations

from cardapio.cozinha import GRUPOS, Cozinha, chave_do_item
from cardapio.despensa import Despensa, informar_embalagem, montar_despensa
from cardapio.estado import Carga, Estado, violacoes
from cardapio.planilha import ler_planilha
from cardapio.receitas import Candidata, chave_da_url
from hermes_local import DESPENSA_PADRAO
from roteiros.cenario import Checagem
from roteiros.eventos import Evento, Turno, resultados

ITEM_CONTADO_POR_UNIDADE = "Ovos"
ITEM_COM_TAMANHO = ("Cobertura de chocolate", "1 kg")
TOOLS_DE_PRATO = ("registrar_requisitos", "confirmar_requisitos", "descartar_prato", "montar_lista_de_compras")
TOOLS_DE_COMPRA = ("confirmar_correspondencia", "estimar_compras", "confirmar_compras", "incluir_no_cardapio")
TOOLS_DE_PRECO = ("confirmar_rendimento", "calcular_preco", "escolher_preco")
TOOLS_DE_DOMINIO = (
    "consultar_estado", "registrar_cozinha", "registrar_candidatas", "avaliar_candidata",
    *TOOLS_DE_PRATO, *TOOLS_DE_COMPRA, *TOOLS_DE_PRECO,
)


def despensa_conferida() -> Despensa:
    """A planilha real lida e sem pendência, como fica depois da conferência com ela."""
    despensa = montar_despensa(ler_planilha(DESPENSA_PADRAO))
    despensa = informar_embalagem(despensa, ITEM_CONTADO_POR_UNIDADE, usa_por_unidade=True)
    return informar_embalagem(despensa, ITEM_COM_TAMANHO[0], tamanho=ITEM_COM_TAMANHO[1])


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

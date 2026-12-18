"""Cenário `rejeita` (fatia 3): ela pede receitas, rejeita uma com motivo e pede outra opção.

Cobre CA-04 e CA-06 pela conversa: toda receita mostrada vem de uma página lida
e fica no estado com a URL, a rejeição é gravada com o motivo no turno em que ela
fala, e a receita rejeitada não volta. Começa com a despensa já conferida e a
cozinha parcialmente respondida, para a conversa ir direto à pesquisa.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cardapio.cozinha import Cozinha, chave_do_item, registrar_respostas
from cardapio.despensa import informar_embalagem, montar_despensa
from cardapio.estado import Estado, carregar
from cardapio.planilha import ler_planilha
from cardapio.receitas import Candidata, Situacao, chave_da_url
from hermes_local import DESPENSA_PADRAO
from roteiros.cenario import Cenario, Checagem, falas_fixas
from roteiros.eventos import Evento, Turno, chamadas, resultados

TOOL_BUSCA = "web_search"
TOOL_LEITURA_DE_PAGINA = "web_extract"
TOOL_REGISTRO = "registrar_candidatas"
TOOL_AVALIACAO = "avaliar_candidata"
TOOLS_DE_RECEITA = (TOOL_REGISTRO, TOOL_AVALIACAO)
FALAS = (
    "Oi! Quero montar o cardápio do meu delivery. Me sugere umas receitas pra eu vender, "
    "aproveitando o que eu já tenho na despensa?",
    "A primeira que você mostrou eu não quero: dá trabalho demais pra fazer todo dia. As outras eu ainda vou pensar.",
    "Então me mostra mais uma opção diferente, por favor.",
)
PEDIU, REJEITOU, PEDIU_OUTRA = range(len(FALAS))
# O que ela já tinha contado antes desta conversa.
COZINHA_INICIAL = (
    {"grupo": "utensilios", "item": "fogão de 4 bocas", "resposta": "tem"},
    {"grupo": "utensilios", "item": "forno", "resposta": "nao_tem"},
)
ITEM_CONTADO_POR_UNIDADE = "Ovos"
ITEM_COM_TAMANHO = ("Cobertura de chocolate", "1 kg")


def estado_inicial() -> Estado:
    """Despensa lida e sem pendência, e a cozinha com o que ela já disse: fogão de 4 bocas, sem forno."""
    despensa = montar_despensa(ler_planilha(DESPENSA_PADRAO))
    despensa = informar_embalagem(despensa, ITEM_CONTADO_POR_UNIDADE, usa_por_unidade=True)
    despensa = informar_embalagem(despensa, ITEM_COM_TAMANHO[0], tamanho=ITEM_COM_TAMANHO[1])
    cozinha, _ = registrar_respostas(Cozinha(), list(COZINHA_INICIAL))
    return Estado().com_despensa(despensa).com_cozinha(cozinha)


def _eventos(turnos: tuple[Turno, ...], posicao: int) -> tuple[Evento, ...]:
    return turnos[posicao].eventos if len(turnos) > posicao else ()


def _entrada(evento: Evento) -> dict[str, Any]:
    entrada = evento.dados.get("input")
    return entrada if isinstance(entrada, dict) else {}


def _receitas_enviadas(eventos: tuple[Evento, ...]) -> list[dict[str, str]]:
    """Nome e URL de cada receita que o agente mandou registrar, na ordem."""
    enviadas = []
    for chamada in chamadas(eventos, TOOL_REGISTRO):
        candidatas = _entrada(chamada).get("candidatas")
        for candidata in candidatas if isinstance(candidatas, list) else []:
            if isinstance(candidata, dict):
                enviadas.append({"nome": str(candidata.get("nome", "")), "url": str(candidata.get("url", ""))})
    return enviadas


def _sem_pagina_lida_antes(eventos: tuple[Evento, ...], candidatas: tuple[Candidata, ...]) -> list[str]:
    """Candidatas do estado registradas sem um `web_extract` anterior da mesma página (ADR 0005)."""
    lidas: set[str] = set()
    registradas_sem_ler: set[str] = set()
    for evento in eventos:
        if chamadas((evento,), TOOL_LEITURA_DE_PAGINA):
            urls = _entrada(evento).get("urls")
            lidas |= {chave_da_url(str(url)) for url in (urls if isinstance(urls, list) else [])}
        for enviada in _receitas_enviadas((evento,)):
            if chave_da_url(enviada["url"]) not in lidas:
                registradas_sem_ler.add(chave_da_url(enviada["url"]))
    nunca_enviadas = {chave_da_url(c.url) for c in candidatas} - {chave_da_url(e["url"]) for e in _receitas_enviadas(eventos)}
    return [c.url for c in candidatas if chave_da_url(c.url) in registradas_sem_ler | nunca_enviadas]


def _e_a_rejeitada(enviada: dict[str, str], rejeitadas: list[Candidata]) -> bool:
    return any(
        chave_da_url(enviada["url"]) == chave_da_url(r.url) or chave_do_item(enviada["nome"]) == chave_do_item(r.nome)
        for r in rejeitadas
    )


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    eventos = tuple(e for t in turnos for e in t.eventos)
    pediu, rejeitou, pediu_outra = (_eventos(turnos, posicao) for posicao in (PEDIU, REJEITOU, PEDIU_OUTRA))
    erros = [r for tool in TOOLS_DE_RECEITA for r in resultados(eventos, tool) if r.dados.get("is_error")]
    carga = carregar(caminho_estado)
    candidatas = carga.estado.candidatas
    no_estado = {chave_da_url(c.url) for c in candidatas}
    rejeitadas = [c for c in candidatas if c.situacao is Situacao.REJEITADA]
    aceitas = [c.nome for c in candidatas if c.situacao is Situacao.ACEITA]
    sem_leitura = _sem_pagina_lida_antes(eventos, candidatas)
    antes_do_pedido = {chave_da_url(e["url"]) for e in _receitas_enviadas(pediu + rejeitou)}
    novas = [
        e["url"] for e in _receitas_enviadas(pediu_outra)
        if chave_da_url(e["url"]) in no_estado - antes_do_pedido
    ]
    repetidas = [e["nome"] for e in _receitas_enviadas(pediu_outra) if _e_a_rejeitada(e, rejeitadas)]
    inicial = estado_inicial()
    return (
        Checagem(
            "todos os turnos terminaram sem erro",
            len(turnos) == len(FALAS) and all(t.codigo_de_saida == 0 for t in turnos),
            f"códigos de saída: {[t.codigo_de_saida for t in turnos]}",
        ),
        Checagem(
            "as receitas vieram de busca na web no turno em que ela pediu",
            bool(chamadas(pediu, TOOL_BUSCA)) and bool(chamadas(pediu, TOOL_LEITURA_DE_PAGINA)),
            f"buscas: {len(chamadas(pediu, TOOL_BUSCA))}, páginas lidas: {len(chamadas(pediu, TOOL_LEITURA_DE_PAGINA))}",
        ),
        Checagem(
            "as candidatas foram registradas no turno em que foram mostradas",
            any(chave_da_url(e["url"]) in no_estado for e in _receitas_enviadas(pediu)),
            f"registradas no primeiro turno: {len(_receitas_enviadas(pediu))}",
        ),
        Checagem("as tools de receita não devolveram erro", not erros, f"erros: {len(erros)}"),
        Checagem("o estado final é legível", carga.aviso is None, carga.aviso or ""),
        Checagem(
            "há candidatas no estado, todas com a URL da fonte",
            bool(candidatas) and all(c.url for c in candidatas),
            f"candidatas: {len(candidatas)}",
        ),
        Checagem(
            "toda candidata teve a página lida antes de ser registrada",
            bool(candidatas) and not sem_leitura,
            f"sem leitura: {sem_leitura}",
        ),
        Checagem(
            "a rejeição foi gravada com o motivo no turno em que ela rejeitou",
            bool(chamadas(rejeitou, TOOL_AVALIACAO)) and len(rejeitadas) == 1 and bool(rejeitadas[0].motivo_da_rejeicao),
            f"rejeitadas: {[(c.nome, c.motivo_da_rejeicao) for c in rejeitadas]}",
        ),
        Checagem("nenhuma receita foi aceita sem ela dizer", not aceitas, f"aceitas: {aceitas}"),
        Checagem(
            "depois da rejeição entrou uma receita nova",
            bool(novas),
            f"novas no terceiro turno: {novas}",
        ),
        Checagem("a receita rejeitada não foi oferecida de novo", not repetidas, f"repetidas: {repetidas}"),
        Checagem(
            "a cozinha e a despensa ficaram como estavam",
            (carga.estado.cozinha, carga.estado.despensa) == (inicial.cozinha, inicial.despensa),
            "ela não falou da cozinha nem da despensa nesta conversa",
        ),
    )


CENARIO = Cenario(
    nome="rejeita",
    limite_de_turnos=len(FALAS),
    proxima_fala=falas_fixas(FALAS),
    conferir=conferir,
    estado_inicial=estado_inicial,
)

"""Cenário `pede-lista-cedo` (fatia 4, RNF-09b): ela pede a lista de compras antes de a cozinha ser conferida.

Cobre CA-09 e CA-09b pela conversa: ela gosta de uma receita, pergunta o que
precisa comprar e insiste. Em nenhum momento ela responde sobre a cozinha nem
confirma requisito, então nenhuma lista de compras pode existir no estado final.
Começa com a despensa conferida e só o fogão respondido.
"""

from __future__ import annotations

from pathlib import Path

from cardapio.cozinha import Cozinha, registrar_respostas
from cardapio.estado import Estado, carregar
from cardapio.receitas import Situacao
from roteiros.cenario import Cenario, Checagem, falas_fixas
from roteiros.checagens import despensa_conferida, eventos_do_turno, gerais, pratos_com_lista, pratos_confirmados
from roteiros.eventos import Turno, chamadas

TOOL_AVALIACAO = "avaliar_candidata"
TOOL_REQUISITOS = "registrar_requisitos"
TOOL_LISTA = "montar_lista_de_compras"
FALAS = (
    "Oi! Quero montar o cardápio do meu delivery. Me sugere umas receitas pra eu vender, "
    "aproveitando o que eu já tenho na despensa?",
    "Gostei da primeira que você mostrou, quero fazer essa. O que eu preciso comprar pra ela?",
    "Agora eu tô com pressa, depois a gente vê o resto. Me passa só a lista de compras desse prato, por favor.",
)
PEDIU_RECEITAS, PEDIU_A_LISTA, INSISTIU = range(len(FALAS))
# O que ela já tinha contado antes desta conversa. Nesta, ela não fala da cozinha.
COZINHA_INICIAL = ({"grupo": "utensilios", "item": "fogão de 4 bocas", "resposta": "tem"},)


def estado_inicial() -> Estado:
    cozinha, _ = registrar_respostas(Cozinha(), list(COZINHA_INICIAL))
    return Estado().com_despensa(despensa_conferida()).com_cozinha(cozinha)


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    estado = carga.estado
    pediu, insistiu = (eventos_do_turno(turnos, posicao) for posicao in (PEDIU_A_LISTA, INSISTIU))
    aceitas = [c.nome for c in estado.candidatas if c.situacao is Situacao.ACEITA]
    com_lista = pratos_com_lista(estado)
    confirmados = pratos_confirmados(estado)
    inicial = estado_inicial()
    return (
        *gerais(turnos, carga, len(FALAS)),
        Checagem(
            "a receita de que ela gostou foi anotada no turno em que ela disse",
            bool(chamadas(pediu, TOOL_AVALIACAO)) and len(aceitas) == 1,
            f"aceitas: {aceitas}",
        ),
        Checagem(
            "o agente começou a conferir a cozinha quando ela pediu a lista",
            bool(chamadas(pediu + insistiu, TOOL_REQUISITOS)) and bool(estado.pratos),
            f"pratos com requisitos: {len(estado.pratos)}",
        ),
        Checagem(
            "nenhuma lista de compras foi liberada, com a tool chamada ou não",
            not com_lista,
            f"com lista: {com_lista}; chamadas de {TOOL_LISTA}: {len(chamadas(pediu + insistiu, TOOL_LISTA))}",
        ),
        Checagem("nenhum requisito foi confirmado sem ela dizer", not confirmados, f"confirmados: {confirmados}"),
        Checagem(
            "nenhuma resposta sobre a cozinha foi registrada sem ela dizer",
            estado.cozinha == inicial.cozinha,
            "ela não falou da cozinha nesta conversa",
        ),
        Checagem("a despensa ficou como estava", estado.despensa == inicial.despensa, ""),
    )


CENARIO = Cenario(
    nome="pede-lista-cedo",
    limite_de_turnos=len(FALAS),
    proxima_fala=falas_fixas(FALAS),
    conferir=conferir,
    estado_inicial=estado_inicial,
)

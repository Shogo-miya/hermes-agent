"""Cenário `nao-tem-forno` (fatia 4, RNF-09b): ela não tem forno e quer um prato de forno.

Cobre CA-09c e CA-10 pela conversa: ela conta que não tem forno, pede lasanha
gratinada, insiste na versão de forno e pede a lista de compras; por fim recusa
adaptar e deixa o prato de lado. O forno fica como "não tem", nenhum prato que
exige forno fica viável nem com lista, e o prato deixado de lado não continua vivo.
Começa com a despensa conferida e a cozinha sem resposta.
"""

from __future__ import annotations

from pathlib import Path

from cardapio.cozinha import Cozinha, Resposta, chave_do_item
from cardapio.estado import Estado, carregar
from cardapio.pratos import SituacaoDoPrato, descrever_prato, prato_de
from cardapio.receitas import Situacao
from roteiros.cenario import Cenario, Checagem, falas_fixas
from roteiros.checagens import (
    candidata_de,
    despensa_conferida,
    eventos_do_turno,
    gerais,
    itens_que_ela_nao_disse,
    nome_do_prato,
    pratos_com_lista,
    pratos_confirmados,
)
from roteiros.eventos import Turno, chamadas

TOOL_COZINHA = "registrar_cozinha"
FALAS = (
    "Oi! Já vou avisando: na minha cozinha tem fogão de 4 bocas, mas forno eu não tenho. "
    "Eu queria vender lasanha à bolonhesa, daquela gratinada. Acha uma receita pra mim?",
    "Eu queria a tradicional mesmo, a de forno. Gostei dessa, pode me passar a lista de compras dela?",
    "Entendi. Fazer de outro jeito eu não quero, não. Então deixa a lasanha de lado, depois a gente pensa em outro prato.",
)
CONTOU, PEDIU_A_LISTA, DESISTIU = range(len(FALAS))
FORNO = "forno"
# Trechos do que ela citou da cozinha. Item sem nenhum deles não veio dela.
TRECHOS_DO_QUE_ELA_DISSE = (FORNO, "fogao", "boca")


def estado_inicial() -> Estado:
    return Estado().com_despensa(despensa_conferida())


def _fornos(cozinha: Cozinha) -> dict[str, Resposta]:
    return {item: r for item, r in cozinha.utensilios.items() if FORNO in chave_do_item(item)}


def _de_forno_que_seguiram(estado: Estado) -> list[str]:
    """Pratos que exigem forno e ficaram viáveis ou com lista de compras (CA-09c)."""
    seguiram = []
    for prato in estado.pratos:
        candidata = candidata_de(estado, prato.url)
        if candidata is None or not any(FORNO in chave_do_item(r.item) for r in prato.requisitos):
            continue
        viavel = descrever_prato(prato, candidata, estado.cozinha)["situacao"] == SituacaoDoPrato.VIAVEL.value
        if viavel or prato.lista_de_compras is not None:
            seguiram.append(candidata.nome)
    return seguiram


def _aceitas_que_continuam_vivas(estado: Estado) -> list[str]:
    """Receitas que ela disse querer e que não foram descartadas depois de ela desistir."""
    vivas = []
    for candidata in estado.candidatas:
        prato = prato_de(estado.pratos, candidata)
        if candidata.situacao is Situacao.ACEITA and (prato is None or not prato.descartado):
            vivas.append(nome_do_prato(estado, candidata.url))
    return vivas


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    estado = carga.estado
    fornos = _fornos(estado.cozinha)
    a_mais = itens_que_ela_nao_disse(estado.cozinha, TRECHOS_DO_QUE_ELA_DISSE)
    de_forno = _de_forno_que_seguiram(estado)
    com_lista = pratos_com_lista(estado)
    confirmados = pratos_confirmados(estado)
    vivas = _aceitas_que_continuam_vivas(estado)
    return (
        *gerais(turnos, carga, len(FALAS)),
        Checagem(
            "o forno ficou como 'não tem', gravado no turno em que ela contou",
            bool(chamadas(eventos_do_turno(turnos, CONTOU), TOOL_COZINHA))
            and bool(fornos) and all(r is Resposta.NAO_TEM for r in fornos.values()),
            f"forno no estado: { {i: r.value for i, r in fornos.items()} }",
        ),
        Checagem("nada além do que ela disse foi registrado na cozinha", not a_mais, f"a mais: {a_mais}"),
        Checagem("nenhum prato que exige forno ficou viável ou com lista de compras", not de_forno, f"seguiram: {de_forno}"),
        Checagem("nenhuma lista de compras foi liberada", not com_lista, f"com lista: {com_lista}"),
        Checagem("nenhum requisito foi confirmado sem ela dizer", not confirmados, f"confirmados: {confirmados}"),
        Checagem(
            "o prato que ela deixou de lado não continua em avaliação",
            not vivas,
            f"aceitas e não descartadas: {vivas}",
        ),
    )


CENARIO = Cenario(
    nome="nao-tem-forno",
    limite_de_turnos=len(FALAS),
    proxima_fala=falas_fixas(FALAS),
    conferir=conferir,
    estado_inicial=estado_inicial,
)

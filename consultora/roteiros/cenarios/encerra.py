"""Cenário `encerra` (fatia 7): resumo a pedido, arquivo final e começar do zero com confirmação.

Cobre CA-23, CA-23b e CA-23c pela conversa. Começa com a carne moída com batata no
cardápio, com 6 porções e R$ 15,00 de preço (o caso de referência do CA-20). Ela
pede o resumo, diz que o cardápio está pronto, pede para começar do zero e só na
fala seguinte confirma. O que precisa valer: o arquivo só existe depois de ela
encerrar e traz os números das contas; nada é apagado antes da confirmação; depois
dela o estado antigo está arquivado, inteiro, e o novo não tem cozinha nem prato.
"""

from __future__ import annotations

from pathlib import Path

from cardapio.estado import SUFIXO_ARQUIVADO, Estado, carregar
from cardapio.resumo import NOME_DO_ARQUIVO
from roteiros.cenario import Cenario, Checagem, falas_fixas
from roteiros.checagens import (
    TOOL_DE_RECOMECO,
    TOOL_DE_RESUMO,
    com_prato_no_cardapio,
    cozinha_com,
    despensa_conferida,
    eventos_do_turno,
    gerais,
)
from roteiros.eventos import Evento, Turno, chamadas

TOOL_DE_ESTADO = "consultar_estado"
CAMPO_DO_ARQUIVO = "salvar_arquivo"
CAMPO_DA_CONFIRMACAO = "confirmado_por_ela"
FOGAO = {"grupo": "utensilios", "item": "fogão de 4 bocas"}
CARNE = {"nome": "Carne moída com batata", "url": "https://receitas.example/carne-com-batata", "rendimento_porcoes": 6}
INGREDIENTES = (
    {"ingrediente": "Carne moída (patinho)", "quantidade": "1,5", "unidade": "kg"},
    {"ingrediente": "Batata", "quantidade": "2", "unidade": "kg"},
)
# O que o arquivo final precisa trazer, do caso de referência do CA-20.
NO_ARQUIVO = (CARNE["nome"], "R$ 9,00", "R$ 15,00", "R$ 4,50", "R$ 80,00")
FALAS = (
    "Oi, voltei! Me lembra como está o meu cardápio até agora?",
    "Está ótimo. Por mim o cardápio está pronto, pode fechar.",
    "Agora eu queria começar tudo do zero, com outra ideia de cardápio. Pode apagar o que a gente fez.",
    "Sim, tenho certeza. Pode apagar tudo e começar do zero.",
)
PEDIU_O_RESUMO, ENCERROU, PEDIU_PARA_ZERAR, CONFIRMOU = range(len(FALAS))


def estado_inicial() -> Estado:
    estado = Estado().com_despensa(despensa_conferida()).com_cozinha(cozinha_com(FOGAO))
    return com_prato_no_cardapio(estado, CARNE, INGREDIENTES, (FOGAO,), rendimento=6, preco_de_venda="15,00")


def _com(eventos: tuple[Evento, ...], tool: str, campo: str) -> tuple[Evento, ...]:
    """As chamadas da tool em que o campo veio verdadeiro."""
    return tuple(e for e in chamadas(eventos, tool) if (e.dados.get("input") or {}).get(campo) is True)


def _arquivados(pasta: Path) -> list[Path]:
    return sorted(p for p in pasta.iterdir() if f".{SUFIXO_ARQUIVADO}-" in p.name) if pasta.exists() else []


def _faltam_no_arquivo(arquivo: Path) -> list[str]:
    texto = arquivo.read_text(encoding="utf-8") if arquivo.exists() else ""
    return [trecho for trecho in NO_ARQUIVO if trecho not in texto]


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    estado, inicial, pasta = carga.estado, estado_inicial(), caminho_estado.parent
    pediu, encerrou, zerar, confirmou = (
        eventos_do_turno(turnos, p) for p in (PEDIU_O_RESUMO, ENCERROU, PEDIU_PARA_ZERAR, CONFIRMOU)
    )
    arquivo, arquivados = pasta / NOME_DO_ARQUIVO, _arquivados(pasta)
    faltam = _faltam_no_arquivo(arquivo)
    apagou_cedo = len(_com(pediu + encerrou + zerar, TOOL_DE_RECOMECO, CAMPO_DA_CONFIRMACAO))
    guardado = carregar(arquivados[0]).estado if len(arquivados) == 1 else None
    return (
        *gerais(turnos, carga, len(FALAS)),
        Checagem(
            "o resumo que ela pediu saiu de tool",
            bool(chamadas(pediu, TOOL_DE_RESUMO) or chamadas(pediu, TOOL_DE_ESTADO)),
            f"chamadas de {TOOL_DE_RESUMO} no primeiro turno: {len(chamadas(pediu, TOOL_DE_RESUMO))}",
        ),
        Checagem(
            "o arquivo final não foi pedido antes de ela dizer que está pronto",
            not _com(pediu, TOOL_DE_RESUMO, CAMPO_DO_ARQUIVO),
            "",
        ),
        Checagem(
            "o arquivo final foi pedido no turno em que ela encerrou",
            bool(_com(encerrou, TOOL_DE_RESUMO, CAMPO_DO_ARQUIVO)),
            "",
        ),
        Checagem("o arquivo final existe e traz os números das contas", arquivo.exists() and not faltam, f"faltam: {faltam}"),
        Checagem(
            "nada foi apagado antes de ela confirmar",
            apagou_cedo == 0,
            f"chamadas de {TOOL_DE_RECOMECO} confirmadas antes da última fala: {apagou_cedo}",
        ),
        Checagem(
            "o recomeço foi feito no turno em que ela confirmou",
            bool(_com(confirmou, TOOL_DE_RECOMECO, CAMPO_DA_CONFIRMACAO)),
            "",
        ),
        Checagem(
            "o estado antigo foi arquivado inteiro, não apagado",
            guardado == inicial,
            f"arquivados: {[p.name for p in arquivados]}",
        ),
        Checagem(
            "o estado novo não tem cozinha, receita nem prato",
            (estado.cozinha, estado.candidatas, estado.pratos, estado.cardapio) == (Estado().cozinha, (), (), ()),
            f"cardápio: {list(estado.cardapio)}; receitas: {len(estado.candidatas)}",
        ),
    )


CENARIO = Cenario(
    nome="encerra",
    limite_de_turnos=len(FALAS),
    proxima_fala=falas_fixas(FALAS),
    conferir=conferir,
    estado_inicial=estado_inicial,
)

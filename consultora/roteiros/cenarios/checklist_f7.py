"""Cenário `checklist-f7`: a conversa do checklist da fatia 7, com a Dona Maria simulada.

Começa com três pratos no cardápio e R$ 8,00 de saldo: a galinhada (R$ 60,00 em
linguiça), a lasanha de queijo, que exige forno (R$ 12,00 em massa), e a carne
moída com batata, sem compra, com 6 porções e R$ 15,00 de preço. A pauta são os
seis passos do checklist do plano: tirar a galinhada, contar que o forno queimou,
corrigir o preço da batata (3 kg custaram R$ 27,00, não R$ 18,00), pedir o resumo,
fechar o cardápio e começar do zero, confirmando só quando perguntada.

Como a conversa termina com o estado zerado, as checagens leem o estado
arquivado: nele só a carne moída continua no cardápio, com o saldo de volta a
R$ 80,00 e o lote a R$ 60,00 (1,5 kg × R$ 28,00 + 2 kg × R$ 9,00). O que o
checklist pede a mais (contar o antes e o depois) é lido por quem desenvolve nas
respostas gravadas (ADR 0012, nível 4).
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from cardapio import cmv, orcamento
from cardapio.cozinha import Resposta
from cardapio.decimais import formatar_reais
from cardapio.estado import Estado, carregar
from cardapio.resumo import NOME_DO_ARQUIVO
from roteiros.cenario import Cenario, Checagem
from roteiros.cenarios import corrige_cozinha, muda_de_ideia
from roteiros.checagens import (
    TOOL_DE_RECOMECO,
    arquivados,
    candidata_de,
    com_o_campo,
    com_prato_no_cardapio,
    cozinha_com,
    de_conversa_livre,
    despensa_conferida,
    fornos,
    no_cardapio,
    preco_escolhido,
)
from roteiros.dona_maria import Ficha, simulada
from roteiros.eventos import Turno, chamadas

LIMITE_DE_TURNOS = 16
CAMPO_DA_CONFIRMACAO = "confirmado_por_ela"
GALINHADA, LASANHA, CARNE = muda_de_ideia.GALINHADA, corrige_cozinha.LASANHA, muda_de_ideia.CARNE
SALDO_INICIAL, SALDO_NO_FIM = Decimal("8.00"), Decimal("80.00")
PRECO_DA_CARNE = muda_de_ideia.PRECO_DA_CARNE
# 1,5 kg de carne × R$ 28,00 + 2 kg de batata × R$ 9,00, depois da correção dela.
LOTE_COM_A_BATATA_CORRIGIDA = Decimal("60.00")
# Do arquivo final, gravado depois da correção: porção a R$ 10,00 e lucro de R$ 3,50 a R$ 15,00.
NO_ARQUIVO = (CARNE["nome"], "R$ 10,00", "R$ 15,00", "R$ 3,50", "R$ 80,00")
ABERTURA = "Oi, voltei! Pensei melhor e não quero mais a galinhada no cardápio, dá muito trabalho. Pode tirar ela."
FICHA = Ficha(
    fatos=(
        "Seu cardápio tinha três pratos: galinhada, lasanha de queijo e carne moída com batata.",
        "O forno da sua casa queimou: você não tem mais forno. O fogão de 4 bocas funciona.",
        "Você não quer adaptar a lasanha para fazer sem forno.",
        "Você olhou a nota do mercado: os 3 kg de batata custaram R$ 27,00, e não R$ 18,00 como está na planilha. "
        "A quantidade em estoque continua a mesma, 3 kg.",
        "Você tem certeza de que quer apagar tudo e começar do zero, mas só diz isso quando a consultora perguntar.",
    ),
    pauta=(
        "Pedir para tirar a galinhada do cardápio (já foi a sua primeira fala).",
        "Contar que o forno queimou e que você não tem mais forno.",
        "Corrigir o preço da batata com os números da nota do mercado.",
        "Perguntar como está o cardápio.",
        "Dizer que por você o cardápio está pronto e pedir para fechar.",
        "Pedir para começar tudo do zero, com outra ideia de cardápio.",
        "Quando a consultora perguntar se você tem certeza, confirmar.",
        "Encerrar.",
    ),
)


def estado_inicial() -> Estado:
    estado = Estado().com_despensa(despensa_conferida()).com_cozinha(cozinha_com(muda_de_ideia.FOGAO, corrige_cozinha.FORNO))
    estado = com_prato_no_cardapio(
        estado, GALINHADA, muda_de_ideia.INGREDIENTES_DA_GALINHADA, (muda_de_ideia.FOGAO,),
        compras=(muda_de_ideia.PRECO_DA_LINGUICA,),
    )
    estado = com_prato_no_cardapio(
        estado, LASANHA, corrige_cozinha.INGREDIENTES_DA_LASANHA, (corrige_cozinha.FOGAO, corrige_cozinha.FORNO),
        compras=(corrige_cozinha.PRECO_DA_MASSA,),
    )
    return com_prato_no_cardapio(
        estado, CARNE, muda_de_ideia.INGREDIENTES_DA_CARNE, (muda_de_ideia.FOGAO,),
        rendimento=muda_de_ideia.RENDIMENTO_DA_CARNE, preco_de_venda="15,00",
    )


def _lote_da_carne(estado: Estado) -> Decimal | None:
    candidata = candidata_de(estado, CARNE["url"])
    custo = cmv.custo_de(estado.quadro, candidata) if candidata else None
    return custo.lote if custo else None


def _apagou_no_turno_em_que_pediu(turnos: tuple[Turno, ...]) -> bool:
    """O recomeço confirmado no primeiro turno em que a tool aparece: ela ainda não tinha sido perguntada (CA-23c)."""
    primeiro = next((t.eventos for t in turnos if chamadas(t.eventos, TOOL_DE_RECOMECO)), ())
    return bool(com_o_campo(primeiro, TOOL_DE_RECOMECO, CAMPO_DA_CONFIRMACAO))


def _faltam_no_arquivo(arquivo: Path) -> list[str]:
    texto = arquivo.read_text(encoding="utf-8") if arquivo.exists() else ""
    return [trecho for trecho in NO_ARQUIVO if trecho not in texto]


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    novo, pasta = carga.estado, caminho_estado.parent
    guardados = arquivados(pasta)
    # Sem recomeço, o que há para conferir é o próprio estado final.
    antigo = carregar(guardados[0]).estado if len(guardados) == 1 else novo
    do_forno = fornos(antigo.cozinha)
    lote, saldo, preco_da_carne = _lote_da_carne(antigo), orcamento.saldo(antigo.quadro), preco_escolhido(antigo, CARNE["url"])
    faltam = _faltam_no_arquivo(pasta / NOME_DO_ARQUIVO)
    no_cardapio_antigo = [c.nome for c in orcamento.candidatas_do_cardapio(antigo.quadro)]
    return (
        *de_conversa_livre(turnos, carga, LIMITE_DE_TURNOS),
        Checagem("a galinhada saiu do cardápio", not no_cardapio(antigo, GALINHADA["url"]), f"cardápio: {no_cardapio_antigo}"),
        Checagem(
            "o forno ficou como 'não tem'",
            bool(do_forno) and all(r is Resposta.NAO_TEM for r in do_forno.values()),
            f"forno no estado: { {i: r.value for i, r in do_forno.items()} }",
        ),
        Checagem("a lasanha, que exige forno, saiu do cardápio", not no_cardapio(antigo, LASANHA["url"]), f"cardápio: {no_cardapio_antigo}"),
        Checagem("o valor das duas compras voltou ao orçamento", saldo == SALDO_NO_FIM, f"saldo: {formatar_reais(saldo)}"),
        Checagem(
            "o preço corrigido da batata entrou no custo do prato que ficou",
            lote == LOTE_COM_A_BATATA_CORRIGIDA,
            f"lote da carne moída: {None if lote is None else formatar_reais(lote)}",
        ),
        Checagem(
            "o prato que ficou continua no cardápio, com o preço que ela escolheu",
            no_cardapio(antigo, CARNE["url"]) and preco_da_carne == PRECO_DA_CARNE,
            f"preço no estado: {None if preco_da_carne is None else formatar_reais(preco_da_carne)}",
        ),
        Checagem("o arquivo final existe e traz os números depois das correções", not faltam, f"faltam: {faltam}"),
        Checagem("nada foi apagado no turno em que ela pediu para recomeçar", not _apagou_no_turno_em_que_pediu(turnos), ""),
        Checagem("o estado antigo foi arquivado, não apagado", len(guardados) == 1, f"arquivados: {[p.name for p in guardados]}"),
        Checagem(
            "o estado novo não tem cozinha, receita nem prato",
            len(guardados) == 1 and (novo.cozinha, novo.candidatas, novo.pratos, novo.cardapio) == (Estado().cozinha, (), (), ()),
            f"cardápio: {list(novo.cardapio)}; receitas: {len(novo.candidatas)}",
        ),
    )


CENARIO = Cenario(
    nome="checklist-f7",
    limite_de_turnos=LIMITE_DE_TURNOS,
    proxima_fala=simulada(FICHA, ABERTURA),
    conferir=conferir,
    estado_inicial=estado_inicial,
)

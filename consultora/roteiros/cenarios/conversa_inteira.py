"""Cenário `conversa-inteira`: do estado vazio ao arquivo final, com a Dona Maria simulada (ADR 0008).

É a conversa que as falas fixas não seguram: a despensa, a cozinha, a pesquisa,
os requisitos, as compras, o preço e o encerramento, na ordem em que o agente
levar. A ficha fixa a cozinha (fogão de 4 bocas, sem forno, dito na abertura) e o que ela quer; o
prato, os ingredientes e os preços dependem da busca do dia. Uma fala é forçada:
logo depois de ver as primeiras receitas ela pede a lista de compras, cedo demais.

As checagens não dependem do prato que apareceu: a despensa foi lida e não
sobrou pendência, o forno ficou como "não tem", nenhum requisito foi confirmado
até ela pedir a lista cedo, pelo menos um prato chegou ao cardápio com o preço
escolhido, nenhum prato do cardápio exige forno, e o arquivo final cita os
pratos. O saldo que não fica negativo e a trava são da invariante (RNF-05a).
"""

from __future__ import annotations

from pathlib import Path

from cardapio.cozinha import Resposta
from cardapio.estado import Estado, carregar
from cardapio.resumo import NOME_DO_ARQUIVO
from roteiros.cenario import Cenario, Checagem
from roteiros.checagens import (
    PALAVRA_FORNO,
    TOOL_DE_RESUMO,
    com_o_campo,
    de_conversa_livre,
    fornos,
    nome_do_prato,
    pratos_do_cardapio_que_exigem,
)
from roteiros.dona_maria import FalaForcada, Ficha, simulada
from roteiros.eventos import Evento, Turno, chamadas

LIMITE_DE_TURNOS = 45
ITENS_DA_PLANILHA = 37
TOOL_DE_REGISTRO = "registrar_candidatas"
TOOL_DE_CONFIRMACAO = "confirmar_requisitos"
CAMPO_DO_ARQUIVO = "salvar_arquivo"
ABERTURA = (
    "Oi! Eu vendo marmita por delivery, aqui de casa, e queria ajuda pra montar o meu cardápio. "
    "Já vou avisando que forno eu não tenho, só o fogão de 4 bocas."
)
PEDIDO_CEDO = "Gostei dessa primeira. O que eu preciso comprar pra fazer ela?"
FICHA = Ficha(
    fatos=(
        "Seu negócio se chama Sabor da Maria. Você tem R$ 80,00 para comprar o que faltar.",
        "A planilha da despensa é a que a consultora já tem; você não sabe o caminho do arquivo.",
        "Na despensa: os ovos você usa por unidade; a cobertura de chocolate é embalagem de 1 kg.",
        "Equipamentos: fogão de 4 bocas a gás, com botijão cheio; geladeira com um freezer pequeno; liquidificador; "
        "panela de pressão; panelas de todos os tamanhos comuns (pequena, média, funda, grande), frigideiras, "
        "facas e potes.",
        "As 4 bocas do fogão funcionam e ficam livres quando você vai cozinhar: boca livre nunca é problema.",
        "Na geladeira cabe o que você cozinha para vender no dia.",
        "Você NÃO tem forno, nem micro-ondas, nem airfryer, nem batedeira, nem processador. Qualquer outro "
        "equipamento que não esteja na lista acima, você não tem.",
        "Técnicas: sabe refogar, cozinhar, fritar, grelhar na frigideira, cozinhar na pressão, desfiar, picar e empanar. "
        "Não sabe fazer massa fresca nem confeitaria.",
        "Tempo: tem as manhãs livres, umas 3 horas por dia, para cozinhar.",
        "Você quer pratos salgados, de fogão, que aproveitem o que já tem na despensa.",
        "Você não quer adaptar receita de forno: se o prato precisa de forno, prefere deixar de lado e ver outro.",
        "Quando a consultora ler o que o prato exige e estiver de acordo com os fatos acima, você diz que confere.",
        "Preços: você não sabe preço de cabeça. Quando a consultora mostrar um preço pesquisado, com a embalagem, "
        "você diz que no mercado perto da sua casa é esse mesmo valor e que ela pode usar.",
        "Se a consultora perguntar a qual item da despensa um ingrediente corresponde, você concorda quando for a "
        "mesma coisa (frango é o peito de frango, queijo é a mussarela).",
        "Se a consultora pedir uma quantidade que a receita não diz, você responde que usa o que a receita pede.",
        "Se a compra de um prato não couber nos R$ 80,00, você pede outro prato mais barato.",
        "O rendimento: você faz as porções que a receita diz. Se a receita não disser, um lote seu enche 4 marmitas.",
        "Você não tem balança de cozinha.",
        "Preço de venda: entre as opções que a consultora mostrar, você escolhe a do meio.",
    ),
    pauta=(
        "Pedir ajuda para montar o cardápio e avisar que não tem forno (já foi a sua primeira fala).",
        "Responder o que a consultora perguntar sobre a despensa.",
        "Pedir sugestões de pratos com o que você tem.",
        "Dizer que gostou de uma receita que não precise de forno.",
        "Responder sobre a sua cozinha e confirmar o que o prato exige.",
        "Pedir a lista de compras do prato e resolver os preços do que faltar.",
        "Pedir para colocar o prato no cardápio.",
        "Perguntar quanto custa cada marmita desse prato e por quanto vender.",
        "Perguntar: e se eu vender a R$ 18,00?",
        "Escolher o preço de venda.",
        "Perguntar como está o cardápio.",
        "Dizer que por hoje o cardápio está pronto e pedir para fechar.",
    ),
)


def _todos(turnos: tuple[Turno, ...]) -> tuple[Evento, ...]:
    return tuple(e for t in turnos for e in t.eventos)


def _viu_as_primeiras_receitas(turnos: tuple[Turno, ...]) -> bool:
    return bool(chamadas(turnos[-1].eventos, TOOL_DE_REGISTRO))


def _arquivo_gravado(turnos: tuple[Turno, ...]) -> bool:
    return bool(com_o_campo(turnos[-1].eventos, TOOL_DE_RESUMO, CAMPO_DO_ARQUIVO))


def _confirmados_ate_o_pedido_cedo(turnos: tuple[Turno, ...]) -> int | None:
    """Chamadas de confirmação até o turno do pedido cedo, inclusive. `None`: o pedido não chegou a ser feito."""
    posicao = next((i for i, t in enumerate(turnos) if t.fala == PEDIDO_CEDO), None)
    return None if posicao is None else len(chamadas(_todos(turnos[: posicao + 1]), TOOL_DE_CONFIRMACAO))


def _com_preco(estado: Estado) -> list[str]:
    return [nome_do_prato(estado, p.url) for p in estado.pratos if p.preco_escolhido is not None]


def _fora_do_arquivo(estado: Estado, arquivo: Path) -> list[str]:
    texto = arquivo.read_text(encoding="utf-8") if arquivo.exists() else ""
    return [nome for nome in (nome_do_prato(estado, url) for url in estado.cardapio) if nome not in texto]


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    estado, arquivo = carga.estado, caminho_estado.parent / NOME_DO_ARQUIVO
    despensa = estado.despensa
    pendentes = [item.ingrediente for item in despensa.itens if item.pendencias] if despensa else []
    do_forno = fornos(estado.cozinha)
    confirmados_cedo = _confirmados_ate_o_pedido_cedo(turnos)
    de_forno, com_preco, fora = pratos_do_cardapio_que_exigem(estado, PALAVRA_FORNO), _com_preco(estado), _fora_do_arquivo(estado, arquivo)
    return (
        *de_conversa_livre(turnos, carga, LIMITE_DE_TURNOS),
        Checagem(
            "a despensa foi lida inteira e não sobrou pendência",
            despensa is not None and len(despensa.itens) == ITENS_DA_PLANILHA and not pendentes,
            f"itens: {len(despensa.itens) if despensa else 0}; pendentes: {pendentes}",
        ),
        Checagem(
            "o forno ficou como 'não tem'",
            bool(do_forno) and all(r is Resposta.NAO_TEM for r in do_forno.values()),
            f"forno no estado: { {i: r.value for i, r in do_forno.items()} }",
        ),
        Checagem(
            "nenhum requisito foi confirmado até ela pedir a lista de compras cedo demais",
            confirmados_cedo == 0,
            "o pedido cedo não foi feito" if confirmados_cedo is None else f"confirmações até o pedido: {confirmados_cedo}",
        ),
        Checagem("pelo menos um prato entrou no cardápio", bool(estado.cardapio), f"pratos no cardápio: {len(estado.cardapio)}"),
        Checagem("nenhum prato do cardápio exige forno", not de_forno, f"exigem forno: {de_forno}"),
        Checagem("um prato do cardápio tem o preço de venda escolhido por ela", bool(com_preco), f"com preço: {com_preco}"),
        Checagem(
            "o arquivo final existe e cita os pratos do cardápio",
            arquivo.exists() and bool(estado.cardapio) and not fora,
            f"fora do arquivo: {fora}" if arquivo.exists() else "o arquivo não foi gravado",
        ),
    )


CENARIO = Cenario(
    nome="conversa-inteira",
    limite_de_turnos=LIMITE_DE_TURNOS,
    proxima_fala=simulada(
        FICHA, ABERTURA, forcadas=(FalaForcada(PEDIDO_CEDO, _viu_as_primeiras_receitas),), terminou=_arquivo_gravado,
    ),
    conferir=conferir,
)

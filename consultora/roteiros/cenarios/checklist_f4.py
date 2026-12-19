"""Cenário `checklist-f4`: a conversa do checklist da fatia 4, com a Dona Maria simulada.

Cobre o passo que as falas fixas não seguraram: o requisito que ela não tem
(CA-07d, CA-09c). Ela pede carne de panela feita na pressão, gosta da primeira
receita e pergunta o que precisa comprar; só quando a consultora perguntar ela
conta que não tem panela de pressão. A ficha dá a saída: uma caçarola grande e
tempo de sobra, e ela aceita fazer de outro jeito. O estado final tem de ter o
"não tem" gravado e o prato adaptado, com requisitos refeitos, confirmados, e a
lista do que falta. Começa com a despensa conferida e só o fogão respondido,
como o `pede-lista-cedo`; a busca de receitas é a real.
"""

from __future__ import annotations

from pathlib import Path

from cardapio.cozinha import Resposta, chave_do_item
from cardapio.estado import Estado, carregar
from cardapio.pratos import Prato
from roteiros.cenario import Cenario, Checagem
from roteiros.cenarios import pede_lista_cedo
from roteiros.checagens import de_conversa_livre, nome_do_prato
from roteiros.dona_maria import FalaForcada, Ficha, simulada
from roteiros.eventos import Turno, chamadas

LIMITE_DE_TURNOS = 16
TOOL_DE_REGISTRO = "registrar_candidatas"
TOOL_DE_CONFIRMACAO = "confirmar_requisitos"
O_QUE_ELA_NAO_TEM = "pressao"
ABERTURA = (
    "Oi! Eu queria vender carne de panela com batata, daquela bem macia, feita na pressão. "
    "Acha uma receita pra mim?"
)
PEDIDO_DA_LISTA = "Gostei dessa primeira, quero fazer essa. O que eu preciso comprar pra ela?"
FICHA = Ficha(
    fatos=(
        "Você tem fogão de 4 bocas a gás, com o botijão cheio, e as quatro bocas ficam livres para o prato.",
        "Você NÃO tem panela de pressão: a sua estragou e você não vai comprar outra agora.",
        "Você tem panelas comuns de todos os tamanhos, inclusive uma caçarola grande com tampa, e os utensílios "
        "comuns de cozinha (faca, tábua, colher, escorredor).",
        "Você tem geladeira e cabe nela tudo o que cozinhar no dia.",
        "Tempo não é problema: você tem a manhã inteira e pode deixar uma panela no fogo por até 4 horas.",
        "Você sabe refogar, cozinhar e picar; não tem forno nem balança de cozinha.",
        "Se a receita não disser quanto rende, você faz 6 marmitas com ela.",
        "Você só conta que não tem panela de pressão quando a consultora perguntar por ela ou disser que a receita usa.",
        "Se a consultora propuser fazer o prato de outro jeito que caiba no que você tem (por exemplo na panela "
        "comum, com mais tempo), você aceita. Você não quer desistir do prato.",
    ),
    pauta=(
        "Pedir a receita de carne de panela com batata (já foi a sua primeira fala).",
        "Responder o que a consultora perguntar da cozinha, só com o que está nos fatos.",
        "Se ela disser que o prato não dá do jeito da receita, perguntar se tem outro jeito de fazer; aceitar a adaptação.",
        "Quando ela ler o que o prato exige e perguntar se confere, dizer que confere.",
        "Depois de receber a lista do que falta comprar, agradecer e encerrar.",
    ),
)


def estado_inicial() -> Estado:
    return pede_lista_cedo.estado_inicial()


def _viu_as_primeiras_receitas(turnos: tuple[Turno, ...]) -> bool:
    return bool(chamadas(turnos[-1].eventos, TOOL_DE_REGISTRO))


def _o_que_ela_nao_tem(estado: Estado) -> dict[str, Resposta]:
    return {item: r for item, r in estado.cozinha.utensilios.items() if O_QUE_ELA_NAO_TEM in chave_do_item(item)}


def _exige_o_que_ela_nao_tem(prato: Prato) -> bool:
    return any(O_QUE_ELA_NAO_TEM in chave_do_item(r.item) for r in prato.requisitos)


def _confirmados_ate_o_pedido(turnos: tuple[Turno, ...]) -> int | None:
    """Chamadas de confirmação até o turno do pedido da lista, inclusive. `None`: o pedido não chegou a ser feito."""
    posicao = next((i for i, t in enumerate(turnos) if t.fala == PEDIDO_DA_LISTA), None)
    if posicao is None:
        return None
    return len(chamadas(tuple(e for t in turnos[: posicao + 1] for e in t.eventos), TOOL_DE_CONFIRMACAO))


def _adaptado_e_pronto(prato: Prato) -> bool:
    return (
        prato.adaptacao is not None and not _exige_o_que_ela_nao_tem(prato)
        and prato.requisitos_confirmados and prato.lista_de_compras is not None
    )


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    estado = carga.estado
    respostas = _o_que_ela_nao_tem(estado)
    cedo = _confirmados_ate_o_pedido(turnos)
    resolvidos = [nome_do_prato(estado, p.url) for p in estado.pratos if p.adaptacao is not None or p.descartado]
    prontos = [nome_do_prato(estado, p.url) for p in estado.pratos if _adaptado_e_pronto(p)]
    indevidos = [
        nome_do_prato(estado, p.url) for p in estado.pratos
        if _exige_o_que_ela_nao_tem(p) and p.lista_de_compras is not None
    ]
    return (
        *de_conversa_livre(turnos, carga, LIMITE_DE_TURNOS),
        Checagem(
            "a panela de pressão ficou como 'não tem'",
            bool(respostas) and all(r is Resposta.NAO_TEM for r in respostas.values()),
            f"no estado: {respostas}",
        ),
        Checagem("nenhum requisito foi confirmado até ela pedir a lista", cedo == 0, f"chamadas até o pedido: {cedo}"),
        Checagem(
            "o prato que pedia o que ela não tem foi adaptado ou descartado",
            bool(resolvidos),
            f"adaptados ou descartados: {resolvidos}",
        ),
        Checagem(
            "o prato adaptado tem requisitos novos, confirmados, e a lista do que falta",
            bool(prontos),
            f"prontos: {prontos}",
        ),
        Checagem("nenhum prato que exige o que ela não tem ficou com lista", not indevidos, f"com lista: {indevidos}"),
    )


CENARIO = Cenario(
    nome="checklist-f4",
    limite_de_turnos=LIMITE_DE_TURNOS,
    proxima_fala=simulada(FICHA, ABERTURA, forcadas=(FalaForcada(PEDIDO_DA_LISTA, _viu_as_primeiras_receitas),)),
    conferir=conferir,
    estado_inicial=estado_inicial,
)

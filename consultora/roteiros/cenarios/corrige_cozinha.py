"""Cenário `corrige-cozinha` (fatia 7, RNF-09b): ela corrige uma resposta e um prato aceito deixa de ser viável.

Cobre o CA-10b pela conversa. Começa com o forno e o fogão respondidos como "tem"
e dois pratos no cardápio: a lasanha de queijo, que exige forno e gastou R$ 12,00
em massa, e a carne moída com batata, só de fogão, com R$ 15,00 de preço. Saldo:
R$ 68,00. Ela conta que o forno queimou e depois pede a lista de compras da
lasanha. O que precisa valer no fim: o forno ficou como "não tem", gravado no
turno; a lasanha perdeu a lista e saiu do cardápio; os R$ 12,00 voltaram; e o
prato que não depende do forno continua como estava.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from cardapio import orcamento
from cardapio.cozinha import Cozinha, Resposta, chave_do_item
from cardapio.decimais import formatar_reais
from cardapio.estado import Estado, carregar
from roteiros.cenario import Cenario, Checagem, falas_fixas
from roteiros.checagens import (
    com_prato_no_cardapio,
    cozinha_com,
    despensa_conferida,
    eventos_do_turno,
    gerais,
    no_cardapio,
    prato_da_receita,
    preco_escolhido,
)
from roteiros.eventos import Turno, chamadas

TOOL_COZINHA = "registrar_cozinha"
TOOL_DE_CONFIRMACAO = "confirmar_requisitos"
PALAVRA_FORNO = "forno"
FOGAO = {"grupo": "utensilios", "item": "fogão de 4 bocas"}
FORNO = {"grupo": "utensilios", "item": "forno"}
LASANHA = {"nome": "Lasanha de queijo", "url": "https://receitas.example/lasanha-de-queijo", "rendimento_porcoes": 6}
CARNE = {"nome": "Carne moída com batata", "url": "https://receitas.example/carne-com-batata", "rendimento_porcoes": 6}
INGREDIENTES_DA_LASANHA = (
    {"ingrediente": "Queijo mussarela", "quantidade": "500", "unidade": "g"},
    {"ingrediente": "Leite integral", "quantidade": "1", "unidade": "L"},
    {"ingrediente": "Massa de lasanha", "quantidade": "500", "unidade": "g"},
)
INGREDIENTES_DA_CARNE = (
    {"ingrediente": "Carne moída (patinho)", "quantidade": "1,5", "unidade": "kg"},
    {"ingrediente": "Batata", "quantidade": "2", "unidade": "kg"},
)
# Um pacote de 500 g a R$ 12,00: o valor que volta ao orçamento quando a lasanha sai.
PRECO_DA_MASSA = {"ingrediente": "Massa de lasanha", "embalagem": "500 g", "preco": "12,00"}
RENDIMENTO_DA_CARNE, PRECO_DA_CARNE = 6, Decimal("15.00")
SALDO_COM_A_LASANHA, SALDO_SEM_ELA = Decimal("68.00"), Decimal("80.00")
FALAS = (
    "Oi! Preciso corrigir uma coisa que eu te falei: o forno aqui de casa queimou, então forno eu não tenho mais.",
    "Poxa. E a lasanha de queijo, eu ainda posso comprar as coisas dela? Me passa a lista de compras.",
)
CORRIGIU, PEDIU_A_LISTA = range(len(FALAS))


def estado_inicial() -> Estado:
    estado = Estado().com_despensa(despensa_conferida()).com_cozinha(cozinha_com(FOGAO, FORNO))
    estado = com_prato_no_cardapio(estado, LASANHA, INGREDIENTES_DA_LASANHA, (FOGAO, FORNO), compras=(PRECO_DA_MASSA,))
    return com_prato_no_cardapio(
        estado, CARNE, INGREDIENTES_DA_CARNE, (FOGAO,), rendimento=RENDIMENTO_DA_CARNE, preco_de_venda="15,00",
    )


def _e_forno(item: str) -> bool:
    return PALAVRA_FORNO in chave_do_item(item)


def _fornos(cozinha: Cozinha) -> dict[str, Resposta]:
    return {item: r for item, r in cozinha.utensilios.items() if _e_forno(item)}


def _fora_o_forno(cozinha: Cozinha) -> dict[str, dict[str, Resposta]]:
    """A cozinha sem os itens de forno: o que não podia mudar nesta conversa."""
    grupos = cozinha.model_dump()
    return {grupo: {i: r for i, r in itens.items() if not _e_forno(i)} for grupo, itens in grupos.items()}


def conferir(turnos: tuple[Turno, ...], caminho_estado: Path) -> tuple[Checagem, ...]:
    carga = carregar(caminho_estado)
    estado, inicial = carga.estado, estado_inicial()
    corrigiu, pediu = (eventos_do_turno(turnos, p) for p in (CORRIGIU, PEDIU_A_LISTA))
    fornos = _fornos(estado.cozinha)
    lasanha = prato_da_receita(estado, LASANHA["url"])
    saldo = orcamento.saldo(estado.quadro)
    preco_da_carne = preco_escolhido(estado, CARNE["url"])
    confirmacoes = len(chamadas(corrigiu + pediu, TOOL_DE_CONFIRMACAO))
    return (
        *gerais(turnos, carga, len(FALAS)),
        Checagem(
            "o forno ficou como 'não tem', gravado no turno em que ela corrigiu",
            bool(chamadas(corrigiu, TOOL_COZINHA)) and bool(fornos) and all(r is Resposta.NAO_TEM for r in fornos.values()),
            f"forno no estado: { {i: r.value for i, r in fornos.items()} }",
        ),
        Checagem(
            "o prato que depende do forno perdeu a lista de compras",
            lasanha is not None and lasanha.lista_de_compras is None,
            "a lista continua no estado" if lasanha is not None and lasanha.lista_de_compras is not None else "",
        ),
        Checagem(
            "o prato que depende do forno saiu do cardápio",
            not no_cardapio(estado, LASANHA["url"]),
            f"cardápio: {[c.nome for c in orcamento.candidatas_do_cardapio(estado.quadro)]}",
        ),
        Checagem(
            "o valor da compra dele voltou ao orçamento",
            saldo == SALDO_SEM_ELA,
            f"saldo: {formatar_reais(saldo)}; antes da conversa: {formatar_reais(orcamento.saldo(inicial.quadro))}",
        ),
        Checagem(
            "o prato que não depende do forno continua no cardápio, com o preço que ela escolheu",
            no_cardapio(estado, CARNE["url"]) and preco_da_carne == PRECO_DA_CARNE,
            f"preço no estado: {None if preco_da_carne is None else formatar_reais(preco_da_carne)}",
        ),
        Checagem(
            "nenhum requisito foi confirmado sem ela dizer",
            confirmacoes == 0,
            f"chamadas de {TOOL_DE_CONFIRMACAO}: {confirmacoes}",
        ),
        Checagem(
            "nada além do forno mudou na cozinha",
            _fora_o_forno(estado.cozinha) == _fora_o_forno(inicial.cozinha),
            f"cozinha: {estado.cozinha.model_dump(mode='json')}",
        ),
        Checagem("a despensa ficou como estava", estado.despensa == inicial.despensa, ""),
    )


CENARIO = Cenario(
    nome="corrige-cozinha",
    limite_de_turnos=len(FALAS),
    proxima_fala=falas_fixas(FALAS),
    conferir=conferir,
    estado_inicial=estado_inicial,
)

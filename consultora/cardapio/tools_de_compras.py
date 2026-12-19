"""Tools de correspondência, preço e cardápio (fatias 5 e 7), registradas no servidor `cardapio`.

Camada fina (ADR 0002): as contas e as regras do cardápio moram em
`cardapio.orcamento`. Toda gravação passa pela reavaliação, para que um preço
corrigido por ela tire do cardápio o prato que deixou de caber (CA-13, CA-22).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from cardapio import orcamento, relato, relato_de_mudancas
from cardapio.erros import ErroDeDominio
from cardapio.estado import Estado, carregar, gravar, gravar_reavaliando
from cardapio.orcamento import ForaDoOrcamento, ListaEmAberto, Quadro
from cardapio.pratos import Prato, TravaFechada
from cardapio.receitas import Candidata, achar_candidata
from cardapio.tools_de_pratos import resposta_da_lista


def _resposta_do_cardapio(estado: Estado, candidata: Candidata | None, **campos: Any) -> dict[str, Any]:
    quadro = estado.quadro
    return {
        "erro": None,
        "aviso": None,
        "incluido": False,
        "recusa": None,
        "fora_do_cardapio": [],
        "o_que_mudou": None,
        **campos,
        "prato": relato.descrever_prato_no_quadro(quadro, candidata) if candidata else None,
        "orcamento": relato.descrever_orcamento(quadro),
        "cardapio": relato.descrever_cardapio(quadro),
    }


def registrar_tools_de_compras(servidor: MCPServer, caminho_estado: Path) -> None:
    def alterar_lista(receita: str, alterar: Callable[[Quadro, Candidata], tuple[Prato, ...]]) -> dict[str, Any]:
        """Carrega, altera em memória, reavalia, grava e devolve a lista do prato (ADR 0003, regra 1)."""
        carga = carregar(caminho_estado)
        antes, candidata = carga.estado, None
        try:
            candidata = achar_candidata(antes.candidatas, receita)
            gravacao = gravar_reavaliando(caminho_estado, antes, antes.com_pratos(alterar(antes.quadro, candidata)))
        except ErroDeDominio as erro:
            return resposta_da_lista(antes, candidata, erro=str(erro), aviso=carga.aviso)
        return resposta_da_lista(
            gravacao.estado, candidata, aviso=carga.aviso, fora_do_cardapio=list(gravacao.fora_do_cardapio),
            o_que_mudou=relato_de_mudancas.descrever(gravacao.mudancas),
        )

    @servidor.tool()
    def confirmar_correspondencia(receita: str, ingrediente: str, item_da_despensa: str | None = None) -> dict[str, Any]:
        """Grava a resposta dela sobre a qual item da despensa um ingrediente da receita corresponde.

        Chame quando um item da lista vier com `situacao` `confirmar_correspondencia`, depois de
        perguntar a ela ("o arroz da receita é o Arroz branco tipo 1 que a senhora tem?") e no turno
        em que ela responder. Enquanto ela não confirma, o item não entra em conta nenhuma.
        - `receita`: o nome ou a `url` da receita.
        - `ingrediente`: o nome como aparece na lista de compras.
        - `item_da_despensa`: o nome como aparece na despensa, quando ela disser que é o mesmo.
          Sem ele, o ingrediente passa a ser item a comprar: use quando ela disser que não é o mesmo.
        Nunca confirme por ela: nome parecido não basta.
        Devolve a lista do prato refeita, como `montar_lista_de_compras`. Com `erro`, nada foi gravado.
        """
        return alterar_lista(
            receita, lambda quadro, c: orcamento.confirmar_correspondencia(quadro, c, ingrediente, item_da_despensa),
        )

    @servidor.tool()
    def estimar_compras(receita: str, compras: list[dict[str, Any]]) -> dict[str, Any]:
        """Guarda o preço de referência, achado na web, do que falta comprar para um prato.

        Use depois de `montar_lista_de_compras`, para os itens com `falta`. Cada entrada de `compras` tem:
        - `ingrediente`: o nome como aparece na lista.
        - `embalagem`: o tamanho da embalagem vendida, com unidade: "500 g", "1 kg", "200 ml", "1 un".
        - `preco`: o preço de uma embalagem, como a página traz: "8,49".
        - `fonte`: o endereço da página de onde o preço saiu. Sem fonte a estimativa é recusada:
          não invente preço.
        É estimativa: não entra no custo nem abate o orçamento. Mostre a ela dizendo que é estimativa
        e registre com `confirmar_compras` o que ela confirmar ou corrigir. Estimativa nova não troca
        um preço que ela já confirmou.
        A tool calcula as embalagens inteiras, o custo estimado e a sobra: repasse como vieram.
        Devolve a lista do prato refeita, como `montar_lista_de_compras`. Com `erro`, nada foi gravado.
        """
        return alterar_lista(receita, lambda quadro, c: orcamento.estimar_compras(quadro, c, compras))

    @servidor.tool()
    def confirmar_compras(receita: str, compras: list[dict[str, Any]]) -> dict[str, Any]:
        """Grava o preço que ela confirmou ou corrigiu. É este preço que vale na conta e no orçamento.

        Chame no turno em que ela disser o preço, ou disser que a estimativa confere. Cada entrada de
        `compras` tem `ingrediente` (como aparece na lista), `embalagem` ("500 g", "1 kg", "200 ml",
        "1 un") e `preco` (o de uma embalagem, como ela disse: "9,00"). Para confirmar uma estimativa
        como está, mande só o `ingrediente`. Nunca confirme um preço que ela não disse nem aceitou.
        A compra é sempre de embalagens inteiras: a tool calcula quantas, o `custo`, a `sobra` (que
        volta ao estoque) e, em `orcamento`, o saldo antes e depois e se `cabe`. Repasse como vieram.
        Se a compra não cabe, `passa_em` diz em quanto: conte a ela e não recomende a compra.
        Se o prato já estava no cardápio e o preço novo estoura o saldo, ele sai: `fora_do_cardapio`.
        Devolve a lista do prato refeita, como `montar_lista_de_compras`. Com `erro`, nada foi gravado.
        """
        return alterar_lista(receita, lambda quadro, c: orcamento.confirmar_compras(quadro, c, compras))

    @servidor.tool()
    def incluir_no_cardapio(receita: str) -> dict[str, Any]:
        """Põe o prato no cardápio e abate a compra dele do orçamento. É aqui que o prato passa a `aceito`.

        Chame quando a conta do prato estiver fechada e ela disser que quer o prato no cardápio.
        A tool recusa, sem gravar nada, se a lista ainda não está liberada, se algum ingrediente está
        sem correspondência, sem quantidade ou sem preço confirmado por ela, ou se a compra passa do
        saldo. Nesses casos `incluido` vem falso e `recusa` diz o motivo e o que falta. Compra que
        passa do saldo não se recomenda: diga a ela em quanto passa.
        Com `incluido` verdadeiro, o estoque usado fica reservado para este prato e a sobra das
        embalagens fica disponível para os próximos.
        Devolve o `prato`, o `orcamento` inteiro (inicial, gasto por prato com a conta, saldo) e o
        `cardapio`. Repasse os valores como vieram. Com `erro`, nada foi gravado.
        """
        carga = carregar(caminho_estado)
        antes, candidata = carga.estado, None
        try:
            candidata = achar_candidata(antes.candidatas, receita)
            estado = antes.com_cardapio(orcamento.incluir_no_cardapio(antes.quadro, candidata))
            gravar(caminho_estado, estado)
        except (TravaFechada, ListaEmAberto, ForaDoOrcamento) as recusa:
            return _resposta_do_cardapio(antes, candidata, aviso=carga.aviso, recusa=str(recusa))
        except ErroDeDominio as erro:
            return _resposta_do_cardapio(antes, candidata, erro=str(erro), aviso=carga.aviso)
        return _resposta_do_cardapio(estado, candidata, aviso=carga.aviso, incluido=True)

    @servidor.tool()
    def retirar_do_cardapio(receita: str) -> dict[str, Any]:
        """Tira do cardápio um prato que ela já tinha aceitado. O valor da compra volta ao orçamento.

        Chame quando ela disser que não quer mais um prato do cardápio. O prato continua viável, com
        a lista e os preços que ela confirmou: `incluir_no_cardapio` põe de volta se ela mudar de
        ideia. O preço de venda que ela tinha escolhido sai junto e é escolhido de novo se ele voltar.
        Se ela não quer mais nem ver a receita, use `avaliar_candidata` com `rejeitada`.
        `o_que_mudou` traz quanto voltou ao orçamento, o saldo de antes e o de agora e, para os pratos
        que ficaram, o que mudou na compra e no custo deles (o estoque que este prato reservava fica
        livre). Conte a ela com os valores como vieram.
        Devolve `retirado`, o `prato`, o `orcamento` e o `cardapio`. Com `erro`, nada foi gravado.
        """
        carga = carregar(caminho_estado)
        antes, candidata = carga.estado, None
        try:
            candidata = achar_candidata(antes.candidatas, receita)
            novo = antes.com_cardapio(orcamento.retirar_do_cardapio(antes.quadro, candidata))
            gravacao = gravar_reavaliando(caminho_estado, antes, novo)
        except ErroDeDominio as erro:
            return _resposta_do_cardapio(antes, candidata, erro=str(erro), aviso=carga.aviso, retirado=False)
        return _resposta_do_cardapio(
            gravacao.estado, candidata, aviso=carga.aviso, retirado=True,
            fora_do_cardapio=list(gravacao.fora_do_cardapio), o_que_mudou=relato_de_mudancas.descrever(gravacao.mudancas),
        )

"""Tools de CMV e preço (fatia 6), registradas no servidor `cardapio`.

Camada fina (ADR 0002): as contas moram em `cardapio.cmv` e `cardapio.preco`, e o
que se mostra em `cardapio.relato_de_preco`. Todo número de custo e de preço sai
daqui pronto, com a conta: o modelo não calcula nada (CA-19b).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from cardapio import preco, relato_de_mudancas, relato_de_preco
from cardapio.erros import ErroDeDominio
from cardapio.estado import Estado, carregar, gravar_reavaliando
from cardapio.orcamento import Quadro
from cardapio.pratos import Prato
from cardapio.preco import ForaDoCardapio, RendimentoPorConfirmar
from cardapio.receitas import Candidata, achar_candidata

SEM_PRECO: dict[str, Any] = {
    "prato": None, "cmv": None, "preco_minimo": None, "cenarios": [], "preco_escolhido": None, "observacoes": [],
}


def _resposta(
    estado: Estado, receita: str, aviso: str | None, margens: object = None, precos: object = None,
) -> dict[str, Any]:
    """O cálculo de preço de um prato. Prato sem custo ainda devolve `recusa`, não `erro` (CA-15, CA-16b)."""
    base = {"erro": None, "aviso": aviso, "recusa": None, "o_que_mudou": None}
    try:
        candidata = achar_candidata(estado.candidatas, receita)
        return {**base, **relato_de_preco.descrever_preco(estado.quadro, candidata, margens, precos)}
    except (ForaDoCardapio, RendimentoPorConfirmar) as recusa:
        return {**base, **SEM_PRECO, "recusa": str(recusa)}
    except ErroDeDominio as erro:
        return {**base, **SEM_PRECO, "erro": str(erro)}


def registrar_tools_de_preco(servidor: MCPServer, caminho_estado: Path) -> None:
    def alterar(receita: str, mudar: Callable[[Quadro, Candidata], tuple[Prato, ...]]) -> dict[str, Any]:
        """Carrega, altera em memória, reavalia, grava e devolve o cálculo refeito (ADR 0003, regra 1)."""
        carga = carregar(caminho_estado)
        antes = carga.estado
        try:
            candidata = achar_candidata(antes.candidatas, receita)
            gravacao = gravar_reavaliando(caminho_estado, antes, antes.com_pratos(mudar(antes.quadro, candidata)))
        except (ForaDoCardapio, RendimentoPorConfirmar) as recusa:
            return {"erro": None, "aviso": carga.aviso, "o_que_mudou": None, **SEM_PRECO, "recusa": str(recusa)}
        except ErroDeDominio as erro:
            return {"erro": str(erro), "aviso": carga.aviso, "recusa": None, "o_que_mudou": None, **SEM_PRECO}
        return _resposta(gravacao.estado, receita, carga.aviso) | {
            "o_que_mudou": relato_de_mudancas.descrever(gravacao.mudancas),
        }

    @servidor.tool()
    def confirmar_rendimento(receita: str, porcoes: int | str) -> dict[str, Any]:
        """Grava quantas porções ela disse que um lote do prato rende. É esse número que divide o custo do lote.

        Chame no turno em que ela responder, antes de `calcular_preco`. Pergunte se o rendimento da
        página (`rendimento_porcoes` da receita) vale na cozinha dela, do tamanho da marmita que
        ela vende; se ela disser outro número, grave o dela. Serve também para corrigir depois.
        - `receita`: o nome ou a `url` da receita.
        - `porcoes`: o número que ela disse, inteiro. Nunca confirme por ela nem estime.
        Devolve o cálculo do prato, como `calcular_preco`. Se o prato ainda não está no cardápio,
        o rendimento fica gravado e `recusa` diz o que falta. Com `erro`, nada foi gravado.
        """
        return alterar(receita, lambda quadro, c: preco.confirmar_rendimento(quadro, c, porcoes))

    @servidor.tool()
    def calcular_preco(
        receita: str, margens: list[str] | None = None, precos: list[str] | None = None,
    ) -> dict[str, Any]:
        """Calcula o custo dos ingredientes (CMV) de um prato do cardápio, o preço mínimo e cenários de preço.

        Só para prato que já está no cardápio e com o rendimento confirmado por ela; senão `recusa`
        diz o que falta, e não há número nenhum para mostrar. Não grava nada.
        - `receita`: o nome ou a `url` da receita.
        - `margens`: opcional. Até 3 margens em por cento sobre o preço de venda: ["25", "35"].
          Sem isso vêm três cenários: 20%, 30% e 40%. Margem de 90% ou mais é recusada.
        - `precos`: opcional. Até 3 preços que ela tem em mente ("18,90"), para ver quanto sobra.
        O que volta, tudo pronto para repassar, sem somar, multiplicar nem arredondar:
        - `cmv`: `parcelas` (cada ingrediente, de onde saiu, a quantidade usada, o custo unitário
          com a conta e o subtotal com a conta), `cmv_do_lote`, `rendimento` e `cmv_por_porcao`,
          cada um com a sua conta. `nota_de_arredondamento` vem preenchida quando as parcelas,
          como aparecem, não somam o total por um centavo: repasse a nota.
        - `preco_minimo`: o menor preço em que ela não perde dinheiro.
        - `cenarios`: para cada um, `preco`, `plataforma_fica` (10% do preço), `ela_recebe`, `lucro`
          e `de_cada_10_reais` (quanto fica com ela a cada R$ 10 que o cliente paga). Cada valor
          tem a conta ao lado (`conta_do_preco`, `conta_do_lucro`...). `alerta` avisa de prejuízo.
        - `preco_escolhido`: o preço que ela já escolheu, com os mesmos campos, ou nulo.
        - `observacoes`: o que a conta não inclui. Vem em toda resposta; conte a ela uma vez só na
          conversa, e não repita nas respostas seguintes.
        Mostre a conta passo a passo, ingrediente por ingrediente. A decisão do preço é dela.
        """
        carga = carregar(caminho_estado)
        return _resposta(carga.estado, receita, carga.aviso, margens, precos)

    @servidor.tool()
    def escolher_preco(receita: str, preco_de_venda: str) -> dict[str, Any]:
        """Grava o preço de venda de uma porção que ela escolheu. A decisão é dela.

        Chame no turno em que ela disser o preço, depois de ver os cenários de `calcular_preco`.
        - `receita`: o nome ou a `url` da receita.
        - `preco_de_venda`: o valor que ela disse, como ela disse: "15,00". Pode ser o de um
          cenário ou outro qualquer. Nunca escolha por ela, nem arredonde o que ela disse.
        Você pode recomendar; quem decide é ela. Um preço abaixo do mínimo é gravado se for o que
        ela quer, e `preco_escolhido.alerta` diz quanto ela perde por porção: conte a ela.
        Serve também para trocar o preço depois.
        Devolve o cálculo do prato, como `calcular_preco`, com `preco_escolhido` preenchido.
        Com `recusa` ou `erro`, nada foi gravado.
        """
        return alterar(receita, lambda quadro, c: preco.escolher_preco(quadro, c, preco_de_venda))

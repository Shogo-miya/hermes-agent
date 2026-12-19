"""Tools de requisitos do prato e da lista de compras (fatias 4 e 5), registradas no servidor `cardapio`.

Camada fina, como o resto do servidor (ADR 0002): acha a receita, chama o núcleo
e devolve JSON. A trava do CA-09 mora em `cardapio.pratos` e as contas em
`cardapio.orcamento`; aqui elas só viram resposta.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from cardapio import orcamento, relato, relato_de_mudancas
from cardapio import pratos as nucleo
from cardapio.erros import EntradaInvalida, ErroDeDominio
from cardapio.estado import Estado, carregar, gravar_reavaliando
from cardapio.pratos import Prato, TravaFechada, avaliar_trava, prato_de
from cardapio.receitas import Candidata, achar_candidata

SEM_LISTA: dict[str, Any] = {"itens": [], "orcamento": None, "no_cardapio": False, "proximo_passo": None}


def resposta_da_lista(estado: Estado, candidata: Candidata | None, **campos: Any) -> dict[str, Any]:
    """A lista de um prato como as tools devolvem. Com a trava fechada não sai item nem conta (CA-09b)."""
    quadro = estado.quadro
    trava = avaliar_trava(prato_de(estado.pratos, candidata), candidata, estado.cozinha) if candidata else None
    liberada = trava is not None and trava.liberada
    return {
        "erro": None,
        "aviso": None,
        "liberada": liberada,
        "recusa": None if liberada or trava is None else " ".join(trava.motivos),
        "falta_perguntar": [r.model_dump() for r in (trava.falta_perguntar if trava else ())],
        "impeditivos": [r.model_dump() for r in (trava.impeditivos if trava else ())],
        **(relato.descrever_lista(quadro, candidata) if liberada and candidata else SEM_LISTA),
        "observacoes": [],
        "fora_do_cardapio": [],
        "o_que_mudou": None,
        "prato": relato.descrever_prato_no_quadro(quadro, candidata) if candidata else None,
        **campos,
    }


def registrar_tools_de_pratos(servidor: MCPServer, caminho_estado: Path) -> None:
    def alterar_prato(receita: str, alterar: Callable[[Estado, Candidata], tuple[Prato, ...]]) -> dict[str, Any]:
        """Carrega, altera em memória, reavalia, grava e devolve o prato (ADR 0003, regra 1)."""
        carga = carregar(caminho_estado)
        antes = carga.estado
        try:
            candidata = achar_candidata(antes.candidatas, receita)
            gravacao = gravar_reavaliando(caminho_estado, antes, antes.com_pratos(alterar(antes, candidata)))
        except ErroDeDominio as erro:
            return {"erro": str(erro), "aviso": carga.aviso, "prato": None, "fora_do_cardapio": [], "o_que_mudou": None}
        return {
            "erro": None,
            "aviso": carga.aviso,
            "prato": relato.descrever_prato_no_quadro(gravacao.estado.quadro, candidata),
            "fora_do_cardapio": list(gravacao.fora_do_cardapio),
            "o_que_mudou": relato_de_mudancas.descrever(gravacao.mudancas),
        }

    @servidor.tool()
    def registrar_requisitos(receita: str, requisitos: list[dict[str, Any]], adaptacao: str | None = None) -> dict[str, Any]:
        """Grava o que um prato exige da cozinha dela, tirado do modo de preparo da receita.

        Chame depois de ler a página da receita, antes de perguntar qualquer coisa sobre o prato.
        - `receita`: o nome ou a `url` da receita, como está em `candidatas`.
        - `requisitos`: tudo o que o modo de preparo exige, uma entrada por item, com `grupo` e `item`:
          `utensilios` (forno, fogão e quantas bocas ficam ocupadas, panela de pressão, liquidificador,
          batedeira, assadeira, frigideira grande), `tecnicas` (toda técnica que a receita cita pelo
          nome: massa fresca, béchamel, ponto de calda, selar a carne), `gas_energia` (quanto tempo de
          fogo ou de forno) e `geladeira_tempo` (espaço para guardar o lote, tempo de preparo, descanso
          ou marinada). Todo equipamento e toda técnica citados viram requisito, menos o básico de
          qualquer cozinha (faca, tábua, panela comum, picar, refogar). Forno sempre entra quando a
          receita assa, gratina ou vai ao forno.
        - `item`: nome curto, uma coisa por requisito. Se o item já existe na cozinha dela
          (`consultar_estado`), use o mesmo nome.
          O requisito não leva resposta: é o que o prato exige, não o que ela tem.
        - `adaptacao`: só quando o prato foi combinado com ela de outro jeito que o da página
          ("na frigideira, em vez do forno"). Os requisitos passam a ser os da versão adaptada.
        Registrar de novo troca os requisitos, desfaz a confirmação dela e retira a lista de compras,
        com os preços: a versão nova começa do zero. Se o prato estava no cardápio, ele sai e o valor
        volta ao orçamento: `fora_do_cardapio` traz o nome dele, avise a ela.
        Devolve o `prato` com `falta_perguntar` (pergunte só isso a ela), `impeditivos` (o que ela
        já disse que não tem: proponha adaptar ou descartar) e `proximo_passo`. Com `erro`, nada foi gravado.
        """
        return alterar_prato(
            receita, lambda e, c: nucleo.registrar_requisitos(e.pratos, c, e.cozinha, requisitos, adaptacao),
        )

    @servidor.tool()
    def confirmar_requisitos(receita: str) -> dict[str, Any]:
        """Registra que ela ouviu os requisitos do prato e disse que conferem.

        Antes de chamar, leia para ela, em palavras simples, tudo o que o prato exige
        ("pra esse prato precisa de forno e de saber fazer molho branco, confere?") e espere a resposta.
        Chame só depois de ela dizer que sim, no turno em que ela disser. Nunca no mesmo turno em que
        os requisitos foram registrados: ela ainda não ouviu a lista.
        Se ela lembrar de algo que falta ou disser que não é bem assim, refaça com `registrar_requisitos`.
        Devolve o `prato` como ficou. Com `erro`, nada foi gravado.
        """
        return alterar_prato(receita, lambda e, c: nucleo.confirmar_requisitos(e.pratos, c))

    @servidor.tool()
    def descartar_prato(receita: str, motivo: str) -> dict[str, Any]:
        """Tira um prato do caminho quando a cozinha dela não dá conta e ela não quer adaptar.

        A decisão é dela: proponha a adaptação antes, e descarte quando ela disser que prefere deixar
        o prato de lado. `motivo`: em poucas palavras ("não tem forno e não quer fazer na frigideira").
        Prato descartado não tem lista de compras nem fica no cardápio: o valor dele volta ao orçamento
        e `fora_do_cardapio` traz o nome dele. Se ela mudar de ideia, levante os requisitos de novo.
        Devolve o `prato` como ficou. Com `erro`, nada foi gravado.
        """
        return alterar_prato(receita, lambda e, c: nucleo.descartar_prato(e.pratos, c, motivo))

    @servidor.tool()
    def montar_lista_de_compras(receita: str, ingredientes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Diz se a lista de compras de um prato já pode sair e, se puder, o que falta comprar e quanto custa.

        É esta tool que decide: chame sempre que ela pedir a lista ou perguntar o que precisa comprar,
        e nunca responda isso por conta própria. A lista só sai quando ela quer o prato, os requisitos
        foram levantados e confirmados por ela, e todos têm resposta "tem" na cozinha.
        - `receita`: o nome ou a `url` da receita.
        - `ingredientes`: os ingredientes da receita, para um lote, como a página traz. Cada entrada tem
          `ingrediente` (o nome da receita), `quantidade` (número) e `unidade`: `kg`, `g`, `L`, `ml`, `un`
          ou a medida caseira como a receita escreve ("xícara", "colher de sopa", "dente", "a gosto", esta
          sem quantidade). Não converta medida caseira: a conversão é feita aqui, pela tabela.
          `item_da_despensa`: só quando o ingrediente da receita tem na despensa um nome diferente
          ("Arroz" e "Arroz branco tipo 1"); é a sua proposta, e só vale depois de ela confirmar.
        Com `liberada` falso, `recusa` explica o motivo, `falta_perguntar` traz o que perguntar a ela e
        `impeditivos` o que ela não tem. Nesse caso não fale de compras nem de preço: explique que antes
        é preciso confirmar que ela consegue fazer o prato, e faça as perguntas que faltam.
        Com `liberada` verdadeiro, `itens` traz, por ingrediente: `necessario` (como a receita pede),
        `necessario_na_base` e `conversao` (a conta da medida caseira: é aproximação, diga isso a ela),
        `em_estoque` (o que sobra na despensa depois dos pratos que já estão no cardápio), `falta`,
        `situacao` e `compra` (embalagens inteiras, preço, `conta` e `sobra`). `orcamento` traz o custo
        do que ela já confirmou, o saldo antes e depois, e `cabe`. Repasse os valores como vieram: não
        some, não multiplique, não arredonde. `proximo_passo` diz o que falta; siga-o.
        `observacoes` traz o que não deu para aproveitar da sua entrada. `fora_do_cardapio` traz o prato
        que saiu do cardápio porque a lista nova deixou de fechar: avise a ela.
        Sem `ingredientes`, devolve a lista já guardada. Com `erro`, nada foi gravado.
        """
        carga = carregar(caminho_estado)
        antes, candidata = carga.estado, None
        try:
            candidata = achar_candidata(antes.candidatas, receita)
            if ingredientes is None:
                _exigir_lista_guardada(antes, candidata)
                return resposta_da_lista(antes, candidata, aviso=carga.aviso)
            pratos, avisos = orcamento.montar_lista(antes.quadro, candidata, ingredientes)
            gravacao = gravar_reavaliando(caminho_estado, antes, antes.com_pratos(pratos))
        except TravaFechada:
            return resposta_da_lista(antes, candidata, aviso=carga.aviso)
        except ErroDeDominio as erro:
            return resposta_da_lista(antes, candidata, erro=str(erro), aviso=carga.aviso)
        return resposta_da_lista(
            gravacao.estado, candidata, aviso=carga.aviso,
            observacoes=list(avisos), fora_do_cardapio=list(gravacao.fora_do_cardapio),
            o_que_mudou=relato_de_mudancas.descrever(gravacao.mudancas),
        )


def _exigir_lista_guardada(estado: Estado, candidata: Candidata) -> None:
    """Com a trava aberta e nenhuma lista guardada, não há o que devolver: faltam os ingredientes."""
    prato = prato_de(estado.pratos, candidata)
    liberada = avaliar_trava(prato, candidata, estado.cozinha).liberada
    if liberada and (prato is None or prato.lista_de_compras is None):
        raise EntradaInvalida(
            "A lista está liberada, mas faltam os ingredientes da receita. Mande em `ingredientes` "
            "o que a página pede para um lote."
        )

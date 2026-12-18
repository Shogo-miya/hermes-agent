"""Tools de requisitos do prato e da lista de compras (fatia 4), registradas no servidor `cardapio`.

Camada fina, como o resto do servidor (ADR 0002): acha a receita, chama o núcleo
e devolve JSON. A trava do CA-09 mora em `cardapio.pratos`; aqui ela só vira resposta.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from cardapio import pratos as nucleo
from cardapio.compras import comparar_com_a_despensa, interpretar_ingredientes
from cardapio.erros import EntradaInvalida, ErroDeDominio
from cardapio.estado import Estado, carregar, gravar
from cardapio.pratos import Prato, Trava, TravaFechada, avaliar_trava, descrever_prato, prato_de
from cardapio.receitas import Candidata, achar_candidata

SEM_PRECO = (
    "Esta lista ainda não tem preço. Não diga quanto custa o que falta nem se cabe no orçamento: "
    "essa conta ainda não existe."
)


def _descrever(estado: Estado, candidata: Candidata) -> dict[str, Any] | None:
    prato = prato_de(estado.pratos, candidata)
    return None if prato is None else descrever_prato(prato, candidata, estado.cozinha)


def _resposta_da_lista(estado: Estado, candidata: Candidata | None, trava: Trava | None, **campos: Any) -> dict[str, Any]:
    prato = prato_de(estado.pratos, candidata) if candidata else None
    lista = prato.lista_de_compras if prato and prato.lista_de_compras is not None else ()
    liberada = trava is not None and trava.liberada
    return {
        "erro": None,
        "aviso": None,
        "liberada": liberada,
        "recusa": None if liberada or trava is None else " ".join(trava.motivos),
        "falta_perguntar": [r.model_dump() for r in (trava.falta_perguntar if trava else ())],
        "impeditivos": [r.model_dump() for r in (trava.impeditivos if trava else ())],
        "itens": comparar_com_a_despensa(lista, estado.despensa) if liberada else [],
        "observacao": SEM_PRECO if liberada else None,
        "prato": _descrever(estado, candidata) if candidata else None,
        **campos,
    }


def registrar_tools_de_pratos(servidor: MCPServer, caminho_estado: Path) -> None:
    def alterar_prato(receita: str, alterar: Callable[[Estado, Candidata], tuple[Prato, ...]]) -> dict[str, Any]:
        """Carrega, altera em memória, grava e devolve o prato (ADR 0003, regra 1)."""
        carga = carregar(caminho_estado)
        try:
            candidata = achar_candidata(carga.estado.candidatas, receita)
            estado = carga.estado.com_pratos(alterar(carga.estado, candidata))
            gravar(caminho_estado, estado)
        except ErroDeDominio as erro:
            return {"erro": str(erro), "aviso": carga.aviso, "prato": None}
        return {"erro": None, "aviso": carga.aviso, "prato": _descrever(estado, candidata)}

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
        Registrar de novo troca os requisitos, desfaz a confirmação dela e retira a lista de compras:
        a versão nova começa do zero.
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
        Prato descartado não tem lista de compras. Se ela mudar de ideia, levante os requisitos de novo.
        Devolve o `prato` como ficou. Com `erro`, nada foi gravado.
        """
        return alterar_prato(receita, lambda e, c: nucleo.descartar_prato(e.pratos, c, motivo))

    @servidor.tool()
    def montar_lista_de_compras(receita: str, ingredientes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Diz se a lista de compras de um prato já pode sair e, se puder, o que falta comprar.

        É esta tool que decide: chame sempre que ela pedir a lista ou perguntar o que precisa comprar,
        e nunca responda isso por conta própria. A lista só sai quando ela quer o prato, os requisitos
        foram levantados e confirmados por ela, e todos têm resposta "tem" na cozinha.
        - `receita`: o nome ou a `url` da receita.
        - `ingredientes`: os ingredientes da receita, para um lote, como a página traz. Cada entrada
          tem `ingrediente` (se ele existe na despensa, use o nome igual ao da despensa), `quantidade`
          (número) e `unidade`: `kg`, `g`, `L`, `ml` ou `un`. Medida caseira vai como a receita escreve
          ("xícara", "colher de sopa", "a gosto", esta sem quantidade): não converta para gramas.
        Com `liberada` falso, `recusa` explica o motivo, `falta_perguntar` traz o que perguntar a ela e
        `impeditivos` o que ela não tem. Nesse caso não fale de compras: explique que antes é preciso
        confirmar que ela consegue fazer o prato, e faça as perguntas que faltam.
        Com `liberada` verdadeiro, `itens` traz, por ingrediente, `necessario`, `em_estoque` e `falta`.
        Repasse como veio. Não há preço: não estime custo nem diga se cabe no orçamento.
        Sem `ingredientes`, devolve a lista já guardada. Com `erro`, nada foi gravado.
        """
        carga = carregar(caminho_estado)
        estado, candidata, trava = carga.estado, None, None
        try:
            candidata = achar_candidata(estado.candidatas, receita)
            prato = prato_de(estado.pratos, candidata)
            trava = avaliar_trava(prato, candidata, estado.cozinha)
            if trava.liberada and ingredientes is None and (prato is None or prato.lista_de_compras is None):
                raise EntradaInvalida(
                    "A lista está liberada, mas faltam os ingredientes da receita. Mande em `ingredientes` "
                    "o que a página pede para um lote."
                )
            if trava.liberada and ingredientes is not None:
                necessidades = interpretar_ingredientes(ingredientes)
                estado = estado.com_pratos(nucleo.com_lista_de_compras(estado.pratos, candidata, estado.cozinha, necessidades))
                gravar(caminho_estado, estado)
        except TravaFechada as recusa:
            trava = recusa.trava
        except ErroDeDominio as erro:
            return _resposta_da_lista(carga.estado, candidata, trava, erro=str(erro), aviso=carga.aviso, itens=[])
        return _resposta_da_lista(estado, candidata, trava, aviso=carga.aviso)

"""Servidor MCP `cardapio`: camada fina sobre o núcleo (ADR 0002).

Valida a entrada, chama o núcleo e devolve JSON. Nenhuma regra de negócio mora aqui.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from cardapio.cozinha import descrever_cozinha, descrever_registro, registrar_respostas
from cardapio.despensa import Despensa, corrigir_item, descrever_item, descrever_pendencias, montar_despensa
from cardapio.despensa import informar_embalagem as nucleo_informar_embalagem
from cardapio.erros import EntradaInvalida, ErroDeDominio, PlanilhaInvalida
from cardapio import relato, relato_de_mudancas, relato_de_preco
from cardapio.estado import Estado, carregar, gravar, gravar_reavaliando
from cardapio.planilha import ler_planilha
from cardapio.receitas import avaliar_candidata as nucleo_avaliar_candidata
from cardapio.receitas import descrever_candidata, o_que_evitar
from cardapio.receitas import registrar_candidatas as nucleo_registrar_candidatas
from cardapio.tools_de_compras import registrar_tools_de_compras
from cardapio.tools_de_encerramento import registrar_tools_de_encerramento
from cardapio.tools_de_preco import registrar_tools_de_preco
from cardapio.tools_de_pratos import registrar_tools_de_pratos

NOME_SERVIDOR = "cardapio"
VAR_ESTADO = "ESTADO_PATH"
VAR_DESPENSA = "DESPENSA_XLSX"
VAR_RESUMO = "RESUMO_DIR"
TOOL_LEITURA = "ler_despensa"
# O Hermes repassa `${VAR}` literal quando a variável não está definida (ADR 0002).
MARCADOR_NAO_RESOLVIDO = "${"


class ConfiguracaoInvalida(RuntimeError):
    pass


def caminho_do_estado(ambiente: dict[str, str]) -> Path:
    valor = ambiente.get(VAR_ESTADO, "").strip()
    if not valor or valor.startswith(MARCADOR_NAO_RESOLVIDO):
        raise ConfiguracaoInvalida(
            f"A variável {VAR_ESTADO} não está definida. Preencha-a no .env do HERMES_HOME "
            "com o caminho absoluto do arquivo de estado."
        )
    caminho = Path(valor)
    if not caminho.is_absolute():
        raise ConfiguracaoInvalida(f"{VAR_ESTADO} precisa ser um caminho absoluto; veio '{valor}'.")
    return caminho


def caminho_da_despensa(ambiente: dict[str, str]) -> Path | None:
    """Caminho padrão da planilha. Sem ele o servidor sobe e a tool pede o caminho a ela (RNF-08)."""
    valor = ambiente.get(VAR_DESPENSA, "").strip()
    if not valor or valor.startswith(MARCADOR_NAO_RESOLVIDO):
        return None
    return Path(valor)


def pasta_do_resumo(ambiente: dict[str, str], caminho_estado: Path) -> Path:
    """Onde o arquivo final do cardápio é gravado (CA-23b). Sem a variável, ao lado do arquivo de estado."""
    valor = ambiente.get(VAR_RESUMO, "").strip()
    if not valor or valor.startswith(MARCADOR_NAO_RESOLVIDO):
        return caminho_estado.parent
    pasta = Path(valor)
    if not pasta.is_absolute():
        raise ConfiguracaoInvalida(f"{VAR_RESUMO} precisa ser um caminho absoluto; veio '{valor}'.")
    return pasta


def _planilha_a_ler(indicada: str | None, padrao: Path | None) -> Path:
    if indicada and indicada.strip():
        caminho = Path(indicada.strip()).expanduser()
        if not caminho.is_absolute():
            raise PlanilhaInvalida(f"Preciso do caminho completo da planilha, desde a pasta inicial; veio '{indicada}'.")
        return caminho
    if padrao is None:
        raise PlanilhaInvalida("Não há caminho padrão da planilha configurado. Peça a ela o caminho completo do arquivo.")
    return padrao


def _resposta_da_despensa(despensa: Despensa | None, **campos: Any) -> dict[str, Any]:
    itens = despensa.itens if despensa else ()
    return {
        "erro": None,
        "aviso": None,
        "fora_do_cardapio": [],
        "o_que_mudou": None,
        **campos,
        "origem": despensa.origem if despensa else None,
        "itens": [descrever_item(item) for item in itens],
        "pendencias": [p for item in itens for p in descrever_pendencias(item)],
    }


def _resposta_do_item(despensa: Despensa | None, ingrediente: str, **campos: Any) -> dict[str, Any]:
    itens = despensa.itens if despensa else ()
    return {
        "erro": None,
        "aviso": None,
        "fora_do_cardapio": [],
        "o_que_mudou": None,
        **campos,
        "item": descrever_item(despensa.item(ingrediente)) if despensa else None,
        "pendencias": [p for item in itens for p in descrever_pendencias(item)],
    }


def _resposta_das_receitas(estado: Estado, **campos: Any) -> dict[str, Any]:
    return {
        "erro": None,
        "aviso": None,
        "listas_retiradas": [],
        "fora_do_cardapio": [],
        "o_que_mudou": None,
        **campos,
        "candidatas": [descrever_candidata(c) for c in estado.candidatas],
        "para_as_proximas_buscas": o_que_evitar(estado.candidatas, estado.cozinha),
    }


def criar_servidor(
    caminho_estado: Path, planilha_padrao: Path | None = None, pasta_do_resumo: Path | None = None,
) -> MCPServer:
    servidor = MCPServer(
        NOME_SERVIDOR,
        instructions="Contas e estado da consultora de cardápio da Dona Maria.",
    )

    def alterar_item(ingrediente: str, alterar: Callable[[Despensa], Despensa]) -> dict[str, Any]:
        """Carrega, altera em memória, reavalia, grava e devolve o item (ADR 0003, regra 1)."""
        carga = carregar(caminho_estado)
        antes = carga.estado
        try:
            if antes.despensa is None:
                raise EntradaInvalida(f"A despensa ainda não foi lida. Chame {TOOL_LEITURA} primeiro.")
            despensa = alterar(antes.despensa)
            gravacao = gravar_reavaliando(caminho_estado, antes, antes.com_despensa(despensa))
        except ErroDeDominio as erro:
            return _resposta_do_item(None, ingrediente, erro=str(erro), aviso=carga.aviso)
        return _resposta_do_item(
            despensa, ingrediente, aviso=carga.aviso, fora_do_cardapio=list(gravacao.fora_do_cardapio),
            o_que_mudou=relato_de_mudancas.descrever(gravacao.mudancas),
        )

    @servidor.tool()
    def consultar_estado() -> dict[str, Any]:
        """Devolve tudo o que já está registrado: cozinha, despensa, receitas, pratos e orçamento.

        Use no começo de cada conversa, para retomar de onde parou, e sempre que
        ela perguntar o que você já sabe. Item da cozinha que não aparece em
        `estado.cozinha` ainda não foi respondido: não trate como "tem". Nos
        quatro grupos, `tem` quer dizer que ela tem o equipamento, domina a
        técnica ou conta com aquela condição; `nao_tem`, que não.
        `estado.despensa` nulo quer dizer que a planilha ainda não foi lida; para
        ver a despensa com os custos, use `ler_despensa`.
        `estado.candidatas` são as receitas já mostradas a ela, cada uma com a `url` da
        fonte e a `situacao`: `apresentada` (ela ainda não respondeu), `aceita` (ela
        gostou e quer seguir; ainda falta conferir a cozinha e os ingredientes) ou
        `rejeitada`, com o `motivo_da_rejeicao`. Receita rejeitada não é oferecida de novo.
        `situacao_dos_pratos` traz, para cada receita que já teve os requisitos levantados, onde
        ela parou: `em_avaliacao` (com `falta_perguntar`, `impeditivos` e se ela já confirmou os
        requisitos), `viavel` (a cozinha dela dá conta; ainda não está no cardápio), `aceito`
        (está no cardápio, com a compra abatida do orçamento) ou `descartado`, e o `proximo_passo`.
        `cardapio` são os pratos aceitos, na ordem em que entraram. `orcamento` traz o valor
        inicial, o que cada prato do cardápio gastou, com a conta, e o `saldo`. `estoque` traz os
        ingredientes que mudaram em relação à despensa: o que está `comprometido` com o cardápio,
        o que foi `comprado` e o que continua `disponivel`. `precos` traz, para cada prato do
        cardápio, o custo dos ingredientes do lote e por porção, o preço mínimo, o preço que ela
        escolheu com o lucro por porção, e em `falta` o que ainda não foi feito (confirmar o
        rendimento, escolher o preço); a conta passo a passo sai de `calcular_preco`. Prato que sai
        do cardápio perde o preço escolhido. Todo valor em reais e toda quantidade saem daqui
        prontos: repasse como vieram, sem somar nem arredondar.
        Se `aviso` vier preenchido, conte a ela o que aconteceu.
        """
        carga = carregar(caminho_estado)
        estado, quadro = carga.estado, carga.estado.quadro
        return {
            "estado": estado.model_dump(mode="json"),
            "situacao_dos_pratos": relato.descrever_pratos(quadro),
            "cardapio": relato.descrever_cardapio(quadro),
            "orcamento": relato.descrever_orcamento(quadro),
            "estoque": relato.descrever_estoque(quadro),
            "precos": relato_de_preco.descrever_precos(quadro),
            "aviso": carga.aviso,
        }

    @servidor.tool()
    def ler_despensa(caminho: str | None = None, substituir: bool = False) -> dict[str, Any]:
        """Lê a planilha da despensa e devolve cada ingrediente com estoque, preço pago e custo unitário.

        Na primeira vez lê o arquivo e guarda a despensa. Depois devolve a
        despensa guardada, com o que ela já corrigiu, sem reler o arquivo.
        - `caminho`: só quando ela disser que a planilha está em outro lugar (caminho completo).
        - `substituir`: `true` apaga a despensa guardada e lê o arquivo de novo. Só a pedido dela.
        `itens[].conta` mostra de onde saiu o custo unitário; repasse os valores como vieram.
        `pendencias` lista o que precisa ser resolvido com ela, e como. Item com
        pendência não tem custo e não entra em nenhuma conta.
        `fora_do_cardapio` traz os pratos que saíram do cardápio porque a despensa relida não fecha
        mais a conta deles, e `o_que_mudou` o saldo e os custos de antes e de agora: avise a ela.
        Se `erro` vier preenchido, nada foi lido: conte a ela e siga o que a mensagem pede.
        """
        carga = carregar(caminho_estado)
        guardada = carga.estado.despensa
        if guardada is not None and not substituir:
            return _resposta_da_despensa(guardada, aviso=carga.aviso, ja_estava_registrada=True)
        try:
            despensa = montar_despensa(ler_planilha(_planilha_a_ler(caminho, planilha_padrao)))
            gravacao = gravar_reavaliando(caminho_estado, carga.estado, carga.estado.com_despensa(despensa))
        except ErroDeDominio as erro:
            return _resposta_da_despensa(None, erro=str(erro), aviso=carga.aviso, ja_estava_registrada=guardada is not None)
        return _resposta_da_despensa(
            despensa, aviso=carga.aviso, ja_estava_registrada=False, fora_do_cardapio=list(gravacao.fora_do_cardapio),
            o_que_mudou=relato_de_mudancas.descrever(gravacao.mudancas),
        )

    @servidor.tool()
    def informar_embalagem(ingrediente: str, tamanho: str | None = None, usa_por_unidade: bool = False) -> dict[str, Any]:
        """Registra a resposta dela sobre um ingrediente que está em `un`, sem peso nem volume.

        Passe só uma das duas respostas:
        - `tamanho`: o peso ou o volume de cada embalagem, como ela disse: "1 kg", "500 g", "400 ml".
        - `usa_por_unidade`: `true` quando ela usa o ingrediente contando unidades (ovo, por exemplo).
        Nunca preencha com um tamanho que ela não disse. `ingrediente` é o nome como aparece na despensa.
        Devolve o item atualizado, com a conta do custo, e as pendências que restam.
        `fora_do_cardapio`, aqui e em `corrigir_item_da_despensa`: os pratos que saíram do cardápio
        porque, com o valor novo, a conta deles não fecha mais. `o_que_mudou`: o saldo, o custo e o
        lucro dos pratos do cardápio, antes e depois da correção. Avise a ela.
        """
        return alterar_item(ingrediente, lambda d: nucleo_informar_embalagem(d, ingrediente, tamanho, usa_por_unidade))

    @servidor.tool()
    def corrigir_item_da_despensa(
        ingrediente: str, quantidade_em_estoque: str, quantidade_comprada: str, unidade: str, preco_pago: str,
    ) -> dict[str, Any]:
        """Troca os valores de um ingrediente pelos que ela informou, para resolver uma inconsistência da planilha.

        Todos os valores vêm dela, como ela disse:
        - `quantidade_em_estoque`: quanto ela tem hoje, por exemplo "2,5".
        - `quantidade_comprada` e `preco_pago`: quanto comprou e quanto pagou por essa compra, por exemplo "5" e "24,90".
        - `unidade`: a unidade das duas quantidades: "kg", "g", "L", "ml", "un" ou embalagem com tamanho, como "un 500g".
        A planilha dela não é alterada; a correção fica guardada na despensa.
        Devolve o item atualizado e as pendências que restam. Com `erro`, nada foi gravado.
        """
        return alterar_item(
            ingrediente,
            lambda d: corrigir_item(d, ingrediente, quantidade_em_estoque, quantidade_comprada, unidade, preco_pago),
        )

    @servidor.tool()
    def registrar_cozinha(respostas: list[dict[str, Any]]) -> dict[str, Any]:
        """Grava o que ela disse sobre a cozinha, ou corrige uma resposta que ela deu antes.

        Chame no mesmo turno em que ela contar, com todos os itens da fala de uma vez.
        Cada entrada de `respostas` tem três campos:
        - `grupo`: `utensilios` (utensílios e equipamentos: fogão e bocas, forno, panela de
          pressão, liquidificador), `tecnicas` (técnicas e habilidades: massa fresca, béchamel,
          ponto de carne), `gas_energia` (gás e energia) ou `geladeira_tempo` (espaço de
          geladeira e de freezer, tempo que ela tem por cozinhada).
        - `item`: o nome curto do equipamento, da técnica ou da condição, com o detalhe que ela
          deu: "fogão de 4 bocas", "até 2 horas de fogo por dia". Antes de criar um nome, veja
          em `consultar_estado` se o item já existe e use o mesmo.
        - `resposta`: `tem` (tem, domina, dá conta), `nao_tem` (não tem, não domina) ou
          `nao_respondido` (ela voltou atrás ou não sabe dizer; apaga a resposta).
        Registre só o que ela disse. Não deduza um item de outro: ter fogão não diz nada do forno.
        Devolve `registradas`, com a `resposta_anterior` de cada item (diferente de
        `nao_respondido` quando foi uma correção), a `cozinha` inteira como ficou e `pratos`:
        para cada prato em avaliação, o que ainda falta perguntar (`falta_perguntar`) e o que
        ela não tem (`impeditivos`). `listas_retiradas` traz os pratos que perderam a lista de
        compras por causa desta resposta, e `fora_do_cardapio` os que saíram do cardápio. Quando
        algo mudou nas contas, `o_que_mudou` traz quanto voltou ao orçamento, o saldo de antes e o de
        agora e o custo novo dos pratos que ficaram: conte a ela, com os valores como vieram.
        Com `erro`, nada foi gravado.
        """
        carga = carregar(caminho_estado)
        anterior = carga.estado
        try:
            cozinha, registros = registrar_respostas(anterior.cozinha, respostas)
            gravacao = gravar_reavaliando(caminho_estado, anterior, anterior.com_cozinha(cozinha))
        except ErroDeDominio as erro:
            return {
                "erro": str(erro), "aviso": carga.aviso, "registradas": [], "listas_retiradas": [], "fora_do_cardapio": [],
                "o_que_mudou": None,
                "cozinha": descrever_cozinha(anterior.cozinha),
                "pratos": relato.descrever_pratos(anterior.quadro),
            }
        return {
            "erro": None,
            "aviso": carga.aviso,
            "registradas": [descrever_registro(r) for r in registros],
            "listas_retiradas": list(gravacao.listas_retiradas),
            "fora_do_cardapio": list(gravacao.fora_do_cardapio),
            "o_que_mudou": relato_de_mudancas.descrever(gravacao.mudancas),
            "cozinha": descrever_cozinha(cozinha),
            "pratos": relato.descrever_pratos(gravacao.estado.quadro),
        }

    @servidor.tool()
    def registrar_candidatas(candidatas: list[dict[str, Any]]) -> dict[str, Any]:
        """Guarda as receitas que você vai mostrar a ela, cada uma com a página de onde veio.

        Chame antes de apresentar, com todas as receitas da vez, depois de ler a página de
        cada uma. Só apresente a ela o que voltar em `registradas`.
        Cada entrada de `candidatas` tem:
        - `nome`: o nome do prato, curto, como ela reconheceria.
        - `url`: o endereço da página da receita, o mesmo que você leu. Sem ele a receita é recusada.
        - `rendimento_porcoes`: quantas porções a página diz que rende, em número inteiro.
          Se a página não diz, não preencha: não estime.
        Não há campo de custo nem de compras: nesta etapa não se fala disso.
        Uma receita que ela já rejeitou é recusada, pela mesma página ou pelo mesmo nome, e o
        `erro` traz o motivo dela. Registrar de novo a mesma página só atualiza nome e rendimento.
        Devolve `registradas`, todas as `candidatas` com a situação de cada uma, e
        `para_as_proximas_buscas`: os motivos das rejeições e o que ela disse que a cozinha
        não tem. Com `erro`, nada foi gravado.
        """
        carga = carregar(caminho_estado)
        try:
            novas, registradas = nucleo_registrar_candidatas(carga.estado.candidatas, candidatas)
        except ErroDeDominio as erro:
            return _resposta_das_receitas(carga.estado, erro=str(erro), aviso=carga.aviso, registradas=[])
        estado = carga.estado.com_candidatas(novas)
        gravar(caminho_estado, estado)
        return _resposta_das_receitas(estado, aviso=carga.aviso, registradas=[descrever_candidata(c) for c in registradas])

    @servidor.tool()
    def avaliar_candidata(receita: str, decisao: str, motivo: str | None = None) -> dict[str, Any]:
        """Grava o que ela achou de uma receita mostrada, ou a mudança de ideia dela.

        Chame no mesmo turno em que ela responder, uma vez por receita.
        - `receita`: o nome ou a `url` da receita, como está em `candidatas`.
        - `decisao`: `aceita` (ela gostou e quer seguir com essa; ainda não é prato do cardápio,
          falta conferir a cozinha e os ingredientes), `rejeitada` (ela não quer) ou
          `apresentada` (ela voltou atrás ou ainda vai pensar).
        - `motivo`: só na rejeição, e obrigatório nela: o que ela disse, em poucas palavras
          ("dá trabalho demais", "não gosta de peixe"). Se ela não disse, pergunte antes.
        A decisão é dela: não aceite nem rejeite por conta própria.
        Devolve a `candidata` como ficou, a `situacao_anterior` e `para_as_proximas_buscas`,
        com os motivos das rejeições e o que a cozinha não tem. `listas_retiradas` traz o prato
        que perdeu a lista de compras por ela ter desistido dele, `fora_do_cardapio` o que saiu
        do cardápio, e `o_que_mudou` quanto voltou ao orçamento e o saldo de antes e de agora: avise
        a ela. Rejeitar é para a receita que ela não quer mais ver; se ela só quer tirar o prato do
        cardápio e talvez voltar a ele, use `retirar_do_cardapio`.
        Com `erro`, nada foi gravado.
        """
        carga = carregar(caminho_estado)
        try:
            novas, avaliacao = nucleo_avaliar_candidata(carga.estado.candidatas, receita, decisao, motivo)
            gravacao = gravar_reavaliando(caminho_estado, carga.estado, carga.estado.com_candidatas(novas))
        except ErroDeDominio as erro:
            return _resposta_das_receitas(carga.estado, erro=str(erro), aviso=carga.aviso, candidata=None, situacao_anterior=None)
        return _resposta_das_receitas(
            gravacao.estado, aviso=carga.aviso,
            listas_retiradas=list(gravacao.listas_retiradas), fora_do_cardapio=list(gravacao.fora_do_cardapio),
            o_que_mudou=relato_de_mudancas.descrever(gravacao.mudancas),
            candidata=descrever_candidata(avaliacao.candidata), situacao_anterior=avaliacao.anterior.value,
        )

    registrar_tools_de_pratos(servidor, caminho_estado)
    registrar_tools_de_compras(servidor, caminho_estado)
    registrar_tools_de_preco(servidor, caminho_estado)
    registrar_tools_de_encerramento(servidor, caminho_estado, pasta_do_resumo or caminho_estado.parent)
    return servidor


def main() -> None:
    ambiente = dict(os.environ)
    estado = caminho_do_estado(ambiente)
    criar_servidor(estado, caminho_da_despensa(ambiente), pasta_do_resumo(ambiente, estado)).run("stdio")


if __name__ == "__main__":
    main()

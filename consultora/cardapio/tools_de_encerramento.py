"""Tools de resumo, arquivo final e começar do zero (fatia 7), registradas no servidor `cardapio`.

Camada fina (ADR 0002): o resumo é montado em `cardapio.resumo`, com os números
que as outras tools já devolvem (CA-19b), e o arquivo final é escrito aqui, não
pelo modelo (ADR 0007). Começar do zero arquiva o estado; nada é apagado (CA-23c).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from cardapio import recomeco, resumo
from cardapio.erros import ErroDeDominio
from cardapio.estado import arquivar, carregar

SEM_PRATOS = (
    "O cardápio ainda não tem nenhum prato: não há o que gravar no arquivo final. "
    "Conte a ela o que falta para o primeiro prato entrar."
)
PEDIR_CONFIRMACAO = (
    "Nada foi apagado. Mostre a ela o que será apagado e pergunte se ela confirma que quer começar do zero. "
    "Só depois de ela confirmar, chame de novo com `confirmado_por_ela` verdadeiro."
)
RECOMECO_FEITO = "Tudo foi zerado. Comece pela despensa, como numa primeira conversa: não reaproveite nada do que valia antes."
NADA_A_APAGAR = "Não há nada registrado: a conversa já está no começo."


def registrar_tools_de_encerramento(servidor: MCPServer, caminho_estado: Path, pasta_do_resumo: Path) -> None:
    @servidor.tool()
    def resumir_cardapio(salvar_arquivo: bool = False) -> dict[str, Any]:
        """Monta o resumo do cardápio: pratos, compras, CMV, preço escolhido, lucro e orçamento.

        Chame sempre que ela pedir para ver como o cardápio está, a qualquer momento da conversa.
        Não grava nada no estado. Todo valor já vem calculado, com a conta: repasse como veio e
        não refaça soma nenhuma.
        - `salvar_arquivo`: mande verdadeiro só quando ela disser que o cardápio está pronto. A tool
          então escreve o arquivo final e devolve o caminho em `arquivo`: diga a ela onde ele ficou.
          Com o cardápio vazio o arquivo não é escrito e `recusa` diz por quê.
        Devolve `pratos` (cada um com `compras`, `custo_das_compras`, `cmv_do_lote`, `rendimento`,
        `cmv_por_porcao`, `preco_minimo`, `preco_escolhido`, `lucro_por_porcao`, `alerta` e `falta`),
        `orcamento` (inicial, gasto, saldo e a conta), `falta` (o que ainda está em aberto),
        `completo`, `sugestao` (o cardápio de 3 a 5 pratos e quantos faltam), `observacoes` (o que o
        custo não inclui) e `texto`, o resumo pronto para mostrar. `alerta` em um prato quer dizer
        prejuízo no preço escolhido: avise a ela. Com `erro`, o arquivo não foi escrito.
        """
        carga = carregar(caminho_estado)
        corpo = resumo.resumir(carga.estado.quadro)
        base = {"erro": None, "aviso": carga.aviso, "recusa": None, **corpo, "texto": None, "arquivo": None}
        if not corpo["pratos"]:
            return {**base, "recusa": SEM_PRATOS if salvar_arquivo else None}
        texto = resumo.em_texto(corpo, datetime.now())
        if not salvar_arquivo:
            return {**base, "texto": texto}
        try:
            arquivo = resumo.gravar_arquivo(pasta_do_resumo, texto)
        except OSError as erro:
            return {**base, "texto": texto, "erro": f"Não consegui gravar o arquivo em '{pasta_do_resumo}': {erro}"}
        return {**base, "texto": texto, "arquivo": str(arquivo)}

    @servidor.tool()
    def comecar_do_zero(confirmado_por_ela: bool = False) -> dict[str, Any]:
        """Zera a conversa inteira: despensa conferida, cozinha, receitas, pratos, cardápio e orçamento.

        Use só quando ela pedir para começar tudo de novo. É em dois passos:
        1. Chame sem `confirmado_por_ela`. Nada é apagado: `o_que_sera_apagado` traz o que ela
           perderia. Mostre a ela e pergunte se confirma.
        2. Só depois de ela responder que sim, nesta conversa, chame com `confirmado_por_ela`
           verdadeiro. Nunca confirme por ela, nem no mesmo turno em que ela pediu.
        Para tirar um prato só, use `retirar_do_cardapio`; para corrigir uma resposta, a tool daquela
        resposta. Começar do zero não é atalho para nenhum dos dois.
        O estado antigo fica guardado em um arquivo ao lado (`arquivado_em`), não é destruído.
        Devolve `apagado`, `o_que_sera_apagado`, `arquivado_em` e `proximo_passo`. Com `erro`, nada mudou.
        """
        carga = carregar(caminho_estado)
        perdas = recomeco.o_que_sera_apagado(carga.estado)
        base = {"erro": None, "aviso": carga.aviso, "apagado": False, "o_que_sera_apagado": perdas, "arquivado_em": None}
        if perdas is None:
            return {**base, "proximo_passo": NADA_A_APAGAR}
        if not confirmado_por_ela:
            return {**base, "proximo_passo": PEDIR_CONFIRMACAO}
        try:
            arquivado = arquivar(caminho_estado)
        except (OSError, ErroDeDominio) as erro:
            return {**base, "erro": f"Não consegui zerar: {erro}", "proximo_passo": None}
        return {**base, "apagado": True, "arquivado_em": arquivado.name if arquivado else None, "proximo_passo": RECOMECO_FEITO}

"""Contratos das tools da fatia 7 na camada MCP: ida e volta, resumo, arquivo final e começar do zero.

Cobre CA-10b, CA-22, CA-23, CA-23b e CA-23c. Os estados de partida são montados pelas
funções do núcleo (as mesmas que as tools chamam) e gravados no arquivo antes da chamada.
"""

import asyncio
import json
from pathlib import Path

import pytest
from apoio_compras import FOGAO, GALINHADA, estado_base, galinhada_no_cardapio
from apoio_preco import CARNE, carne_pronta, escolher
from mcp import Client

from cardapio.estado import gravar
from cardapio.resumo import NOME_DO_ARQUIVO
from cardapio.servidor import ConfiguracaoInvalida, criar_servidor, pasta_do_resumo

TOOLS_DA_FATIA = {"retirar_do_cardapio", "resumir_cardapio", "comecar_do_zero"}
TOTAL_DE_TOOLS = 21


def _tool(caminho_estado, tool, argumentos=None, **servidor):
    async def executar():
        async with Client(criar_servidor(caminho_estado, **servidor)) as cliente:
            resultado = await cliente.call_tool(tool, argumentos or {})
            assert not resultado.is_error
            return json.loads(resultado.content[0].text)

    return asyncio.run(executar())


def _em_disco(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def _com(tmp_path, estado) -> Path:
    caminho = tmp_path / "estado.json"
    gravar(caminho, estado)
    return caminho


def _carne_com_preco():
    return escolher(carne_pronta(), CARNE, "15,00")


def test_servidor_expoe_as_tools_da_fatia_7(tmp_path):
    async def listar():
        async with Client(criar_servidor(tmp_path / "estado.json")) as cliente:
            return {t.name for t in (await cliente.list_tools()).tools}

    tools = asyncio.run(listar())

    assert TOOLS_DA_FATIA <= tools
    assert len(tools) == TOTAL_DE_TOOLS


# --- retirar um prato aceito (CA-22) ----------------------------------------------------------


def test_retirar_do_cardapio_devolve_o_valor_e_avisa_o_que_mudou(tmp_path):
    """A galinhada gastou R$ 60,00: o saldo volta de R$ 20,00 para R$ 80,00 e o frango fica livre."""
    estado = _com(tmp_path, galinhada_no_cardapio())

    corpo = _tool(estado, "retirar_do_cardapio", {"receita": "Galinhada"})

    assert corpo["erro"] is None and corpo["retirado"] is True
    assert corpo["cardapio"] == [] and corpo["fora_do_cardapio"] == ["Galinhada"]
    assert corpo["orcamento"]["saldo"] == "R$ 80,00"
    assert corpo["o_que_mudou"]["saiu_do_cardapio"] == [{"prato": "Galinhada", "devolvido_ao_orcamento": "R$ 60,00"}]
    assert (corpo["o_que_mudou"]["saldo_antes"], corpo["o_que_mudou"]["saldo_depois"]) == ("R$ 20,00", "R$ 80,00")
    assert _em_disco(estado)["cardapio"] == []


def test_retirar_do_cardapio_mantem_a_lista_e_os_precos_e_tira_o_preco_de_venda(tmp_path):
    """O prato continua viável, com a compra confirmada: ela pode pôr de volta. O preço de venda sai (CA-15)."""
    estado = _com(tmp_path, _carne_com_preco())

    corpo = _tool(estado, "retirar_do_cardapio", {"receita": CARNE["nome"]})
    (prato,) = _em_disco(estado)["pratos"]

    assert corpo["retirado"] is True and corpo["prato"]["situacao"] == "viavel"
    assert prato["lista_de_compras"] is not None
    assert (prato["rendimento_confirmado"], prato["preco_escolhido"]) == (6, None)


def test_prato_retirado_pode_voltar_ao_cardapio(tmp_path):
    estado = _com(tmp_path, galinhada_no_cardapio())
    _tool(estado, "retirar_do_cardapio", {"receita": "Galinhada"})

    corpo = _tool(estado, "incluir_no_cardapio", {"receita": "Galinhada"})

    assert corpo["incluido"] is True and corpo["orcamento"]["saldo"] == "R$ 20,00"


def test_retirar_prato_que_nao_esta_no_cardapio_e_erro_e_nao_grava(tmp_path):
    estado = _com(tmp_path, galinhada_no_cardapio())
    _tool(estado, "retirar_do_cardapio", {"receita": "Galinhada"})
    antes = estado.read_bytes()

    corpo = _tool(estado, "retirar_do_cardapio", {"receita": "Galinhada"})

    assert "não está no cardápio" in corpo["erro"] and corpo["retirado"] is False
    assert estado.read_bytes() == antes


# --- o aviso do que mudou nas correções (CA-10b, CA-22) ----------------------------------------


def test_resposta_da_cozinha_corrigida_avisa_o_valor_que_voltou_ao_orcamento(tmp_path):
    """CA-10b: a correção torna o prato inviável; a lista sai, o valor volta e o agente tem o que avisar."""
    estado = _com(tmp_path, galinhada_no_cardapio())

    corpo = _tool(estado, "registrar_cozinha", {"respostas": [{**FOGAO, "resposta": "nao_tem"}]})

    assert corpo["listas_retiradas"] == ["Galinhada"] and corpo["fora_do_cardapio"] == ["Galinhada"]
    assert corpo["o_que_mudou"]["saiu_do_cardapio"] == [{"prato": "Galinhada", "devolvido_ao_orcamento": "R$ 60,00"}]
    assert corpo["o_que_mudou"]["saldo_depois"] == "R$ 80,00"


def test_receita_aceita_rejeitada_depois_avisa_o_que_mudou(tmp_path):
    """CA-22: rejeitar um prato já aceito."""
    estado = _com(tmp_path, galinhada_no_cardapio())

    corpo = _tool(estado, "avaliar_candidata", {"receita": "Galinhada", "decisao": "rejeitada", "motivo": "dá trabalho"})

    assert corpo["fora_do_cardapio"] == ["Galinhada"]
    assert corpo["o_que_mudou"]["saldo_antes"] == "R$ 20,00" and corpo["o_que_mudou"]["saldo_depois"] == "R$ 80,00"


def test_despensa_corrigida_avisa_do_custo_e_do_lucro_que_mudaram(tmp_path):
    """Batata de R$ 6,00 para R$ 9,00 o kg: lote de R$ 54,00 para R$ 60,00; a R$ 15,00 o lucro cai de 4,50 para 3,50."""
    estado = _com(tmp_path, _carne_com_preco())

    corpo = _tool(estado, "corrigir_item_da_despensa", {
        "ingrediente": "Batata", "quantidade_em_estoque": "3", "quantidade_comprada": "3", "unidade": "kg", "preco_pago": "27,00",
    })
    (carne,) = corpo["o_que_mudou"]["pratos_afetados"]

    assert corpo["fora_do_cardapio"] == []
    assert (carne["cmv_do_lote_antes"], carne["cmv_do_lote_depois"]) == ("R$ 54,00", "R$ 60,00")
    assert (carne["lucro_por_porcao_antes"], carne["lucro_por_porcao_depois"]) == ("R$ 4,50", "R$ 3,50")


def test_gravacao_que_nao_mexe_em_conta_nenhuma_nao_tem_o_que_avisar(tmp_path):
    estado = _com(tmp_path, galinhada_no_cardapio())

    corpo = _tool(estado, "registrar_cozinha", {"respostas": [
        {"grupo": "utensilios", "item": "liquidificador", "resposta": "tem"},
    ]})

    assert corpo["erro"] is None and corpo["o_que_mudou"] is None


def test_escolher_o_preco_nao_e_uma_mudanca_a_avisar(tmp_path):
    estado = _com(tmp_path, carne_pronta())

    corpo = _tool(estado, "escolher_preco", {"receita": CARNE["nome"], "preco_de_venda": "15,00"})

    assert corpo["preco_escolhido"]["lucro"] == "R$ 4,50" and corpo["o_que_mudou"] is None


# --- resumo a qualquer momento e arquivo final (CA-23, CA-23b) ----------------------------------


def test_resumir_cardapio_devolve_o_resumo_sem_gravar_arquivo(tmp_path):
    estado = _com(tmp_path, _carne_com_preco())
    antes = estado.read_bytes()

    corpo = _tool(estado, "resumir_cardapio")
    (carne,) = corpo["pratos"]

    assert corpo["erro"] is None and corpo["recusa"] is None and corpo["arquivo"] is None
    assert (carne["cmv_por_porcao"], carne["preco_escolhido"], carne["lucro_por_porcao"]) == ("R$ 9,00", "R$ 15,00", "R$ 4,50")
    assert corpo["orcamento"]["saldo"] == "R$ 80,00" and corpo["completo"] is True
    assert "3 a 5" in corpo["sugestao"]
    assert [p.name for p in tmp_path.iterdir()] == ["estado.json"]
    assert estado.read_bytes() == antes


def test_resumir_cardapio_grava_o_arquivo_final_ao_lado_do_estado(tmp_path):
    """CA-23b: ao encerrar, o arquivo é escrito pela tool, com os números das contas (ADR 0007)."""
    estado = _com(tmp_path, _carne_com_preco())
    antes = estado.read_bytes()

    corpo = _tool(estado, "resumir_cardapio", {"salvar_arquivo": True})
    arquivo = Path(corpo["arquivo"])

    assert arquivo == tmp_path / NOME_DO_ARQUIVO and arquivo.is_absolute()
    texto = arquivo.read_text(encoding="utf-8")
    assert texto == corpo["texto"]
    assert "Carne moída com batata" in texto and "R$ 15,00" in texto and "R$ 4,50" in texto
    assert estado.read_bytes() == antes


def test_resumir_cardapio_grava_na_pasta_configurada(tmp_path):
    estado = _com(tmp_path, _carne_com_preco())
    pasta = tmp_path / "entrega"

    corpo = _tool(estado, "resumir_cardapio", {"salvar_arquivo": True}, pasta_do_resumo=pasta)

    assert Path(corpo["arquivo"]) == pasta / NOME_DO_ARQUIVO and (pasta / NOME_DO_ARQUIVO).exists()


def test_arquivo_final_de_cardapio_vazio_e_recusado(tmp_path):
    estado = _com(tmp_path, estado_base())

    corpo = _tool(estado, "resumir_cardapio", {"salvar_arquivo": True})

    assert corpo["erro"] is None and "nenhum prato" in corpo["recusa"]
    assert corpo["arquivo"] is None and corpo["texto"] is None
    assert not (tmp_path / NOME_DO_ARQUIVO).exists()


def test_arquivo_final_com_prato_sem_preco_e_gravado_e_diz_o_que_falta(tmp_path):
    """Quem decide que o cardápio está pronto é ela (CA-23b): a tool grava e mostra o que ficou em aberto."""
    estado = _com(tmp_path, carne_pronta())

    corpo = _tool(estado, "resumir_cardapio", {"salvar_arquivo": True})

    assert corpo["completo"] is False and len(corpo["falta"]) == 1
    assert "escolher o preço" in Path(corpo["arquivo"]).read_text(encoding="utf-8")


def test_pasta_do_resumo_vem_da_variavel_ou_fica_ao_lado_do_estado(tmp_path):
    estado = tmp_path / "var" / "estado.json"

    assert pasta_do_resumo({}, estado) == tmp_path / "var"
    assert pasta_do_resumo({"RESUMO_DIR": "${RESUMO_DIR}"}, estado) == tmp_path / "var"
    assert pasta_do_resumo({"RESUMO_DIR": str(tmp_path / "entrega")}, estado) == tmp_path / "entrega"
    with pytest.raises(ConfiguracaoInvalida):
        pasta_do_resumo({"RESUMO_DIR": "entrega"}, estado)


# --- começar do zero (CA-23c) --------------------------------------------------------------------


def test_comecar_do_zero_sem_a_confirmacao_dela_nao_apaga_nada(tmp_path):
    estado = _com(tmp_path, galinhada_no_cardapio())
    antes = estado.read_bytes()

    corpo = _tool(estado, "comecar_do_zero")

    assert corpo["apagado"] is False and corpo["arquivado_em"] is None
    assert corpo["o_que_sera_apagado"]["pratos_no_cardapio"] == ["Galinhada"]
    assert "confirm" in corpo["proximo_passo"]
    assert estado.read_bytes() == antes
    assert [p.name for p in tmp_path.iterdir()] == ["estado.json"]


def test_comecar_do_zero_confirmado_arquiva_o_estado_e_recomeca_vazio(tmp_path):
    estado = _com(tmp_path, galinhada_no_cardapio())
    antes = estado.read_bytes()

    corpo = _tool(estado, "comecar_do_zero", {"confirmado_por_ela": True})
    arquivado = tmp_path / corpo["arquivado_em"]
    depois = _tool(estado, "consultar_estado")

    assert corpo["erro"] is None and corpo["apagado"] is True
    assert arquivado.name.startswith("estado.arquivado-") and arquivado.read_bytes() == antes
    assert depois["aviso"] is None and depois["estado"]["despensa"] is None
    assert depois["estado"]["cozinha"] == {"utensilios": {}, "tecnicas": {}, "gas_energia": {}, "geladeira_tempo": {}}
    assert (depois["cardapio"], depois["orcamento"]["saldo"]) == ([], "R$ 80,00")


def test_comecar_do_zero_com_estado_vazio_nao_tem_o_que_apagar(tmp_path):
    corpo = _tool(tmp_path / "estado.json", "comecar_do_zero", {"confirmado_por_ela": True})

    assert corpo["apagado"] is False and corpo["o_que_sera_apagado"] is None
    assert list(tmp_path.iterdir()) == []


def test_depois_de_recomecar_a_trava_volta_a_valer_do_zero(tmp_path, planilha_real):
    """RNF-05a: estado vazio é 'não respondido'. A lista que existia não vale para a conversa nova."""
    estado = _com(tmp_path, galinhada_no_cardapio())
    _tool(estado, "comecar_do_zero", {"confirmado_por_ela": True})
    _tool(estado, "registrar_candidatas", {"candidatas": [GALINHADA]})

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": "Galinhada", "ingredientes": [
        {"ingrediente": "Peito de frango", "quantidade": "1", "unidade": "kg"},
    ]})

    assert corpo["liberada"] is False and corpo["itens"] == []

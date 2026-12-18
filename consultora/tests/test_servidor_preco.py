"""Contratos das tools de CMV e preço na camada MCP (fatia 6: CA-15 a CA-21, CA-19b)."""

import asyncio
import json

from mcp import Client

from cardapio.servidor import criar_servidor

# Caso de referência do CA-20: 1,5 kg × R$ 28,00 + 2 kg × R$ 6,00 = R$ 54,00; ÷ 6 porções = R$ 9,00.
CARNE = {"nome": "Carne moída com batata", "url": "https://receitas.example/carne-com-batata", "rendimento_porcoes": 6}
INGREDIENTES = [
    {"ingrediente": "Carne moída (patinho)", "quantidade": "1,5", "unidade": "kg"},
    {"ingrediente": "Batata", "quantidade": "2", "unidade": "kg"},
]
FOGAO = {"grupo": "utensilios", "item": "fogão de 4 bocas"}
TOOLS_DA_FATIA = {"confirmar_rendimento", "calcular_preco", "escolher_preco"}
NOME = {"receita": CARNE["nome"]}


def _tool(caminho_estado, tool, argumentos=None, despensa=None):
    async def executar():
        async with Client(criar_servidor(caminho_estado, despensa)) as cliente:
            resultado = await cliente.call_tool(tool, argumentos or {})
            assert not resultado.is_error
            return json.loads(resultado.content[0].text)

    return asyncio.run(executar())


def _em_disco(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def _com_lista(estado, planilha):
    """A despensa conferida e a carne com batata com a lista montada: tudo sai do estoque, sem compra."""
    _tool(estado, "ler_despensa", despensa=planilha)
    _tool(estado, "informar_embalagem", {"ingrediente": "Ovos", "usa_por_unidade": True})
    _tool(estado, "informar_embalagem", {"ingrediente": "Cobertura de chocolate", "tamanho": "1 kg"})
    _tool(estado, "registrar_cozinha", {"respostas": [{**FOGAO, "resposta": "tem"}]})
    _tool(estado, "registrar_candidatas", {"candidatas": [CARNE]})
    _tool(estado, "avaliar_candidata", {**NOME, "decisao": "aceita"})
    _tool(estado, "registrar_requisitos", {**NOME, "requisitos": [FOGAO]})
    _tool(estado, "confirmar_requisitos", NOME)
    _tool(estado, "montar_lista_de_compras", {**NOME, "ingredientes": INGREDIENTES})


def _no_cardapio(estado, planilha):
    _com_lista(estado, planilha)
    assert _tool(estado, "incluir_no_cardapio", NOME)["incluido"] is True


def _pronto(estado, planilha):
    _no_cardapio(estado, planilha)
    return _tool(estado, "confirmar_rendimento", {**NOME, "porcoes": 6})


def test_servidor_expoe_as_tools_da_fatia_6(tmp_path):
    async def listar():
        async with Client(criar_servidor(tmp_path / "estado.json")) as cliente:
            return {t.name for t in (await cliente.list_tools()).tools}

    assert TOOLS_DA_FATIA <= asyncio.run(listar())


# --- só prato aceito, com rendimento confirmado (CA-15, CA-16b) -------------------------------


def test_calcular_preco_de_prato_fora_do_cardapio_recusa_sem_numero_nenhum(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _com_lista(estado, planilha_real)

    corpo = _tool(estado, "calcular_preco", NOME)

    assert corpo["erro"] is None and "incluir_no_cardapio" in corpo["recusa"]
    assert (corpo["cmv"], corpo["preco_minimo"], corpo["cenarios"]) == (None, None, [])
    assert "R$" not in json.dumps(corpo, ensure_ascii=False)


def test_calcular_preco_sem_rendimento_confirmado_manda_perguntar_a_ela(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _no_cardapio(estado, planilha_real)

    corpo = _tool(estado, "calcular_preco", NOME)

    assert "6 porções" in corpo["recusa"] and "confirmar_rendimento" in corpo["recusa"]
    assert corpo["cmv"] is None


def test_confirmar_rendimento_grava_o_numero_dela_e_ja_devolve_a_conta(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"

    corpo = _pronto(estado, planilha_real)

    assert _em_disco(estado)["pratos"][0]["rendimento_confirmado"] == 6
    assert (corpo["cmv"]["cmv_do_lote"], corpo["cmv"]["cmv_por_porcao"]) == ("R$ 54,00", "R$ 9,00")


def test_confirmar_rendimento_invalido_devolve_erro_e_nao_grava(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _no_cardapio(estado, planilha_real)

    corpo = _tool(estado, "confirmar_rendimento", {**NOME, "porcoes": "umas seis"})

    assert "porções" in corpo["erro"]
    assert _em_disco(estado)["pratos"][0]["rendimento_confirmado"] is None


# --- a conta inteira pela camada MCP (CA-16 a CA-20, CA-19b) ----------------------------------


def test_calcular_preco_devolve_o_caso_de_referencia_com_as_parcelas_e_os_cenarios(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _pronto(estado, planilha_real)
    antes = _em_disco(estado)

    corpo = _tool(estado, "calcular_preco", NOME)

    assert (corpo["erro"], corpo["recusa"], corpo["prato"]) == (None, None, CARNE["nome"])
    assert [(p["ingrediente"], p["conta"]) for p in corpo["cmv"]["parcelas"]] == [
        ("Carne moída (patinho)", "1,5 kg × R$ 28,00 = R$ 42,00"),
        ("Batata", "2 kg × R$ 6,00 = R$ 12,00"),
    ]
    assert corpo["cmv"]["conta_por_porcao"] == "R$ 54,00 ÷ 6 porções = R$ 9,00"
    assert corpo["preco_minimo"]["preco"] == "R$ 10,00"
    trinta = corpo["cenarios"][1]
    assert (trinta["margem"], trinta["preco"], trinta["plataforma_fica"], trinta["ela_recebe"], trinta["lucro"]) == (
        "30%", "R$ 15,00", "R$ 1,50", "R$ 13,50", "R$ 4,50",
    )
    assert corpo["preco_escolhido"] is None and corpo["observacoes"]
    # Calcular não grava nada.
    assert _em_disco(estado) == antes


def test_calcular_preco_aceita_margens_e_precos_que_ela_pedir(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _pronto(estado, planilha_real)

    corpo = _tool(estado, "calcular_preco", {**NOME, "margens": ["50"], "precos": ["18,90"]})

    assert [(c["margem"], c["preco"]) for c in corpo["cenarios"]] == [("50%", "R$ 22,50"), (None, "R$ 18,90")]


def test_margem_de_90_por_cento_volta_como_erro_que_da_para_repassar(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _pronto(estado, planilha_real)

    corpo = _tool(estado, "calcular_preco", {**NOME, "margens": ["90"]})

    assert "10%" in corpo["erro"] and corpo["cenarios"] == []


def test_receita_que_nao_existe_volta_como_erro(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _pronto(estado, planilha_real)

    assert "Não achei" in _tool(estado, "calcular_preco", {"receita": "Feijoada"})["erro"]


# --- a escolha dela (CA-21) -------------------------------------------------------------------


def test_escolher_preco_grava_o_valor_dela_e_devolve_o_cenario(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _pronto(estado, planilha_real)

    corpo = _tool(estado, "escolher_preco", {**NOME, "preco_de_venda": "15,00"})

    assert _em_disco(estado)["pratos"][0]["preco_escolhido"] == "15.00"
    escolhido = corpo["preco_escolhido"]
    assert (escolhido["preco"], escolhido["ela_recebe"], escolhido["lucro"], escolhido["alerta"]) == (
        "R$ 15,00", "R$ 13,50", "R$ 4,50", None,
    )


def test_escolher_preco_sem_rendimento_recusa_e_nao_grava(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _no_cardapio(estado, planilha_real)

    corpo = _tool(estado, "escolher_preco", {**NOME, "preco_de_venda": "15,00"})

    assert "confirmar_rendimento" in corpo["recusa"]
    assert _em_disco(estado)["pratos"][0]["preco_escolhido"] is None


def test_escolher_preco_invalido_devolve_erro_e_nao_grava(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _pronto(estado, planilha_real)

    corpo = _tool(estado, "escolher_preco", {**NOME, "preco_de_venda": "baratinho"})

    assert "preço" in corpo["erro"]
    assert _em_disco(estado)["pratos"][0]["preco_escolhido"] is None


def test_preco_abaixo_do_minimo_e_gravado_com_o_alerta_do_prejuizo(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _pronto(estado, planilha_real)

    escolhido = _tool(estado, "escolher_preco", {**NOME, "preco_de_venda": "9,50"})["preco_escolhido"]

    assert escolhido["da_prejuizo"] is True and "R$ 0,45" in escolhido["alerta"]
    assert _em_disco(estado)["pratos"][0]["preco_escolhido"] == "9.50"


# --- retomada e correção (CA-22, CA-23, RNF-05) -----------------------------------------------


def test_consultar_estado_traz_o_resumo_de_preco_de_cada_prato_do_cardapio(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _no_cardapio(estado, planilha_real)
    sem_rendimento = _tool(estado, "consultar_estado")["precos"]
    _tool(estado, "confirmar_rendimento", {**NOME, "porcoes": 6})
    sem_preco = _tool(estado, "consultar_estado")["precos"]
    _tool(estado, "escolher_preco", {**NOME, "preco_de_venda": "15,00"})

    completo = _tool(estado, "consultar_estado")["precos"]

    assert (sem_rendimento[0]["cmv_do_lote"], sem_rendimento[0]["cmv_por_porcao"]) == ("R$ 54,00", None)
    assert "confirmar_rendimento" in sem_rendimento[0]["falta"]
    assert (sem_preco[0]["cmv_por_porcao"], sem_preco[0]["preco_minimo"]) == ("R$ 9,00", "R$ 10,00")
    assert "escolher" in sem_preco[0]["falta"]
    assert completo == [{
        "prato": CARNE["nome"], "cmv_do_lote": "R$ 54,00", "rendimento": 6, "cmv_por_porcao": "R$ 9,00",
        "preco_minimo": "R$ 10,00", "preco_escolhido": "R$ 15,00", "lucro_por_porcao": "R$ 4,50", "alerta": None,
        "falta": None,
    }]


def test_prato_que_sai_do_cardapio_por_uma_correcao_dela_perde_o_preco(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _pronto(estado, planilha_real)
    _tool(estado, "escolher_preco", {**NOME, "preco_de_venda": "15,00"})

    corpo = _tool(estado, "registrar_cozinha", {"respostas": [{**FOGAO, "resposta": "nao_tem"}]})

    assert corpo["fora_do_cardapio"] == [CARNE["nome"]]
    assert _em_disco(estado)["pratos"][0]["preco_escolhido"] is None
    assert _tool(estado, "consultar_estado")["precos"] == []

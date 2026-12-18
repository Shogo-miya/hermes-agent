"""Contratos das tools de compras e orçamento na camada MCP (fatia 5: CA-11 a CA-14, CA-16c, CA-19b)."""

import asyncio
import json

from mcp import Client

from cardapio.servidor import criar_servidor

GALINHADA = {"nome": "Galinhada", "url": "https://receitas.example/galinhada", "rendimento_porcoes": 4}
ESTROGONOFE = {"nome": "Estrogonofe de frango", "url": "https://receitas.example/estrogonofe", "rendimento_porcoes": 6}
FOGAO = {"grupo": "utensilios", "item": "fogão de 4 bocas"}
FRANGO = {"ingrediente": "Peito de frango", "quantidade": "1", "unidade": "kg"}
LINGUICA = {"ingrediente": "Linguiça calabresa", "quantidade": "1", "unidade": "kg"}
CREME = {"ingrediente": "Creme de leite", "quantidade": "400", "unidade": "g"}
ARROZ = {"ingrediente": "Arroz", "quantidade": "2", "unidade": "xícaras", "item_da_despensa": "Arroz branco tipo 1"}
FONTE = "https://mercado.example/creme-de-leite"
PRECO_DA_LINGUICA = {"ingrediente": "Linguiça calabresa", "embalagem": "500 g", "preco": "30,00"}
PRECO_DO_CREME = {"ingrediente": "Creme de leite", "embalagem": "200 g", "preco": "9,00"}
TOOLS_DA_FATIA = {"confirmar_correspondencia", "estimar_compras", "confirmar_compras", "incluir_no_cardapio"}


def _tool(caminho_estado, tool, argumentos=None, despensa=None):
    async def executar():
        async with Client(criar_servidor(caminho_estado, despensa)) as cliente:
            resultado = await cliente.call_tool(tool, argumentos or {})
            assert not resultado.is_error
            return json.loads(resultado.content[0].text)

    return asyncio.run(executar())


def _em_disco(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def _despensa_conferida(estado, planilha):
    _tool(estado, "ler_despensa", despensa=planilha)
    _tool(estado, "informar_embalagem", {"ingrediente": "Ovos", "usa_por_unidade": True})
    _tool(estado, "informar_embalagem", {"ingrediente": "Cobertura de chocolate", "tamanho": "1 kg"})
    _tool(estado, "registrar_cozinha", {"respostas": [{**FOGAO, "resposta": "tem"}]})


def _viavel(estado, receita):
    """Receita aceita, com o fogão como único requisito, confirmado por ela."""
    _tool(estado, "registrar_candidatas", {"candidatas": [receita]})
    _tool(estado, "avaliar_candidata", {"receita": receita["nome"], "decisao": "aceita"})
    _tool(estado, "registrar_requisitos", {"receita": receita["nome"], "requisitos": [FOGAO]})
    _tool(estado, "confirmar_requisitos", {"receita": receita["nome"]})


def _com_lista(estado, receita, ingredientes):
    _viavel(estado, receita)
    return _tool(estado, "montar_lista_de_compras", {"receita": receita["nome"], "ingredientes": ingredientes})


def _confirmar(estado, receita, *precos):
    return _tool(estado, "confirmar_compras", {"receita": receita["nome"], "compras": list(precos)})


def _galinhada_no_cardapio(estado, planilha):
    """R$ 60,00 gastos e 1 kg de peito de frango comprometido."""
    _despensa_conferida(estado, planilha)
    _com_lista(estado, GALINHADA, [FRANGO, LINGUICA])
    _confirmar(estado, GALINHADA, PRECO_DA_LINGUICA)
    return _tool(estado, "incluir_no_cardapio", {"receita": GALINHADA["nome"]})


def _item(corpo, ingrediente):
    return next(i for i in corpo["itens"] if i["ingrediente"] == ingrediente)


def test_servidor_expoe_as_tools_da_fatia_5(tmp_path):
    async def listar():
        async with Client(criar_servidor(tmp_path / "estado.json")) as cliente:
            return {t.name for t in (await cliente.list_tools()).tools}

    assert TOOLS_DA_FATIA <= asyncio.run(listar())


# --- a lista com conversão e correspondência (CA-11, CA-11b, CA-16c) -----------------------


def test_a_lista_converte_a_medida_caseira_e_pede_a_confirmacao_da_correspondencia(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _despensa_conferida(estado, planilha_real)

    corpo = _com_lista(estado, GALINHADA, [ARROZ, FRANGO, {"ingrediente": "Sal", "unidade": "a gosto"}])

    arroz, frango, sal = corpo["itens"]
    assert corpo["liberada"] is True
    assert (arroz["situacao"], arroz["correspondencia"], arroz["item_da_despensa"]) == (
        "confirmar_correspondencia", "a_confirmar", "Arroz branco tipo 1",
    )
    assert (frango["situacao"], frango["correspondencia"]) == ("tem_o_bastante", "exata")
    assert (sal["necessario"], sal["necessario_na_base"], sal["situacao"]) == ("a gosto", "0,002 kg", "tem_o_bastante")
    assert "aproxima" in sal["conversao"]
    assert "confirmar_correspondencia" in corpo["proximo_passo"]
    assert corpo["no_cardapio"] is False


def test_confirmar_correspondencia_grava_a_resposta_dela_e_devolve_a_lista(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _despensa_conferida(estado, planilha_real)
    _com_lista(estado, GALINHADA, [ARROZ, FRANGO])

    corpo = _tool(
        estado, "confirmar_correspondencia",
        {"receita": GALINHADA["nome"], "ingrediente": "Arroz", "item_da_despensa": "Arroz branco tipo 1"},
    )

    arroz = _item(corpo, "Arroz")
    assert corpo["erro"] is None
    assert (arroz["correspondencia"], arroz["necessario_na_base"], arroz["situacao"]) == ("confirmada_por_ela", "0,384 kg", "tem_o_bastante")
    assert "≈" in arroz["conversao"]
    assert _em_disco(estado)["pratos"][0]["lista_de_compras"][0]["correspondencia_confirmada"] is True


def test_correspondencia_com_item_que_nao_existe_devolve_erro_e_nao_grava(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _despensa_conferida(estado, planilha_real)
    _com_lista(estado, GALINHADA, [ARROZ])
    antes = estado.read_bytes()

    corpo = _tool(
        estado, "confirmar_correspondencia",
        {"receita": GALINHADA["nome"], "ingrediente": "Arroz", "item_da_despensa": "Arroz integral"},
    )

    assert "despensa" in corpo["erro"]
    assert estado.read_bytes() == antes


def test_item_proposto_que_nao_existe_volta_como_observacao_e_item_a_comprar(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _despensa_conferida(estado, planilha_real)

    corpo = _com_lista(estado, GALINHADA, [{**ARROZ, "item_da_despensa": "Arroz integral"}])

    assert corpo["itens"][0]["situacao"] == "nao_esta_na_despensa"
    assert "Arroz integral" in corpo["observacoes"][0]


# --- preço estimado e confirmado (CA-12, CA-12b) -------------------------------------------


def test_estimativa_fica_rotulada_e_nao_abate_o_orcamento(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _despensa_conferida(estado, planilha_real)
    _com_lista(estado, ESTROGONOFE, [FRANGO, CREME])

    corpo = _tool(
        estado, "estimar_compras",
        {"receita": ESTROGONOFE["nome"], "compras": [{**PRECO_DO_CREME, "preco": "4,50", "fonte": FONTE}]},
    )

    compra = _item(corpo, "Creme de leite")["compra"]
    assert corpo["erro"] is None
    assert (compra["situacao"], compra["preco_estimado"], compra["custo_estimado"], compra["custo"]) == (
        "estimado", "R$ 4,50", "R$ 9,00", None,
    )
    assert "estimativa" in compra["conta"]
    assert (corpo["orcamento"]["custo"], corpo["orcamento"]["conta_fechada"]) == ("R$ 0,00", False)
    assert "confirmar_compras" in corpo["proximo_passo"]
    assert _tool(estado, "consultar_estado")["orcamento"]["saldo"] == "R$ 80,00"


def test_preco_confirmado_por_ela_fecha_a_conta_com_a_embalagem_inteira(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _despensa_conferida(estado, planilha_real)
    _com_lista(estado, ESTROGONOFE, [FRANGO, {**CREME, "quantidade": "300"}])

    corpo = _confirmar(estado, ESTROGONOFE, PRECO_DO_CREME)

    compra = _item(corpo, "Creme de leite")["compra"]
    assert (compra["embalagens"], compra["custo"], compra["sobra"]) == (2, "R$ 18,00", "0,1 kg")
    assert compra["conta"] == "2 embalagens de 0,2 kg × R$ 9,00 = R$ 18,00"
    assert (corpo["orcamento"]["custo"], corpo["orcamento"]["saldo_depois"], corpo["orcamento"]["cabe"]) == (
        "R$ 18,00", "R$ 62,00", True,
    )
    assert "incluir_no_cardapio" in corpo["proximo_passo"]
    assert _em_disco(estado)["pratos"][0]["compras"][0]["preco_confirmado"] == "9.00"
    assert _em_disco(estado)["cardapio"] == []


def test_compra_invalida_devolve_erro_e_o_estado_fica_igual(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _despensa_conferida(estado, planilha_real)
    _com_lista(estado, ESTROGONOFE, [FRANGO, CREME])
    antes = estado.read_bytes()

    sem_fonte = _tool(estado, "estimar_compras", {"receita": ESTROGONOFE["nome"], "compras": [PRECO_DO_CREME]})
    negativo = _confirmar(estado, ESTROGONOFE, {**PRECO_DO_CREME, "preco": "-9"})
    sobrando = _confirmar(estado, ESTROGONOFE, {"ingrediente": "Peito de frango", "embalagem": "1 kg", "preco": "14,00"})

    assert "fonte" in sem_fonte["erro"]
    assert "maior que zero" in negativo["erro"]
    assert "não precisa" in sobrando["erro"]
    assert estado.read_bytes() == antes


def test_sem_a_trava_aberta_nao_ha_preco_nem_cardapio(tmp_path, planilha_real):
    """CA-09 e RNF-05a: prato que ela ainda não confirmou que consegue fazer não recebe preço nem abate o orçamento."""
    estado = tmp_path / "estado.json"
    _despensa_conferida(estado, planilha_real)
    _tool(estado, "registrar_candidatas", {"candidatas": [ESTROGONOFE]})
    _tool(estado, "avaliar_candidata", {"receita": ESTROGONOFE["nome"], "decisao": "aceita"})
    _tool(estado, "registrar_requisitos", {"receita": ESTROGONOFE["nome"], "requisitos": [FOGAO, {"grupo": "utensilios", "item": "forno"}]})
    antes = estado.read_bytes()

    estimada = _tool(estado, "estimar_compras", {"receita": ESTROGONOFE["nome"], "compras": [{**PRECO_DO_CREME, "fonte": FONTE}]})
    confirmada = _confirmar(estado, ESTROGONOFE, PRECO_DO_CREME)
    incluida = _tool(estado, "incluir_no_cardapio", {"receita": ESTROGONOFE["nome"]})

    assert "montar_lista_de_compras" in estimada["erro"]
    assert "montar_lista_de_compras" in confirmada["erro"]
    assert (estimada["liberada"], estimada["itens"]) == (False, [])
    assert incluida["incluido"] is False
    assert "forno" in incluida["recusa"]
    assert estado.read_bytes() == antes


# --- cardápio, saldo e estoque (CA-13, CA-14) ----------------------------------------------


def test_incluir_no_cardapio_abate_o_saldo_e_compromete_o_estoque(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"

    corpo = _galinhada_no_cardapio(estado, planilha_real)
    consulta = _tool(estado, "consultar_estado")

    assert (corpo["erro"], corpo["incluido"], corpo["recusa"]) == (None, True, None)
    assert corpo["cardapio"] == ["Galinhada"]
    assert (corpo["orcamento"]["gasto"], corpo["orcamento"]["saldo"]) == ("R$ 60,00", "R$ 20,00")
    assert corpo["prato"]["situacao"] == "aceito"
    assert consulta["cardapio"] == ["Galinhada"]
    assert consulta["orcamento"]["saldo"] == "R$ 20,00"
    assert consulta["orcamento"]["pratos"][0]["compras"][0]["conta"] == "2 embalagens de 0,5 kg × R$ 30,00 = R$ 60,00"
    assert consulta["estoque"] == [{
        "item": "Peito de frango", "na_despensa": "2 kg", "comprometido": "1 kg", "comprado": None, "disponivel": "1 kg",
    }]
    assert [(p["nome"], p["situacao"], p["no_cardapio"]) for p in consulta["situacao_dos_pratos"]] == [("Galinhada", "aceito", True)]
    assert _em_disco(estado)["cardapio"] == [GALINHADA["url"]]


def test_compra_que_estoura_o_orcamento_nao_entra_no_cardapio(tmp_path, planilha_real):
    """CA-13: saldo de R$ 20,00, compra de R$ 36,00. A tool recusa e diz em quanto passa."""
    estado = tmp_path / "estado.json"
    _galinhada_no_cardapio(estado, planilha_real)
    _com_lista(estado, ESTROGONOFE, [FRANGO, {**CREME, "quantidade": "800"}])
    lista = _confirmar(estado, ESTROGONOFE, PRECO_DO_CREME)
    antes = estado.read_bytes()

    corpo = _tool(estado, "incluir_no_cardapio", {"receita": ESTROGONOFE["nome"]})

    assert (lista["orcamento"]["saldo_antes"], lista["orcamento"]["custo"]) == ("R$ 20,00", "R$ 36,00")
    assert (lista["orcamento"]["cabe"], lista["orcamento"]["passa_em"]) == (False, "R$ 16,00")
    assert "não cabe" in lista["proximo_passo"]
    assert (corpo["erro"], corpo["incluido"]) == (None, False)
    assert "R$ 16,00" in corpo["recusa"]
    assert corpo["cardapio"] == ["Galinhada"]
    assert corpo["orcamento"]["saldo"] == "R$ 20,00"
    assert estado.read_bytes() == antes


def test_prato_com_preco_por_confirmar_nao_entra_no_cardapio(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _despensa_conferida(estado, planilha_real)
    _com_lista(estado, ESTROGONOFE, [FRANGO, CREME])
    _tool(estado, "estimar_compras", {"receita": ESTROGONOFE["nome"], "compras": [{**PRECO_DO_CREME, "fonte": FONTE}]})

    corpo = _tool(estado, "incluir_no_cardapio", {"receita": ESTROGONOFE["nome"]})

    assert corpo["incluido"] is False
    assert "Creme de leite" in corpo["recusa"]
    assert _em_disco(estado)["cardapio"] == []


def test_o_estoque_comprometido_aparece_na_lista_do_prato_seguinte(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _galinhada_no_cardapio(estado, planilha_real)

    corpo = _com_lista(estado, ESTROGONOFE, [{**FRANGO, "quantidade": "1,5"}])

    frango = _item(corpo, "Peito de frango")
    assert (frango["em_estoque"], frango["falta"], frango["situacao"]) == ("1 kg", "0,5 kg", "falta_parte")
    assert corpo["orcamento"]["saldo_antes"] == "R$ 20,00"


# --- voltar atrás (CA-10b, CA-22) ----------------------------------------------------------


def test_corrigir_a_cozinha_para_nao_tem_desfaz_a_lista_e_o_abatimento(tmp_path, planilha_real):
    """O teste nomeado do RNF-09 pela camada MCP: a correção é gravada, e a tool diz o que saiu."""
    estado = tmp_path / "estado.json"
    _galinhada_no_cardapio(estado, planilha_real)

    corpo = _tool(estado, "registrar_cozinha", {"respostas": [{**FOGAO, "resposta": "nao_tem"}]})
    consulta = _tool(estado, "consultar_estado")

    assert corpo["erro"] is None
    assert corpo["listas_retiradas"] == ["Galinhada"]
    assert corpo["fora_do_cardapio"] == ["Galinhada"]
    assert (consulta["cardapio"], consulta["orcamento"]["saldo"], consulta["estoque"]) == ([], "R$ 80,00", [])
    assert _em_disco(estado)["pratos"][0]["compras"] == []


def test_rejeitar_a_receita_devolve_o_saldo(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _galinhada_no_cardapio(estado, planilha_real)

    corpo = _tool(estado, "avaliar_candidata", {"receita": GALINHADA["nome"], "decisao": "rejeitada", "motivo": "enjoou"})

    assert corpo["fora_do_cardapio"] == ["Galinhada"]
    assert _tool(estado, "consultar_estado")["orcamento"]["saldo"] == "R$ 80,00"


def test_descartar_o_prato_devolve_o_saldo(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _galinhada_no_cardapio(estado, planilha_real)

    corpo = _tool(estado, "descartar_prato", {"receita": GALINHADA["nome"], "motivo": "dá trabalho demais"})

    assert corpo["erro"] is None
    assert corpo["fora_do_cardapio"] == ["Galinhada"]
    assert _em_disco(estado)["cardapio"] == []


def test_corrigir_a_despensa_tira_do_cardapio_o_prato_que_deixou_de_fechar(tmp_path, planilha_real):
    """A correção dela é gravada; o prato que contava com o estoque antigo sai do cardápio, sem exceção."""
    estado = tmp_path / "estado.json"
    _galinhada_no_cardapio(estado, planilha_real)

    corpo = _tool(estado, "corrigir_item_da_despensa", {
        "ingrediente": "Peito de frango", "quantidade_em_estoque": "0,5", "quantidade_comprada": "2",
        "unidade": "kg", "preco_pago": "28,00",
    })
    lista = _tool(estado, "montar_lista_de_compras", {"receita": GALINHADA["nome"]})

    assert corpo["erro"] is None
    assert corpo["item"]["em_estoque"] == "0,5 kg"
    assert corpo["fora_do_cardapio"] == ["Galinhada"]
    assert _em_disco(estado)["cardapio"] == []
    assert (lista["liberada"], _item(lista, "Peito de frango")["falta"]) == (True, "0,5 kg")


def test_reenviar_a_lista_de_um_prato_do_cardapio_tira_o_prato_se_ele_deixa_de_fechar(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _galinhada_no_cardapio(estado, planilha_real)

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": GALINHADA["nome"], "ingredientes": [FRANGO, LINGUICA, CREME]})

    assert corpo["fora_do_cardapio"] == ["Galinhada"]
    assert corpo["no_cardapio"] is False
    assert _item(corpo, "Linguiça calabresa")["compra"]["preco_confirmado"] == "R$ 30,00"
    assert _em_disco(estado)["cardapio"] == []


# --- retomada (RNF-05) ---------------------------------------------------------------------


def test_saldo_e_cardapio_sobrevivem_a_um_servidor_novo_e_somem_com_o_estado_ilegivel(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _galinhada_no_cardapio(estado, planilha_real)

    retomado = _tool(estado, "consultar_estado")
    estado.write_text("lixo", encoding="utf-8")
    perdido = _tool(estado, "consultar_estado")

    assert (retomado["cardapio"], retomado["orcamento"]["saldo"]) == (["Galinhada"], "R$ 20,00")
    assert (perdido["cardapio"], perdido["orcamento"]["saldo"]) == ([], "R$ 80,00")
    assert perdido["aviso"]

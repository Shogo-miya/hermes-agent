"""Contratos das tools de requisitos e da lista de compras na camada MCP (fatia 4, CA-09b, RNF-00)."""

import asyncio
import json

from mcp import Client

from cardapio.servidor import criar_servidor

LASANHA = {"nome": "Lasanha à bolonhesa", "url": "https://receitas.example/lasanha", "rendimento_porcoes": 6}
FORNO = {"grupo": "utensilios", "item": "forno"}
BECHAMEL = {"grupo": "tecnicas", "item": "molho béchamel"}
FRIGIDEIRA = {"grupo": "utensilios", "item": "frigideira grande"}
INGREDIENTES = [
    {"ingrediente": "Queijo mussarela", "quantidade": "800", "unidade": "g"},
    {"ingrediente": "Massa para lasanha", "quantidade": "500", "unidade": "g"},
]
TOOLS_DA_FATIA = {"registrar_requisitos", "confirmar_requisitos", "descartar_prato", "montar_lista_de_compras"}


def _tool(caminho_estado, tool, argumentos=None, despensa=None):
    async def executar():
        async with Client(criar_servidor(caminho_estado, despensa)) as cliente:
            resultado = await cliente.call_tool(tool, argumentos or {})
            assert not resultado.is_error
            return json.loads(resultado.content[0].text)

    return asyncio.run(executar())


def _em_disco(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def _responder(estado, *respostas):
    return _tool(estado, "registrar_cozinha", {"respostas": list(respostas)})


def _lasanha_aceita(estado, requisitos=(FORNO, BECHAMEL)):
    _tool(estado, "registrar_candidatas", {"candidatas": [LASANHA]})
    _tool(estado, "avaliar_candidata", {"receita": LASANHA["nome"], "decisao": "aceita"})
    return _tool(estado, "registrar_requisitos", {"receita": LASANHA["nome"], "requisitos": list(requisitos)})


def _lasanha_liberada(estado, despensa=None):
    _lasanha_aceita(estado)
    _responder(estado, {**FORNO, "resposta": "tem"}, {**BECHAMEL, "resposta": "tem"})
    _tool(estado, "confirmar_requisitos", {"receita": LASANHA["nome"]})
    return _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": INGREDIENTES}, despensa)


def test_servidor_expoe_as_tools_da_fatia_4(tmp_path):
    async def listar():
        async with Client(criar_servidor(tmp_path / "estado.json")) as cliente:
            return {t.name for t in (await cliente.list_tools()).tools}

    assert TOOLS_DA_FATIA <= asyncio.run(listar())


def test_registrar_requisitos_devolve_o_que_falta_perguntar(tmp_path):
    estado = tmp_path / "estado.json"
    _responder(estado, {**FORNO, "resposta": "nao_tem"})

    corpo = _lasanha_aceita(estado)

    assert corpo["erro"] is None
    assert corpo["prato"]["situacao"] == "em_avaliacao"
    assert corpo["prato"]["impeditivos"] == [FORNO]
    assert corpo["prato"]["falta_perguntar"] == [BECHAMEL]
    assert _em_disco(estado)["pratos"][0]["requisitos"] == [FORNO, BECHAMEL]


def test_requisito_invalido_devolve_erro_e_o_estado_fica_igual(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_aceita(estado)
    antes = estado.read_bytes()

    corpo = _tool(estado, "registrar_requisitos", {"receita": LASANHA["nome"], "requisitos": [{"grupo": "panelas", "item": "forno"}]})

    assert "grupo" in corpo["erro"]
    assert corpo["prato"] is None
    assert estado.read_bytes() == antes


def test_requisitos_de_receita_que_nao_foi_registrada_devolve_erro(tmp_path):
    estado = tmp_path / "estado.json"

    corpo = _tool(estado, "registrar_requisitos", {"receita": "Lasanha", "requisitos": [FORNO]})

    assert "registrar_candidatas" in corpo["erro"]
    assert not estado.exists()


def test_o_erro_de_receita_nao_registrada_serve_para_a_tool_de_compras_e_para_a_de_descarte(tmp_path):
    # O texto falava em "anotar a resposta dela", que só faz sentido em `avaliar_candidata`.
    estado = tmp_path / "estado.json"

    da_lista = _tool(estado, "montar_lista_de_compras", {"receita": "Lasanha", "ingredientes": INGREDIENTES})
    do_descarte = _tool(estado, "descartar_prato", {"receita": "Lasanha", "motivo": "não tem forno"})

    for corpo in (da_lista, do_descarte):
        assert "registrar_candidatas" in corpo["erro"]
        assert "anotar a resposta" not in corpo["erro"]
        assert "web" in corpo["erro"]
    assert not estado.exists()


# --- a trava na tool (CA-09b, RNF-00) ------------------------------------------------------


def test_pedir_a_lista_com_estado_incompleto_devolve_recusa_com_o_que_falta_perguntar(tmp_path):
    """O teste nomeado do ADR 0002 e do RNF-00: estado incompleto."""
    estado = tmp_path / "estado.json"
    _lasanha_aceita(estado)
    _responder(estado, {**FORNO, "resposta": "tem"})
    _tool(estado, "confirmar_requisitos", {"receita": LASANHA["nome"]})
    antes = estado.read_bytes()

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": INGREDIENTES})

    assert corpo["erro"] is None
    assert corpo["liberada"] is False
    assert corpo["falta_perguntar"] == [BECHAMEL]
    assert corpo["impeditivos"] == []
    assert corpo["itens"] == []
    assert "molho béchamel" in corpo["recusa"]
    assert estado.read_bytes() == antes


def test_pedir_a_lista_com_requisito_impeditivo_devolve_recusa(tmp_path):
    """RNF-00: requisito impeditivo."""
    estado = tmp_path / "estado.json"
    _lasanha_aceita(estado)
    _responder(estado, {**FORNO, "resposta": "nao_tem"}, {**BECHAMEL, "resposta": "tem"})
    _tool(estado, "confirmar_requisitos", {"receita": LASANHA["nome"]})

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": INGREDIENTES})

    assert corpo["liberada"] is False
    assert corpo["impeditivos"] == [FORNO]
    assert corpo["itens"] == []
    assert _em_disco(estado)["pratos"][0]["lista_de_compras"] is None


def test_pedir_a_lista_antes_de_levantar_os_requisitos_devolve_recusa(tmp_path):
    estado = tmp_path / "estado.json"
    _tool(estado, "registrar_candidatas", {"candidatas": [LASANHA]})
    _tool(estado, "avaliar_candidata", {"receita": LASANHA["nome"], "decisao": "aceita"})

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": INGREDIENTES})

    assert corpo["liberada"] is False
    assert "registrar_requisitos" in corpo["recusa"]
    assert _em_disco(estado)["pratos"] == []


def test_pedir_a_lista_sem_ela_confirmar_os_requisitos_devolve_recusa(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_aceita(estado)
    _responder(estado, {**FORNO, "resposta": "tem"}, {**BECHAMEL, "resposta": "tem"})

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": INGREDIENTES})

    assert corpo["liberada"] is False
    assert "confirm" in corpo["recusa"]


def test_a_recusa_nao_olha_os_ingredientes(tmp_path):
    """Com a trava fechada, nem ingrediente inválido vira assunto: nada de compras antes da hora (CA-09)."""
    estado = tmp_path / "estado.json"
    _lasanha_aceita(estado)

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": [{"ingrediente": ""}]})

    assert corpo["erro"] is None
    assert corpo["liberada"] is False


def test_com_tudo_atendido_a_lista_sai_com_necessario_estoque_e_falta_e_nenhum_custo_inventado(tmp_path, planilha_real):
    estado = tmp_path / "estado.json"
    _tool(estado, "ler_despensa", despensa=planilha_real)

    corpo = _lasanha_liberada(estado, planilha_real)

    assert corpo["erro"] is None
    assert corpo["liberada"] is True
    assert corpo["recusa"] is None
    assert [(i["ingrediente"], i["necessario"], i["em_estoque"], i["falta"], i["situacao"]) for i in corpo["itens"]] == [
        ("Queijo mussarela", "0,8 kg", "0,5 kg", "0,3 kg", "falta_parte"),
        ("Massa para lasanha", "0,5 kg", None, "0,5 kg", "nao_esta_na_despensa"),
    ]
    assert all(i["compra"] is None for i in corpo["itens"])
    assert (corpo["orcamento"]["custo"], corpo["orcamento"]["cabe"]) == ("R$ 0,00", None)
    assert corpo["orcamento"]["falta_fechar"] == ["Queijo mussarela", "Massa para lasanha"]
    assert corpo["prato"]["lista_de_compras_liberada"] is True
    assert len(_em_disco(estado)["pratos"][0]["lista_de_compras"]) == 2


def test_lista_liberada_sem_ingredientes_devolve_erro(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_liberada(estado)
    _tool(estado, "registrar_requisitos", {"receita": LASANHA["nome"], "requisitos": [FORNO, BECHAMEL]})
    _tool(estado, "confirmar_requisitos", {"receita": LASANHA["nome"]})

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"]})

    assert corpo["liberada"] is True
    assert "ingredientes" in corpo["erro"]
    assert _em_disco(estado)["pratos"][0]["lista_de_compras"] is None


def test_lista_ja_liberada_e_devolvida_de_novo_sem_reenviar_os_ingredientes(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_liberada(estado)

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"]})

    assert corpo["erro"] is None
    assert [i["ingrediente"] for i in corpo["itens"]] == ["Queijo mussarela", "Massa para lasanha"]


def test_ingrediente_invalido_com_a_trava_aberta_devolve_erro_e_nao_grava(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_liberada(estado)
    antes = estado.read_bytes()

    corpo = _tool(
        estado, "montar_lista_de_compras",
        {"receita": LASANHA["nome"], "ingredientes": [{"ingrediente": "Arroz", "quantidade": "-1", "unidade": "kg"}]},
    )

    assert "maior que zero" in corpo["erro"]
    assert estado.read_bytes() == antes


# --- a invariante em toda gravação (RNF-05a, CA-10b) ---------------------------------------


def test_corrigir_a_cozinha_para_nao_tem_retira_a_lista_ja_liberada(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_liberada(estado)

    corpo = _responder(estado, {**FORNO, "resposta": "nao_tem"})

    assert corpo["erro"] is None
    assert corpo["listas_retiradas"] == ["Lasanha à bolonhesa"]
    assert corpo["pratos"][0]["impeditivos"] == [FORNO]
    assert corpo["pratos"][0]["lista_de_compras_liberada"] is False
    assert _em_disco(estado)["cozinha"]["utensilios"] == {"forno": "nao_tem"}
    assert _em_disco(estado)["pratos"][0]["lista_de_compras"] is None


def test_apagar_uma_resposta_tambem_retira_a_lista(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_liberada(estado)

    corpo = _responder(estado, {**BECHAMEL, "resposta": "nao_respondido"})

    assert corpo["listas_retiradas"] == ["Lasanha à bolonhesa"]
    assert corpo["pratos"][0]["falta_perguntar"] == [BECHAMEL]


def test_rejeitar_a_receita_retira_a_lista_ja_liberada(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_liberada(estado)

    corpo = _tool(estado, "avaliar_candidata", {"receita": LASANHA["nome"], "decisao": "rejeitada", "motivo": "mudou de ideia"})

    assert corpo["erro"] is None
    assert corpo["listas_retiradas"] == ["Lasanha à bolonhesa"]
    assert _em_disco(estado)["pratos"][0]["lista_de_compras"] is None


def test_resposta_da_cozinha_mostra_o_que_ainda_falta_para_cada_prato(tmp_path):
    """CA-08: depois de cada resposta dela, a tool diz o que ainda falta perguntar."""
    estado = tmp_path / "estado.json"
    _lasanha_aceita(estado)

    corpo = _responder(estado, {**FORNO, "resposta": "tem"})

    assert corpo["listas_retiradas"] == []
    assert [(p["nome"], p["falta_perguntar"]) for p in corpo["pratos"]] == [("Lasanha à bolonhesa", [BECHAMEL])]


# --- adaptar e descartar (CA-07d, CA-09c) --------------------------------------------------


def test_adaptar_o_prato_refaz_os_requisitos_e_a_trava_volta_do_zero(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_liberada(estado)
    _responder(estado, {**FORNO, "resposta": "nao_tem"}, {**FRIGIDEIRA, "resposta": "tem"})

    adaptado = _tool(
        estado, "registrar_requisitos",
        {"receita": LASANHA["nome"], "requisitos": [FRIGIDEIRA, BECHAMEL], "adaptacao": "na frigideira, em vez do forno"},
    )
    recusada = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": INGREDIENTES})
    _tool(estado, "confirmar_requisitos", {"receita": LASANHA["nome"]})
    liberada = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": INGREDIENTES})

    assert adaptado["prato"]["adaptacao"] == "na frigideira, em vez do forno"
    assert adaptado["prato"]["requisitos_confirmados"] is False
    assert recusada["liberada"] is False
    assert liberada["liberada"] is True


def test_descartar_prato_grava_o_motivo_e_fecha_a_lista(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_liberada(estado)

    descartado = _tool(estado, "descartar_prato", {"receita": LASANHA["nome"], "motivo": "não tem forno e não quer adaptar"})
    recusada = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": INGREDIENTES})

    assert descartado["prato"]["situacao"] == "descartado"
    assert descartado["prato"]["motivo_do_descarte"] == "não tem forno e não quer adaptar"
    assert recusada["liberada"] is False
    assert _em_disco(estado)["pratos"][0]["lista_de_compras"] is None


def test_descartar_sem_motivo_devolve_erro(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_aceita(estado)
    antes = estado.read_bytes()

    corpo = _tool(estado, "descartar_prato", {"receita": LASANHA["nome"], "motivo": ""})

    assert "motivo" in corpo["erro"]
    assert estado.read_bytes() == antes


def test_confirmar_requisitos_que_nao_foram_levantados_devolve_erro(tmp_path):
    estado = tmp_path / "estado.json"
    _tool(estado, "registrar_candidatas", {"candidatas": [LASANHA]})

    corpo = _tool(estado, "confirmar_requisitos", {"receita": LASANHA["nome"]})

    assert "registrar_requisitos" in corpo["erro"]
    assert corpo["prato"] is None


# --- retomada (RNF-05, CA-23c) -------------------------------------------------------------


def test_consultar_estado_mostra_a_situacao_de_cada_prato(tmp_path):
    estado = tmp_path / "estado.json"
    _lasanha_aceita(estado)
    _responder(estado, {**FORNO, "resposta": "nao_tem"})

    corpo = _tool(estado, "consultar_estado")

    assert corpo["estado"]["pratos"][0]["url"] == LASANHA["url"]
    assert [(p["nome"], p["situacao"], p["impeditivos"]) for p in corpo["situacao_dos_pratos"]] == [
        ("Lasanha à bolonhesa", "em_avaliacao", [FORNO]),
    ]


def test_a_trava_sobrevive_a_um_servidor_novo(tmp_path):
    """RNF-05a: a liberação e a recusa estão no arquivo, não no processo nem na conversa."""
    estado = tmp_path / "estado.json"
    _lasanha_liberada(estado)
    _responder(estado, {**FORNO, "resposta": "nao_tem"})

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": INGREDIENTES})

    assert corpo["liberada"] is False
    assert corpo["impeditivos"] == [FORNO]


def test_estado_ilegivel_fecha_a_trava(tmp_path):
    """RNF-05a: estado perdido significa "não respondido", nunca "atendido"."""
    estado = tmp_path / "estado.json"
    _lasanha_liberada(estado)
    estado.write_text("lixo", encoding="utf-8")

    corpo = _tool(estado, "montar_lista_de_compras", {"receita": LASANHA["nome"], "ingredientes": INGREDIENTES})

    assert corpo["liberada"] is False
    assert "não pôde ser lido" in corpo["aviso"]
    assert "registrar_candidatas" in (corpo["erro"] or corpo["recusa"])

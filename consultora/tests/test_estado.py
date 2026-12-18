"""Contratos do armazenamento do estado (ADR 0003, RNF-05, RNF-05a, RNF-01b)."""

import json
import os
from datetime import datetime
from decimal import Decimal

import pytest

from cardapio import estado as mod
from cardapio.cozinha import Resposta
from cardapio.estado import Estado, carregar, gravar

AGORA = datetime(2026, 12, 16, 10, 30, 0)


def test_arquivo_inexistente_vira_estado_vazio(tmp_path):
    carga = carregar(tmp_path / "estado.json")

    assert carga.estado == Estado()
    assert carga.aviso is None


def test_estado_vazio_tem_orcamento_cheio_e_nada_respondido():
    vazio = Estado()

    assert vazio.orcamento_inicial == Decimal("80.00")
    for grupo in ("utensilios", "tecnicas", "gas_energia", "geladeira_tempo"):
        assert getattr(vazio.cozinha, grupo) == {}


def test_json_invalido_vira_estado_vazio_e_preserva_o_arquivo(tmp_path):
    caminho = tmp_path / "estado.json"
    caminho.write_text("{isto nao e json", encoding="utf-8")

    carga = carregar(caminho, agora=AGORA)

    assert carga.estado == Estado()
    assert carga.aviso
    assert not caminho.exists()
    preservado = tmp_path / "estado.ilegivel-20261216-103000.json"
    assert preservado.read_text(encoding="utf-8") == "{isto nao e json"


@pytest.mark.parametrize(
    "conteudo",
    [
        {"versao_schema": 999},
        {"versao_schema": 1, "campo_desconhecido": True},
        {"versao_schema": 1, "cozinha": {"utensilios": {"forno": "talvez"}}},
        {"versao_schema": 1, "orcamento_inicial": 80.0},
        ["lista", "no", "lugar", "de", "objeto"],
    ],
    ids=["versao_antiga", "campo_extra", "valor_fora_dos_tres", "dinheiro_em_float", "nao_e_objeto"],
)
def test_json_fora_do_schema_e_ilegivel(tmp_path, conteudo):
    caminho = tmp_path / "estado.json"
    caminho.write_text(json.dumps(conteudo), encoding="utf-8")

    carga = carregar(caminho, agora=AGORA)

    assert carga.estado == Estado()
    assert carga.aviso
    assert (tmp_path / "estado.ilegivel-20261216-103000.json").exists()


def test_gravar_e_carregar_devolve_o_mesmo_estado(tmp_path):
    caminho = tmp_path / "estado.json"
    original = Estado().com_resposta("utensilios", "forno", Resposta.NAO_TEM)

    gravar(caminho, original)

    assert carregar(caminho).estado == original


def test_com_resposta_nao_altera_o_estado_de_origem():
    origem = Estado()

    origem.com_resposta("tecnicas", "massa fresca", Resposta.TEM)

    assert origem == Estado()


def test_dinheiro_vai_para_o_json_como_texto_decimal(tmp_path):
    caminho = tmp_path / "estado.json"

    gravar(caminho, Estado())

    bruto = json.loads(caminho.read_text(encoding="utf-8"))
    assert bruto["orcamento_inicial"] == "80.00"


def test_gravar_cria_a_pasta_que_falta(tmp_path):
    caminho = tmp_path / "pasta" / "nova" / "estado.json"

    gravar(caminho, Estado())

    assert carregar(caminho).estado == Estado()


def test_gravacao_interrompida_deixa_o_arquivo_anterior_intacto(tmp_path, monkeypatch):
    caminho = tmp_path / "estado.json"
    gravar(caminho, Estado())
    antes = caminho.read_bytes()

    def falha(origem, destino):
        raise OSError("disco cheio")

    monkeypatch.setattr(mod.os, "replace", falha)
    novo = Estado().com_resposta("utensilios", "forno", Resposta.TEM)

    with pytest.raises(OSError):
        gravar(caminho, novo)

    assert caminho.read_bytes() == antes
    assert os.listdir(tmp_path) == ["estado.json"]


# --- despensa no estado (fatia 1) --------------------------------------------------------


def _despensa_real(planilha_real):
    from cardapio.despensa import montar_despensa
    from cardapio.planilha import ler_planilha

    return montar_despensa(ler_planilha(planilha_real))


def test_estado_vazio_nao_tem_despensa():
    assert Estado().despensa is None


def test_estado_da_fatia_0_continua_legivel(tmp_path):
    caminho = tmp_path / "estado.json"
    caminho.write_text(json.dumps({"versao_schema": 1, "orcamento_inicial": "80.00", "cozinha": {}}), encoding="utf-8")

    carga = carregar(caminho)

    assert carga.aviso is None
    assert carga.estado.despensa is None


def test_despensa_gravada_volta_igual_e_em_texto_decimal(tmp_path, planilha_real):
    caminho = tmp_path / "estado.json"
    original = Estado().com_despensa(_despensa_real(planilha_real))

    gravar(caminho, original)

    assert carregar(caminho).estado == original
    bruto = json.loads(caminho.read_text(encoding="utf-8"))
    cobertura = next(i for i in bruto["despensa"]["itens"] if i["ingrediente"] == "Cobertura de chocolate")
    assert cobertura["preco_pago"] == "79.90"
    assert cobertura["pendencias"][0]["tipo"] == "sem_gramatura"
    assert "custo_unitario" not in cobertura


def test_numero_em_ponto_flutuante_na_despensa_torna_o_arquivo_ilegivel(tmp_path, planilha_real):
    caminho = tmp_path / "estado.json"
    gravar(caminho, Estado().com_despensa(_despensa_real(planilha_real)))
    bruto = json.loads(caminho.read_text(encoding="utf-8"))
    bruto["despensa"]["itens"][0]["preco_pago"] = 24.9
    caminho.write_text(json.dumps(bruto), encoding="utf-8")

    carga = carregar(caminho, agora=AGORA)

    assert carga.estado == Estado()
    assert carga.aviso


# --- cozinha no estado (fatia 2) ---------------------------------------------------------


def test_resposta_da_cozinha_vai_para_o_json_como_um_dos_tres_valores(tmp_path):
    caminho = tmp_path / "estado.json"

    gravar(caminho, Estado().com_resposta("utensilios", "forno", Resposta.NAO_TEM))

    assert json.loads(caminho.read_text(encoding="utf-8"))["cozinha"]["utensilios"] == {"forno": "nao_tem"}


def test_com_resposta_preserva_a_despensa(planilha_real):
    com_despensa = Estado().com_despensa(_despensa_real(planilha_real))

    novo = com_despensa.com_resposta("tecnicas", "massa fresca", Resposta.TEM)

    assert novo.despensa == com_despensa.despensa
    assert novo.cozinha.resposta("tecnicas", "massa fresca") is Resposta.TEM


# --- receitas candidatas (fatia 3) -------------------------------------------------------

CANDIDATA = {"nome": "Feijoada simples", "url": "https://receitas.example/feijoada", "rendimento_porcoes": 6}


def _com_candidata_rejeitada():
    from cardapio.receitas import avaliar_candidata, registrar_candidatas

    candidatas, _ = registrar_candidatas((), [CANDIDATA])
    return Estado().com_candidatas(avaliar_candidata(candidatas, "Feijoada simples", "rejeitada", "dá trabalho demais")[0])


def test_estado_vazio_nao_tem_candidatas():
    assert Estado().candidatas == ()


def test_estado_da_fatia_2_sem_candidatas_continua_legivel(tmp_path):
    caminho = tmp_path / "estado.json"
    caminho.write_text(json.dumps({"versao_schema": 1, "cozinha": {"utensilios": {"forno": "nao_tem"}}}), encoding="utf-8")

    carga = carregar(caminho)

    assert carga.aviso is None
    assert carga.estado.candidatas == ()
    assert carga.estado.cozinha.resposta("utensilios", "forno") is Resposta.NAO_TEM


def test_candidata_rejeitada_volta_do_arquivo_com_a_fonte_e_o_motivo(tmp_path):
    caminho = tmp_path / "estado.json"
    estado = _com_candidata_rejeitada()

    gravar(caminho, estado)

    assert carregar(caminho).estado == estado
    assert json.loads(caminho.read_text(encoding="utf-8"))["candidatas"] == [
        {**CANDIDATA, "situacao": "rejeitada", "motivo_da_rejeicao": "dá trabalho demais"},
    ]


@pytest.mark.parametrize(
    "candidata",
    [
        {"nome": "Feijoada simples"},
        {**CANDIDATA, "url": "feijoada"},
        {**CANDIDATA, "situacao": "rejeitada"},
        {**CANDIDATA, "situacao": "aceita", "motivo_da_rejeicao": "não gostou"},
        {**CANDIDATA, "rendimento_porcoes": 0},
        {**CANDIDATA, "custo": "12.00"},
    ],
    ids=["sem_url", "url_que_nao_e_endereco", "rejeitada_sem_motivo", "aceita_com_motivo", "rendimento_zero", "campo_extra"],
)
def test_candidata_fora_do_schema_torna_o_arquivo_ilegivel(tmp_path, candidata):
    """RNF-03: no arquivo não existe receita sem fonte nem rejeição sem motivo."""
    caminho = tmp_path / "estado.json"
    caminho.write_text(json.dumps({"versao_schema": 1, "candidatas": [candidata]}), encoding="utf-8")

    carga = carregar(caminho, agora=AGORA)

    assert carga.aviso
    assert carga.estado == Estado()


def test_com_candidatas_preserva_a_cozinha_e_nao_altera_a_origem():
    origem = Estado().com_resposta("utensilios", "forno", Resposta.NAO_TEM)

    novo = origem.com_candidatas(_com_candidata_rejeitada().candidatas)

    assert origem.candidatas == ()
    assert novo.cozinha == origem.cozinha


# --- pratos e a invariante (fatia 4) -----------------------------------------------------

LASANHA = {"nome": "Lasanha à bolonhesa", "url": "https://receitas.example/lasanha", "rendimento_porcoes": 6}
FORNO = {"grupo": "utensilios", "item": "forno"}


def _com_lista_liberada():
    """Lasanha aceita, com o forno respondido, os requisitos confirmados e a lista de compras liberada."""
    from cardapio.compras import interpretar_ingredientes
    from cardapio.pratos import com_lista_de_compras, confirmar_requisitos, registrar_requisitos
    from cardapio.receitas import avaliar_candidata, registrar_candidatas

    candidatas, _ = registrar_candidatas((), [LASANHA])
    candidatas, _ = avaliar_candidata(candidatas, LASANHA["url"], "aceita")
    estado = Estado().com_candidatas(candidatas).com_resposta("utensilios", "forno", Resposta.TEM)
    pratos = confirmar_requisitos(registrar_requisitos((), candidatas[0], estado.cozinha, [FORNO]), candidatas[0])
    ingredientes = interpretar_ingredientes([{"ingrediente": "Queijo mussarela", "quantidade": "300", "unidade": "g"}])
    return estado.com_pratos(com_lista_de_compras(pratos, candidatas[0], estado.cozinha, ingredientes))


def test_estado_vazio_nao_tem_pratos_e_nao_viola_a_invariante():
    assert Estado().pratos == ()
    assert mod.violacoes(Estado()) == ()


def test_estado_da_fatia_3_sem_pratos_continua_legivel(tmp_path):
    caminho = tmp_path / "estado.json"
    caminho.write_text(json.dumps({"versao_schema": 1, "candidatas": [CANDIDATA]}), encoding="utf-8")

    carga = carregar(caminho)

    assert carga.aviso is None
    assert carga.estado.pratos == ()


def test_prato_com_lista_liberada_volta_do_arquivo(tmp_path):
    caminho = tmp_path / "estado.json"
    estado = _com_lista_liberada()

    gravar(caminho, estado)

    assert carregar(caminho).estado == estado
    assert json.loads(caminho.read_text(encoding="utf-8"))["pratos"] == [{
        "url": LASANHA["url"],
        "requisitos": [FORNO],
        "requisitos_confirmados": True,
        "adaptacao": None,
        "motivo_do_descarte": None,
        "lista_de_compras": [{
            "ingrediente": "Queijo mussarela", "quantidade": "300", "unidade": "g",
            "item_da_despensa": None, "correspondencia_confirmada": False,
        }],
        "compras": [],
        "rendimento_confirmado": None,
        "preco_escolhido": None,
    }]


def test_gravacao_que_violaria_a_invariante_deixa_o_arquivo_como_estava(tmp_path):
    """ADR 0003, regra 1: se a invariante falhar, nada é gravado."""
    caminho = tmp_path / "estado.json"
    liberado = _com_lista_liberada()
    gravar(caminho, liberado)
    antes = caminho.read_bytes()
    sem_forno = liberado.com_resposta("utensilios", "forno", Resposta.NAO_TEM)

    with pytest.raises(mod.InvarianteViolada, match="forno"):
        gravar(caminho, sem_forno)

    assert caminho.read_bytes() == antes
    assert not list(tmp_path.glob(".estado-*"))


def test_gravacao_que_violaria_a_invariante_nao_cria_o_arquivo(tmp_path):
    caminho = tmp_path / "estado.json"

    with pytest.raises(mod.InvarianteViolada):
        gravar(caminho, _com_lista_liberada().com_resposta("utensilios", "forno", Resposta.NAO_RESPONDIDO))

    assert not caminho.exists()


def test_reavaliar_retira_a_lista_e_o_estado_volta_a_poder_ser_gravado(tmp_path):
    caminho = tmp_path / "estado.json"
    sem_forno = _com_lista_liberada().com_resposta("utensilios", "forno", Resposta.NAO_TEM)

    reavaliado, retiradas = mod.reavaliar(sem_forno)
    gravar(caminho, reavaliado)

    assert retiradas == ("Lasanha à bolonhesa",)
    assert carregar(caminho).estado.pratos[0].lista_de_compras is None
    assert carregar(caminho).estado.pratos[0].requisitos_confirmados is True


def test_reavaliar_nao_mexe_em_estado_que_respeita_a_invariante():
    liberado = _com_lista_liberada()

    assert mod.reavaliar(liberado) == (liberado, ())


def test_arquivo_que_viola_a_invariante_e_ilegivel(tmp_path):
    """RNF-05a: a regra sobrevive ao reinício. Um arquivo mexido por fora não libera compra nenhuma."""
    caminho = tmp_path / "estado.json"
    bruto = json.loads(_com_lista_liberada().model_dump_json())
    bruto["cozinha"]["utensilios"] = {"forno": "nao_tem"}
    caminho.write_text(json.dumps(bruto), encoding="utf-8")

    carga = carregar(caminho, agora=AGORA)

    assert carga.estado == Estado()
    assert "não pôde ser lido" in carga.aviso
    assert (tmp_path / "estado.ilegivel-20261216-103000.json").exists()


@pytest.mark.parametrize(
    "prato",
    [
        {"url": LASANHA["url"], "requisitos_confirmados": True},
        {"url": LASANHA["url"], "requisitos": [FORNO], "lista_de_compras": []},
        {"url": LASANHA["url"], "requisitos": [{"grupo": "panelas", "item": "forno"}]},
        {"url": LASANHA["url"], "requisitos": [FORNO], "situacao": "viavel"},
    ],
    ids=["confirmado_sem_requisitos", "lista_sem_confirmacao", "grupo_desconhecido", "campo_extra"],
)
def test_prato_fora_do_schema_torna_o_arquivo_ilegivel(tmp_path, prato):
    caminho = tmp_path / "estado.json"
    caminho.write_text(json.dumps({"versao_schema": 1, "candidatas": [LASANHA], "pratos": [prato]}), encoding="utf-8")

    carga = carregar(caminho, agora=AGORA)

    assert carga.aviso
    assert carga.estado == Estado()


# --- compras, cardápio e orçamento (fatia 5) ---------------------------------------------


def _galinhada_no_cardapio():
    from apoio_compras import galinhada_no_cardapio

    return galinhada_no_cardapio()


def test_estado_vazio_nao_tem_cardapio():
    assert Estado().cardapio == ()


def test_estado_da_fatia_4_sem_compras_nem_cardapio_continua_legivel(tmp_path):
    caminho = tmp_path / "estado.json"
    bruto = json.loads(_com_lista_liberada().model_dump_json())
    del bruto["cardapio"]
    for prato in bruto["pratos"]:
        del prato["compras"]
        prato["lista_de_compras"] = [{"ingrediente": "Queijo mussarela", "quantidade": "300", "unidade": "g"}]
    caminho.write_text(json.dumps(bruto), encoding="utf-8")

    carga = carregar(caminho)

    assert carga.aviso is None
    assert carga.estado == _com_lista_liberada()


def test_compra_e_cardapio_voltam_do_arquivo_com_o_dinheiro_em_texto_decimal(tmp_path):
    caminho = tmp_path / "estado.json"
    estado = _galinhada_no_cardapio()

    gravar(caminho, estado)

    bruto = json.loads(caminho.read_text(encoding="utf-8"))
    assert carregar(caminho).estado == estado
    assert bruto["cardapio"] == ["https://receitas.example/galinhada"]
    assert bruto["pratos"][0]["compras"] == [{
        "ingrediente": "Linguiça calabresa",
        "embalagem": "0.5",
        "unidade_base": "kg",
        "preco_estimado": None,
        "fonte": None,
        "preco_confirmado": "30.00",
    }]


def test_resposta_corrigida_para_nao_tem_depois_da_liberacao_desfaz_lista_e_abatimento(tmp_path):
    """Teste nomeado do RNF-09, agora inteiro: a lista sai, o prato sai do cardápio e o valor volta ao orçamento."""
    from cardapio import relato

    caminho = tmp_path / "estado.json"
    aceito = _galinhada_no_cardapio()
    gravar(caminho, aceito)
    assert relato.descrever_orcamento(aceito.quadro)["saldo"] == "R$ 20,00"
    sem_fogao = aceito.com_resposta("utensilios", "fogão de 4 bocas", Resposta.NAO_TEM)

    with pytest.raises(mod.InvarianteViolada):
        gravar(caminho, sem_fogao)
    reavaliado, retiradas = mod.reavaliar(sem_fogao)
    gravar(caminho, reavaliado)

    gravado = carregar(caminho).estado
    assert retiradas == ("Galinhada",)
    assert gravado.pratos[0].lista_de_compras is None
    assert gravado.pratos[0].compras == ()
    assert gravado.cardapio == ()
    assert relato.descrever_orcamento(gravado.quadro)["saldo"] == "R$ 80,00"
    assert relato.descrever_estoque(gravado.quadro) == []


def test_gravacao_de_cardapio_que_estoura_o_orcamento_deixa_o_arquivo_como_estava(tmp_path):
    """CA-13 na camada da invariante: nem um defeito em outra tool grava um cardápio que passa dos R$ 80,00."""
    from apoio_compras import ESTROGONOFE, GALINHADA, estrogonofe_com_precos

    caminho = tmp_path / "estado.json"
    estado = estrogonofe_com_precos(_galinhada_no_cardapio())
    gravar(caminho, estado)
    antes = caminho.read_bytes()

    with pytest.raises(mod.InvarianteViolada, match="orçamento"):
        gravar(caminho, estado.com_cardapio((GALINHADA["url"], ESTROGONOFE["url"])))

    assert caminho.read_bytes() == antes


def test_arquivo_com_prato_no_cardapio_sem_a_trava_e_ilegivel(tmp_path):
    """RNF-05a: valor abatido do orçamento com requisito que não está atendido não sobrevive à leitura."""
    caminho = tmp_path / "estado.json"
    bruto = json.loads(_galinhada_no_cardapio().model_dump_json())
    bruto["cozinha"]["utensilios"]["fogão de 4 bocas"] = "nao_tem"
    caminho.write_text(json.dumps(bruto), encoding="utf-8")

    carga = carregar(caminho, agora=AGORA)

    assert carga.estado == Estado()
    assert carga.aviso


@pytest.mark.parametrize(
    "alterar",
    [
        lambda bruto: bruto["pratos"][0].update(lista_de_compras=None),
        lambda bruto: bruto["pratos"][0]["compras"].append(dict(bruto["pratos"][0]["compras"][0])),
        lambda bruto: bruto["pratos"][0]["compras"][0].update(ingrediente="Presunto"),
        lambda bruto: bruto["pratos"][0]["compras"][0].update(preco_confirmado=30.0),
        lambda bruto: bruto["pratos"][0]["compras"][0].update(preco_confirmado=None),
        lambda bruto: bruto["pratos"][0]["compras"][0].update(embalagem="0"),
        lambda bruto: bruto.update(cardapio=bruto["cardapio"] * 2),
    ],
    ids=[
        "compra_sem_lista", "compra_repetida", "compra_de_ingrediente_fora_da_lista", "preco_em_ponto_flutuante",
        "compra_sem_preco", "embalagem_zero", "prato_repetido_no_cardapio",
    ],
)
def test_compra_ou_cardapio_fora_do_schema_torna_o_arquivo_ilegivel(tmp_path, alterar):
    caminho = tmp_path / "estado.json"
    bruto = json.loads(_galinhada_no_cardapio().model_dump_json())
    alterar(bruto)
    caminho.write_text(json.dumps(bruto), encoding="utf-8")

    carga = carregar(caminho, agora=AGORA)

    assert carga.aviso
    assert carga.estado == Estado()

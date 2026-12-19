"""Começar do zero: o estado é arquivado, não apagado (fatia 7: CA-23c, ADR 0003 e ADR 0004)."""

from datetime import datetime

from apoio_compras import estado_base, galinhada_no_cardapio

from cardapio import recomeco
from cardapio.estado import Estado, arquivar, carregar, gravar

AGORA = datetime(2026, 12, 18, 14, 3, 1)


def test_arquivar_guarda_o_estado_com_outro_nome_e_deixa_o_caminho_livre(tmp_path):
    caminho = tmp_path / "estado.json"
    gravar(caminho, galinhada_no_cardapio())
    conteudo = caminho.read_bytes()

    arquivado = arquivar(caminho, AGORA)

    assert arquivado == tmp_path / "estado.arquivado-20261218-140301.json"
    assert arquivado.read_bytes() == conteudo
    assert not caminho.exists()


def test_depois_de_arquivar_o_estado_e_o_vazio_e_sem_aviso(tmp_path):
    """Estado vazio: nada respondido sobre a cozinha, nenhum prato aceito, orçamento cheio (RNF-05a)."""
    caminho = tmp_path / "estado.json"
    gravar(caminho, galinhada_no_cardapio())

    arquivar(caminho, AGORA)
    carga = carregar(caminho)

    assert carga.estado == Estado() and carga.aviso is None


def test_o_estado_arquivado_continua_legivel(tmp_path):
    """Nada se perde: o arquivo antigo pode ser lido de volta."""
    caminho = tmp_path / "estado.json"
    antes = galinhada_no_cardapio()
    gravar(caminho, antes)

    arquivado = arquivar(caminho, AGORA)

    assert carregar(arquivado).estado == antes


def test_arquivar_sem_arquivo_nao_faz_nada(tmp_path):
    assert arquivar(tmp_path / "estado.json", AGORA) is None
    assert list(tmp_path.iterdir()) == []


def test_estado_vazio_nao_tem_o_que_apagar():
    assert recomeco.o_que_sera_apagado(Estado()) is None


def test_o_que_sera_apagado_lista_o_que_ela_perderia():
    """A confirmação é dela: o agente precisa poder dizer o que some (CA-23c)."""
    descrito = recomeco.o_que_sera_apagado(galinhada_no_cardapio())

    assert descrito["despensa_conferida"] is True
    assert descrito["respostas_sobre_a_cozinha"] == 2
    assert descrito["receitas"] == ["Galinhada"]
    assert descrito["pratos_no_cardapio"] == ["Galinhada"]
    assert descrito["saldo_do_orcamento"] == "R$ 20,00"


def test_o_que_sera_apagado_conta_a_despensa_mesmo_sem_prato():
    descrito = recomeco.o_que_sera_apagado(estado_base())

    assert descrito["despensa_conferida"] is True
    assert (descrito["receitas"], descrito["pratos_no_cardapio"]) == ([], [])
    assert descrito["saldo_do_orcamento"] == "R$ 80,00"

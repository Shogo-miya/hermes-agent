"""O resumo do cardápio e o arquivo final (fatia 7: CA-23, CA-23b, CA-19b).

O estado dos testes, com as contas à mão sobre a planilha real (`apoio_preco.py`):
- Carne moída com batata: sem compra; lote R$ 54,00; 6 porções, R$ 9,00 cada; mínimo R$ 10,00;
  ela escolheu R$ 15,00 e lucra R$ 4,50 por porção.
- Queijo na chapa: compra 1 pacote de 500 g por R$ 22,00; lote 20,00 + 13,20 = R$ 33,20; 4 porções,
  R$ 8,30 cada; mínimo 8,30 ÷ 0,90 = 9,2222, para cima: R$ 9,23. Ela ainda não escolheu o preço.
- Orçamento: R$ 80,00 − R$ 22,00 = R$ 58,00.
"""

import json
import re
from datetime import datetime
from decimal import Decimal

from apoio_compras import estado_base
from apoio_preco import CARNE, INGREDIENTES_DO_QUEIJO, PRECO_DO_QUEIJO, QUEIJO, carne_pronta, escolher, pronto

from cardapio import resumo
from cardapio.estado import Estado

AGORA = datetime(2026, 12, 18, 14, 3, 1)
VALOR_EM_REAIS = re.compile(r"R\$ -?[\d.]+,\d+")


def _dois_pratos() -> Estado:
    return pronto(QUEIJO, INGREDIENTES_DO_QUEIJO, PRECO_DO_QUEIJO, estado=escolher(carne_pronta(), CARNE, "15,00"))


def _prato(resumido: dict, nome: str) -> dict:
    return next(p for p in resumido["pratos"] if p["prato"] == nome)


def test_resumo_de_cardapio_vazio_nao_tem_prato_nem_gasto():
    resumido = resumo.resumir(estado_base().quadro)

    assert (resumido["pratos"], resumido["quantos_pratos"]) == ([], 0)
    assert (resumido["orcamento"]["gasto"], resumido["orcamento"]["saldo"]) == ("R$ 0,00", "R$ 80,00")
    assert resumido["completo"] is False


def test_resumo_traz_os_pratos_aceitos_na_ordem_com_a_fonte_de_cada_um():
    """CA-23: pratos aceitos. RNF-03: toda receita com a URL de origem."""
    resumido = resumo.resumir(_dois_pratos().quadro)

    assert [(p["prato"], p["fonte"]) for p in resumido["pratos"]] == [
        ("Carne moída com batata", CARNE["url"]), ("Queijo na chapa", QUEIJO["url"]),
    ]
    assert resumido["quantos_pratos"] == 2


def test_resumo_traz_as_compras_de_cada_prato_e_o_saldo_do_orcamento():
    """CA-23: compras necessárias e saldo do orçamento."""
    resumido = resumo.resumir(_dois_pratos().quadro)

    assert _prato(resumido, "Carne moída com batata")["compras"] == []
    queijo = _prato(resumido, "Queijo na chapa")
    assert queijo["compras"] == [{
        "ingrediente": "Queijo mussarela", "conta": "1 embalagem de 0,5 kg × R$ 22,00 = R$ 22,00", "custo": "R$ 22,00",
    }]
    assert queijo["custo_das_compras"] == "R$ 22,00"
    assert resumido["orcamento"] == {
        "inicial": "R$ 80,00", "gasto": "R$ 22,00", "saldo": "R$ 58,00", "conta": "R$ 80,00 − R$ 22,00 = R$ 58,00",
    }


def test_resumo_traz_cmv_preco_escolhido_e_lucro_por_prato():
    """CA-23: CMV, preço escolhido e lucro por prato. O caso de referência do CA-20 aparece inteiro."""
    carne = _prato(resumo.resumir(_dois_pratos().quadro), "Carne moída com batata")

    assert (carne["rendimento"], carne["cmv_do_lote"], carne["cmv_por_porcao"]) == (6, "R$ 54,00", "R$ 9,00")
    assert (carne["preco_minimo"], carne["preco_escolhido"], carne["lucro_por_porcao"]) == ("R$ 10,00", "R$ 15,00", "R$ 4,50")
    assert carne["falta"] is None


def test_resumo_diz_o_que_falta_em_cada_prato_e_no_cardapio():
    resumido = resumo.resumir(_dois_pratos().quadro)
    queijo = _prato(resumido, "Queijo na chapa")

    assert (queijo["cmv_por_porcao"], queijo["preco_minimo"]) == ("R$ 8,30", "R$ 9,23")
    assert queijo["preco_escolhido"] is None and queijo["lucro_por_porcao"] is None
    assert "escolher o preço" in queijo["falta"]
    assert resumido["completo"] is False
    assert resumido["falta"] == [f"Queijo na chapa: {queijo['falta']}"]


def test_resumo_fica_completo_quando_todo_prato_tem_preco_escolhido():
    estado = escolher(_dois_pratos(), QUEIJO, "12,00")

    resumido = resumo.resumir(estado.quadro)

    assert resumido["completo"] is True and resumido["falta"] == []


def test_sugestao_de_fechamento_segue_o_ca_23b():
    """Sugere 3 a 5 pratos, e para quando o orçamento acaba. A decisão continua dela."""
    poucos = resumo.sugestao(2, Decimal("58.00"))
    dentro = resumo.sugestao(4, Decimal("10.00"))
    sem_saldo = resumo.sugestao(2, Decimal("0.00"))

    assert "3 a 5" in poucos and "decisão é dela" in poucos
    assert "3 a 5" in dentro and "fechar" in dentro
    assert "orçamento acabou" in sem_saldo
    assert "Ainda não há prato" in resumo.sugestao(0, Decimal("80.00"))


def test_texto_do_arquivo_tem_o_conteudo_do_resumo_e_a_data():
    """CA-23b: o arquivo tem o mesmo conteúdo do CA-23."""
    resumido = resumo.resumir(_dois_pratos().quadro)

    texto = resumo.em_texto(resumido, AGORA)

    assert "Sabor da Maria" in texto and "18/12/2026" in texto
    for trecho in (
        "Carne moída com batata", CARNE["url"], "6 porções", "R$ 54,00", "R$ 9,00", "R$ 15,00", "R$ 4,50",
        "Queijo na chapa", "1 embalagem de 0,5 kg × R$ 22,00 = R$ 22,00", "R$ 33,20", "R$ 8,30", "R$ 9,23",
        "R$ 80,00", "R$ 58,00", "escolher o preço",
    ):
        assert trecho in texto, trecho


def test_todo_valor_em_reais_do_arquivo_saiu_do_resumo_calculado():
    """CA-19b: o texto só repete valores que as contas produziram; não soma nem arredonda de novo."""
    resumido = resumo.resumir(_dois_pratos().quadro)

    no_texto = set(VALOR_EM_REAIS.findall(resumo.em_texto(resumido, AGORA)))

    assert no_texto <= set(VALOR_EM_REAIS.findall(json.dumps(resumido, ensure_ascii=False)))
    assert "R$ 4,50" in no_texto


def test_texto_avisa_do_preco_que_da_prejuizo():
    estado = escolher(_dois_pratos(), QUEIJO, "9,00")

    texto = resumo.em_texto(resumo.resumir(estado.quadro), AGORA)

    assert "R$ 9,23" in texto and "perde" in texto


def test_texto_diz_o_que_a_conta_nao_inclui():
    """CA-16d e seção 5 da spec: o custo é só de ingredientes, sem perdas."""
    texto = resumo.em_texto(resumo.resumir(_dois_pratos().quadro), AGORA)

    assert "embalagem" in texto and "perdas" in texto


def test_arquivo_e_gravado_na_pasta_e_substitui_o_anterior(tmp_path):
    pasta = tmp_path / "ainda" / "nao" / "existe"

    primeiro = resumo.gravar_arquivo(pasta, "primeira versão\n")
    segundo = resumo.gravar_arquivo(pasta, "segunda versão\n")

    assert primeiro == segundo == pasta / resumo.NOME_DO_ARQUIVO
    assert segundo.read_text(encoding="utf-8") == "segunda versão\n"
    assert [p.name for p in pasta.iterdir()] == [resumo.NOME_DO_ARQUIVO]

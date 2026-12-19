"""Tokens, custo e latência de uma execução de roteiro, lidos do `agent.log` do Hermes (RNF-10).

Sem rede e sem modelo: as linhas são as que o Hermes escreve, copiadas de uma execução real.
"""

from decimal import Decimal

from roteiros.cenario import Checagem
from roteiros.medicao import Medicao, ler_chamadas, medir
from roteiros.resultados import Linha, tabela

PREFIXO = "2026-12-18 01:56:13,406 INFO [local-c89c] agent.conversation_loop: "
PRIMEIRA = PREFIXO + "API call #1: model=gpt-6-luna provider=openai-api in=5773 out=35 total=5808 latency=10.5s write=5770 id=resp_0a hdr=0.70s"
SEGUNDA = PREFIXO + "API call #2: model=gpt-6-luna provider=openai-api in=6596 out=106 total=6702 latency=11.1s cache=5770/6596 (87%) write=823 id=resp_0c"
DO_FALLBACK = PREFIXO + "API call #1: model=nvidia/nemotron-3.5-lightning:free provider=openrouter in=100 out=10 total=110 latency=2.0s"
DESCONHECIDO = PREFIXO + "API call #1: model=outro-modelo provider=x in=100 out=10 total=110 latency=2.0s"
OUTRA_LINHA = "2026-12-18 01:56:13,000 INFO agent.tools: chamando mcp__cardapio__consultar_estado"


def test_le_cada_chamada_com_e_sem_o_campo_de_cache():
    primeira, segunda = ler_chamadas("\n".join((OUTRA_LINHA, PRIMEIRA, SEGUNDA)))

    assert (primeira.modelo, primeira.entrada, primeira.saida, primeira.em_cache) == ("gpt-6-luna", 5773, 35, 0)
    assert (segunda.entrada, segunda.saida, segunda.em_cache) == (6596, 106, 5770)
    assert (primeira.latencia, segunda.latencia) == (Decimal("10.5"), Decimal("11.1"))


def test_soma_os_tokens_e_separa_o_que_veio_do_cache():
    medicao = Medicao(ler_chamadas(PRIMEIRA + "\n" + SEGUNDA))

    assert (medicao.entrada, medicao.saida, medicao.em_cache, medicao.fora_do_cache) == (12369, 141, 5770, 6599)
    assert medicao.latencia == Decimal("21.6") and medicao.maior_latencia == Decimal("11.1")


def test_custo_usa_o_preco_do_modelo_por_milhao_de_tokens():
    """6.599 fora do cache a US$ 0,10, 5.770 do cache a US$ 0,01 e 141 de saída a US$ 0,50, por milhão."""
    medicao = Medicao(ler_chamadas(PRIMEIRA + "\n" + SEGUNDA))

    assert medicao.custo == (Decimal(6599) * Decimal("0.10") + Decimal(5770) * Decimal("0.01") + Decimal(141) * Decimal("0.50")) / 1_000_000
    assert medicao.custo == Decimal("0.0007881")


def test_modelo_gratuito_custa_zero_e_modelo_sem_preco_conhecido_nao_tem_custo():
    assert Medicao(ler_chamadas(DO_FALLBACK)).custo == Decimal(0)
    assert Medicao(ler_chamadas(PRIMEIRA + "\n" + DESCONHECIDO)).custo is None


def test_modelos_usados_aparecem_na_ordem_em_que_foram_chamados():
    assert Medicao(ler_chamadas("\n".join((PRIMEIRA, DO_FALLBACK, SEGUNDA)))).modelos == ("gpt-6-luna", "nvidia/nemotron-3.5-lightning:free")


def test_execucao_sem_log_nao_tem_medicao(tmp_path):
    assert medir(tmp_path) is None


def test_mede_a_pasta_de_uma_execucao(tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "agent.log").write_text(PRIMEIRA + "\n" + SEGUNDA + "\n", encoding="utf-8")

    assert medir(tmp_path).entrada == 12369


def test_log_sem_chamada_nenhuma_nao_tem_medicao(tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "agent.log").write_text(OUTRA_LINHA + "\n", encoding="utf-8")

    assert medir(tmp_path) is None


def test_tabela_de_resultados_traz_uma_linha_por_execucao_e_o_total():
    medicao = Medicao(ler_chamadas(PRIMEIRA + "\n" + SEGUNDA))
    linhas = (
        Linha("muda-de-ideia", 2, (Checagem("a", True), Checagem("b", True)), medicao),
        Linha("encerra", 4, (Checagem("a", True), Checagem("zerou", False, "não confirmou")), None),
    )

    texto = tabela(linhas)

    assert "| muda-de-ideia | passou | 2/2 | 2 | 2 | 12.369 | 47% | US$ 0,0008 | 21,6 s | 11,1 s |" in texto
    assert "| encerra | **falhou**: zerou | 1/2 | 4 | sem log |" in texto
    assert "1 de 2 execuções passaram" in texto

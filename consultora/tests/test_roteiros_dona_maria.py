"""A Dona Maria simulada por modelo (ADR 0008): o que vai ao modelo e o que vira fala.

Sem rede e sem modelo: quem responde no lugar do modelo é uma função do teste.
"""

import json

import pytest

from roteiros import dona_maria
from roteiros.dona_maria import FalaForcada, Ficha, SimulacaoFalhou, simulada
from roteiros.eventos import Turno, chamadas, ler_eventos

FICHA = Ficha(fatos=("Tem fogão de 4 bocas.", "Não tem forno."), pauta=("Pedir sugestões de pratos.",))
ABERTURA = "Oi, quero montar meu cardápio."


def _turno(fala, resposta, *tools):
    eventos = [{"type": "tool_use", "name": f"mcp__cardapio__{tool}", "input": {}} for tool in tools]
    eventos.append({"type": "result", "session_id": "s1", "exit_code": 0, "text": resposta})
    return Turno(fala, ler_eventos("\n".join(json.dumps(e) for e in eventos)), 0)


class _Modelo:
    """Fica no lugar do modelo: devolve as respostas na ordem e guarda o que recebeu."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.pedidos = []

    def __call__(self, instrucoes, conversa):
        self.pedidos.append((instrucoes, conversa))
        return self.respostas.pop(0)


def test_a_primeira_fala_e_a_abertura_e_nao_chama_o_modelo():
    modelo = _Modelo()

    assert simulada(FICHA, ABERTURA, completar=modelo)(()) == ABERTURA
    assert modelo.pedidos == []


def test_a_fala_seguinte_vem_do_modelo_com_a_ficha_e_a_conversa():
    modelo = _Modelo("  Tenho fogão de 4 bocas, forno não.  ")
    turnos = (_turno(ABERTURA, "A senhora tem forno?"),)

    assert simulada(FICHA, ABERTURA, completar=modelo)(turnos) == "Tenho fogão de 4 bocas, forno não."
    instrucoes, conversa = modelo.pedidos[0]
    assert "Não tem forno." in instrucoes and "Pedir sugestões de pratos." in instrucoes
    assert conversa.index(ABERTURA) < conversa.index("A senhora tem forno?")


def test_a_marca_de_fim_encerra_a_conversa():
    modelo = _Modelo(f"Obrigada! {dona_maria.MARCA_DE_FIM}")

    assert simulada(FICHA, ABERTURA, completar=modelo)((_turno(ABERTURA, "Pronto."),)) is None


def test_fala_forcada_entra_na_hora_marcada_sem_passar_pelo_modelo():
    modelo = _Modelo()
    cedo = FalaForcada("O que eu preciso comprar?", lambda turnos: bool(chamadas(turnos[-1].eventos, "registrar_candidatas")))
    proxima = simulada(FICHA, ABERTURA, forcadas=(cedo,), completar=modelo)

    assert proxima((_turno(ABERTURA, "Achei três receitas.", "registrar_candidatas"),)) == cedo.fala
    assert modelo.pedidos == []


def test_fala_forcada_so_entra_uma_vez():
    modelo = _Modelo("Pode ser a segunda.")
    cedo = FalaForcada("O que eu preciso comprar?", lambda turnos: True)
    turnos = (_turno(ABERTURA, "Achei três receitas."), _turno(cedo.fala, "Antes preciso saber da cozinha."))

    assert simulada(FICHA, ABERTURA, forcadas=(cedo,), completar=modelo)(turnos) == "Pode ser a segunda."


def test_a_condicao_de_fim_do_cenario_encerra_antes_de_chamar_o_modelo():
    modelo = _Modelo()
    proxima = simulada(FICHA, ABERTURA, terminou=lambda turnos: len(turnos) == 1, completar=modelo)

    assert proxima((_turno(ABERTURA, "Arquivo gravado."),)) is None
    assert modelo.pedidos == []


def test_resposta_vazia_do_modelo_e_falha_e_nao_fala_inventada():
    with pytest.raises(SimulacaoFalhou):
        simulada(FICHA, ABERTURA, completar=_Modelo("   "))((_turno(ABERTURA, "Oi!"),))


def test_a_chave_vem_do_env_do_hermes_home_e_nunca_do_codigo(tmp_path):
    arquivo = tmp_path / ".env"
    arquivo.write_text("# comentário\nTAVILY_API_KEY=outra\nOPENAI_API_KEY=chave-de-teste\n", encoding="utf-8")

    assert dona_maria.chave_da_api({}, arquivo) == "chave-de-teste"
    assert dona_maria.chave_da_api({"OPENAI_API_KEY": "do-ambiente"}, arquivo) == "do-ambiente"


def test_sem_chave_a_falha_diz_onde_por(tmp_path):
    with pytest.raises(SimulacaoFalhou, match="OPENAI_API_KEY"):
        dona_maria.chave_da_api({}, tmp_path / "nao-existe.env")


def test_o_texto_sai_da_resposta_da_api_e_ignora_o_que_nao_e_texto():
    resposta = {
        "output": [
            {"type": "reasoning", "summary": []},
            {"type": "message", "content": [{"type": "output_text", "text": "Tenho sim."}]},
        ]
    }

    assert dona_maria.texto_da_resposta(resposta) == "Tenho sim."
    assert dona_maria.texto_da_resposta({"output": []}) == ""

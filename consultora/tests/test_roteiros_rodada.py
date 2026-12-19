"""Uma rodada de roteiros por vez no mesmo `hermes_home/` (ADR 0008).

Em 18/12/2026 duas rodadas em paralelo se derrubaram: o gateway do Hermes é um
só, e cada execução o para no começo e no fim.
"""

import sys

import pytest

import roteiros.__main__ as lancador
from roteiros.rodada import RodadaEmAndamento, rodada_exclusiva


def test_segunda_rodada_ao_mesmo_tempo_e_recusada(tmp_path):
    trava = tmp_path / "var" / "rodada.lock"

    with rodada_exclusiva(trava):
        with pytest.raises(RodadaEmAndamento) as recusa:
            with rodada_exclusiva(trava):
                pytest.fail("a segunda rodada não podia ter começado")

    assert "outra rodada" in str(recusa.value)


def test_rodada_que_terminou_libera_a_seguinte(tmp_path):
    trava = tmp_path / "rodada.lock"

    with rodada_exclusiva(trava):
        pass
    with rodada_exclusiva(trava):
        pass


def test_rodada_que_quebrou_tambem_libera_a_seguinte(tmp_path):
    trava = tmp_path / "rodada.lock"

    with pytest.raises(RuntimeError):
        with rodada_exclusiva(trava):
            raise RuntimeError("caiu no meio")
    with rodada_exclusiva(trava):
        pass


def test_o_lancador_nao_roda_nada_com_outra_rodada_em_andamento(tmp_path, monkeypatch, capsys):
    rodados = []
    monkeypatch.setattr(lancador, "PASTA_DAS_EXECUCOES", tmp_path)
    monkeypatch.setattr(lancador, "_rodar", lambda nomes, repeticoes: rodados.append(nomes) or ())
    monkeypatch.setattr(sys, "argv", ["roteiros", "fumaca"])

    with rodada_exclusiva(tmp_path / lancador.ARQUIVO_DA_TRAVA):
        codigo = lancador.main()

    assert codigo == 1
    assert rodados == []
    assert "outra rodada" in capsys.readouterr().err
    assert not list(tmp_path.glob("resultados-*.md"))

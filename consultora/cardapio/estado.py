"""Estado da consultora: schema, leitura e gravação atômica (ADR 0003).

Regras que este módulo garante:
- arquivo ausente ou ilegível significa "não respondido", nunca "atendido" (RNF-05a);
- o arquivo ilegível é preservado com outro nome, não apagado (RNF-08);
- dinheiro trafega como texto decimal, nunca como ponto flutuante (RNF-01b);
- toda alteração produz um estado novo; a gravação é atômica;
- a invariante do RNF-05a é checada em toda gravação e em toda leitura: um estado
  que a viola não vai para o disco, e um arquivo que a viola é ilegível.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from cardapio.cozinha import Cozinha, Grupo, Resposta
from cardapio.decimais import Dec
from cardapio.despensa import Despensa
from cardapio.erros import ErroDeDominio
from cardapio.pratos import Prato, retirar_listas_sem_trava
from cardapio.pratos import violacoes as violacoes_dos_pratos
from cardapio.receitas import Candidata

VERSAO_SCHEMA = 1
ORCAMENTO_INICIAL = Decimal("80.00")
SUFIXO_ILEGIVEL = "ilegivel"
FORMATO_DATA_ARQUIVO = "%Y%m%d-%H%M%S"

_CONFIG = ConfigDict(frozen=True, extra="forbid")


class Estado(BaseModel):
    model_config = _CONFIG

    versao_schema: Literal[1] = VERSAO_SCHEMA
    orcamento_inicial: Dec = ORCAMENTO_INICIAL
    cozinha: Cozinha = Field(default_factory=Cozinha)
    # A planilha depois de lida, com o que ela já resolveu. `None`: ainda não foi lida.
    despensa: Despensa | None = None
    # Receitas achadas na web e mostradas a ela, com a fonte e o que ela achou (CA-04, CA-06).
    candidatas: tuple[Candidata, ...] = ()
    # O que cada receita exige da cozinha, e a lista de compras quando a trava abre (CA-07b, CA-09).
    pratos: tuple[Prato, ...] = ()

    def com_despensa(self, despensa: Despensa) -> Estado:
        return self.model_copy(update={"despensa": despensa})

    def com_candidatas(self, candidatas: tuple[Candidata, ...]) -> Estado:
        return self.model_copy(update={"candidatas": candidatas})

    def com_pratos(self, pratos: tuple[Prato, ...]) -> Estado:
        return self.model_copy(update={"pratos": pratos})

    def com_cozinha(self, cozinha: Cozinha) -> Estado:
        return self.model_copy(update={"cozinha": cozinha})

    def com_resposta(self, grupo: Grupo, item: str, resposta: Resposta) -> Estado:
        return self.com_cozinha(self.cozinha.com_resposta(grupo, item, resposta))


class InvarianteViolada(ErroDeDominio):
    """O estado tem prato com lista de compras e requisito que não está atendido (RNF-05a)."""


def violacoes(estado: Estado) -> tuple[str, ...]:
    """A invariante do RNF-05a sobre o estado inteiro. Vazio quer dizer que ela vale."""
    return violacoes_dos_pratos(estado.pratos, estado.candidatas, estado.cozinha)


def reavaliar(estado: Estado) -> tuple[Estado, tuple[str, ...]]:
    """Retira a lista de compras dos pratos que deixaram de cumprir a trava (CA-10b).

    Devolve o estado e o nome dos pratos que perderam a lista, para o agente avisar a ela.
    """
    pratos, afetados = retirar_listas_sem_trava(estado.pratos, estado.candidatas, estado.cozinha)
    if not afetados:
        return estado, ()
    nomes = {c.url: c.nome for c in estado.candidatas}
    return estado.com_pratos(pratos), tuple(nomes.get(p.url, p.url) for p in afetados)


@dataclass(frozen=True)
class Carga:
    """Resultado de ler o estado. `aviso` vem preenchido quando o arquivo estava ilegível."""

    estado: Estado
    aviso: str | None = None


def carregar(caminho: Path, agora: datetime | None = None) -> Carga:
    if not caminho.exists():
        return Carga(Estado())
    try:
        estado = Estado.model_validate(json.loads(caminho.read_text(encoding="utf-8")))
        _exigir_invariante(estado)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValidationError, InvarianteViolada) as erro:
        preservado = _preservar_ilegivel(caminho, agora or datetime.now())
        aviso = (
            "O arquivo de estado não pôde ser lido e foi guardado como "
            f"{preservado.name}. O estado recomeçou vazio: nada sobre a cozinha "
            f"está respondido e nenhum prato está aceito. Motivo: {type(erro).__name__}."
        )
        return Carga(Estado(), aviso)
    return Carga(estado)


def gravar(caminho: Path, estado: Estado) -> None:
    """Grava em arquivo temporário na mesma pasta e troca pelo definitivo.

    Um estado que viola a invariante não é gravado: levanta `InvarianteViolada`
    e o arquivo em disco continua como estava (ADR 0003, regra 1).
    """
    _exigir_invariante(estado)
    conteudo = estado.model_dump_json(indent=2)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    descritor, temporario = tempfile.mkstemp(dir=caminho.parent, prefix=".estado-", suffix=".tmp")
    try:
        with os.fdopen(descritor, "w", encoding="utf-8") as arquivo:
            arquivo.write(conteudo)
        os.replace(temporario, caminho)
    except BaseException:
        Path(temporario).unlink(missing_ok=True)
        raise


def _exigir_invariante(estado: Estado) -> None:
    apontadas = violacoes(estado)
    if apontadas:
        raise InvarianteViolada("O estado não foi gravado. " + " ".join(apontadas))


def _preservar_ilegivel(caminho: Path, agora: datetime) -> Path:
    carimbo = agora.strftime(FORMATO_DATA_ARQUIVO)
    destino = caminho.with_name(f"{caminho.stem}.{SUFIXO_ILEGIVEL}-{carimbo}{caminho.suffix}")
    os.replace(caminho, destino)
    return destino

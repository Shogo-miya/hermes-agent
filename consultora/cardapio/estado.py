"""Estado da consultora: schema, leitura e gravação atômica (ADR 0003).

Regras que este módulo garante:
- arquivo ausente ou ilegível significa "não respondido", nunca "atendido" (RNF-05a);
- o arquivo ilegível é preservado com outro nome, não apagado (RNF-08);
- dinheiro trafega como texto decimal, nunca como ponto flutuante (RNF-01b);
- toda alteração produz um estado novo; a gravação é atômica;
- a invariante do RNF-05a é checada em toda gravação e em toda leitura: um estado
  que a viola não vai para o disco, e um arquivo que a viola é ilegível;
- saldo do orçamento, estoque disponível, CMV e lucro não são guardados: saem do
  cardápio e das compras a cada leitura (regra 5 do ADR 0003);
- começar do zero arquiva o arquivo com outro nome, não apaga (CA-23c).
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

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from cardapio import mudancas, orcamento, preco
from cardapio.cozinha import Cozinha, Grupo, Resposta
from cardapio.decimais import Dec
from cardapio.despensa import Despensa
from cardapio.erros import ErroDeDominio
from cardapio.pratos import Prato, retirar_listas_sem_trava
from cardapio.pratos import violacoes as violacoes_dos_pratos
from cardapio.receitas import Candidata, chave_da_url

VERSAO_SCHEMA = 1
ORCAMENTO_INICIAL = Decimal("80.00")
SUFIXO_ILEGIVEL = "ilegivel"
SUFIXO_ARQUIVADO = "arquivado"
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
    # Endereço das receitas que ela pôs no cardápio, na ordem em que entraram (CA-13, CA-15).
    # É dessa ordem e das compras de cada prato que saem o saldo e o estoque.
    cardapio: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _sem_prato_repetido(self) -> Estado:
        chaves = [chave_da_url(url) for url in self.cardapio]
        if len(set(chaves)) != len(chaves):
            raise ValueError("prato repetido no cardápio")
        return self

    @property
    def quadro(self) -> orcamento.Quadro:
        """O que as contas de orçamento e estoque leem do estado."""
        return orcamento.Quadro(
            self.pratos, self.candidatas, self.cozinha, self.despensa, self.cardapio, self.orcamento_inicial,
        )

    def com_cardapio(self, cardapio: tuple[str, ...]) -> Estado:
        return self.model_copy(update={"cardapio": cardapio})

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
    """O estado tem prato com lista de compras ou valor abatido e requisito que não está atendido (RNF-05a)."""


def violacoes(estado: Estado) -> tuple[str, ...]:
    """A invariante do RNF-05a sobre o estado inteiro. Vazio quer dizer que ela vale.

    Três partes: nenhuma lista de compras com a trava fechada; nenhum prato no
    cardápio (com valor abatido do orçamento) sem a trava, sem a conta fechada ou
    acima do saldo; e nenhum preço escolhido em prato fora do cardápio (CA-15).
    """
    quadro = estado.quadro
    return (
        violacoes_dos_pratos(estado.pratos, estado.candidatas, estado.cozinha)
        + orcamento.violacoes(quadro)
        + preco.violacoes(quadro)
    )


def reavaliar(estado: Estado) -> tuple[Estado, tuple[str, ...]]:
    """Desfaz o que uma correção dela tornou inválido (CA-10b, CA-22).

    Retira a lista de compras dos pratos que deixaram de cumprir a trava e tira do
    cardápio os que deixaram de fechar; o valor volta ao orçamento e o estoque fica
    livre, porque os dois são derivados. O prato que sai do cardápio perde o preço
    que ela tinha escolhido. Devolve o estado e o nome dos pratos que perderam a
    lista. Quem saiu do cardápio sai de `orcamento.fora_do_cardapio`.
    """
    pratos, afetados = retirar_listas_sem_trava(estado.pratos, estado.candidatas, estado.cozinha)
    com_pratos = estado.com_pratos(pratos) if afetados else estado
    cardapio = orcamento.reavaliar(com_pratos.quadro)
    novo = com_pratos if cardapio == com_pratos.cardapio else com_pratos.com_cardapio(cardapio)
    sem_precos = preco.sem_precos_fora_do_cardapio(novo.pratos, novo.cardapio)
    novo = novo if sem_precos == novo.pratos else novo.com_pratos(sem_precos)
    nomes = {c.url: c.nome for c in estado.candidatas}
    return novo, tuple(nomes.get(p.url, p.url) for p in afetados)


@dataclass(frozen=True)
class Gravacao:
    """O estado que foi para o disco e o que a reavaliação desfez, para o agente avisar a ela."""

    estado: Estado
    listas_retiradas: tuple[str, ...] = ()
    fora_do_cardapio: tuple[str, ...] = ()
    # Saldo, estoque e custo dos pratos, antes e depois: o que há para contar a ela (CA-10b, CA-22).
    mudancas: mudancas.Mudancas | None = None


def gravar_reavaliando(caminho: Path, antes: Estado, novo: Estado) -> Gravacao:
    """Reavalia, grava e diz o que saiu: a forma de gravar qualquer alteração que mexa em prato, cozinha ou despensa."""
    reavaliado, retiradas = reavaliar(novo)
    gravar(caminho, reavaliado)
    return Gravacao(
        reavaliado, retiradas, orcamento.fora_do_cardapio(antes.quadro, reavaliado.quadro),
        mudancas.comparar(antes.quadro, reavaliado.quadro),
    )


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


def arquivar(caminho: Path, agora: datetime | None = None) -> Path | None:
    """Guarda o arquivo de estado com outro nome e deixa o caminho livre: é o começar do zero (CA-23c).

    O estado antigo não é apagado. Sem arquivo no caminho o estado já é o vazio,
    e não há o que arquivar: devolve `None`.
    """
    if not caminho.exists():
        return None
    return _renomear(caminho, SUFIXO_ARQUIVADO, agora or datetime.now())


def _preservar_ilegivel(caminho: Path, agora: datetime) -> Path:
    return _renomear(caminho, SUFIXO_ILEGIVEL, agora)


def _renomear(caminho: Path, sufixo: str, agora: datetime) -> Path:
    carimbo = agora.strftime(FORMATO_DATA_ARQUIVO)
    destino = caminho.with_name(f"{caminho.stem}.{sufixo}-{carimbo}{caminho.suffix}")
    os.replace(caminho, destino)
    return destino

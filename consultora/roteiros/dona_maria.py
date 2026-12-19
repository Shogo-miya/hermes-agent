"""A Dona Maria simulada por modelo, para conversas que falas fixas não seguram (ADR 0008).

Um modelo pequeno responde no papel dela a partir da ficha do cenário: os fatos
da cozinha, que ela não pode contrariar nem aumentar, e a pauta, o que ela quer
fazer nesta conversa. As falas forçadas entram no momento marcado sem passar
pelo modelo. A fala exata varia entre execuções; o que o cenário confere são os
fatos da ficha no estado final e as chamadas de tool.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import hermes_local
from roteiros.eventos import Turno

MODELO = "gpt-6-luna"
ENDERECO = "https://api.openai.com/v1/responses"
VARIAVEL_DA_CHAVE = "OPENAI_API_KEY"
ARQUIVO_DE_SEGREDOS = hermes_local.HERMES_HOME_PADRAO / ".env"
MARCA_DE_FIM = "[FIM]"
LIMITE_DA_CHAMADA_S = 120
TENTATIVAS = 2
TIPO_MENSAGEM, TIPO_TEXTO = "message", "output_text"
QUEM_E_ELA, QUEM_E_A_CONSULTORA = "Dona Maria", "Consultora"

PAPEL = f"""Você faz o papel da Dona Maria em um teste de uma consultora de cardápio. Você NÃO é a consultora.

Dona Maria vende marmitas por delivery, de casa. Escreve como em uma conversa de celular: frases curtas, \
palavras simples, sem termo técnico, sem listas e sem formatação. Uma fala por vez, de uma a três frases.

Regras:
- Só afirme o que está em "Fatos". Não invente equipamento, técnica, preço, quantidade nem ingrediente.
- Se a consultora perguntar algo que os fatos não respondem, diga que não sabe ou que não tem.
- Responda primeiro ao que a consultora perguntou. Quando ela fizer várias perguntas, responda todas.
- Siga a "Pauta" na ordem, um item por fala, e só avance quando o item anterior estiver resolvido.
- Não repita o que já disse em falas anteriores. Se a conversa estiver andando em círculos, diga isso com as \
suas palavras e peça para seguir por outro caminho.
- Não faça o trabalho da consultora: não calcule, não sugira receita, não explique nada.
- Devolva só a fala da Dona Maria, sem aspas e sem o nome dela na frente.
- Quando a pauta inteira estiver cumprida, devolva apenas {MARCA_DE_FIM}."""

Completar = Callable[[str, str], str]
Momento = Callable[[tuple[Turno, ...]], bool]


class SimulacaoFalhou(RuntimeError):
    pass


@dataclass(frozen=True)
class Ficha:
    # O que é verdade neste cenário. Ela só afirma o que está aqui.
    fatos: tuple[str, ...]
    # O que ela quer fazer na conversa, na ordem.
    pauta: tuple[str, ...]


@dataclass(frozen=True)
class FalaForcada:
    """Uma fala que entra como está, uma vez, no primeiro turno em que `quando` vale."""

    fala: str
    quando: Momento


def instrucoes_de(ficha: Ficha) -> str:
    fatos = "\n".join(f"- {fato}" for fato in ficha.fatos)
    pauta = "\n".join(f"{numero}. {item}" for numero, item in enumerate(ficha.pauta, start=1))
    return f"{PAPEL}\n\nFatos:\n{fatos}\n\nPauta:\n{pauta}"


def conversa_em_texto(turnos: tuple[Turno, ...]) -> str:
    linhas = [f"{QUEM_E_ELA}: {t.fala}\n\n{QUEM_E_A_CONSULTORA}: {t.resposta}" for t in turnos]
    return "Conversa até agora:\n\n" + "\n\n".join(linhas) + f"\n\nEscreva a próxima fala da {QUEM_E_ELA}."


def simulada(
    ficha: Ficha, abertura: str, forcadas: tuple[FalaForcada, ...] = (),
    terminou: Momento | None = None, completar: Completar | None = None,
) -> Callable[[tuple[Turno, ...]], str | None]:
    """A `proxima_fala` de um cenário em que o modelo responde por ela."""
    instrucoes = instrucoes_de(ficha)

    def proxima(turnos: tuple[Turno, ...]) -> str | None:
        if not turnos:
            return abertura
        if terminou is not None and terminou(turnos):
            return None
        ja_ditas = {t.fala for t in turnos}
        for forcada in forcadas:
            if forcada.fala not in ja_ditas and forcada.quando(turnos):
                return forcada.fala
        fala = (completar or chamar_modelo)(instrucoes, conversa_em_texto(turnos)).strip()
        if not fala:
            raise SimulacaoFalhou("o modelo no papel da Dona Maria devolveu uma fala vazia")
        return None if MARCA_DE_FIM in fala else fala

    return proxima


def chave_da_api(ambiente: Mapping[str, str], segredos: Path = ARQUIVO_DE_SEGREDOS) -> str:
    """A chave do ambiente ou, sem ela, a do `.env` do `hermes_home/`, a mesma da consultora (RNF-07)."""
    if ambiente.get(VARIAVEL_DA_CHAVE, "").strip():
        return ambiente[VARIAVEL_DA_CHAVE].strip()
    linhas = segredos.read_text(encoding="utf-8").splitlines() if segredos.exists() else []
    for linha in linhas:
        nome, _, valor = linha.partition("=")
        if nome.strip() == VARIAVEL_DA_CHAVE and valor.strip():
            return valor.strip()
    raise SimulacaoFalhou(f"falta {VARIAVEL_DA_CHAVE} no ambiente ou em {segredos}")


def texto_da_resposta(resposta: Mapping[str, Any]) -> str:
    partes = [
        str(parte.get("text", ""))
        for item in resposta.get("output") or [] if item.get("type") == TIPO_MENSAGEM
        for parte in item.get("content") or [] if parte.get("type") == TIPO_TEXTO
    ]
    return "".join(partes)


def chamar_modelo(instrucoes: str, conversa: str) -> str:
    """Uma chamada à API da OpenAI, sem SDK: o projeto não ganha dependência por causa do teste."""
    corpo = json.dumps({"model": MODELO, "instructions": instrucoes, "input": conversa}).encode("utf-8")
    cabecalhos = {"Authorization": f"Bearer {chave_da_api(os.environ)}", "Content-Type": "application/json"}
    ultimo: Exception | None = None
    for _ in range(TENTATIVAS):
        pedido = urllib.request.Request(ENDERECO, data=corpo, headers=cabecalhos, method="POST")
        try:
            with urllib.request.urlopen(pedido, timeout=LIMITE_DA_CHAMADA_S) as resposta:  # noqa: S310 - endereço fixo, https
                return texto_da_resposta(json.loads(resposta.read().decode("utf-8")))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as erro:
            ultimo = erro
    raise SimulacaoFalhou(f"a chamada ao modelo no papel da Dona Maria falhou: {ultimo}") from ultimo

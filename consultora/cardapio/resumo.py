"""O resumo do cardápio, a qualquer momento e no arquivo final (CA-23, CA-23b).

O resumo junta o que as outras contas já produzem: os pratos do cardápio com a
fonte, as compras de cada um, o saldo do orçamento, o CMV, o preço que ela
escolheu e o lucro por porção. Nenhum número nasce aqui, e o texto do arquivo só
repete os valores do resumo (CA-19b). O arquivo é escrito pela tool, não pelo
modelo (ADR 0007).
"""

from __future__ import annotations

import os
import tempfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from cardapio import relato, relato_de_preco
from cardapio.orcamento import Quadro, candidatas_do_cardapio, saldo

NOME_DO_ARQUIVO = "cardapio-sabor-da-maria.md"
NOME_DO_NEGOCIO = "Sabor da Maria"
FORMATO_DA_DATA = "%d/%m/%Y às %H:%M"
MINIMO_SUGERIDO, MAXIMO_SUGERIDO = 3, 5
ZERO = Decimal(0)
O_QUE_NAO_ENTRA = (
    "O custo de cada prato é só dos ingredientes. Não entram embalagem, gás, energia, entrega, impostos nem o tempo "
    "de trabalho, e a conta não desconta perdas no preparo (casca, aparas, o que evapora)."
)
O_QUE_E_APROXIMADO = "Quando a receita pede medida caseira (xícara, colher), a quantidade foi convertida por tabela e é aproximação."


def sugestao(quantos_pratos: int, saldo_do_orcamento: Decimal) -> str:
    """O que o agente pode sugerir sobre fechar o cardápio. Quem decide é ela (CA-23b)."""
    faixa = f"{MINIMO_SUGERIDO} a {MAXIMO_SUGERIDO}"
    if quantos_pratos == 0:
        return "Ainda não há prato no cardápio."
    pratos = "1 prato" if quantos_pratos == 1 else f"{quantos_pratos} pratos"
    if quantos_pratos < MINIMO_SUGERIDO:
        texto = f"O cardápio tem {pratos}. A sugestão é fechar com {faixa}; ela pode fechar antes, se estiver satisfeita."
    elif quantos_pratos <= MAXIMO_SUGERIDO:
        texto = f"O cardápio tem {pratos}, dentro da sugestão de {faixa}. Pergunte se ela quer fechar ou incluir mais um."
    else:
        texto = f"O cardápio tem {pratos}, mais que a sugestão de {faixa}. Pergunte se ela quer fechar assim."
    if saldo_do_orcamento <= ZERO:
        texto += " O orçamento acabou: não cabe compra nova."
    return texto + " A decisão é dela."


def _prato(fonte: str, do_orcamento: dict[str, Any], do_preco: dict[str, Any]) -> dict[str, Any]:
    return {
        "prato": do_orcamento["prato"],
        "fonte": fonte,
        "compras": do_orcamento["compras"],
        "custo_das_compras": do_orcamento["custo"],
        **{campo: valor for campo, valor in do_preco.items() if campo != "prato"},
    }


def resumir(quadro: Quadro) -> dict[str, Any]:
    """Os pratos do cardápio na ordem em que entraram, com as compras, o custo, o preço e o lucro (CA-23)."""
    orcamento = relato.descrever_orcamento(quadro)
    precos = relato_de_preco.descrever_precos(quadro)
    fontes = [c.url for c in candidatas_do_cardapio(quadro)]
    pratos = [_prato(*partes) for partes in zip(fontes, orcamento["pratos"], precos, strict=True)]
    falta = [f"{p['prato']}: {p['falta']}" for p in pratos if p["falta"]]
    return {
        "pratos": pratos,
        "quantos_pratos": len(pratos),
        "orcamento": {campo: orcamento[campo] for campo in ("inicial", "gasto", "saldo", "conta")},
        "falta": falta,
        "completo": bool(pratos) and not falta,
        "sugestao": sugestao(len(pratos), saldo(quadro)),
        "observacoes": [O_QUE_NAO_ENTRA, O_QUE_E_APROXIMADO],
    }


def _linhas_do_prato(posicao: int, prato: dict[str, Any]) -> list[str]:
    linhas = [f"### {posicao}. {prato['prato']}", "", f"- Receita: {prato['fonte']}"]
    if prato["rendimento"] is not None:
        porcoes = "1 porção" if prato["rendimento"] == 1 else f"{prato['rendimento']} porções"
        linhas.append(f"- Um lote rende {porcoes}")
    if prato["compras"]:
        linhas.append(f"- Compras, {prato['custo_das_compras']} no total:")
        linhas += [f"  - {c['ingrediente']}: {c['conta']}" for c in prato["compras"]]
    else:
        linhas.append("- Compras: nenhuma, o lote sai do que ela já tem")
    linhas.append(f"- Custo dos ingredientes do lote: {prato['cmv_do_lote']}")
    rotulos = (
        ("cmv_por_porcao", "Custo dos ingredientes por porção"), ("preco_minimo", "Preço mínimo para não perder dinheiro"),
        ("preco_escolhido", "Preço de venda escolhido"), ("lucro_por_porcao", "Lucro por porção, já sem os 10% da plataforma"),
        ("alerta", "Atenção"), ("falta", "Falta"),
    )
    linhas += [f"- {rotulo}: {prato[campo]}" for campo, rotulo in rotulos if prato[campo] is not None]
    return [*linhas, ""]


def em_texto(resumo: dict[str, Any], agora: datetime) -> str:
    """O resumo como vai para o arquivo final: só repete os valores de `resumir` (CA-23b)."""
    orcamento = resumo["orcamento"]
    linhas = [
        f"# Cardápio de lançamento — {NOME_DO_NEGOCIO}", "",
        f"Gerado em {agora.strftime(FORMATO_DA_DATA)}. Os valores saíram das contas da consultora, a partir da "
        "despensa e do que a Dona Maria confirmou.", "",
        "## Pratos", "",
    ]
    for posicao, prato in enumerate(resumo["pratos"], start=1):
        linhas += _linhas_do_prato(posicao, prato)
    linhas += [
        "## Orçamento", "",
        f"- Valor inicial: {orcamento['inicial']}",
        f"- Gasto com as compras dos pratos: {orcamento['gasto']}",
        f"- Saldo: {orcamento['saldo']}", "",
    ]
    if resumo["falta"]:
        linhas += ["## O que ainda falta", "", *[f"- {item}" for item in resumo["falta"]], ""]
    linhas += ["## O que estas contas não incluem", "", *[f"- {observacao}" for observacao in resumo["observacoes"]], ""]
    return "\n".join(linhas)


def gravar_arquivo(pasta: Path, texto: str) -> Path:
    """Grava o arquivo final na pasta, por arquivo temporário e troca. Substitui o anterior."""
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / NOME_DO_ARQUIVO
    descritor, temporario = tempfile.mkstemp(dir=pasta, prefix=".resumo-", suffix=".tmp")
    try:
        with os.fdopen(descritor, "w", encoding="utf-8", newline="\n") as arquivo:
            arquivo.write(texto)
        os.replace(temporario, destino)
    except BaseException:
        Path(temporario).unlink(missing_ok=True)
        raise
    return destino

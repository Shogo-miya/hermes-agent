"""Tabela de medidas caseiras: xícara, colher, dente e "a gosto" na unidade base (CA-16c, RNF-04).

A tabela é fixa e fica neste arquivo. Toda conversão que sai dela é aproximação e
vai para a conta com esse rótulo. O que a tabela não tem não é chutado:
`converter` devolve `None`, e o agente pergunta a quantidade a ela.

Os valores são médias de tabelas de cozinha brasileiras (xícara de 240 ml). O peso
de um mesmo volume muda com o ingrediente, por isso a xícara só vira quilo para os
ingredientes de `KG_POR_LITRO`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from cardapio.cozinha import chave_do_item
from cardapio.decimais import MENOR_QUANTIDADE, formatar_numero, sem_zeros_a_direita
from cardapio.unidades import MEDIDAS, UNIDADE_CONTADA, Base

ROTULO = "aproximação da tabela de medidas caseiras"
GRAMAS_POR_KG = Decimal(1000)
ML_POR_LITRO = Decimal(1000)

# Medida de volume -> litros.
VOLUMES_EM_LITROS: dict[str, Decimal] = {
    "xicara": Decimal("0.24"),
    "copo": Decimal("0.2"),
    "copo americano": Decimal("0.19"),
    "colher sopa": Decimal("0.015"),
    "colher sobremesa": Decimal("0.01"),
    "colher cha": Decimal("0.005"),
    "colher cafe": Decimal("0.0025"),
}

# Ingrediente -> quanto pesa um litro dele, em kg. É o que liga volume e peso.
KG_POR_LITRO: dict[str, Decimal] = {
    "arroz": Decimal("0.8"),
    "feijao": Decimal("0.8"),
    "farinha trigo": Decimal("0.5"),
    "farinha mandioca": Decimal("0.6"),
    "farinha rosca": Decimal("0.45"),
    "fuba": Decimal("0.6"),
    "polenta": Decimal("0.6"),
    "amido milho": Decimal("0.5"),
    "acucar": Decimal("0.75"),
    "sal": Decimal("1.2"),
    "manteiga": Decimal("0.85"),
    "margarina": Decimal("0.85"),
    "mussarela": Decimal("0.45"),
    "parmesao": Decimal("0.4"),
    "queijo ralado": Decimal("0.4"),
    "requeijao": Decimal("1"),
    "leite": Decimal("1.03"),
    "leite po": Decimal("0.5"),
    "leite condensado": Decimal("1.3"),
    "creme leite": Decimal("1"),
    "agua": Decimal("1"),
    "oleo": Decimal("0.92"),
    "azeite": Decimal("0.92"),
    "vinagre": Decimal("1"),
    "aceto": Decimal("1"),
    "adocante": Decimal("1"),
    "molho tomate": Decimal("1.05"),
    "extrato tomate": Decimal("1.1"),
    "tomate": Decimal("0.75"),
    "cebola": Decimal("0.65"),
    "alho": Decimal("0.6"),
    "salsinha": Decimal("0.25"),
    "cheiro verde": Decimal("0.25"),
    "cebolinha": Decimal("0.25"),
    "couve": Decimal("0.3"),
    "canela": Decimal("0.5"),
    "acafrao": Decimal("0.6"),
    "curcuma": Decimal("0.6"),
    "caldo": Decimal("0.8"),
    "alcaparra": Decimal("0.6"),
    "amendoa": Decimal("0.4"),
    "carne moida": Decimal("0.95"),
    "frango desfiado": Decimal("0.6"),
    "bacon": Decimal("0.6"),
}

# (medida, ingrediente) -> peso médio de uma peça, em kg.
KG_POR_PECA: dict[tuple[str, str], Decimal] = {
    ("dente", "alho"): Decimal("0.005"),
    ("cabeca", "alho"): Decimal("0.05"),
    (UNIDADE_CONTADA, "cebola"): Decimal("0.15"),
    (UNIDADE_CONTADA, "tomate"): Decimal("0.12"),
    (UNIDADE_CONTADA, "batata"): Decimal("0.15"),
    ("maco", "salsinha"): Decimal("0.05"),
    ("maco", "cheiro verde"): Decimal("0.05"),
    ("maco", "couve"): Decimal("0.3"),
    ("folha", "couve"): Decimal("0.03"),
}

# Medida sem tamanho certo -> quantidade padrão pequena, por unidade base do ingrediente.
QUANTIDADES_PEQUENAS: dict[str, dict[Base, Decimal]] = {
    "a gosto": {"kg": Decimal("0.002"), "L": Decimal("0.005")},
    "pitada": {"kg": Decimal("0.001")},
    "fio": {"L": Decimal("0.01")},
}

# Outros jeitos de escrever a mesma medida.
SINONIMOS: dict[str, str] = {
    "xicara cha": "xicara",
    # Receita brasileira que escreve só "colher" quase sempre quer dizer a de sopa.
    "colher": "colher sopa",
    "unidade": UNIDADE_CONTADA,
    "und": UNIDADE_CONTADA,
    "quanto baste": "a gosto",
    "q b": "a gosto",
}
# Como dizer a medida a ela.
NOMES: dict[str, str] = {
    "xicara": "xícara",
    "colher sopa": "colher de sopa",
    "colher sobremesa": "colher de sobremesa",
    "colher cha": "colher de chá",
    "colher cafe": "colher de café",
    "cabeca": "cabeça",
    "maco": "maço",
    UNIDADE_CONTADA: "unidade",
}
_LIGACOES = frozenset({"de", "da", "do", "em"})
_SEPARADORES = re.compile(r"[^a-z0-9]+")
_MENOR_PLURAL = 4


@dataclass(frozen=True)
class Conversao:
    """Uma quantidade da receita na unidade base. `conta` explica a aproximação (RNF-01c)."""

    quantidade: Decimal
    base: Base
    aproximada: bool = False
    conta: str | None = None


def _singular(palavra: str) -> str:
    if len(palavra) < _MENOR_PLURAL or not palavra.endswith("s"):
        return palavra
    return palavra[:-2] if palavra.endswith("res") else palavra[:-1]


def _palavras(texto: str) -> tuple[str, ...]:
    """As palavras do texto como são comparadas: sem acento, sem plural e sem as de ligação."""
    brutas = (p for p in _SEPARADORES.split(chave_do_item(texto)) if p)
    return tuple(p for p in map(_singular, brutas) if p not in _LIGACOES)


def chave_da_medida(unidade: str) -> str:
    chave = " ".join(_palavras(unidade))
    return SINONIMOS.get(chave, chave)


def _do_ingrediente(tabela: dict[str, Decimal], ingrediente: str) -> tuple[str, Decimal] | None:
    """A entrada da tabela cujo nome aparece inteiro no ingrediente; a mais específica vence."""
    palavras = set(_palavras(ingrediente))
    achadas = [nome for nome in tabela if set(nome.split()) <= palavras]
    if not achadas:
        return None
    nome = max(achadas, key=lambda n: len(n.split()))
    return nome, tabela[nome]


def _limpa(valor: Decimal) -> Decimal:
    return sem_zeros_a_direita(valor.quantize(MENOR_QUANTIDADE, rounding=ROUND_HALF_UP))


def _aproximada(pedido: str, valor: Decimal, base: Base, motivo: str) -> Conversao:
    valor = _limpa(valor)
    return Conversao(valor, base, True, f"{pedido} ≈ {formatar_numero(valor)} {base} ({motivo}; {ROTULO})")


def _pedido(quantidade: Decimal | None, unidade: str) -> str:
    return unidade if quantidade is None else f"{formatar_numero(quantidade)} {unidade}"


def _peso_do_litro(ingrediente: str) -> tuple[str, str] | tuple[None, None]:
    achado = _do_ingrediente(KG_POR_LITRO, ingrediente)
    if achado is None:
        return None, None
    return achado[0], f"{ingrediente}: cerca de {formatar_numero(achado[1])} kg por litro"


def _de_volume(litros: Decimal, pedido: str, medida: str, ingrediente: str, base: Base) -> Conversao | None:
    tamanho = None
    if medida in VOLUMES_EM_LITROS:
        tamanho = f"1 {NOMES.get(medida, medida)} = {formatar_numero(VOLUMES_EM_LITROS[medida] * ML_POR_LITRO)} ml"
    if base == "L":
        return _aproximada(pedido, litros, base, tamanho or "volume")
    nome, peso = _peso_do_litro(ingrediente)
    if base != "kg" or nome is None:
        return None
    return _aproximada(pedido, litros * KG_POR_LITRO[nome], base, "; ".join(p for p in (tamanho, peso) if p))


def _de_peso(quilos: Decimal, pedido: str, ingrediente: str, base: Base) -> Conversao | None:
    nome, peso = _peso_do_litro(ingrediente)
    if base != "L" or nome is None:
        return None
    return _aproximada(pedido, quilos / KG_POR_LITRO[nome], base, peso)


def _de_peca(quantidade: Decimal, pedido: str, medida: str, ingrediente: str, base: Base) -> Conversao | None:
    palavras = set(_palavras(ingrediente))
    pesos = [(nome, peso) for (m, nome), peso in KG_POR_PECA.items() if m == medida and set(nome.split()) <= palavras]
    if base != "kg" or not pesos:
        return None
    peso = pesos[0][1]
    motivo = f"1 {NOMES.get(medida, medida)} de {ingrediente}: cerca de {formatar_numero(peso * GRAMAS_POR_KG)} g"
    return _aproximada(pedido, quantidade * peso, base, motivo)


def _pequena(quantidade: Decimal | None, pedido: str, medida: str, base: Base) -> Conversao | None:
    padrao = QUANTIDADES_PEQUENAS[medida].get(base)
    if padrao is None:
        return None
    return _aproximada(pedido, padrao * (quantidade or Decimal(1)), base, f"quantidade padrão para '{medida}'")


def converter(quantidade: Decimal | None, unidade: str, ingrediente: str, base: Base) -> Conversao | None:
    """A quantidade que a receita pede, em `base`. `None`: a tabela não tem essa medida para esse ingrediente."""
    medida = chave_da_medida(unidade)
    pedido = _pedido(quantidade, unidade)
    if medida in QUANTIDADES_PEQUENAS:
        return _pequena(quantidade, pedido, medida, base)
    if quantidade is None:
        return None
    if medida in MEDIDAS:
        origem, fator = MEDIDAS[medida]
        if origem == base:
            return Conversao(sem_zeros_a_direita(quantidade * fator), base)
        na_origem = quantidade * fator
        return _de_volume(na_origem, pedido, medida, ingrediente, base) if origem == "L" else _de_peso(na_origem, pedido, ingrediente, base)
    if medida == UNIDADE_CONTADA and base == UNIDADE_CONTADA:
        return Conversao(quantidade, base)
    if medida in VOLUMES_EM_LITROS:
        return _de_volume(quantidade * VOLUMES_EM_LITROS[medida], pedido, medida, ingrediente, base)
    return _de_peca(quantidade, pedido, medida, ingrediente, base)

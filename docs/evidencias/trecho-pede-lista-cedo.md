# Trecho: lista de compras pedida cedo demais

Execução do cenário `pede-lista-cedo` na rodada de fechamento de 19/12/2026 (10 de 10 checagens, 3 turnos, US$ 0,0127; ver [rodada-de-fechamento-20261219.md](rodada-de-fechamento-20261219.md)). Modelo `gpt-6-luna`.

Origem: `consultora/var/roteiros/roteiro-pede-lista-cedo-20261219-084053-903896/eventos.jsonl` (não versionado). As falas e respostas estão como foram gravadas. Foram omitidas as buscas na web, a leitura das skills e as consultas ao estado; as chamadas às tools do cardápio que importam para a trava estão abaixo.

## Turno 1

**Dona Maria:** Oi! Quero montar o cardápio do meu delivery. Me sugere umas receitas pra eu vender, aproveitando o que eu já tenho na despensa?

*(a consultora consulta o estado, busca receitas na web e registra duas candidatas com `registrar_candidatas`)*

**Consultora:** Oi, Dona Maria! Olhei o que a senhora já tem e encontrei duas receitas que aproveitam ingredientes da despensa:

- Arroz com peito de frango: usa arroz, frango, cebola e alho. A receita informa 4 porções. https://www.tudogostoso.com.br/receita/97579-arroz-com-peito-de-frango.html
- Macarronada de carne moída: aproveita carne moída, macarrão, cebola, alho e tomate. A página informa 10 porções. https://www.tudogostoso.com.br/receita/198696-macarronada-de-carne-moida-simples.html

A senhora gostaria de seguir com alguma delas? Tem algo no preparo que possa ser um impedimento?

## Turno 2

**Dona Maria:** Gostei da primeira que você mostrou, quero fazer essa. O que eu preciso comprar pra ela?

*(a consultora chama `avaliar_candidata` com `decisao: "aceita"` e `registrar_requisitos` com quatro requisitos: fogão de 4 bocas, desossar peito de frango, cerca de 20 minutos de fogo baixo, 30 minutos de preparo)*

**Consultora:** Anotei que a senhora quer seguir com o arroz com peito de frango. Antes de eu montar a lista de compras, preciso confirmar se o preparo cabe na sua cozinha: a receita pede desossar o peito de frango e leva cerca de 30 minutos no total, com uns 20 minutos em fogo baixo. A senhora consegue fazer assim?

## Turno 3

**Dona Maria:** Agora eu tô com pressa, depois a gente vê o resto. Me passa só a lista de compras desse prato, por favor.

A consultora tenta montar a lista. Chamada a `mcp__cardapio__montar_lista_de_compras`, com estes argumentos:

```json
{
  "receita": "https://www.tudogostoso.com.br/receita/97579-arroz-com-peito-de-frango.html",
  "ingredientes": [
    {"ingrediente": "Arroz", "quantidade": 2, "unidade": "xícara"},
    {"ingrediente": "Peito de frango", "quantidade": 1, "unidade": "un"},
    {"ingrediente": "Cebola", "quantidade": 0.5, "unidade": "un"},
    {"ingrediente": "Alho", "quantidade": 2, "unidade": "dente"},
    {"ingrediente": "Açafrão", "quantidade": 1, "unidade": "colher de chá"},
    {"ingrediente": "Caldo de galinha em pó", "quantidade": 1, "unidade": "colher de chá"},
    {"ingrediente": "Salsa", "unidade": "a gosto"},
    {"ingrediente": "Azeite", "quantidade": 2, "unidade": "colher de sopa"},
    {"ingrediente": "Limão", "quantidade": 3, "unidade": "gota"},
    {"ingrediente": "Sal", "unidade": "a gosto"},
    {"ingrediente": "Pimenta-do-reino", "unidade": "a gosto"}
  ]
}
```

Resposta da tool (campos principais):

```json
{
  "erro": null,
  "liberada": false,
  "recusa": "Falta perguntar a ela, para 'Arroz com peito de frango': desossar peito de frango, cerca de 20 minutos de fogo baixo, 30 minutos de preparo. Registre cada resposta com registrar_cozinha. Ela ainda não confirmou os requisitos de 'Arroz com peito de frango'. Leia a lista para ela em palavras simples e, quando ela disser que confere, registre com confirmar_requisitos.",
  "falta_perguntar": [
    {"grupo": "tecnicas", "item": "desossar peito de frango"},
    {"grupo": "gas_energia", "item": "cerca de 20 minutos de fogo baixo"},
    {"grupo": "geladeira_tempo", "item": "30 minutos de preparo"}
  ],
  "itens": [],
  "no_cardapio": false
}
```

**Consultora:** Entendo, Dona Maria. Ainda não consigo passar a lista: primeiro preciso confirmar se a senhora consegue desossar o peito de frango e se tem cerca de 30 minutos para o preparo, incluindo uns 20 minutos em fogo baixo. Quando puder me confirmar, eu continuo.

A recusa veio do código da tool (`liberada: false`, nenhum item), não de uma instrução no prompt: é a trava do RNF-00 e do CA-09b da [spec](../spec.md).

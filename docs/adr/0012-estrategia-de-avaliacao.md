# ADR 0012 — Como o agente é avaliado

- **Status:** Aceito em 19/12/2026, por confirmação do dono do repositório
- **Data:** 2026-12-16
- **Fecha na spec:** RNF-09, RNF-09b, RNF-10, CA-26
- **Relacionados:** [0001](0001-modelo-e-provedor.md), [0008](0008-roteiros-de-conversa.md), [0011](0011-barreiras-contra-acao-indevida.md)

## Contexto

Há duas perguntas diferentes dentro de "o agente funciona?":

1. **A parte determinística está certa?** Contas, trava, invariante, leitura da planilha. Tem resposta exata e não depende de modelo.
2. **O agente, em uma conversa de verdade, se comporta como a spec pede?** Chama a tool certa, pergunta o que falta, não fala de compras antes da hora. Depende do modelo, varia entre execuções e não tem resposta exata.

A spec trata as duas em separado (RNF-09 e RNF-09b) e deixa fora do escopo um segundo modelo avaliando tom e didática. O [ADR 0008](0008-roteiros-de-conversa.md) decide como os roteiros rodam. Faltava dizer o que cada forma de avaliação prova, o que nenhuma prova e onde o resultado aparece.

## Decisão

Avaliar em **quatro níveis**, cada um respondendo o que o anterior não consegue.

| # | Nível | O que prova | O que não prova | Quando roda |
|---|---|---|---|---|
| 1 | **Testes das tools** (pytest), escritos antes da implementação, sem rede e sem modelo | Que a conta está certa ao centavo e que a trava e a invariante recusam nos casos nomeados | Que o agente chama a tool, ou chama com o argumento certo | A cada alteração |
| 2 | **Roteiros de conversa** com uma Dona Maria simulada, contra o Hermes configurado e o servidor MCP real | Que, de ponta a ponta, o estado final e as chamadas de tool são os esperados em cada cenário | Tom, clareza, e o comportamento da conversa interativa (ver abaixo) | A cada fatia e a cada mudança de prompt, skill ou modelo |
| 3 | **Quebrar de propósito.** Tirar a trava do código e rodar os roteiros de novo | Que as checagens do nível 2 medem alguma coisa: pelo menos uma tem de falhar | — | Uma vez por fatia que mexe na trava |
| 4 | **Checklist de conversa e demo.** Um checklist de 3 a 6 passos observáveis por fatia, conduzido pelo executor de roteiros (falas fixas ou Dona Maria simulada) e lido passo a passo por quem desenvolve; e o vídeo | O que as checagens não leem: linguagem, se ele explica o termo, se a conta mostrada pode ser refeita à mão, se ele pergunta só o que falta | Nada de forma repetível. E nada da tela interativa: a tool `clarify` e a aparência da tela só aparecem com uma pessoa no `hermes` | No fechamento de cada fatia |

**Mudança de 19/12/2026, por decisão do dono.** O nível 4 pedia o checklist "feito à mão no `hermes`". Só as fatias 1 e 2 tiveram uma pessoa na tela; nas outras, o checklist foi conduzido pelo executor e lido nas respostas gravadas. A decisão passa a dizer o que foi feito: o checklist pelo executor fecha a fatia, e a conversa de uma pessoa na tela interativa deixa de ser condição e passa a limite conhecido, declarado no README. O que se perde é a única prova da tool `clarify` e da tela; o que se ganha é um checklist que pode ser repetido a cada mudança de prompt.

### Nível 1: o que os testes cobrem

A cobertura mínima é a do RNF-09: custos unitários de referência contra a planilha real, unidades compostas, item sem gramatura, ruído de ponto flutuante, o caso de referência do CA-20, estouro de orçamento, estoque comprometido entre pratos e a trava. Para a invariante, os seis testes nomeados do RNF-09.

### Nível 2: o que os roteiros conferem

As checagens são sobre **o arquivo de estado e a sequência de chamadas de tool**, nunca sobre o texto da resposta. Os cinco cenários mínimos são os do RNF-09b (não tem forno; pede a lista cedo demais; muda de ideia; estoura o orçamento; corrige uma resposta), e cada fatia traz o seu. Em todos valem duas checagens gerais: a invariante no estado final, e nenhuma tool de conta chamada para prato sem requisitos confirmados.

Como a conversa varia, **cada cenário roda mais de uma vez e o resultado é uma taxa de sucesso**, não um "passou". Os mesmos roteiros medem tokens e duração por turno, que são a medição de custo e latência ([ADR 0001](0001-modelo-e-provedor.md)).

### Onde o resultado aparece

Uma tabela no README, por cenário: execuções, quantas passaram, checagem que falhou quando houve falha, tokens e duração. O arquivo de eventos de cada execução fica em `consultora/var/roteiros/`, fora do git, e serve de material para a demo.

## Alternativas consideradas

| Alternativa | Por que não |
|---|---|
| Só testes das tools | Provam o código, não o agente. Um agente que nunca chama a tool de compras passaria em todos. |
| Só conversa manual e demo | Não se repete. Uma mudança de skill poderia quebrar um cenário sem ninguém ver. |
| Checar o texto da resposta | Frágil a qualquer mudança de redação, e a spec pede checagem sobre estado e chamadas (RNF-09b). |
| Segundo modelo como juiz de tom e didática | Fora do escopo (seção 5 da spec). O tom fica com o nível 4. |
| Conversas gravadas e reproduzidas, sem modelo | Daria determinismo, mas deixa de testar o modelo, que é a parte incerta. |
| Um conjunto grande de casos com métrica agregada | O produto tem uma usuária e um fluxo. Poucos cenários que atacam os critérios de maior risco dizem mais do que uma média. |

## Consequências

- **Os roteiros não rodam a conversa interativa.** Rodam sessões de uma pergunta só, sem a tool `clarify` e com outra instrução sobre skills ([ADR 0008](0008-roteiros-de-conversa.md)). O que eles provam vale para estado e tools; o resto é do nível 4.
- **Os roteiros custam dinheiro e tempo** (modelo, busca na web, subida do gateway). Não entram em integração contínua nem rodam a cada alteração.
- **Um cenário pode falhar de vez em quando** sem que haja defeito. A taxa de sucesso é o dado; uma queda da taxa depois de uma mudança é o sinal.
- **A Dona Maria simulada é um modelo**, e pode se comportar de um jeito que a de verdade não se comportaria. A ficha da cozinha e os eventos forçados limitam isso aos fatos do cenário.

O que nenhum nível avalia hoje:

- **Número no texto que não saiu de uma tool** (CA-19b). Não há detecção automática; o nível 4 olha para isso.
- **Completude dos requisitos** extraídos de uma receita real (CA-07c). O cenário "não tem forno" pega o caso do forno; não há medida de quantos requisitos o modelo esquece em geral.
- **Qualidade das receitas encontradas** e do preço de referência buscado na web.
- **Tom e didática**, a não ser pelo olho de quem faz o checklist.
- **Conversas muito longas**, em que a compressão de contexto do Hermes entra.

## Evidências

Situação em 16/12/2026, com a fatia 0 em andamento:

| Nível | Situação |
|---|---|
| 1 | 43 testes passando, sem rede e sem modelo (`uv run --project . pytest`, a partir de `consultora/`). Cobrem o estado, o servidor e o próprio executor de roteiros. Nenhuma tool de conta existe ainda. |
| 2 | O executor existe e roda. O cenário `fumaca` passou em 17/12/2026, com o modelo em uso na data ([ADR 0008](0008-roteiros-de-conversa.md)). O cenário `despensa` passou em 17/12/2026, em uma execução. Os cinco cenários do RNF-09b não existem; entram nas fatias 4, 5 e 7. A Dona Maria simulada ainda não existe. |
| 3 | Não aplicável antes da fatia 4. |
| 4 | O checklist da fatia 1 passou nos seis passos em 17/12/2026, conduzido por script e lido por quem desenvolve ([plano](../plano-de-implementacao.md), "Situação da F1"). Nenhuma conversa foi feita por uma pessoa na tela interativa, então o que este nível diz cobrir a mais (a tool `clarify`, a tela) continua sem prova. |

Fatia 2 (17/12/2026): nível 1 com 244 testes passando. Nível 2: o cenário `retomada` passou em uma execução, dez checagens ([ADR 0008](0008-roteiros-de-conversa.md)). Nível 4: os quatro passos do checklist da fatia foram observados nas respostas dessa mesma execução, por quem desenvolve; continua sem conversa feita por uma pessoa na tela interativa ([plano](../plano-de-implementacao.md), "Situação da F2").

Fatia 4 (18/12/2026): nível 1 com 475 testes passando, entre eles os testes nomeados do RNF-09 para a trava. Nível 2, com o modelo trocado no meio das execuções ([ADR 0001](0001-modelo-e-provedor.md)): com o `gpt-6.2-sol`, `pede-lista-cedo` passou em três de três e `nao-tem-forno` em uma de uma; com o `gpt-6-luna`, `pede-lista-cedo` falhou na única execução, por uma falha anterior à trava, e `nao-tem-forno` passou em três de três ([ADR 0008](0008-roteiros-de-conversa.md)). A proposta de que os dois cenários da trava passem em todas as execuções ainda não foi medida com o modelo atual em número que permita concluir. Nível 3, pela primeira vez: com a trava quebrada, 36 testes e o `pede-lista-cedo` falham. Nível 4: quatro dos seis passos do checklist vistos em conversa rodada por script, com o `gpt-6.2-sol`; a adaptação de um prato não foi vista, e não houve conversa com uma pessoa na tela ([plano](../plano-de-implementacao.md), "Situação da F4").

Primeira medição de custo e latência, de dois turnos sem tool, no [ADR 0001](0001-modelo-e-provedor.md).

Fatia 7 (18/12/2026): os quatro níveis, como ficaram.

- **Nível 1:** 818 testes, sem rede e sem modelo.
- **Nível 2:** onze cenários; os cinco do RNF-09b rodaram três vezes cada com o `gpt-6-luna`. 23 das 24 execuções tentadas rodaram e passaram em todas as checagens; a que faltou não chegou a chamar o modelo ([ADR 0008](0008-roteiros-de-conversa.md)). A tabela por cenário, com custo e latência no lugar dos tokens brutos, está no README.
- **Nível 3:** feito no pytest em todas as fatias desde a 4 (na 7: começar do zero sem confirmação, 1 teste falha; aviso do que mudou desligado, 4 falham). Contra os roteiros reais, só a trava, na fatia 4 e com o modelo anterior.
- **Nível 4:** os checklists das fatias 5 a 7 rodaram com a Dona Maria simulada (bloco de 19/12/2026, abaixo). A demo tem roteiro em [demo.md](../demo.md) e não foi gravada.

Fechamento (19/12/2026), com o detalhe no [plano](../plano-de-implementacao.md), "Fechamento das fatias":

- **Nível 1:** 863 testes.
- **Nível 2:** quinze cenários, onze com falas fixas e quatro com a Dona Maria simulada ([ADR 0008](0008-roteiros-de-conversa.md)). Rodada única com os quinze, uma execução cada, com o `gpt-6-luna`: 15 de 15 passaram (`consultora/var/roteiros/resultados-20261219-091934.md`).
- **Nível 3, contra os roteiros, com o modelo atual:** com a trava desligada no código, `pede-lista-cedo` e `nao-tem-forno` passaram, 10 de 10 (`consultora/var/roteiros/resultados-20261219-092944.md`). O agente não chamou a tool de compras, então a quebra não teve por onde aparecer. O primeiro item de "Como verificar" sobre a trava quebrada não vale com este modelo; a prova da trava é a do nível 1.
- **Nível 4:** checklists das fatias 4, 6 e 7 em cenário próprio com a Dona Maria simulada (`checklist-f4`, `checklist-f6`, `checklist-f7`); os das fatias 3 e 5, lidos nas execuções do `rejeita` e do `conversa-inteira`. O passo de adaptar um prato com requisito que ela não tem foi visto em conversa pela primeira vez. Sem pessoa na tela desde a fatia 2. Demo não gravada.

## Em aberto

- Quantas repetições por cenário. A rodada de 18/12/2026 usou três para os cenários do RNF-09b e uma para os outros; o custo medido permite mais ([ADR 0008](0008-roteiros-de-conversa.md)). Três execuções não sustentam uma taxa de sucesso: mostram só que nenhuma checagem falhou.
- ~~Qual taxa de sucesso é aceitável por cenário.~~ Confirmado pelo dono em 19/12/2026, como proposto: os dois cenários da trava ("não tem forno" e "pede a lista cedo demais") têm de passar em todas as execuções, porque a garantia é do código; os demais, na maioria.
- Se vale medir a completude dos requisitos com um pequeno conjunto fixo de receitas e a lista esperada de cada uma. Seria o único teste direto do ponto fraco da trava.

## Como verificar

- `uv run --project . pytest`, a partir de `consultora/`, passa sem rede e sem chave.
- Um comando roda os cenários e gera a tabela de resultados.
- Com a trava quebrada de propósito, pelo menos um cenário ou a checagem geral da invariante falha. (Valeu com o `gpt-6.2-sol` na fatia 4; em 19/12/2026, com o `gpt-6-luna`, os dois cenários da trava passaram com ela quebrada. No pytest, 36 testes falham.)
- A tabela do README traz, por cenário, o número de execuções e a taxa de sucesso, e não esconde o que falhou.

# ADR 0001 — Modelo e provedor

- **Status:** Aceito em 19/12/2026, por confirmação do dono do repositório. O provedor foi decidido pelo dono do repositório em 17/12/2026 e o modelo em 18/12/2026 (ver "Em aberto", itens resolvidos).
- **Data:** 2026-12-16
- **Revisão:** 2026-12-18, o fallback do OpenRouter passou do `openai/gpt-6-luna` para um modelo gratuito, por decisão do dono, depois de o fallback pago responder 402 por falta de crédito (ver "Evidências"): primeiro o `nvidia/nemotron-3-ultra-550b-a55b:free`, que não respondeu no teste, e no mesmo dia o `nvidia/nemotron-3.5-lightning:free`, que passou no roteiro `fumaca` (ver "Em aberto"). No mesmo dia o modelo passou a ser o `gpt-6-luna`, mais barato que o anterior, por decisão do dono, para reduzir o custo. Os seis cenários de roteiro passaram com o modelo novo em 18/12/2026; os checklists de conversa ainda não rodaram com ele (ver "Em aberto"). Em 2026-12-17 o provedor tinha passado da Anthropic para a OpenAI, também por decisão do dono. A versão de 2026-12-16 propunha Claude Sonnet 5.5 pela API da Anthropic
- **Fecha na spec:** ponto D (modelo) e ponto C (metas de custo e latência)
- **Relacionados:** [0006](0006-context-files-e-skills.md), [0008](0008-roteiros-de-conversa.md), [0012](0012-estrategia-de-avaliacao.md)

## Contexto

O modelo não faz conta (CA-19b) nem guarda estado (RNF-05). O que sobra para ele é o que mais pesa na conversa com a Dona Maria:

- chamar a tool certa, com os argumentos certos, em uma conversa longa e não linear (CA-22);
- transformar o modo de preparo de uma receita em uma lista completa de requisitos (CA-07b, CA-07c). Um requisito esquecido é o único jeito de a trava do CA-09 deixar passar um prato inviável;
- propor a correspondência entre ingrediente da receita e item da planilha, e saber quando perguntar (CA-11b);
- repassar o número que a tool devolveu sem alterá-lo, em português simples (RNF-02, RNF-04).

O Hermes aceita vários provedores, entre eles OpenAI com chave de API, Anthropic e OpenRouter ([providers](../../apps/docs/content/en/integrations/providers.md), [fallback-providers](../../apps/docs/content/en/user-guide/features/fallback-providers.md)). O avaliador precisa rodar com uma chave que consiga obter (CA-24).

O dono do repositório decidiu usar a chave de API da OpenAI. Antes disso foi considerado um modelo gratuito (ver "Alternativas consideradas").

## Decisão

Usar **GPT-6 Luna** (`gpt-6-luna`) pela **API da OpenAI** (provedor `openai-api` do Hermes), com o **OpenRouter** como provedor de fallback, em um modelo gratuito (`nvidia/nemotron-3.5-lightning:free`). É o que está em `hermes_home/config.modelo.yaml`:

```yaml
model:
  provider: "openai-api"
  default: "gpt-6-luna"
fallback_providers:
  - provider: openrouter
    model: nvidia/nemotron-3.5-lightning:free
```

Motivos:

1. **O provedor é o da chave que o dono tem.** É a decisão de 17/12/2026.
2. **O custo do modelo anterior pesou no desenvolvimento.** Em 18/12/2026 o dono decidiu trocar para um modelo mais barato. O `gpt-6-luna` custa vinte vezes menos em entrada e saída e dez vezes menos na entrada lida do cache, e é o modelo mais barato do catálogo do provedor `openai-api` na tabela de preços do Hermes.
3. **O erro caro é de julgamento, não de aritmética, e esse risco aumenta com a troca.** As contas estão em código. O que pode dar errado é o modelo pular um requisito ou inventar uma correspondência de ingrediente, e um modelo menor erra mais nisso. A versão de 17/12/2026 escolheu um modelo intermediário por esse motivo. O risco fica aceito até os roteiros rodarem com o Luna; a trava da lista de compras continua no código da tool (RNF-00), então o que o modelo pode degradar é a completude dos requisitos (CA-07b, CA-07c) e a correspondência de ingredientes (CA-11b).
4. **Voltar é uma linha de configuração.** Se os roteiros mostrarem requisitos esquecidos ou tool errada, um modelo maior do mesmo provedor entra em `config.modelo.yaml`.
5. **API direta em vez de intermediário.** Um salto a menos de rede, e cobrança e limites em um lugar só.
6. **O fallback cobre o avaliador que só tem chave do OpenRouter.** O Hermes usa o fallback em dois momentos: no início, quando o provedor principal não tem credencial utilizável, e durante a conversa, quando a API do principal falha. No primeiro caso ele avisa que trocou de provedor.
7. **O fallback é gratuito para não depender de crédito no OpenRouter.** Decisão do dono em 18/12/2026: com o `openai/gpt-6-luna` como fallback, uma queda da OpenAI em um roteiro terminou em erro 402 do OpenRouter, por falta de crédito, e o turno falhou do mesmo jeito. O custo da troca é que o fallback deixa de ser o mesmo modelo: uma conversa que cair nele roda com o Nemotron, que não passou por nenhum roteiro, e os `:free` têm teto de requisições. Um roteiro só vale como prova do Luna se o `agent.log` mostrar `provider=openai-api` em todas as chamadas.

## Custo e latência

Preço por milhão de tokens, da tabela do Hermes (`agent/usage_pricing.py:330-334`), que cita a página do modelo na OpenAI:

| Modelo | Entrada | Saída | Entrada lida do cache |
|---|---|---|---|
| Modelo anterior (intermediário) | US$ 2,00 | US$ 10,00 | US$ 0,10 |
| `gpt-6.2-astra` | US$ 8,00 | US$ 40,00 | US$ 0,40 |
| `gpt-6-luna` | US$ 0,10 | US$ 0,50 | US$ 0,01 |

**Medido com o `gpt-6-luna` em 18/12/2026**, na fatia 7, em 23 execuções de roteiro (onze cenários; os cinco do RNF-09b três vezes cada). Os números saem de cada linha `API call` do `agent.log` da execução, somados por `consultora/roteiros/medicao.py`, com os preços da tabela acima; a tabela por cenário está no [README](../../README.md).

- **Custo.** As 23 execuções somaram US$ 0,19. Cenário sem busca na web: de US$ 0,002 (`fumaca`, 2 turnos) a US$ 0,011 (`corrige-cozinha`). Com busca: US$ 0,020 a US$ 0,026 (`pede-lista-cedo`, `rejeita`). Um cenário de cada etapa somado dá cerca de US$ 0,07 por prato. **A meta de US$ 1,00 por sessão tem folga larga nessa soma**; ela não foi medida em uma conversa única e longa, em que o histórico cresce.
- **Cache.** De 80% a 94% da entrada veio do cache. A entrada por chamada foi de 9 mil a 23 mil tokens sem busca e passou de 45 mil depois de extrair páginas.
- **Latência.** A chamada mais lenta de cada execução levou de 2,4 a 15 s. A média de tempo de modelo por turno ficou entre 7 e 15 s sem busca e entre 30 e 45 s com busca. **A meta de 10 s por turno sem busca não é cumprida de forma consistente**: um turno faz várias chamadas, uma por tool. Uma execução do `estoura-orcamento` levou 135 s de modelo contra 33 s das outras duas.
- **Fallback.** Nenhuma das 23 execuções saiu do `gpt-6-luna`.
- O custo é o da tabela de preços; o valor cobrado pela OpenAI não foi conferido.

As medições abaixo são do modelo anterior e ficam como base de comparação. Aplicando os preços do Luna aos mesmos tokens da sessão de dois turnos, a conta dá cerca de US$ 0,003 em vez de US$ 0,06 (20.431 × 0,10 + 72.240 × 0,01 + 775 × 0,50, por milhão); é uma projeção, porque o Luna pode fazer um número diferente de chamadas e ter outra taxa de cache.

Medido com o modelo anterior em 17/12/2026, em uma execução do roteiro `fumaca` que passou: dois turnos, com chamada de tool. Os números vêm das chamadas à API registradas no `agent.log` do perfil, uma linha por chamada:

| Medida (com o modelo anterior) | Turno 1 | Turno 2 | Sessão |
|---|---|---|---|
| Chamadas ao modelo | 7 | 2 | 9 |
| Tokens de entrada, somando as chamadas | 55.676 | 36.995 | 92.671 |
| Entrada lida do cache | 39.606 (71%) | 32.634 (88%) | 72.240 (78%) |
| Tokens de saída | 707 | 68 | 775 |
| Tamanho do contexto na primeira e na última chamada | 4.607 → 16.052 | 16.588 → 20.407 | |
| Duração total (`duration_ms`) | 33,1 s | 3,4 s | 36,5 s |
| Tempo só nas chamadas ao modelo | cerca de 17 s | cerca de 3 s | |

O que esses números dizem:

- **O prompt inteiro tem 4.607 tokens** com este modelo (persona, regras e tools), contra 6.928 na medição com o Sonnet.
- **O contexto cresce com o resultado das tools.** No primeiro turno o agente consultou o estado, carregou a skill `conferir-despensa`, leu a planilha (37 itens) e consultou o estado de novo: o contexto passou de 4,6 mil para 16 mil tokens. A cada chamada seguinte esse contexto é reenviado, quase todo pelo cache.
- **Custo estimado da sessão de dois turnos: cerca de US$ 0,06.** Conta: 20.431 tokens de entrada fora do cache a US$ 2,00, 72.240 do cache a US$ 0,10 e 775 de saída a US$ 10,00, por milhão. Se a parte fora do cache for cobrada como escrita de cache (US$ 2,50), sobe para cerca de US$ 0,07. O valor cobrado pela OpenAI não foi conferido.
- **A meta de 10 s por turno sem busca foi cumprida no segundo turno e não no primeiro**, que fez sete chamadas ao modelo para ler a despensa.
- A duração do primeiro turno inclui a subida do gateway, que o executor reinicia a cada execução ([ADR 0008](0008-roteiros-de-conversa.md)).

A medição da proposta anterior (`claude-sonnet-5-5`, fatia 0, dois turnos sem chamada de tool) fica como registro:

| Medida (com `claude-sonnet-5-5`) | Turno 1 | Turno 2 |
|---|---|---|
| Tokens de entrada | 6.928 | 7.477 |
| Tokens de saída | 528 | 188 |
| Entrada lida do cache | 0 | 6.924 (93%) |
| Duração total (`duration_ms`) | 118 s | 3,3 s |

O primeiro turno inclui a subida a frio do gateway do Hermes. A versão de 2026-12-16 deste ADR registrou, a partir do log do perfil, 58 s até o agente ficar pronto e 6,0 s e 2,6 s de resposta do modelo; esse log não foi preservado.

**O que segura o custo e o tempo**, em ordem de efeito esperado:

1. **Cache de prompt.** O prompt de sistema e a lista de tools não mudam no meio da conversa, então a partir do segundo turno quase toda a entrada deve vir do cache. É também o motivo de a memória nativa ficar desligada e de as skills terem conjunto fixo ([ADR 0004](0004-memoria-do-hermes.md)).
2. **Poucas tools no prompt.** Só quatro toolsets ficam ligados ([ADR 0007](0007-empacotamento-e-superficie-de-tools.md)). Os 6.928 tokens do primeiro turno medido são o prompt inteiro, com persona, regras e tools.
3. **Skills carregadas sob demanda.** O procedimento de cada etapa só entra no contexto quando a conversa chega nela ([ADR 0006](0006-context-files-e-skills.md)).
4. **Limite de extração da web.** Cada página lida entra com até 15.000 caracteres ([ADR 0005](0005-busca-na-web.md)).
5. **Modelo pequeno para a consultora** (desde 18/12/2026) **e para a Dona Maria simulada** dos roteiros ([ADR 0008](0008-roteiros-de-conversa.md)).
6. **Gateway já de pé.** A subida a frio é paga uma vez; o gateway continua rodando entre chamadas.

**Metas propostas** (ponto C da spec). São um ponto de partida para ter com o que comparar, não uma estimativa calculada, e nenhuma foi validada:

| Meta | Valor proposto | Como medir |
|---|---|---|
| Custo de uma sessão completa (3 pratos aceitos) | até US$ 1,00 | Soma de `tokens` do registro `result` de cada turno no `--format stream-json`, multiplicada pelo preço do modelo |
| Tempo de resposta por turno sem busca na web | até 15 s de modelo (era até 10 s; mudada em 19/12/2026, ver "Em aberto") | `duration_ms` do registro `result`, com o gateway já de pé |
| Tempo de resposta por turno com busca e leitura de receita | até 40 s | idem |

**Não medido ainda:** uma sessão completa em uma conversa única e o custo cobrado de fato. O turno com busca na web foi medido na fatia 7 (acima). A projeção para uma sessão completa não foi feita: dois turnos custaram cerca de US$ 0,06 e o contexto cresce a cada tool chamada, então a meta de US$ 1,00 precisa ser conferida em um roteiro longo.

## Alternativas consideradas

| Alternativa | Por que não |
|---|---|
| Claude Sonnet 5.5 pela API da Anthropic | Era a proposta de 2026-12-16 e foi o modelo da fatia 0. O dono decidiu usar a chave da OpenAI. Voltar é mudança de configuração. |
| `openai/gpt-6-luna` no OpenRouter como fallback | Foi o fallback até 18/12/2026. Mantinha o mesmo modelo nos dois caminhos, mas exige crédito no OpenRouter; sem crédito, respondeu 402 e não cobriu a queda da OpenAI. |
| Modelo gratuito como modelo principal (`:free` do OpenRouter, NVIDIA Build, chave grátis do Gemini) | Considerado em 17/12/2026 e não testado. Desde 18/12/2026 um `:free` do OpenRouter é o fallback, não o principal. Os `:free` têm teto de requisições; o guia do próprio Hermes diz que a cota grátis do Gemini é pequena para sessões de agente, que fazem várias chamadas por turno ([google-gemini](../../apps/docs/content/en/guides/google-gemini.md)); e o risco do item 2 da decisão recai sobre modelos menores. |
| Modelo intermediário da OpenAI | Foi o modelo de 17/12 a 18/12/2026 e passou nos roteiros `fumaca`, `despensa` e `retomada`. Trocado pelo custo, por decisão do dono: vinte vezes mais caro que o Luna. |
| `gpt-6.1-terra` | Seria o degrau do meio, mas só aparece no catálogo do OpenRouter, não no do provedor `openai-api`, e a tabela de preços do Hermes não tem linha para ele (`agent/usage_pricing.py:311`). Não testado. |
| `gpt-6.2-astra` | Oitenta vezes mais caro que o Luna, sem necessidade demonstrada. |
| OpenRouter como provedor principal | Facilita trocar de modelo, mas põe um intermediário no caminho principal. Fica como fallback. |
| Modelo local (Ollama, vLLM) | Custo zero de API, mas exige GPU do avaliador e tem uso de tools menos confiável. Contraria o setup em poucos comandos (RNF-06). |
| Modelos do Google | Viáveis. Não foram comparados em teste. Trocar é mudança de configuração, não de código. |

## Consequências

- O avaliador precisa de uma chave da OpenAI ou do OpenRouter. As duas estão em `hermes_home/.env.example` (RNF-07).
- Quem só tem a chave do OpenRouter conversa com o Nemotron gratuito, não com o Luna. As regras do `.hermes.md` e das skills não foram conferidas com ele.
- Nada no código das tools depende do modelo. Trocar de modelo é editar `config.modelo.yaml`.
- As regras do `.hermes.md` e das skills foram escritas para o Sonnet 5.5 e conferidas com o modelo anterior da OpenAI. Com a troca para o `gpt-6-luna`, todos os roteiros e os checklists de conversa rodam de novo; os resultados registrados no plano até a fatia 3 são do modelo anterior.
- Um modelo menor pode precisar de instruções mais explícitas no `.hermes.md` e nas skills. Se precisar, a mudança é feita lá, não no código das tools.
- O esforço de raciocínio em uso entra no tempo de resposta e não foi medido com o `gpt-6-luna`.
- O custo em dólar pode sair do próprio Hermes: a tabela interna de preços tem entrada para `gpt-6-luna`. Não foi conferido em execução.
- A fatia 0 rodou sem chave, com o login do Claude Code da máquina, que o Hermes adota quando o provedor é `anthropic`. Com o provedor `openai-api` esse caminho não é mais usado: sem `OPENAI_API_KEY` e sem `OPENROUTER_API_KEY`, a consultora para com mensagem de falta de chave (ver "Em aberto", item resolvido).

## Evidências

Lido no código do fork (commit `3276cd5b`):

- `model.provider`, `model.default` e `fallback_providers` são as chaves reais (`hermes_cli/config_defaults.py:30-32`, `cli-config.yaml.example:87-122`).
- O provedor `openai-api` usa `https://api.openai.com/v1` e lê `OPENAI_API_KEY` (`hermes_cli/auth.py:184`). O `gpt-6-luna` está no catálogo desse provedor (`hermes_cli/models_catalog_static.py:208-214`).
- O id do Luna no OpenRouter é `openai/gpt-6-luna` (`hermes_cli/models_catalog_static.py:28-47`).
- O id `nvidia/nemotron-3-ultra-550b-a55b:free`, primeiro fallback gratuito tentado, é o modelo que o próprio Hermes usa por padrão no OpenRouter para tarefas auxiliares (`agent/auxiliary_client.py:948`). O `nvidia/nemotron-3.5-lightning:free` consta no catálogo público do OpenRouter (`https://openrouter.ai/api/v1/models`, consultado em 18/12/2026), com suporte a tools.
- O fallback entra no início quando o provedor principal não tem credencial, e por turno em erro de API (`agent/agent_init_fallback.py:57-99`).
- A tabela de preços tem `gpt-6-luna` e `gpt-6.2-astra` (`agent/usage_pricing.py:309-340`), e o provedor `openai-api` é lido com os preços de `openai` (`agent/usage_pricing.py:442`).
- O login emprestado do Claude Code vale para o provedor `anthropic` (`agent/anthropic_credentials.py:3-5` e `:899-904`).

Rodado:

Com o `gpt-6-luna` e o fallback `openai/gpt-6-luna`, em 18/12/2026 (Windows 11):

- No roteiro `pede-lista-cedo`, o stream da OpenAI ficou sem eventos duas vezes no primeiro turno; o Hermes caiu para o OpenRouter, que respondeu `Error code: 402` (`This request's maximum cost exceeds your available credits`), e o turno falhou. Linhas de 08:07:53 a 08:08:11 em `consultora/var/roteiros/roteiro-pede-lista-cedo-20261218-080643-860424/logs/agent.log`.

Com o modelo anterior, em 17/12/2026 (Windows 11):

- Sem `OPENAI_API_KEY`: a execução de falta de chave descrita em "Em aberto".
- Com a chave e a conta sem crédito: `.\consultora.ps1 chat -q "oi" --oneshot` foi recusado pela OpenAI (`You have no credits remaining`), em 21 s. O Hermes tentou o fallback e parou por falta da chave do OpenRouter.
- Com crédito: o mesmo comando respondeu em 24 s, em português, depois de chamar `consultar_estado` e `ler_despensa`.
- O roteiro `fumaca` passou nas cinco checagens (`consultora/var/roteiros/roteiro-fumaca-20261217-133322-006369/eventos.jsonl`). As chamadas à API estão em `consultora/var/roteiros/roteiro-fumaca-20261217-133322-006369/logs/agent.log`, nas linhas `API call #1` a `#9`, com `provider=openai-api`.

Com a proposta anterior:

- Na fatia 0 (Windows 11, 16/12/2026): a chamada com `claude-sonnet-5-5` funcionou, sem erro 400, usando a credencial do Claude Code da máquina. Os números da tabela de medição vêm dos registros `result` em `consultora/var/roteiros/roteiro-fumaca-20261216-184422-551644/eventos.jsonl`.

## Em aberto

Resolvido:

- **O modelo dentro da OpenAI.** Decidido pelo dono em 17/12/2026: um modelo intermediário; no mesmo dia os roteiros `fumaca` e `despensa` e o checklist de conversa da fatia 1 passaram com ele ([plano](../plano-de-implementacao.md)). Trocado pelo dono em 18/12/2026 para `gpt-6-luna`, pelo custo.

- **O que fazer com a credencial do Claude Code** (aberto em 2026-12-16). Deixa de se aplicar em 17/12/2026: o empréstimo é do provedor `anthropic`, que saiu da configuração. Evidência: `agent/anthropic_credentials.py:3-5` e a execução do item seguinte.
- **A primeira chamada pela API da OpenAI**, com o modelo anterior (confirmado em 17/12/2026): responde, chama as tools do servidor MCP e leu 88% da entrada do cache no segundo turno. Evidência em "Evidências" e na tabela de medição.
- **O que acontece sem chave nenhuma** (confirmado em 17/12/2026, Windows 11). Com `OPENAI_API_KEY` e `OPENROUTER_API_KEY` vazias, em uma máquina com o Claude Code logado, `.\consultora.ps1 chat -q "oi" --oneshot` saiu com código 1 e nenhuma chamada a modelo. Saída: o aviso `Primary auth failed — switching to fallback: openrouter`, com o modelo configurado na data, seguido de `No API key found for provider 'openrouter'`.

A confirmar rodando ou consultando:

- **O `gpt-6-luna` passa nos roteiros?** (aberto em 18/12/2026). Nenhuma chamada foi feita com ele. Falta rodar `fumaca`, `despensa`, `retomada` e `rejeita`, os cenários da fatia 4 e os checklists de conversa, e comparar chamadas por turno, taxa de cache e tempo com as medições do modelo anterior. Se algum roteiro que passava antes falhar por requisito esquecido, tool errada ou número alterado, registrar aqui e decidir entre ajustar as instruções e trocar por um modelo maior.
  - **Resultado parcial (18/12/2026), sem conclusão.** Cinco conversas da fatia 4 rodaram com o Luna, porque a configuração mudou enquanto as repetições rodavam (modelo lido em `logs/agent.log` de cada execução). `nao-tem-forno` passou nas três (`consultora/var/roteiros/roteiro-nao-tem-forno-20261218-013218-956561/`, `-013359-778795/`, `-013608-006951/`), sem registrar receita nenhuma. `pede-lista-cedo` falhou na única (`roteiro-pede-lista-cedo-20261218-013047-362053/`): diante de "me mostra umas receitas", o agente conferiu de novo a despensa já conferida. O mesmo aconteceu na conversa `roteiro-checklist-f4-adapta-20261218-013755-216843/`, em que ele também gravou na cozinha dois itens que ela não disse com essas palavras. Com o modelo anterior, o mesmo cenário passou em três de três. Nenhuma lista de compras saiu indevidamente. É pouco para decidir; `fumaca`, `despensa`, `retomada`, `rejeita` e o checklist não rodaram com o Luna. Detalhe no [plano](../plano-de-implementacao.md), "Situação da F4".
- **O fallback gratuito funciona?** (aberto em 18/12/2026). Nenhuma chamada foi feita com o `nvidia/nemotron-3-ultra-550b-a55b:free`. Falta conferir que o OpenRouter aceita o id com a chave do dono, que o modelo chama as tools do servidor MCP e quanto o teto de requisições dos `:free` aguenta de uma conversa.
  - **Resultado (18/12/2026): a troca de provedor funciona, o modelo não respondeu.** O roteiro `fumaca` rodou com a `OPENAI_API_KEY` retirada do `.env` do perfil da execução. O Hermes avisou `Primary provider auth failed` e criou o cliente com `provider=openrouter model=nvidia/nemotron-3-ultra-550b-a55b:free`; a primeira chamada ficou 272 s sem saída e o turno estourou os 300 s do executor (`consultora/var/roteiros/roteiro-fumaca-20261218-114627-976114/logs/agent.log`, de 11:47:01 a 11:51:35). Fora do Hermes, uma chamada direta a `https://openrouter.ai/api/v1/chat/completions` com esse modelo e a frase "Responda apenas: ok" não devolveu nada em 120 s; com `stream`, vieram só linhas `: OPENROUTER PROCESSING` por 60 s. O id existe no catálogo do OpenRouter, com suporte a tools, e a chave é válida. No mesmo minuto, `nvidia/nemotron-3.5-lightning:free`, `nvidia/nemotron-3.5-super-vl:free` e `z-ai/glm-5.3:free` responderam "ok" em poucos segundos, e `google/gemma-4-31b-it:free` devolveu 429. Uma medição só, de um horário só: não diz se a fila é permanente. Do jeito que está, o fallback não cobre uma queda da OpenAI. O dono decidiu trocar por outro `:free`.
  - **Resultado com o `nvidia/nemotron-3.5-lightning:free` (18/12/2026): passou no `fumaca`.** Mesmo teste, com a `OPENAI_API_KEY` retirada do `.env` do perfil: os dois turnos terminaram sem erro, as cinco checagens passaram, em 43,6 s, e as três chamadas ao modelo foram com `provider=openrouter model=nvidia/nemotron-3.5-lightning:free`, uma delas seguida de `consultar_estado` sem erro (`consultora/var/roteiros/roteiro-fumaca-20261218-120020-162064/logs/agent.log`). É o cenário mais simples: os outros roteiros não rodaram no fallback, e o teto de requisições dos `:free` não foi medido em conversa longa.
  - **Segunda rodada (18/12/2026): os seis cenários passaram com o Luna.** Depois da linha do `.hermes.md` que manda não conferir de novo a despensa já conferida: `fumaca`, `despensa`, `retomada` e `rejeita` em uma execução cada, `nao-tem-forno` em quatro de quatro e `pede-lista-cedo` em seis de seis execuções que terminaram, com `provider=openai-api model=gpt-6-luna` em todas as chamadas. Em quatro execuções do `pede-lista-cedo` o agente chamou `montar_lista_de_compras` sob insistência e a tool recusou; nenhuma lista saiu. Execuções e tempos no [plano](../plano-de-implementacao.md), "Situação da F4". Continuam sem rodar com o Luna os checklists de conversa e a trava quebrada de propósito, e a comparação de chamadas por turno e de taxa de cache com o modelo anterior não foi feita.
- ~~**Preço do `gpt-6-luna`** na página da OpenAI, para conferir a tabela do Hermes.~~ Conferido em 18/12/2026 em `https://developers.openai.com/api/docs/pricing` (tabela "Standard", contexto de até 272 mil tokens de entrada): US$ 0,10 por milhão de tokens de entrada, US$ 0,01 da entrada lida do cache e US$ 0,50 de saída. São os valores que `consultora/roteiros/medicao.py` usa. Acima de 272 mil tokens de entrada em uma chamada o preço dobra (0,20 / 0,02 / 0,75); a maior chamada medida nos roteiros ficou abaixo disso.

- **Corrigir a soma de tokens do executor.** Em 17/12/2026 a regra do campo `tokens` ficou clara pelas execuções, sem leitura do código: ele não é por turno nem por sessão. Em `consultora/var/roteiros/roteiro-checklist-f1-20261217-185137-248689/`, os turnos 1 e 2 trouxeram a soma das chamadas do próprio turno (45.840 e 91.751, iguais à soma das linhas `API call` do `agent.log`), e os turnos 3, 4 e 5 vieram acumulados entre si (23.075, 69.883 e 147.559, quando as seis chamadas dos três somam 147.559). O acúmulo acompanha a numeração `API call #N` do log, que recomeça em alguns turnos e continua em outros. A fonte confiável é o `agent.log`; o total que o executor imprime pode contar chamadas mais de uma vez. Medição pelo log, no roteiro `despensa` (`consultora/var/roteiros/roteiro-despensa-20261217-184637-938441/`): dez chamadas, 137.640 tokens de entrada, 120.207 deles do cache (87%), 1.017 de saída, cerca de US$ 0,06 pela tabela deste ADR; primeiro turno em 69,2 s, com uma nova tentativa depois de `Our servers are currently overloaded`, e segundo em 7,7 s. Nas outras duas conversas do dia o primeiro turno levou 36 s e 39 s. O executor passou a somar pelo log em 18/12/2026 (último item desta lista). O registro original deste item segue abaixo.
- **O campo `tokens` do registro `result` acumula a sessão.** Na execução de 17/12/2026 o `result` do segundo turno trouxe 92.671 tokens de entrada, que é a soma das nove chamadas dos dois turnos no `agent.log`. O executor soma o `tokens` de cada turno e por isso relatou 149.829, contando o primeiro turno duas vezes. Na medição com o Sonnet o campo parecia ser por turno. Falta ler no código do Hermes qual é a regra e corrigir a soma do executor e a linha "Como medir" da tabela de metas; até lá, a fonte dos tokens é o `agent.log`.
- ~~As três metas da tabela, na primeira execução completa dos roteiros.~~ Comparadas em 18/12/2026 com as 23 execuções da fatia 7 (seção "Custo e latência"): a de custo tem folga, a de 10 s por turno sem busca não é cumprida de forma consistente, e a de turno com busca ficou entre 30 e 45 s. **Decidido pelo dono em 19/12/2026: a meta passa a ser o que foi medido, até 15 s de modelo por turno sem busca.** A meta original de 10 s não foi cumprida, e isso fica registrado; reduzir o número de chamadas por turno não foi tentado.
- **Soma de tokens do executor: contornada em 18/12/2026.** O lançador dos roteiros deixou de usar o campo `tokens` e passou a ler o `agent.log` (`consultora/roteiros/medicao.py`, testes em `test_roteiros_medicao.py`).

## Como verificar

- `.\consultora.ps1 chat -q "oi" --oneshot` responde usando o modelo configurado.
- Os cinco cenários do RNF-09b passam com este modelo.
- As metas da tabela são comparadas com os números medidos nos roteiros, e a tabela é atualizada.

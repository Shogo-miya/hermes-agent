# ADRs — Consultora de Cardápio e Precificação da Dona Maria

Registros das decisões de arquitetura que a [spec](../spec.md) deixou em aberto (seção 6, pontos A, C e D) e que o [desafio](../desafio-senior-ai-engineer.md) pede justificadas.

Os ADRs 0001 a 0012 estão com status **Aceito** desde 19/12/2026, por confirmação do dono do repositório; o 0013, de 20/12/2026, está **Proposto**. Um ADR aceito não é editado na decisão: muda por um ADR novo, e passa a **Substituído**.

## Como uma decisão muda

- **Proposto:** pode ser corrigido no próprio arquivo, com aprovação do dono do repositório.
- **Aceito:** a decisão não é editada. Um ADR novo, com o próximo número, explica a troca; o antigo passa a `Substituído por NNNN` e fica como histórico.
- Itens de "Em aberto" são resolvidos no próprio ADR, com data e evidência.
- Toda mudança atualiza a tabela abaixo.

As mesmas regras estão no [AGENTS.md](../../AGENTS.md) da raiz, que o agente de código carrega ([ADR 0009](0009-agents-md-de-desenvolvimento-e-de-conversa.md)).

| # | Decisão | Status | Fecha na spec |
|---|---|---|---|
| [0001](0001-modelo-e-provedor.md) | GPT-6 Luna pela API da OpenAI, com um modelo gratuito do OpenRouter (`nvidia/nemotron-3.5-lightning:free`) como fallback desde 18/12/2026; metas e alavancas de custo e latência. Provedor decidido pelo dono em 17/12/2026; modelo trocado para GPT-6 Luna em 18/12/2026, pelo custo; os onze cenários de roteiro passaram com ele (23 execuções em 18/12/2026, custo e latência medidos); a meta de 10 s por turno não é cumprida de forma consistente; os checklists de conversa das fatias 5 a 7 não rodaram | Aceito | D (modelo), C |
| [0002](0002-tools-como-servidor-mcp.md) | Contas e estado em um servidor MCP Python, projeto próprio em `consultora/` | Aceito | D (tools) |
| [0003](0003-armazenamento-do-estado.md) | Estado em um arquivo JSON validado, com a invariante checada em toda gravação (implementada na fatia 4, em 18/12/2026; cardápio, saldo e estoque derivados desde a fatia 5; CMV e lucro derivados, rendimento e preço escolhido guardados, desde a fatia 6; começar do zero arquiva o arquivo, e o aviso do que mudou é a diferença entre dois quadros derivados, desde a fatia 7) | Aceito | D (estado) |
| [0004](0004-memoria-do-hermes.md) | O estado do domínio é a única memória: o que armazenar, quando recuperar, atualizar e esquecer. Memória nativa do Hermes desligada. "Quando esquecer" implementado na fatia 7 | Aceito | D (memória) |
| [0005](0005-busca-na-web.md) | `web_search` e `web_extract` nativos, com backend fixado em Tavily e sem revezamento. Uso sem chave testado e descartado em 17/12/2026 | Aceito | D (busca) |
| [0006](0006-context-files-e-skills.md) | `SOUL.md` para a persona, `.hermes.md` para as regras, uma skill por etapa (as seis existem desde a fatia 7); postura de código desligada | Aceito | D (context files, skills) |
| [0007](0007-empacotamento-e-superficie-de-tools.md) | `HERMES_HOME` dentro do repositório com modelo de configuração, lançador próprio e só quatro toolsets ligados. Arquivo final do cardápio em `RESUMO_DIR` ou ao lado do estado, desde a fatia 7. Docker Compose como segundo caminho desde 19/12/2026 (imagem escrita, ainda não construída) | Aceito | A, D |
| [0008](0008-roteiros-de-conversa.md) | Roteiros de conversa pela CLI, um perfil do Hermes por execução, checados pelo estado e pelas chamadas de tool. Onze cenários com falas fixas e quatro com a Dona Maria simulada por modelo; os quinze passaram na rodada de 19/12/2026 | Aceito | RNF-09b |
| [0009](0009-agents-md-de-desenvolvimento-e-de-conversa.md) | `AGENTS.md` da raiz para desenvolvimento; regras da consultora em `.hermes.md`, também na raiz | Aceito | D (context files) |
| [0010](0010-entrega-como-fork-do-hermes.md) | A entrega é um fork do Hermes Agent, sem mudança no código dele; o README da raiz é o da consultora, completo desde a fatia 7 | Aceito | D |
| [0011](0011-barreiras-contra-acao-indevida.md) | Barreiras contra ação indevida em camadas: garantia no código, texto de prompt como reforço, risco residual declarado. Trava e invariante no código desde a fatia 4; orçamento na invariante desde a fatia 5; preço escolhido na invariante desde a fatia 6; começar do zero em dois passos, com a confirmação declarada como risco residual, desde a fatia 7 | Aceito | RNF-00, RNF-05a |
| [0012](0012-estrategia-de-avaliacao.md) | Avaliação em quatro níveis: testes das tools, roteiros, quebra proposital da trava, conversa interativa. Desde 19/12/2026 o checklist de conversa pelo executor fecha a fatia; com o modelo atual, a trava quebrada não reprova os roteiros, só os testes | Aceito | RNF-09, RNF-09b |
| [0013](0013-integracao-continua-da-consultora.md) | Fluxo próprio no GitHub Actions (`.github/workflows/consultora.yml`): `setup-consultora.sh`, pytest e o lançador em Ubuntu e macOS, sem chave; nenhum fluxo do Hermes alterado. Primeira execução verde nos dois em 20/12/2026 | Proposto | — |

## Onde está a resposta para cada pergunta

| Pergunta | ADR |
|---|---|
| Como a memória do agente foi implementada? O que armazenar, quando recuperar, atualizar e esquecer? | [0004](0004-memoria-do-hermes.md), com o formato no [0003](0003-armazenamento-do-estado.md) |
| Como o agente foi avaliado? | [0012](0012-estrategia-de-avaliacao.md), com o detalhe dos roteiros no [0008](0008-roteiros-de-conversa.md) |
| Como se impede o agente de executar uma ação indevida? | [0011](0011-barreiras-contra-acao-indevida.md) |
| E o custo e a latência? | [0001](0001-modelo-e-provedor.md), seção "Custo e latência" |

## Como ler

Cada ADR tem as mesmas seções:

- **Contexto**, **Decisão**, **Alternativas consideradas**, **Consequências**;
- **Evidências**, em duas listas: o que foi lido no código do Hermes, com arquivo e linha, e o que foi rodado, com o comando ou o arquivo de log;
- **Em aberto**: decisão pendente do dono do repositório, ou hipótese que só se fecha rodando;
- **Como verificar**.

A seção "Decisão" descreve o que vale hoje. O que ainda não foi implementado ou rodado está dito em "Evidências" e em "Em aberto", não misturado à decisão. Os critérios da spec são citados pelo identificador (CA-09, RNF-05a), sem repetir o texto.

## De onde vêm os fatos sobre o Hermes

1. **O código do Hermes neste repositório**, commit `3276cd5b` da branch main do projeto original, de 16/12/2026 ([ADR 0010](0010-entrega-como-fork-do-hermes.md)). As referências são a arquivos da raiz. A pasta `hermes_home/installs/` guarda uma cópia do código e não é fonte.
2. **A documentação do Hermes que está no fork**, em `apps/docs/content/en/`, na versão do mesmo commit.
3. **A execução da fatia 0**, no Windows 11, em 16/12/2026: setup, `hermes tools --summary`, `hermes mcp test` e o roteiro `fumaca`. Os logs estão em `hermes_home/logs/` e os eventos do roteiro em `consultora/var/roteiros/`, os dois fora do git.

Onde a documentação e o código divergem, vale o código, porque é ele que roda aqui.

Ler o código responde "o que o Hermes faz", não "funciona nesta máquina". A fatia 0 rodou sem busca na web, sem conversa interativa e só no Windows. O que depende disso continua em "Em aberto" e precisa ser checado antes de o ADR virar Aceito.

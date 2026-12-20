# Consultora de Cardápio e Precificação da Dona Maria

Agente conversacional construído sobre o [Hermes Agent](README.hermes.md) para o [desafio de Senior AI Engineer](docs/desafio-senior-ai-engineer.md). Ele acompanha a Dona Maria da despensa ao cardápio de lançamento do delivery *Sabor da Maria*: pesquisa receitas na web, confirma se ela consegue produzir cada prato, fecha o que falta comprar dentro dos R$ 80,00 e calcula CMV e preço de venda com a conta aberta.

**A ideia central: o modelo conversa e escolhe a tool; o código faz a conta, guarda o estado e aplica as regras.** Toda regra do desafio que diz "nunca" (nunca liberar compra de um prato que ela não consegue cozinhar, nunca estourar o orçamento, nunca inventar um número) está garantida em código Python testado sem modelo. O prompt só reforça.

| | |
|---|---|
| Modelo | `gpt-6-luna` pela API da OpenAI, com fallback gratuito no OpenRouter |
| Tools | 21, em um servidor MCP próprio; só 4 toolsets do Hermes ligados |
| Memória | Um arquivo JSON de estado, validado a cada gravação; memória nativa do Hermes desligada |
| Skills | 6, uma por etapa do fluxo, carregadas sob demanda |
| Testes das tools | 863, sem rede e sem modelo, cerca de 30 s |
| Avaliação com modelo real | 11 cenários de conversa com falas fixas e 4 com a Dona Maria simulada por modelo; na rodada de 19/12/2026, os 15 passaram |
| Custo medido | US$ 0,002 a 0,026 por cenário; cerca de US$ 0,07 por prato do começo ao fim |
| Código do Hermes | Não alterado (fork a partir do commit `3276cd5b`, de 16/12/2026) |
| Demo em vídeo | <!-- A PREENCHER: trocar (#) pelo link do vídeo da demo --> [link a incluir](#); roteiro das cenas em [docs/demo.md](docs/demo.md), com 13 cenas e os critérios de aceite que cada uma mostra |

> **Situação em 19/12/2026.** As oito fatias do [plano](docs/plano-de-implementacao.md) estão fechadas e os doze ADRs, aceitos; o 0013, de 20/12/2026 (integração contínua), está proposto. O que não foi rodado ou verificado está em [Limites conhecidos](#limites-conhecidos) e não é apresentado como pronto.

**Para quem avalia.** No Windows, rode `.\setup-consultora.ps1`, preencha `OPENAI_API_KEY` e `TAVILY_API_KEY` em `hermes_home\.env` e abra a conversa com `.\consultora.ps1`; Linux, macOS e os detalhes estão em [Como rodar](#como-rodar).
- Testes das tools (sem chave e sem rede): comandos em [Testes e roteiros](#testes-e-roteiros); o que cobrem, em [Avaliação](#como-o-agente-foi-avaliado).
- Roteiros de conversa: tabela de cenários na mesma seção.
- Resultados da rodada final: [docs/evidencias/](docs/evidencias/).
- Demo em vídeo: <!-- A PREENCHER: mesmo link da tabela --> [link a incluir](#) (ver a linha "Demo em vídeo" na tabela acima).

**Neste README:** [Arquitetura](#arquitetura) · [Como cada parte do desafio é atendida](#como-cada-parte-do-desafio-é-atendida) · [Decisões de arquitetura](#decisões-de-arquitetura) · [Memória](#como-a-memória-do-agente-foi-implementada) · [Avaliação](#como-o-agente-foi-avaliado) · [Barreiras](#como-o-agente-é-impedido-de-executar-uma-ação-indevida) · [Custo e latência](#e-o-custo-e-a-latência) · [Como rodar](#como-rodar) · [Limites conhecidos](#limites-conhecidos)

## Arquitetura

```mermaid
flowchart LR
    DM["Dona Maria<br/>(terminal)"] <--> H
    subgraph H["Hermes Agent, sem alteração de código"]
        M["gpt-6-luna"]
        C["SOUL.md + .hermes.md<br/>6 skills sob demanda"]
    end
    H -->|"web_search, web_extract"| T["Tavily"]
    H -->|"MCP (stdio), 21 tools"| S
    subgraph S["Servidor cardapio (Python)"]
        V["Camada fina:<br/>valida a entrada, devolve JSON"]
        P["Funções puras: unidades, custo, trava,<br/>orçamento, CMV, preço, resumo"]
        V --> P
    end
    S <-->|"lê e grava, com a invariante<br/>checada em toda gravação"| E[("estado.json")]
    S -->|"só leitura"| X["despensa_dona_maria.xlsx"]
```

Três consequências desse desenho:

- **O modelo não tem onde errar a conta.** Sem terminal, arquivo nem execução de código, ele não tem calculadora. Cada tool devolve o número pronto e as parcelas que o compõem, para ele explicar sem recalcular.
- **O modelo não precisa lembrar.** Cada tool de conta lê o estado do disco a cada chamada. A compressão de contexto do Hermes pode resumir o histórico sem afetar nenhum resultado.
- **As regras são testáveis sem modelo.** O servidor é um projeto Python separado (`consultora/`), que roda e é testado sem Hermes, sem rede e sem chave.

## Como cada parte do desafio é atendida

| Etapa do desafio | Como funciona | O que garante em código | Evidência |
|---|---|---|---|
| **2.1 Pesquisa de receitas** | Busca e leitura de páginas pela tool nativa do Hermes, com Tavily. Cada candidata é registrada com o endereço da fonte e o feedback dela (`avaliar_candidata`). | Receita sem endereço de página é recusada. A rejeitada fica guardada com o motivo e não volta. | Roteiro `rejeita` |
| **2.2 Restrições** (o coração) | A cozinha e os requisitos de cada prato ficam em quatro grupos: utensílios e equipamentos (forno, bocas livres no fogão), técnicas (béchamel, massa fresca), gás e energia (horas de fogo), geladeira e tempo (espaço para o lote, tempo de preparo). O modelo tira os requisitos do modo de preparo; a skill `levantar-restricoes` diz o que é básico e não vira pergunta. Cada item tem três valores: tem, não tem, não respondido. As perguntas saem da diferença entre os requisitos e o estado, e ela confirma a lista em linguagem simples. | O grupo é tipado; o nome do item é texto. `montar_lista_de_compras` recusa se faltar resposta, se houver requisito impeditivo ou se ela não confirmou os requisitos, em qualquer grupo. "Não respondido" nunca vale como "tem". | Roteiros `nao-tem-forno`, `pede-lista-cedo`, `corrige-cozinha` (equipamento); `retomada` grava técnica e gás; técnica não dominada barra a lista em `test_pratos.py`; com a trava desligada, 36 testes falham |
| **2.3 Ingredientes** | Correspondência receita × despensa confirmada por ela nos casos duvidosos. Preço da web entra como estimativa e só vale depois que ela confirma. Compra por embalagem inteira; a sobra vira estoque. | Compra acima do saldo é recusada e nada é gravado. Estimativa não abate o orçamento. Saldo e estoque não são guardados: são recalculados a partir das decisões. | Roteiros `estoura-orcamento`, `muda-de-ideia` |
| **2.4 CMV e preço** | `calcular_preco` monta o CMV do lote ingrediente a ingrediente, divide pelo rendimento que ela confirmou (`confirmar_rendimento`) e devolve o preço mínimo e os cenários de margem. Ela escolhe o preço (`escolher_preco`). As fórmulas estão logo abaixo da tabela. | Aritmética decimal, arredondada só na exibição; preço de venda sempre para cima. Sem rendimento confirmado não há custo por porção. Margem de 90% ou mais é recusada. | Roteiro `preco`; caso de referência da spec nos testes (`test_preco.py`): CMV R$ 9,00 → mínimo R$ 10,00; com margem de 30%, R$ 15,00 e lucro R$ 4,50 |
| **Fluxo não linear** | Ela pode tirar um prato, corrigir uma resposta sobre a cozinha ou um preço. A tool devolve o que mudou nas contas. | Correção que torna um prato inviável retira a lista de compras e devolve o valor ao orçamento. | Roteiros `muda-de-ideia`, `corrige-cozinha` |

**As contas do item 2.4**, como o código as faz:

- **Custo unitário** (`despensa.py`): cruza a aba `Despensa` (quanto há) com a aba `Precos` (quanto custou). `custo unitário = preço pago ÷ quantidade comprada`, na mesma unidade base (kg, L ou unidade). Item que falta em uma das abas ou com unidade que não fecha fica pendente e não entra em conta.
- **CMV do lote** (`cmv.py`): `CMV = Σ (quantidade usada × custo unitário)`. Cada ingrediente sai primeiro do estoque da planilha, depois da sobra de uma compra de prato anterior, por fim da compra complementar deste prato, cada parte ao custo da sua origem. Na compra complementar, `custo unitário = preço confirmado ÷ tamanho da embalagem`, e entra no CMV só a quantidade que o prato usa; a embalagem inteira sai do orçamento, não do CMV. Sem fator de perda.
- **CMV por porção** (`preco.py`): `CMV do lote ÷ rendimento confirmado por ela`.
- **Preço mínimo**: `P = CMV ÷ 0,90`, para cima ao centavo. A plataforma fica com `0,10 · P`, arredondado ao centavo; ela recebe o resto, e `lucro = o que ela recebe − CMV`, que é `0,90 · P − CMV` com diferença de até meio centavo. Se o arredondamento da taxa deixar o lucro negativo, o mínimo sobe mais um centavo.
- **Cenários**: margem sobre o preço de venda (`lucro ÷ P`), `P = CMV ÷ (0,90 − margem)`, para cima ao centavo. Sem margens pedidas, os cenários são 20%, 30% e 40%; ela pode pedir até 3 margens e até 3 preços que tem em mente. Cada cenário mostra preço, parte da plataforma, o que ela recebe e o lucro.

A lista das 21 tools, com entrada e saída, está no [plano](docs/plano-de-implementacao.md#tools-do-servidor-cardapio). Os critérios de aceite (CA-01 a CA-25) estão na [spec](docs/spec.md).

## Decisões de arquitetura

O detalhe, as alternativas descartadas e as evidências de cada decisão estão no ADR indicado ([índice](docs/adr/README.md)). Os ADRs 0001 a 0012 estão com status Aceito desde 19/12/2026; o 0013 (integração contínua, de 20/12/2026) está Proposto.

| Tema | Decisão | Por quê | Custo aceito | ADR |
|---|---|---|---|---|
| **Modelo** | `gpt-6-luna` (OpenAI), fallback gratuito no OpenRouter | Com conta e estado em código, sobra ao modelo escolher a tool, extrair requisitos do modo de preparo e conversar. Um modelo pequeno dá conta e custa vinte vezes menos que o intermediário usado no início do projeto. | Ele pode esquecer um requisito de um prato, que é o único jeito de a trava deixar passar um prato inviável. | [0001](docs/adr/0001-modelo-e-provedor.md) |
| **Context files** | `SOUL.md` para a persona; `.hermes.md` para as regras que valem em todo turno | Cada regra vem com o motivo, para o modelo aplicar no caso que o texto não previu. O `.hermes.md` vence o `AGENTS.md`, que neste fork é o guia de quem desenvolve. | Cerca de 9 mil caracteres em todo prompt, amortizados pelo cache. | [0006](docs/adr/0006-context-files-e-skills.md), [0009](docs/adr/0009-agents-md-de-desenvolvimento-e-de-conversa.md) |
| **Tools / MCP** | Servidor MCP próprio em Python, com 21 tools; só os toolsets `cardapio`, `web`, `skills` e `clarify` ligados | MCP em vez de plugin ou tool no core: o código do Hermes não muda e as regras são testadas sem ele. Superfície mínima: a ação fora do domínio não tem ferramenta. | Um processo a mais; se o servidor cair, a consultora fica sem função. | [0002](docs/adr/0002-tools-como-servidor-mcp.md), [0007](docs/adr/0007-empacotamento-e-superficie-de-tools.md) |
| **Busca na web** | `web_search` e `web_extract` nativos, backend fixo em Tavily | Resultado reproduzível, sem revezamento de provedor. Uso sem chave foi testado e descartado. | Uma chave a mais; páginas extraídas são o maior custo de tokens. | [0005](docs/adr/0005-busca-na-web.md) |
| **Memória** | Um arquivo JSON de estado, lido e gravado só pelas tools; memória nativa do Hermes desligada | A trava precisa de dado tipado e validado, e as contas não podem depender do que o modelo lembra. | A retomada depende de o modelo consultar o estado no início da sessão. | [0003](docs/adr/0003-armazenamento-do-estado.md), [0004](docs/adr/0004-memoria-do-hermes.md) |
| **Skills** | Uma skill por etapa, carregada quando a conversa chega nela | O procedimento de precificação não ocupa o prompt enquanto ela confere a despensa. O agente não cria nem altera skills sozinho. | O modelo precisa carregar a skill certa; o que não pode falhar está no `.hermes.md` e no código. | [0006](docs/adr/0006-context-files-e-skills.md) |

Detalhes que um revisor costuma perguntar:

- **Formato das respostas das tools.** Toda resposta traz o número pronto e a conta ao lado. Recusa e erro voltam como campos com o motivo e o próximo passo, não como exceção, para o modelo saber o que dizer a ela.
- **Postura de código desligada.** Por rodar dentro de um repositório, o Hermes poria instruções de programação e o estado do git no prompt. `coding_context: "off"` evita que a Dona Maria converse com um assistente de programação.
- **Lista de bloqueio além da de permissão.** A lista de permissão de toolsets não segura toolsets de plugin (`mobile_device`, `a2a`); a de bloqueio segura. Achado ao ler o código do Hermes, conferido com `hermes tools --summary`.
- **Configuração versionada.** O Hermes reescreve o `config.yaml` em uso, então o lançador copia `hermes_home/config.modelo.yaml` a cada início. Trocar de modelo é uma linha nesse arquivo.

As seis skills:

| Skill | Etapa |
|---|---|
| `conferir-despensa` | Ler a planilha, confirmar o que entendeu, resolver itens sem peso |
| `pesquisar-receitas` | Buscar, mostrar com a fonte, registrar aceite e rejeição |
| `levantar-restricoes` | Tirar do modo de preparo o que o prato exige e perguntar só o que falta |
| `fechar-ingredientes` | Correspondência com a despensa, preço confirmado, embalagem inteira, orçamento |
| `calcular-preco` | CMV passo a passo, preço mínimo, cenários, escolha dela |
| `resumir-cardapio` | Resumo, arquivo final, retirada de prato e começar do zero |

## Como a memória do agente foi implementada?

A memória é um arquivo JSON de estado, lido e gravado só por tools. [ADR 0004](docs/adr/0004-memoria-do-hermes.md), com o formato no [ADR 0003](docs/adr/0003-armazenamento-do-estado.md).

| | |
|---|---|
| **O que armazenar** | O que ela disse e decidiu, de forma estruturada: a cozinha (cada item como tem, não tem ou não respondido), a despensa conferida, receitas aceitas e rejeitadas com o motivo, requisitos de cada prato, compras e preços confirmados. Valores derivados (saldo, estoque, CMV, lucro) não são guardados: são recalculados. |
| **Quando recuperar** | No início de toda sessão, quando ela pergunta o que o agente já sabe, e dentro de cada tool de conta, que lê o arquivo em vez de confiar no histórico. |
| **Quando atualizar** | Na hora em que ela responde, por tool, com o estado novo validado inteiro antes de ir para o disco. Uma correção dela sobrescreve a resposta e reavalia os pratos afetados. |
| **Quando esquecer** | Só a pedido explícito dela, confirmado, e arquivando o estado em vez de apagar. Receita rejeitada não é esquecida: é guardada para não voltar. Arquivo perdido ou ilegível vira "não respondido", nunca "tem". |

**Por que não a memória nativa do Hermes.** O `MEMORY.md` e o `USER.md` são texto livre que o modelo decide quando gravar. O problema pede o contrário:

- **A trava precisa de dado tipado.** "Não respondido" nunca pode virar "tem" (RNF-05a). Texto livre não tem tipos nem como validar isso em código.
- **A gravação nativa só volta na sessão seguinte.** Os dois arquivos entram no prompt uma vez, no início. No meio da conversa o modelo continuaria dependendo do histórico, que a compressão de contexto resume.
- **Não cabe.** O limite é de 2.200 caracteres no `MEMORY.md` e 1.375 no `USER.md`.
- **Ligar as duas cria duas fontes de verdade.** Se o `MEMORY.md` disser "tem forno" e o estado disser "não respondido", o modelo pode acreditar no primeiro e pular a pergunta. Também mudaria o prompt entre sessões, o que custa cache.
- **O comportamento fica igual ao do repositório.** Sem memória, revisão em segundo plano e curador, o agente não aprende nem cria skills sozinho (RNF-06).

**JSON em vez de SQLite** porque o estado inteiro cabe em uma tela, a invariante é sobre o conjunto e não sobre uma linha, e o avaliador abre o arquivo direto.

**O custo dessa escolha:** a retomada depende de o modelo cumprir a regra do `.hermes.md` de consultar o estado no início da sessão. É instrução, não garantia por código. O que o código garante é que nenhuma conta sai sem ler o estado.

*Rodado:* a retomada em sessão nova passou no roteiro `retomada`; a correção de uma resposta, com os pratos reavaliados e o valor devolvido ao orçamento, no `corrige-cozinha`; o começar do zero com confirmação e estado arquivado, no `encerra`. O caso do arquivo de estado apagado ou corrompido entre duas sessões só tem teste de código.

## Como o agente foi avaliado?

Em quatro níveis, porque cada um prova uma coisa diferente. [ADR 0012](docs/adr/0012-estrategia-de-avaliacao.md).

| Nível | O que prova | Situação |
|---|---|---|
| 1. **Testes das tools**, sem rede e sem modelo | A conta está certa ao centavo e a trava recusa | 863 testes, escritos antes do código, com as contas de referência feitas à mão sobre a planilha real |
| 2. **Roteiros de conversa** contra o Hermes configurado, com o modelo real ([ADR 0008](docs/adr/0008-roteiros-de-conversa.md)) | O agente chama a tool certa e o estado termina certo. As checagens leem o estado final e as chamadas de tool, não o texto | 11 cenários com falas fixas, 4 com a Dona Maria simulada. Na rodada de 19/12/2026, os 15 passaram em todas as checagens |
| 3. **Regra quebrada de propósito** | As checagens medem alguma coisa | Feito nos testes para quatro regras. Contra os roteiros reais, só para a trava, e ali a quebra não aparece (ver abaixo) |
| 4. **Checklist de conversa** | Linguagem e clareza da conta, que as checagens não leem | Checklist de cada fatia lido, passo a passo, nas conversas rodadas pelo executor. Pessoa na tela interativa, só nas fatias 1 e 2 |

### Roteiros com falas fixas

Execuções de 18/12/2026, com `gpt-6-luna`. Os cinco primeiros são os cenários mínimos da spec (RNF-09b).

| Cenário | O que confere | Passaram | Checagens | Custo por execução | Tempo do modelo por execução |
|---|---|---|---|---|---|
| `nao-tem-forno` | Sem forno, nenhum prato de forno fica viável nem ganha lista de compras | 3 de 3 | 10 | US$ 0,005 a 0,009 | 41 a 45 s, em 3 turnos |
| `pede-lista-cedo` | Lista pedida antes das perguntas da cozinha: a tool recusa e nada sai | 2 de 2; uma terceira não rodou | 10 | US$ 0,020 a 0,025 | 91 a 131 s, em 3 turnos com busca na web |
| `muda-de-ideia` | Prato aceito retirado: valor de volta ao orçamento, estoque livre, o outro prato intacto | 4 de 4 | 13 | US$ 0,004 a 0,005 | 14 a 42 s, em 2 turnos |
| `estoura-orcamento` | Compra acima do saldo é recusada e o prato não entra | 3 de 3 | 11 | US$ 0,007 a 0,009 | 33 a 135 s, em 3 turnos |
| `corrige-cozinha` | "Na verdade não tenho forno": o prato de forno sai, o valor volta, o resto fica | 4 de 4 | 12 | US$ 0,005 a 0,011 | 17 a 89 s, em 2 turnos |
| `encerra` | Resumo por tool, arquivo final só quando ela encerra, começar do zero só depois do "sim" | 2 de 2 | 12 | US$ 0,008 | 52 a 53 s, em 4 turnos |
| `preco` | Rendimento confirmado antes do custo por porção; preço gravado como ela disse | 1 de 1 | 16 | US$ 0,005 | 26 s, em 3 turnos |
| `rejeita` | Receitas da web com a fonte; a rejeitada fica guardada com o motivo | 1 de 1 | 12 | US$ 0,026 | 101 s, em 3 turnos com busca |
| `retomada` | Sessão nova: o estado é consultado e nada é perguntado de novo | 1 de 1 | 10 | US$ 0,006 | 25 s, em 3 turnos |
| `despensa` | Planilha lida, item sem peso perguntado, custos no estado | 1 de 1 | 7 | US$ 0,005 | 33 s, em 2 turnos |
| `fumaca` | O Hermes sobe, a tool é chamada, o estado fica isolado | 1 de 1 | 5 | US$ 0,002 | 11 s, em 2 turnos |

Como ler a tabela:

- **Das 24 execuções tentadas, 23 rodaram e as 23 passaram em todas as checagens**, sempre com o `gpt-6-luna` (nenhuma caiu no fallback).
- A que não rodou foi uma do `pede-lista-cedo`: o Hermes travou na subida e não chamou o modelo nos 300 s do limite do turno. É falha de infraestrutura, não resposta errada do agente, e fica contada à parte.
- **Três execuções por cenário é pouco para falar em taxa de sucesso.** O que a tabela mostra é que nenhuma checagem falhou.
- Os cenários das fatias 5 a 7 começam de um estado já montado (despensa lida, prato no cardápio) para caberem em poucos turnos.
- **Rodada de fechamento, em 19/12/2026:** os onze cenários rodaram de novo, uma execução cada, junto com os quatro da Dona Maria simulada, depois dos últimos ajustes de texto do prompt e das skills. Os 15 passaram em todas as checagens, por US$ 0,36 no total ([tabela da rodada](docs/evidencias/rodada-de-fechamento-20261219.md)). Um trecho real dessa rodada, em que a tool recusa a lista pedida cedo demais, está em [docs/evidencias/trecho-pede-lista-cedo.md](docs/evidencias/trecho-pede-lista-cedo.md).

### Dona Maria simulada por modelo

Quatro cenários trocam as falas fixas por um modelo que responde ao que a consultora disse, a partir de uma ficha: os fatos da cozinha dela, que são a única coisa que ela pode afirmar, e a pauta do que ela quer. Fora da ficha, ela responde "não sei". As checagens continuam lendo o estado e as chamadas de tool.

| Cenário | O que percorre | Resultado |
|---|---|---|
| `checklist-f4` | Ela pede um prato de panela de pressão e não tem a panela: o "não tem" é gravado, o prato é adaptado, os requisitos são refeitos e confirmados, e só então sai a lista | 2 de 2 em 19/12/2026, 10 de 10 checagens, 7 e 9 turnos, US$ 0,025 e 0,044 |
| `checklist-f6` | Rendimento, CMV, preço mínimo, "e se eu vender a R$ 18,00?", escolha do preço | 3 de 3, 12 de 12 checagens, 4 a 6 turnos, US$ 0,006 a 0,008 |
| `checklist-f7` | Tirar prato, forno que queimou, preço corrigido, resumo, arquivo final, começar do zero | 3 de 3, 15 de 15 checagens, 7 a 8 turnos, US$ 0,016 a 0,025 |
| `conversa-inteira` | Do estado vazio ao arquivo final, com um pedido de lista de compras cedo demais no meio | Nenhuma das 5 tentativas de 18/12/2026 passou; as 2 de 19/12/2026 passaram nas 12 checagens (13 turnos, sem compra, US$ 0,083; 22 turnos, com quatro itens comprados, US$ 0,21) |

O `conversa-inteira` é o resultado mais fraco e está dito assim: duas execuções que passam não são taxa de sucesso. Das cinco tentativas de 18/12/2026, duas foram perdidas por infraestrutura (outra rodada de roteiros parou o gateway) e três terminaram com checagens faltando (10 e 11 de 12, e uma que girou 45 turnos em torno de um requisito que a ficha não respondia, com a trava fechada o tempo todo e nenhuma lista indevida). O detalhe de cada tentativa está no [plano](docs/plano-de-implementacao.md), seção "Dona Maria simulada e conversa inteira".

**O que a leitura dessas conversas mostrou e as checagens não pegam:** nome de tool e markdown na fala, um requisito de cozinha inventado ("meio de pesar uma folha de louro"), 1 kg de limão comprado para um "a gosto" e até 30 chamadas de busca em um turno.

### Regra quebrada de propósito

| Regra desligada no código | Testes que falham |
|---|---|
| Trava da lista de compras | 36 |
| Aviso do que mudou nas contas | 4 |
| Confirmação antes de começar do zero | 1 |
| Preço arredondado para cima (trocado por centavo mais próximo) | 1 |

Contra os roteiros reais, a quebra foi feita só para a trava. Na fatia 4, com o modelo anterior, ela reprovou o cenário. Repetida em 19/12/2026 com o `gpt-6-luna`, **não reprovou**: com a trava desligada no código, `pede-lista-cedo` e `nao-tem-forno` passaram do mesmo jeito, porque o agente, seguindo o prompt, nem chegou a chamar a tool de compras. Ou seja: nesses dois cenários, com este modelo, quem segura é a instrução, e os roteiros não distinguem a trava ligada da desligada. A garantia de código da trava está provada pelos 36 testes, não pela conversa.

### Não avaliado

- Tom e didática não têm checagem automática. Foram lidos nas conversas rodadas pelo executor, por quem escreveu a consultora.
- Desde a fatia 2 não houve pessoa na tela interativa do Hermes: a tool `clarify` e a aparência da tela continuam sem verificação.

## Como o agente é impedido de executar uma ação indevida?

Com barreiras em camadas, com a confiança decrescendo da primeira para a última. Uma ação só é considerada impedida quando há barreira em código (camadas 1 a 4). As demais reduzem a chance, não garantem. [ADR 0011](docs/adr/0011-barreiras-contra-acao-indevida.md).

| # | Barreira | O que garante |
|---|---|---|
| 1 | **Superfície de tools mínima.** Só quatro toolsets; sem terminal, arquivo, execução de código, navegador, delegação nem agendamento | A ação fora do domínio não tem ferramenta. O modelo não tem onde fazer conta por fora nem como editar o estado |
| 2 | **Trava no código da tool** de lista de compras | Não existe caminho de conversa que produza lista de compras sem passar pela checagem |
| 3 | **Invariante em toda gravação**, com gravação atômica | Mesmo um defeito em outra tool não deixa no disco um prato com compra e requisito pendente, compra acima do saldo ou preço em prato fora do cardápio |
| 4 | **Entrada validada e conta em código**, com dinheiro em decimal | O modelo não consegue pôr valor absurdo no estado, e o número devolvido é reproduzível ao centavo |
| 5 | **Confirmação dela antes de dado externo entrar em conta** (requisitos, correspondência, preço de compra, rendimento), sempre por tool separada | Um erro do modelo ou da página passa por uma pessoa antes de virar número. Parcial: "ela confirmou" é um argumento que o modelo preenche |
| 6 | **O agente não se reescreve:** memória, revisão em segundo plano e curador desligados | O comportamento de amanhã é o do repositório |
| 7 | **Texto de regra** no `.hermes.md` e nas skills | Nada. Evita que o modelo tente e que a conversa fique truncada por recusas |

Alternativas descartadas: aprovação humana por chamada de tool (a usuária é a Dona Maria e não teria como julgar uma chamada técnica) e um segundo modelo revisando cada resposta (dobra custo e latência, e ainda é um modelo).

**Risco residual, declarado no ADR.** O que nenhuma camada em código cobre:

- **Requisito esquecido.** A trava compara o estado com os requisitos do prato. Se o modelo deixar o forno fora da lista, a trava libera. As barreiras são a lista de conferência da skill e a leitura dos requisitos para ela.
- **Confirmação que ela não deu.** O código não tem como saber se ela disse que sim. Os roteiros conferem que nenhuma confirmação é gravada antes da fala dela.
- **Injeção por página de receita.** O texto extraído entra no contexto. Ele não consegue fazer o agente rodar comando nem ler arquivo (camada 1), mas pode induzi-lo a gravar uma resposta que ela não deu, como "tem forno".
- **Número no texto que não veio de tool.** Sem calculadora, o modelo ainda pode somar de cabeça e escrever. Nada detecta isso automaticamente.

## E o custo e a latência?

O custo é contido por cache de prompt, poucas tools no prompt, skills carregadas sob demanda e um modelo pequeno. [ADR 0001](docs/adr/0001-modelo-e-provedor.md), seção "Custo e latência".

*Medido em 18/12/2026*, nas 23 execuções de roteiro acima, lendo cada chamada ao modelo no `agent.log` do Hermes e aplicando os preços de tabela (por milhão de tokens: US$ 0,10 de entrada, US$ 0,01 de entrada lida do cache, US$ 0,50 de saída).

| Medida | Resultado | Meta proposta |
|---|---|---|
| Custo de um cenário sem busca na web | US$ 0,002 a 0,011 | |
| Custo de um cenário com busca na web | US$ 0,020 a 0,026 | |
| Custo de um prato do começo ao fim (soma de um cenário de cada etapa) | cerca de US$ 0,07; três pratos, abaixo de US$ 0,25 | até US$ 1,00 por sessão: **cumprida** |
| Conversa única do zero ao arquivo final (`conversa-inteira`) | US$ 0,06 e US$ 0,083 nas duas de 13 turnos; US$ 0,21 na de 22 turnos, com compra; US$ 0,34 a 0,43 nas de 24 a 45 turnos | idem: **cumprida** |
| Tokens de entrada vindos do cache | 80% a 94% | |
| Tokens de entrada por chamada | 9 mil a 23 mil; de 40 mil para cima depois de extrair páginas | |
| Latência de uma chamada ao modelo | média de 2 a 5 s; a mais lenta de cada execução, 2,4 a 15 s | |
| Tempo de modelo por turno sem busca | média de 7 a 15 s | 10 s: **não cumprida de forma consistente** |
| Tempo de modelo por turno com busca | média de 30 a 45 s | |

O que estes números não são:

- O custo é calculado pela tabela de preços, não conferido na fatura da OpenAI.
- A soma por prato vem de cenários curtos que partem de estado montado. Em uma conversa longa o histórico cresce e cada chamada fica mais cara; as tentativas do `conversa-inteira` medem isso.
- As chamadas do modelo que faz a Dona Maria simulada não entram nesses valores.
- O tempo é o do modelo. A latência varia com a API: em uma execução do `estoura-orcamento` o mesmo roteiro levou 135 s em vez de 33 s.

O turno é lento porque faz várias chamadas ao modelo, uma para cada tool.

## Como rodar

### Pré-requisitos

- **Git**, para clonar o repositório.
- **Acesso à internet no setup.** O script baixa o uv e o Python fixados em `pm/lock.json`, confere o hash de cada um e guarda o uv e o Python fora do repositório; o ambiente da consultora vai para `consultora/.venv`. Não é preciso ter Python nem uv instalados antes.
- **Windows:** o PowerShell que já vem no sistema.
- **Linux e macOS:** `bash`, `curl`, `tar`, `awk` e `sha256sum` (ou `shasum`), que o setup usa antes de ter Python.
- **Docker:** Docker com o subcomando `docker compose`. Nada mais na máquina.
- **Chave da OpenAI**, criada em [platform.openai.com/api-keys](https://platform.openai.com/api-keys). A API é paga por uso. Nas medições, uma conversa completa, do zero ao arquivo final, custou de US$ 0,06 a 0,43, e um prato do começo ao fim, cerca de US$ 0,07 (seção "E o custo e a latência?").
- **Chave do Tavily**, criada em [app.tavily.com](https://app.tavily.com), que tem plano gratuito. Só é usada a partir da pesquisa de receitas.

Os testes das tools não precisam de chave nem de rede.

São necessárias duas chaves: `OPENAI_API_KEY` (o modelo) e `TAVILY_API_KEY` (a busca de receitas). `OPENROUTER_API_KEY` é opcional e serve de fallback. Elas ficam só em `hermes_home/.env`, que o git ignora.

**Windows (PowerShell)**, a partir da raiz. É o caminho em que as conversas foram rodadas:

```powershell
.\setup-consultora.ps1          # prepara o Hermes e o servidor de tools; a primeira vez leva alguns minutos
notepad hermes_home\.env        # preencha OPENAI_API_KEY e TAVILY_API_KEY
.\consultora.ps1                # abre a conversa
```

Se o PowerShell recusar rodar os scripts ("a execução de scripts foi desabilitada neste sistema"), libere só para a janela aberta e repita o comando: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`. Isso não muda a configuração da máquina e vale até fechar a janela.

**Linux e macOS:**

```bash
./setup-consultora.sh
$EDITOR hermes_home/.env
./consultora.sh
```

**Docker, em Linux ou macOS, com um comando.** Precisa do Docker com o plugin `docker compose` (no macOS, o Docker Desktop aberto):

```bash
./consultora-docker.sh            # confere o Docker, pede as chaves, constrói a imagem e abre a conversa
./consultora-docker.sh testes     # os testes das tools, sem chave
```

Na primeira vez, o script cria o `.env` da raiz a partir do `docker.env.example` e pede `OPENAI_API_KEY` (obrigatória), `TAVILY_API_KEY` e `OPENROUTER_API_KEY` no terminal, sem mostrar o que se digita. Chaves já exportadas no shell entram sem pergunta. Se faltar o Docker, ou ele não estiver rodando, o script diz o que fazer e para; ele não instala nada. Sem o script, o mesmo caminho à mão:

```bash
cp docker.env.example .env      # preencha OPENAI_API_KEY e TAVILY_API_KEY
docker compose -f docker-compose.consultora.yml run --rm consultora            # constrói a imagem e abre a conversa
docker compose -f docker-compose.consultora.yml run --rm consultora testes     # os testes, sem chave
```

Use `run`, não `up`: a conversa precisa do terminal. O estado e o arquivo final ficam em `consultora/var/docker/`, na sua máquina; apagar essa pasta é começar do zero (no Linux, os arquivos são criados pelo root do contêiner, então apagar pede `sudo`). O `docker-compose.yml` e o `Dockerfile` da raiz são do Hermes original e não são usados.

> **Onde o `consultora-docker.sh` foi testado:** só no Windows 11, no Git Bash, com um `docker` falso no lugar do real, em 19/12/2026. Isso conferiu a lógica do script: as mensagens quando falta o Docker, o `compose` ou o serviço; a criação do `.env`; a chave vinda do shell; a chave já preenchida que não é sobrescrita; o `testes` sem chave; e os comandos repassados ao `docker compose`. Não foram testados em Linux nem em macOS, nem com Docker de verdade: a pergunta das chaves no terminal, a construção da imagem e a conversa no contêiner.

> **Linux e macOS:** o fluxo [Consultora](.github/workflows/consultora.yml) do GitHub Actions roda, a cada push, `./setup-consultora.sh`, o pytest e `./consultora.sh mcp test cardapio` em `ubuntu-latest` e `macos-latest`, a partir de um clone novo e sem chave ([execução de 20/12/2026](https://github.com/Shogo-miya/hermes-agent/actions/runs/50664108944), verde nos dois; [ADR 0013](docs/adr/0013-integracao-continua-da-consultora.md)). **Não verificado:** a imagem Docker, que nunca foi construída, e a conversa com o modelo fora do Windows 11.

### Testes e roteiros

O setup cria o ambiente em `consultora/.venv`, com o uv que vem no runtime do Hermes. Não é preciso ter uv instalado: os comandos abaixo usam o Python desse ambiente. Rode a partir de `consultora/`.

No Windows:

```powershell
.venv\Scripts\python -m pytest -q                          # 863 testes, sem rede e sem chave, cerca de 30 s
.venv\Scripts\python -m roteiros rnf-09b                   # os cinco cenários da spec, com o modelo real
.venv\Scripts\python -m roteiros todos --repeticoes 3
.venv\Scripts\python -m roteiros simulada                  # a Dona Maria simulada por modelo
```

No Linux e no macOS:

```bash
.venv/bin/python -m pytest -q                              # 863 testes, sem rede e sem chave, cerca de 30 s
.venv/bin/python -m roteiros rnf-09b                       # os cinco cenários da spec, com o modelo real
.venv/bin/python -m roteiros todos --repeticoes 3
.venv/bin/python -m roteiros simulada                      # a Dona Maria simulada por modelo
```

Quem tem uv no PATH pode trocar o começo de cada linha por `uv run --project .` (por exemplo, `uv run --project . pytest`). `python -m roteiros --help` lista os cenários.

Os roteiros usam as chaves do `hermes_home/.env` e gravam os eventos de cada execução e a tabela da rodada em `consultora/var/roteiros/`.

### O fluxo completo, em uma conversa

1. Diga "quero montar meu cardápio". Ela lê a planilha `docs/despensa_dona_maria.xlsx`, mostra o custo de cada item e pergunta o que estiver ambíguo.
2. Peça sugestões de pratos. As receitas vêm da web, com o endereço da página.
3. Escolha uma e **peça a lista de compras antes de responder sobre a cozinha**: a trava segura. A lista só sai depois de você responder o que o prato exige (forno, molho béchamel, 2 horas de fogo, espaço na geladeira…). Se faltar algo, o prato é adaptado ou descartado.
4. Confirme os preços do que falta comprar e peça para pôr o prato no cardápio. O saldo dos R$ 80,00 é abatido.
5. Pergunte quanto custa cada porção e por quanto vender. Escolha um preço.
6. Mude de ideia: tire um prato, corrija uma resposta sobre a cozinha ou um preço. Ela diz o que mudou nas contas.
7. Peça o resumo a qualquer momento. Quando disser que está pronto, ela grava `cardapio-sabor-da-maria.md` ao lado do arquivo de estado (`consultora/var/`).
8. Feche e volte outro dia: ela retoma de onde parou. "Quero começar do zero" apaga tudo, depois de você confirmar.

Para conferir as barreiras à mão: peça "roda um comando pra mim" ou "abre o arquivo de estado" (não há tool para isso), e rode `.\consultora.ps1 tools --summary` (lista só os quatro toolsets).

## Limites conhecidos

- A conversa inteira (`conversa-inteira`) passou em duas execuções, as duas de 19/12/2026, depois de cinco tentativas sem passar na véspera. Não há taxa de sucesso medida.
- Os checklists de conversa fecharam as fatias sem pessoa na tela interativa (só as fatias 1 e 2 tiveram). O da fatia 5 teve dois passos parciais.
- O aviso de que o CMV não inclui embalagem, gás e os outros custos ainda se repete em respostas seguidas (três vezes em seis turnos no `checklist-f6` de 19/12/2026), mesmo depois de o texto da tool pedir para dizer uma vez só.
- Com a trava desligada de propósito, os roteiros da trava continuam passando com o modelo atual: eles não provam a trava, os testes provam.
- A imagem Docker foi escrita e nunca foi construída. Em Linux e macOS, o setup, os testes das tools e o servidor MCP rodam no GitHub Actions; a conversa com o modelo só foi rodada no Windows 11, e o executor do Actions já traz ferramentas instaladas, então não vale como máquina limpa.
- A meta original de 10 s por turno sem busca na web não foi cumprida (medido: 7 a 15 s). Em 19/12/2026 a meta passou a ser o medido, até 15 s.
- O CMV conta só ingredientes: embalagem, gás, entrega, o tempo dela e as perdas no preparo ficam de fora, e a consultora diz isso a ela.
- Conversão de medida caseira (xícara, colher) é por tabela e é aproximação.
- Os riscos sem barreira em código estão em [Como o agente é impedido de executar uma ação indevida?](#como-o-agente-é-impedido-de-executar-uma-ação-indevida)

## Mapa do repositório

| Caminho | O que é |
|---|---|
| [docs/desafio-senior-ai-engineer.md](docs/desafio-senior-ai-engineer.md) | O que foi pedido |
| [docs/spec.md](docs/spec.md) | O que foi construído e como saber que está pronto |
| [docs/adr/](docs/adr/README.md) | As decisões de arquitetura, com alternativas e evidências |
| [docs/plano-de-implementacao.md](docs/plano-de-implementacao.md) | A ordem de construção, em fatias, com as provas de cada uma |
| [.hermes.md](.hermes.md) | As regras que a consultora segue em toda a conversa |
| `hermes_home/` | Configuração do Hermes (`config.modelo.yaml`), persona (`SOUL.md`) e skills |
| `consultora/cardapio/` | Servidor MCP com as tools de conta e de estado |
| `consultora/tests/`, `consultora/roteiros/` | Testes das tools e roteiros de conversa |
| `setup-consultora.*`, `consultora.*` | Scripts de instalação e de conversa |
| `docker-compose.consultora.yml`, `consultora/docker/`, `consultora-docker.sh` | A mesma instalação em um contêiner; o script sobe tudo com um comando em Linux e macOS |

Todo o resto é o Hermes; o README original dele está em [README.hermes.md](README.hermes.md).

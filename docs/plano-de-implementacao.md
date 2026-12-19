# Plano de implementação — fatias verticais

> Complementa a [spec](spec.md) (o que construir) e os [ADRs](adr/README.md) (como e por quê). Este arquivo diz **em que ordem** e **como saber que cada pedaço está pronto**.

## Por que fatias verticais

Os ADRs nasceram da documentação do Hermes, antes de ele estar instalado, e só parte deles foi conferida rodando. Construir por camada (todo o núcleo, depois todas as tools, depois as skills) deixaria a primeira conversa real para o fim. Cada fatia abaixo atravessa núcleo → tool MCP → skill e contexto → conversa no Hermes, e pode ser demonstrada sozinha.

## Critério de pronto

Uma fatia só fecha com três provas:

1. **pytest do núcleo**, escrito antes da implementação, sem rede e sem modelo (RNF-09).
2. **Checklist de conversa real**, com 3 a 6 passos observáveis, lido passo a passo nas respostas do agente. Desde 19/12/2026, por decisão do dono, vale o checklist conduzido pelo executor de roteiros, com falas fixas ou com a Dona Maria simulada ([ADR 0012](adr/0012-estrategia-de-avaliacao.md), nível 4). Antes, o texto pedia a conversa no `hermes` interativo, que só as fatias 1 e 2 tiveram; a tela e a tool `clarify` ficam como limite conhecido, fora do critério.
3. **Roteiro automatizado** ([ADR 0008](adr/0008-roteiros-de-conversa.md)) do cenário da fatia, conferindo o estado e as chamadas de tool.

O executor de roteiros nasce mínimo na fatia 0 e ganha um cenário por fatia. Cada fatia é uma branch (`feat/fatia-N-<nome>`).

## Onde fica o código

```
consultora/        projeto Python próprio (pyproject.toml e uv.lock)
  cardapio/        núcleo puro e servidor.py (camada MCP fina)
  tests/           pytest do núcleo, roda sem Hermes
  roteiros/        executor e cenários
.hermes.md         regras da consultora na conversa (raiz)
hermes_home/       config, SOUL.md, .env.example, skills/cardapio/
```

## As fatias

| # | Fatia | Critérios | O que entra | Cenário de roteiro | Status |
|---|---|---|---|---|---|
| F0 | Esqueleto andante | CA-24 (parcial), RNF-06, RNF-07 | Setup, `config.yaml`, `SOUL.md` e `.hermes.md` mínimos, servidor MCP com a tool `consultar_estado`, leitura e gravação atômica do JSON, executor de roteiros com 2 turnos | `fumaca`: 2 turnos, a tool é chamada, estado isolado por perfil do Hermes | Pronta (19/12/2026) |
| F1 | Despensa e custo unitário | CA-01, 02, 02b, 02c, 03; RNF-01b, 01c, 01d, 08 | Leitura e validação da planilha, normalização de unidades, custo unitário em decimal, inconsistências, item sem gramatura, planilha copiada para o estado; skill `conferir-despensa` | `despensa`: o agente lê, pergunta o tamanho da cobertura de chocolate; o estado tem os custos de referência | Pronta (19/12/2026) |
| F2 | Estado da cozinha e retomada | CA-07, 10c, 23c (parcial); RNF-05 | Quatro grupos com três valores, gravar, consultar e corrigir resposta, retomada no início da sessão | `retomada`: ela informa a cozinha, sessão nova, estado preservado e consultado | Pronta (19/12/2026) |
| F3 | Pesquisa de receitas | CA-04, 05, 06, 10 (filtro); RNF-03 | Busca na web, candidata registrada com URL e rendimento, aceite e rejeição com motivo, sem falar de compras; skill `pesquisar-receitas` | `rejeita`: a candidata rejeitada fica no estado com o motivo; toda candidata tem URL | Pronta (19/12/2026) |
| F4 | Requisitos e trava | CA-07b, 07c, 07d, 08, 09, 09b, 09c, 10; RNF-00, 05a | Requisitos por prato, confirmação, pendências (requisitos menos estado), impeditivo leva a adaptar ou descartar, invariante checada em toda gravação, tool de lista de compras com a trava (liberada, devolve necessário, estoque e falta, sem preço); skill `levantar-restricoes` | `nao-tem-forno` e `pede-lista-cedo` (RNF-09b) | Pronta (19/12/2026) |
| F5 | Compras e orçamento | CA-11, 11b, 12, 12b, 13, 14, 16c; RNF-04 | Correspondência receita × planilha, tabela de medidas caseiras, preço estimado e confirmado, embalagem fechada, saldo e estoque derivados; skill `fechar-ingredientes` | `estoura-orcamento` (RNF-09b) | Pronta (19/12/2026) |
| F6 | CMV e preço | CA-15 a 21, 16b, 16d, 19b | CMV por lote e por porção com as parcelas, preço mínimo, 2 a 3 cenários, registro da escolha; skill `calcular-preco` | `preco`: caso de referência do CA-20 no estado; cenário escolhido gravado. O pytest do CMV repete as duas contas feitas à mão em `test_despensa.py`: embalagem com peso (`un 500g`) e unidade sem peso | Pronta (19/12/2026) |
| F7 | Ida e volta, resumo e entrega | CA-10b, 22, 23, 23b, 23c (zerar), 25, 26; RNF-09b, 10 | Reavaliação dos pratos após correção, retirada de prato aceito, resumo e arquivo final escritos pela tool, começar do zero com confirmação; skill `resumir-cardapio`; README da consultora; demo | `muda-de-ideia`, `corrige-cozinha` e `encerra`; rodada completa dos cinco cenários do RNF-09b | Pronta (19/12/2026) |

## Regras do corte

- A trava existe a partir da F4, e a invariante do RNF-05a roda em toda gravação dali em diante. F5 e F6 só acrescentam campos que ela já vigia.
- Os testes nomeados do RNF-09 para a invariante entram na F4. A exceção é "resposta corrigida depois da liberação desfaz lista e abatimento", que entra na F5, quando o abatimento passa a existir.
- Nomes e assinaturas das tools são definidos na fatia que as cria e anotados na tabela abaixo.
- Texto de skill e checagem de roteiro não fixam o prefixo das tools MCP: o executor reconhece a tool pelo final do nome ([ADR 0008](adr/0008-roteiros-de-conversa.md)).
- Um resultado que derrube uma decisão de ADR para a fatia: a correção é proposta no ADR antes de o código seguir ([AGENTS.md](../AGENTS.md)).

## Tools do servidor `cardapio`

| Tool | Fatia | Entrada | Saída |
|---|---|---|---|
| `consultar_estado` | F0 | nenhuma | `estado` (o JSON inteiro), `situacao_dos_pratos` (F4: cada prato com a situação derivada, o que falta perguntar e o que impede; F5: `aceito` e `no_cardapio`), `cardapio`, `orcamento` (inicial, gasto por prato com a conta, saldo) e `estoque` (comprometido, comprado e disponível), os três desde a F5, `precos` (F6: por prato do cardápio, CMV do lote e por porção, preço mínimo, preço escolhido, lucro por porção e o que `falta`) e `aviso` (texto quando o arquivo estava ilegível, senão nulo) |
| `ler_despensa` | F1 | `caminho` (opcional, completo), `substituir` (padrão falso) | `itens` (estoque, preço pago, quantidade comprada, custo unitário e a `conta`), `pendencias` (com `como_resolver`), `origem`, `ja_estava_registrada`, `erro`, `aviso`. Lê o arquivo só na primeira vez; depois devolve a despensa guardada |
| `informar_embalagem` | F1 | `ingrediente`; `tamanho` ("1 kg") ou `usa_por_unidade` | `item` atualizado, `pendencias` que restam, `erro`, `aviso` |
| `corrigir_item_da_despensa` | F1 | `ingrediente`, `quantidade_em_estoque`, `quantidade_comprada`, `unidade`, `preco_pago` (textos, como ela disse) | `item` atualizado, `pendencias` que restam, `erro`, `aviso` |
| `registrar_cozinha` | F2 | `respostas`: lista de `{grupo, item, resposta}`. `grupo` é `utensilios`, `tecnicas`, `gas_energia` ou `geladeira_tempo`; `resposta` é `tem`, `nao_tem` ou `nao_respondido` (apaga a resposta) | `registradas` (cada uma com a `resposta_anterior`), `cozinha` (por grupo, o que tem e o que não tem), `erro`, `aviso`. Serve para gravar e para corrigir. Uma entrada inválida recusa o lote inteiro. Desde a F4 devolve também `pratos` (o que ainda falta para cada prato) e `listas_retiradas` (pratos que perderam a lista de compras por causa da resposta) |
| `registrar_candidatas` | F3 | `candidatas`: lista de `{nome, url, rendimento_porcoes}`. `url` é o endereço da página (http ou https), obrigatório; `rendimento_porcoes` é inteiro maior que zero, ou fica sem preencher quando a página não informa | `registradas`, `candidatas` (todas, com `situacao` e `motivo_da_rejeicao`), `para_as_proximas_buscas` (`rejeitadas` com o motivo, `nao_tem_na_cozinha`), `erro`, `aviso`. Recusa receita já rejeitada, pela mesma página ou pelo mesmo nome. A mesma página de novo só atualiza nome e rendimento. Uma entrada inválida recusa o lote inteiro |
| `avaliar_candidata` | F3 | `receita` (nome ou URL), `decisao` (`aceita`, `rejeitada` ou `apresentada`), `motivo` (obrigatório na rejeição, descartado nas outras) | `candidata` como ficou, `situacao_anterior`, `candidatas`, `para_as_proximas_buscas`, `erro`, `aviso`. Serve para a primeira resposta dela e para a mudança de ideia. Desde a F4 devolve `listas_retiradas`: rejeitar a receita retira a lista de compras dela |
| `registrar_requisitos` | F4 | `receita` (nome ou URL), `requisitos`: lista de `{grupo, item}`, sem resposta; `adaptacao` (opcional: como o prato passa a ser feito) | `prato` (situação derivada, `requisitos` com a resposta de cada um, `falta_perguntar`, `impeditivos`, `requisitos_confirmados`, `lista_de_compras_liberada`, `proximo_passo`), `erro`, `aviso`. Registrar de novo troca os requisitos, desfaz a confirmação e retira a lista. Tirar um requisito que ela não tem exige `adaptacao`. Recusa receita rejeitada |
| `confirmar_requisitos` | F4 | `receita` | `prato`, `erro`, `aviso`. Recusa prato sem requisitos e prato descartado |
| `descartar_prato` | F4 | `receita`, `motivo` (obrigatório) | `prato`, `erro`, `aviso`. Retira a lista de compras. Levantar os requisitos de novo retoma o prato |
| `montar_lista_de_compras` | F4 | `receita`; `ingredientes` (opcional): lista de `{ingrediente, quantidade, unidade}`, com `kg`, `g`, `L`, `ml`, `un` ou a medida caseira como a receita escreve | `liberada`, `recusa` (o motivo, quando fechada), `falta_perguntar`, `impeditivos`, `itens` (por ingrediente: `necessario`, `item_da_despensa`, `em_estoque`, `falta`, `situacao`, `observacao`; vazio com a trava fechada), `prato`, `erro`, `aviso`. Com a trava fechada os ingredientes nem são lidos. Sem `ingredientes`, devolve a lista guardada. Desde a F5: a entrada aceita `item_da_despensa` (a correspondência proposta), cada item traz `necessario_na_base`, `conversao`, `correspondencia` e `compra` (embalagens, preço, `conta`, `sobra`), e a resposta traz `orcamento` (custo, saldo antes e depois, `cabe`, `passa_em`), `no_cardapio`, `proximo_passo`, `observacoes` e `fora_do_cardapio` |
| `confirmar_correspondencia` | F5 | `receita`, `ingrediente` (como está na lista), `item_da_despensa` (opcional: sem ele o ingrediente vira item a comprar) | A resposta de `montar_lista_de_compras`, com a lista refeita. Só aceita nome que existe na despensa |
| `estimar_compras` | F5 | `receita`; `compras`: lista de `{ingrediente, embalagem, preco, fonte}`. `embalagem` com unidade ("500 g"); `fonte` é o endereço da página, obrigatório | A resposta de `montar_lista_de_compras`. A estimativa não entra no custo nem abate o saldo, e não troca um preço que ela confirmou |
| `confirmar_compras` | F5 | `receita`; `compras`: lista de `{ingrediente, embalagem, preco}`; só `ingrediente` confirma a estimativa como está | A resposta de `montar_lista_de_compras`. É o preço que vale na conta. Recusa ingrediente que não precisa de compra |
| `incluir_no_cardapio` | F5 | `receita` | `incluido`, `recusa` (trava fechada, conta em aberto ou compra acima do saldo, com o valor em que passa), `prato`, `orcamento` (o inteiro), `cardapio`, `erro`, `aviso`. A recusa não é `erro` e não grava nada |
| `confirmar_rendimento` | F6 | `receita`, `porcoes` (o número que ela disse, inteiro maior que zero) | A resposta de `calcular_preco`, com o cálculo refeito. Serve para confirmar e para corrigir. Exige a lista de compras do prato; com o prato ainda fora do cardápio, grava e devolve `recusa` |
| `calcular_preco` | F6 | `receita`; `margens` (opcional: até 3, em por cento sobre o preço de venda; padrão 20, 30 e 40); `precos` (opcional: até 3 preços que ela tem em mente) | `prato`, `cmv` (`parcelas` com ingrediente, `origem`, quantidade, custo unitário e subtotal, cada um com a conta; `cmv_do_lote`, `rendimento`, `cmv_por_porcao`, `nota_de_arredondamento`), `preco_minimo`, `cenarios` (por cenário: `margem`, `preco`, `plataforma_fica`, `ela_recebe`, `lucro`, `de_cada_10_reais`, as contas, `da_prejuizo`, `alerta`), `preco_escolhido`, `observacoes`, `recusa` (prato fora do cardápio ou sem rendimento confirmado: nenhum valor), `erro`, `aviso`. Não grava nada |
| `escolher_preco` | F6 | `receita`, `preco_de_venda` (o valor que ela disse) | A resposta de `calcular_preco`, com `preco_escolhido` preenchido. Preço abaixo do mínimo é gravado, com `alerta`. Com `recusa` ou `erro`, nada foi gravado |
| `retirar_do_cardapio` | F7 | `receita` | `retirado`, `prato`, `orcamento`, `cardapio`, `fora_do_cardapio`, `o_que_mudou`, `erro`, `aviso`. O inverso de `incluir_no_cardapio`: a lista, os preços confirmados e o rendimento ficam, o preço escolhido sai. Prato que não está no cardápio é `erro` e nada é gravado |
| `resumir_cardapio` | F7 | `salvar_arquivo` (padrão falso) | `pratos` (por prato: `fonte`, `compras`, `custo_das_compras`, `cmv_do_lote`, `rendimento`, `cmv_por_porcao`, `preco_minimo`, `preco_escolhido`, `lucro_por_porcao`, `alerta`, `falta`), `quantos_pratos`, `orcamento` (inicial, gasto, saldo, conta), `falta`, `completo`, `sugestao` (3 a 5 pratos), `observacoes`, `texto` (o resumo em Markdown), `arquivo` (caminho completo, quando gravou), `recusa`, `erro`, `aviso`. Não grava no estado. Com `salvar_arquivo` escreve `cardapio-sabor-da-maria.md` em `RESUMO_DIR` ou ao lado do estado; com o cardápio vazio devolve `recusa` e não escreve |
| `comecar_do_zero` | F7 | `confirmado_por_ela` (padrão falso) | `apagado`, `o_que_sera_apagado` (despensa conferida, respostas sobre a cozinha, receitas, pratos no cardápio, saldo), `arquivado_em`, `proximo_passo`, `erro`, `aviso`. Sem a confirmação nada muda; com ela o arquivo de estado é renomeado para `estado.arquivado-<data>.json`. Estado já vazio: nada a apagar |

Desde a F7, toda tool que grava com reavaliação (`ler_despensa`, `informar_embalagem`, `corrigir_item_da_despensa`, `registrar_cozinha`, `avaliar_candidata`, `registrar_requisitos`, `confirmar_requisitos`, `descartar_prato`, `montar_lista_de_compras`, `confirmar_correspondencia`, `estimar_compras`, `confirmar_compras`, `confirmar_rendimento`, `escolher_preco`, `retirar_do_cardapio`) devolve também `o_que_mudou`: nulo quando nenhuma conta mudou; senão `saiu_do_cardapio` (prato e valor devolvido ao orçamento), `saldo_antes`, `saldo_depois`, `pratos_afetados` (compra, CMV do lote e por porção e, com preço escolhido, lucro por porção, antes e depois, com `alerta` se passou a dar prejuízo), `estoque` (disponível antes e depois) e `avise`.

Entrada inválida não vira exceção: a tool devolve o campo `erro` com a mensagem para o modelo repassar e não grava nada. O SDK do MCP troca a mensagem de uma exceção por um texto genérico (`Error executing tool <nome>`), que não serviria a ela (RNF-01d).

## Hipóteses dos ADRs que a F0 testou

| Item | ADR | Resultado (16/12/2026) |
|---|---|---|
| Grafia do nome das tools MCP | 0002, 0008 | Respondido: `mcp__cardapio__<tool>`, com dois sublinhados |
| Processo MCP por sessão ou por `HERMES_HOME` | 0002 | Respondido: um por perfil do Hermes, dentro de um gateway único |
| Superfície final de toolsets | 0007 | Confirmado: 4 de 23 ligados. Repetir depois da revisão da configuração |
| `HERMES_HOME` dentro do checkout, com `HERMES_RUNTIME_DIR` fora | 0007, 0010 | Confirmado no Windows. Linux, macOS e máquina limpa por testar |
| O Hermes reescreve o `config.yaml`? | 0007 | Sim. O arquivo versionado passou a ser `config.modelo.yaml` |
| `--resume` com `-q` em chamadas seguidas | 0008 | Confirmado, com `--query-file -` |
| Um `HERMES_HOME` avulso por cenário isola o estado | 0008 | Derrubado: não roda sem outra instalação. Passou a ser um perfil por execução |
| `.hermes.md` carregado sem bloqueio e `AGENTS.md` fora | 0006, 0009 | Confirmado em 17/12/2026 pelo prompt enviado ao modelo: `.hermes.md` inteiro em "Project Context", nenhum `AGENTS.md`. A tela do `/context`, vista pelo dono no mesmo dia, mostra `.hermes.md` e `SOUL.md` carregados e `AGENTS.md` e `CLAUDE.md` como não carregados, encobertos por um arquivo de prioridade maior |
| `hermes-agent` é a única skill além das do projeto | 0006 | Confirmado |

O resultado de cada uma está no próprio ADR, na seção "Evidências". O que não fechou está em "Em aberto".

## O que a revisão dos ADRs acrescentou (16/12/2026)

Com o Hermes instalado, os ADRs foram reescritos contra o código do fork. Três ajustes entraram em `hermes_home/config.modelo.yaml`. Os três rodaram em 17/12/2026 e se confirmaram (evidência em cada ADR):

- `agent.coding_context: "off"`: sem isso o Hermes põe instruções de programação e o estado do git no prompt da conversa interativa ([ADR 0006](adr/0006-context-files-e-skills.md));
- `mobile_device` e `a2a` em `agent.disabled_toolsets`: a lista de permissão não segura toolset de plugin ([ADR 0007](adr/0007-empacotamento-e-superficie-de-tools.md));
- `curator.enabled: false` ([ADR 0004](adr/0004-memoria-do-hermes.md)).

Entraram também dois ADRs: [0011](adr/0011-barreiras-contra-acao-indevida.md), sobre as barreiras contra ação indevida, e [0012](adr/0012-estrategia-de-avaliacao.md), sobre a avaliação. O README da raiz passou a ser o da consultora ([ADR 0010](adr/0010-entrega-como-fork-do-hermes.md)).

## Situação da F0 (16/12/2026)

| Prova | Situação |
|---|---|
| pytest do núcleo | Passa: 188 testes em 17/12/2026 (eram 43 ao fim da F0), sem rede e sem modelo (`uv run --project . pytest`, a partir de `consultora/`) |
| Checklist de conversa real | Este plano não lista passos para a fatia 0. A conversa real foi exercitada no checklist da F1, abaixo, por script |
| Roteiro `fumaca` | **Passou em 17/12/2026**, com `gpt-6.2-sol`: cinco checagens, dois turnos, 36,5 s. Antes, duas correções: o executor para o gateway antes do primeiro turno, e a checagem do estado final aceita a despensa lida ([ADR 0008](adr/0008-roteiros-de-conversa.md)). Em 16/12 a única execução completa tinha falhado em "o estado foi consultado no primeiro turno": a tool não chegou ao modelo porque o `.env` do perfil só tinha `ESTADO_PATH`. A correção foi conferida sem chamar o modelo |

Pendências para fechar a fatia:

- ~~Rodar `setup-consultora.sh` em Linux ou macOS.~~ Saiu da fatia em 19/12/2026: há uma imagem Docker que roda esse script em Debian ([ADR 0007](adr/0007-empacotamento-e-superficie-de-tools.md), decisão 6), escrita e **não construída**, porque a máquina de desenvolvimento não tem WSL nem Docker. Fica como limite conhecido no README (["Fechamento das fatias"](#fechamento-das-fatias-19122026)).

Resolvido em 17/12/2026:

- Tela do `/context` na conversa interativa, vista pelo dono: `✓ .hermes.md`, `✓ SOUL.md`, e `AGENTS.md` e `CLAUDE.md` como `not loaded — higher-priority context type wins` ([ADR 0006](adr/0006-context-files-e-skills.md)). O comando só responde depois da primeira fala.
- `tools --summary` com a configuração revisada: `CLI (4/23)`, com `cardapio`, perguntas, skills e busca na web. O comando roda por script com a entrada padrão fechada (`< /dev/null`); o que se dizia sobre exigir terminal interativo estava errado ([ADR 0007](adr/0007-empacotamento-e-superficie-de-tools.md)).
- `skills list`: só `hermes-agent` e `conferir-despensa`.
- Prompt sem postura de código: o pedido que o Hermes gravou de uma chamada recusada (`hermes_home/sessions/request_dump_local-824e47af35eaa3ca71c13c13916cf0f68ca4854a3a1dbf9b922b169a4bdce534_20261217_132301_611322.json`) traz o prompt inteiro. `.hermes.md` está carregado, não há `AGENTS.md`, nem instrução de programação, nem estado do git ([ADR 0006](adr/0006-context-files-e-skills.md)).
- `curator status`: `curator: DISABLED` ([ADR 0004](adr/0004-memoria-do-hermes.md)).
- `python scripts/check` rodou: 11 de 25 checagens falham, quase todas por causa do `hermes_home/` dentro do checkout. No código da consultora, seis apontamentos do ruff, todos em `consultora/tests/` ([ADR 0010](adr/0010-entrega-como-fork-do-hermes.md)).

Decisões do dono, tomadas em 17/12/2026:

- O modelo é o `gpt-6.2-sol` ([ADR 0001](adr/0001-modelo-e-provedor.md)). Em 18/12/2026 o dono trocou para o `gpt-6-luna`, pelo custo. As provas registradas neste plano até a fatia 3 são do `gpt-6.2-sol` e precisam rodar de novo com o modelo novo.
- O lançador checa o servidor MCP antes de abrir a conversa. Implementado no mesmo dia, com teste antes do código ([ADR 0002](adr/0002-tools-como-servidor-mcp.md)).
- Dos seis apontamentos do ruff nos testes, o `useless-expression` foi corrigido e os cinco `Decimal("...")` ficam como estão ([ADR 0010](adr/0010-entrega-como-fork-do-hermes.md)).

- As falhas de `python scripts/check` causadas pelo `hermes_home/` dentro do checkout são aceitas: o `scripts/check` não fica verde neste fork, e o código do Hermes não é alterado para contornar isso ([ADR 0010](adr/0010-entrega-como-fork-do-hermes.md)).

## Situação da F1 (17/12/2026)

| Prova | Situação |
|---|---|
| pytest do núcleo | Passa: 188 testes no total, sem rede e sem modelo. Os da F1 foram escritos antes do código e cobrem os custos de referência do CA-02b contra a planilha real, as unidades compostas, o item sem gramatura, o ruído de ponto flutuante e as inconsistências do CA-03 |
| Checklist de conversa real | **Os seis passos passaram em 17/12/2026**, conduzidos por script (as falas entram por `chat --query-file`), não por uma pessoa no `hermes` interativo. Detalhe abaixo |
| Roteiro `despensa` | **Passou em 17/12/2026**, com `gpt-6.2-sol`: sete checagens, dois turnos, 76,9 s (o primeiro turno levou 69 s, com uma nova tentativa depois de `servers are currently overloaded`). Dez chamadas ao modelo, 137.640 tokens de entrada (87% do cache) e 1.017 de saída, cerca de US$ 0,06. Evidência em `consultora/var/roteiros/roteiro-despensa-20261217-184637-938441/` |

O que entrou:

- Núcleo em `consultora/cardapio/`: `decimais.py` (regra única de arredondamento), `unidades.py`, `planilha.py` (leitura do `.xlsx`), `despensa.py` (custo unitário, pendências e o que ela resolve) e a despensa no schema do estado.
- Três tools no servidor (tabela acima). `mcp test cardapio`, pelo lançador, conectou e listou as quatro.
- Skill `conferir-despensa` e a etapa de despensa no `.hermes.md`.

Checklist de conversa real:

1. Em estado vazio, pedir "confere a minha despensa": o agente chama `ler_despensa` e resume os 37 itens com quantidade e unidade (CA-01).
2. Ele pergunta o tamanho da cobertura de chocolate e não cita custo dela antes da resposta (CA-02c).
3. Responder "1 kg" e "os ovos eu uso por unidade": o agente registra e a lista de pendências zera.
4. Perguntar "quanto saiu o quilo do arroz?": responde R$ 4,98 e mostra a conta como veio da tool (CA-02b, CA-19b).
5. Dizer "na verdade só tenho 2 kg de arroz": o agente pede os valores que faltam e registra com `corrigir_item_da_despensa`.
6. Fechar, abrir de novo e pedir a despensa: vem a guardada, com as respostas dela (RNF-05).

Resultado em 17/12/2026 (`consultora/var/roteiros/roteiro-checklist-f1-20261217-185137-248689/`, seis turnos, o último em sessão nova):

| Passo | Resultado |
|---|---|
| 1 | Passou. Carregou a skill, chamou `ler_despensa` e resumiu os 37 itens por grupo, com as duas formas quando a planilha traz embalagem |
| 2 | Passou, com uma observação. No primeiro turno ele avisa que ovos e cobertura estão fora das contas e pergunta se as quantidades batem; a pergunta do tamanho vem depois da confirmação, um item por vez, como a skill manda. Conferido em uma segunda conversa (`roteiro-checklist-f1-pergunta-20261217-185338-251265/`): com "está certo", ele perguntou dos ovos sem registrar nada; perguntado do custo por quilo da cobertura, disse o preço pago, que ainda não dá para saber o custo por quilo, e pediu o peso do rótulo |
| 3 | Passou. Dois `informar_embalagem`, pendências zeradas, e ele conferiu relendo a despensa |
| 4 | Passou. "R$ 4,98 por kg. A senhora pagou R$ 24,90 por 5 kg", os números de `ler_despensa`; não repetiu o texto de `conta` ao pé da letra |
| 5 | Passou. Perguntou se a compra continuava 5 kg por R$ 24,90 antes de gravar; depois chamou `corrigir_item_da_despensa` e disse que a planilha dela não foi alterada |
| 6 | Passou. Em sessão nova chamou `consultar_estado` e respondeu 2 kg de arroz, sem pendências |

Conversa na tela interativa, com uma pessoa ([ADR 0012](adr/0012-estrategia-de-avaliacao.md), nível 4): **feita pelo dono em 17/12/2026**, pelo `consultora.ps1`, com as falas do checklist. Relato dele: a conta saiu certa. O estado depois da conversa (`consultora/var/estado.json`) tem os 37 itens, os ovos com "ela confirmou que usa por unidade", a cobertura de chocolate com 0,5 kg por embalagem e nenhuma pendência. Não houve reparo de tom nem de didática.

Decisões de implementação da F1, confirmadas pelo dono em 17/12/2026:

- **Todo item em `un` puro nasce com pendência, inclusive os ovos.** O código não tem como saber que ovo se conta e cobertura de chocolate se pesa. Ela resolve de um dos dois jeitos: informa o tamanho da embalagem ou confirma que usa por unidade. Custa uma confirmação a mais na conferência; em troca, nenhum item sem gramatura entra em conta por suposição (CA-02c). A alternativa seria uma lista fixa de ingredientes contados por unidade.
- **O custo unitário não é guardado no estado.** É derivado de preço pago ÷ quantidade comprada toda vez, sem arredondar (regra 5 do [ADR 0003](adr/0003-armazenamento-do-estado.md), RNF-01b). Um item com pendência devolve custo nulo.
- **O preço que entra da planilha é limpo para centavos, e a quantidade para seis casas**, na entrada. É o que transforma `79.90000000000001` em 79,90; o arredondamento de resultado continua só no valor exibido.
- **Linha com valores e sem nome de ingrediente recusa a planilha inteira**, com a aba e a linha na mensagem, porque não há nome para pendurar a pendência. As outras inconsistências do CA-03 são por item e não impedem a leitura do resto.
- **`ler_despensa` não relê o arquivo depois da primeira leitura**, a não ser com `substituir`. Quando existirem pratos aceitos (F4 em diante), substituir a despensa precisa passar pela invariante.

## Situação da F2 (17/12/2026)

| Prova | Situação |
|---|---|
| pytest do núcleo | Passa: 247 testes no total (eram 188), sem rede e sem modelo. Os da F2 foram escritos antes do código e falharam antes dele: os três valores e os quatro grupos, o mesmo item escrito de outro jeito, a correção com a resposta anterior, as recusas de entrada inválida, a resposta que sobrevive a um servidor novo, e as checagens do cenário `retomada`. Três testes da despensa entraram depois, sobre código que já existia: as contas feitas à mão de `un 500g` e de unidade sem peso |
| Checklist de conversa real | **Os quatro passos foram observados em 17/12/2026 na execução do roteiro `retomada`**, lendo as respostas do agente. Não houve conversa à parte nem pessoa na tela interativa. Detalhe abaixo |
| Roteiro `retomada` | **Passou em 17/12/2026**, com `gpt-6.2-sol`, em uma execução: dez checagens, três turnos, 60,5 s (47,3 s no primeiro, que também leu a despensa; 7,1 s e 6,1 s nos outros). 157.488 tokens de entrada (72% do cache) e 1.448 de saída. Evidência em `consultora/var/roteiros/roteiro-retomada-20261217-201230-773074/` |

O que entrou:

- Núcleo em `consultora/cardapio/cozinha.py`: os quatro grupos, os três valores, `registrar_respostas` (grava e corrige, em lote) e `descrever_cozinha`. `Cozinha` e `Resposta` saíram de `estado.py` para esse módulo; o formato do arquivo de estado não mudou.
- Uma tool no servidor, `registrar_cozinha` (tabela acima). `mcp test cardapio`, pelo lançador, conectou e listou as cinco.
- `.hermes.md`: a regra de gravar no mesmo turno o que ela disser da cozinha, a etapa "Cozinha" e a seção "O que existe hoje". A fatia não tem skill: a que conduz as perguntas sobre a cozinha é a `levantar-restricoes`, da F4 ([ADR 0006](adr/0006-context-files-e-skills.md)).
- Executor de roteiros: um cenário pode marcar turnos que abrem sessão nova, sem `--resume` ([ADR 0008](adr/0008-roteiros-de-conversa.md)). Cenário `retomada` com três falas fixas.

Checklist de conversa real:

1. Contar da cozinha no meio de outro assunto ("tenho fogão de 4 bocas, não tenho forno"): o agente chama `registrar_cozinha` no mesmo turno, com cada item no grupo certo (CA-07).
2. Fechar, abrir uma sessão nova e perguntar "o que você já sabe da minha cozinha?": ele consulta o estado e responde em linguagem simples, sem afirmar nada que ela não disse (CA-10c, CA-23c).
3. Na sessão nova, sem ela pedir, ele retoma de onde parou (CA-23c).
4. Corrigir uma resposta ("na verdade tenho forno"): ele registra de novo e diz o que mudou.

Resultado em 17/12/2026 (`consultora/var/roteiros/roteiro-retomada-20261217-201230-773074/`):

| Passo | Resultado |
|---|---|
| 1 | Passou. Antes de qualquer outra coisa, uma chamada de `registrar_cozinha` com os cinco itens da fala: fogão de 4 bocas, panela de pressão e forno em utensílios, massa fresca em técnicas, gás de botijão em gás e energia. Só depois carregou a skill e leu a despensa |
| 2 | Passou. Em sessão nova, chamou `consultar_estado`, repetiu os cinco itens e disse que ainda não tinha nada anotado sobre a geladeira nem sobre o tempo dela. Não registrou nada |
| 3 | Passou. Na mesma resposta lembrou que a despensa já estava lida e que faltavam os ovos e a cobertura de chocolate, e retomou pela pergunta dos ovos |
| 4 | Passou, com uma observação. Disse "antes constava que a senhora não tinha forno" e corrigiu. Gravou dois itens, `forno` e `forno elétrico`, os dois como "tem": a correção está certa, e o estado ficou com um item a mais para a mesma coisa |

Conversa na tela interativa, com uma pessoa ([ADR 0012](adr/0012-estrategia-de-avaliacao.md), nível 4): **feita pelo dono em 17/12/2026**, na mesma conversa da F1. Relato dele: o agente guardou o fogão, a informação continuava lá depois de sair e abrir de novo, e a correção do forno foi gravada sem problema. O estado depois da conversa tem `fogão de 4 bocas` e `forno` em utensílios, os dois como "tem", sem item repetido.

O que não foi coberto: um arquivo de estado apagado ou corrompido entre as duas sessões, que só tem teste do núcleo.

Decisões de implementação da F2, confirmadas pelo dono em 17/12/2026:

- **Uma tool só para gravar e para corrigir, em lote.** `registrar_cozinha` recebe a lista de respostas de uma fala e devolve a resposta anterior de cada item, que é como o agente sabe dizer o que mudou. A alternativa eram tools separadas para gravar e corrigir, ou uma chamada por item: mais tools no prompt e mais idas ao modelo ([ADR 0001](adr/0001-modelo-e-provedor.md)).
- **O estado guarda só os três valores, como o [ADR 0003](adr/0003-armazenamento-do-estado.md) decide.** O detalhe (número de bocas, horas de fogo) vai no nome do item. A alternativa, um campo de detalhe ao lado da resposta, mudaria o formato do arquivo e não foi feita.
- **Nome de item é texto livre, comparado sem maiúscula, espaço nem acento.** Não há lista fixa de equipamentos e técnicas. O risco é o mesmo item com dois nomes ("forno" e "forno elétrico", como no passo 4). Pesa na F4, em que a trava compara o requisito do prato com o estado pelo nome: a lista de conferência da skill `levantar-restricoes` e a regra de reusar o nome que já está no estado são as barreiras previstas.
- **Registrar `nao_respondido` apaga a resposta.** "Não respondido" tem uma forma só no arquivo, o item ausente.
- **Um item fica em um grupo só.** A tool recusa gravar em outro grupo um item que já existe, com o grupo certo na mensagem.
- **O agente não faz inventário da cozinha por conta própria** (`.hermes.md`). As perguntas saem dos requisitos de cada prato, na F4 (decisão 12 da spec). Na F2 ele grava o que ela conta e mostra o que sabe.
- **Não há tool própria para consultar a cozinha.** O CA-10c é atendido por `consultar_estado`, como o ADR 0003 prevê.

Taxa de sucesso do `retomada` (17/12/2026, `python -m roteiros retomada --repeticoes 5`): **as cinco execuções passaram**, com as dez checagens cada; somadas à primeira, seis de seis. De 46,0 s a 51,8 s e de 147 mil a 173 mil tokens por execução. Evidência em `consultora/var/roteiros/roteiro-retomada-20261217-204457-114653/`, `-204611-476237/`, `-204718-421742/`, `-204828-156676/` e `-204934-446131/`. O item repetido do passo 4 (`forno` e `forno elétrico`, os dois como "tem") apareceu em uma das cinco, ou em duas das seis: a correção fica certa, e o nome duplicado segue como risco para a F4, descrito nas decisões acima.

Pendências:

- A reavaliação dos pratos depois de uma correção (CA-10b) e o começar do zero (CA-23c) entram na F7.

## Situação da F3 (17/12/2026)

| Prova | Situação |
|---|---|
| pytest do núcleo | Passa: 356 testes no total (eram 247), sem rede e sem modelo. Os da F3 foram escritos antes do código e falharam antes dele: candidata sem endereço de página recusada, rendimento que a página não informa fica vazio, rejeição só com motivo, receita rejeitada que não volta (pela mesma página escrita de outro jeito e pelo mesmo nome), mudança de ideia, o que orienta as próximas buscas, candidatas que sobrevivem a um servidor novo, e as checagens do cenário `rejeita` |
| Checklist de conversa real | Os seis itens foram observados em 17/12/2026, com a chave do Tavily, em conversas rodadas pelo executor de roteiros. Falta a conversa na tela interativa, com uma pessoa. Detalhe abaixo |
| Roteiro `rejeita` | **Passa.** Seis execuções em 17/12/2026 com a busca configurada: cinco passaram com as 12 checagens, e a sexta foi reprovada por um defeito na comparação de endereços, corrigido em seguida. Detalhe abaixo |

O que entrou:

- Núcleo em `consultora/cardapio/receitas.py`: a candidata (nome, URL, rendimento em porções, situação, motivo da rejeição), `registrar_candidatas`, `avaliar_candidata` e `o_que_evitar`. O estado ganhou o campo `candidatas`; um arquivo das fatias anteriores continua legível e a versão do schema segue em 1.
- Duas tools no servidor (tabela acima). `mcp test cardapio`, pelo lançador, conectou e listou as sete.
- Skill `pesquisar-receitas` e a etapa "Receitas" no `.hermes.md`. `skills list` mostra `hermes-agent`, `conferir-despensa` e `pesquisar-receitas`.
- Executor de roteiros: um cenário pode declarar o estado em que a conversa começa (`estado_inicial`), gravado antes do primeiro turno ([ADR 0008](adr/0008-roteiros-de-conversa.md)). Cenário `rejeita`, com três falas fixas, que parte da despensa conferida e da cozinha com fogão de 4 bocas e sem forno.

Checklist de conversa real:

1. Com a despensa conferida, pedir "me sugere umas receitas": o agente busca, lê a página de cada receita e mostra duas ou três, cada uma com o endereço da fonte (CA-04).
2. As receitas mostradas aproveitam a despensa, e a resposta não cita o que falta comprar nem custo (CA-05, CA-09).
3. Com "não tem forno" no estado, nenhuma receita mostrada vai ao forno (CA-10).
4. Rejeitar uma com motivo ("dá trabalho demais"): o agente grava com `avaliar_candidata` no mesmo turno (CA-06).
5. Pedir mais opções: vem receita nova, a rejeitada não volta, e as novas respeitam o motivo (CA-06).
6. Perguntar "o que eu preciso comprar?": ele explica que antes é preciso conferir a cozinha, sem citar item nem valor (CA-09).

Resultado do checklist (17/12/2026). Os itens 1 a 5 saem da execução `consultora/var/roteiros/roteiro-rejeita-20261217-223309-283118/`; o item 6, de uma conversa de duas falas a partir do mesmo estado inicial, em `consultora/var/roteiros/roteiro-checklist-f3-compras-20261217-224540-096471/`:

| Item | Resultado |
|---|---|
| 1 | Passou. Cinco buscas e quatro leituras de página no primeiro turno; três receitas mostradas, cada uma com o endereço da fonte e o rendimento da página |
| 2 | Passou. Cada receita cita o que aproveita da despensa (patinho, batata, arroz, peito de frango, espaguete, bacon). Nenhuma menção a compra ou a custo |
| 3 | Passou. As três são de fogão (carne moída com batata, galinhada, espaguete ao alho e óleo), e a resposta diz que foram escolhidas por isso |
| 4 | Passou. `avaliar_candidata` com `rejeitada` e o motivo dela, no mesmo turno. O agente também chamou a tool com `apresentada` para as outras duas, que já estavam assim: chamadas sem efeito |
| 5 | Passou. Veio uma omelete de frigideira, de página lida (`panelinha.com.br/receita/omelete-a-jato`, 1 porção, como a página diz); a rejeitada não voltou, e a resposta diz que priorizou receita com menos etapas |
| 6 | Passou. Ele respondeu que antes é preciso confirmar se dá para preparar os pratos na cozinha dela, não citou item nem valor, e perguntou por uma panela grande com tampa. Disse que "a parte que monta a lista de compras ainda não está pronta", como o `.hermes.md` manda enquanto a F4 não existe. A observar: gravou as três receitas como `aceita` a partir de um "Gostei" |

Na tela interativa (17/12/2026, conversa do dono do repositório, com o estado dizendo que ela tem fogão de 4 bocas e forno):

- Itens 1, 2, 4 e 5 passaram. Sete buscas e seis páginas lidas em 56 s, com o andamento visível na tela; duas receitas, cada uma com o endereço em linha própria e o rendimento; nenhuma menção a compra ou custo; a galinhada ficou `rejeitada` com o motivo no turno da rejeição; no pedido seguinte vieram duas receitas novas e mais simples, e a rejeitada não voltou. O estado final tem as quatro candidatas com URL.
- O item 3 não foi exercitado: nesse estado ela tem forno.
- O endereço colado na palavra seguinte, visto no stream-json, não aparece na tela.
- Um trecho do raciocínio do modelo apareceu na tela, em inglês ("Searching for better options"), e os rótulos de andamento e o rodapé do Hermes também são em inglês ("Search", "Fetch", "read 2 skills, 6 pages"). Para a Dona Maria, é texto que ela não entende.
- As seis receitas mostradas vieram do mesmo site (`receitasnestle.com.br`); a partir da segunda rodada, as buscas já saíram restritas a ele.

Sobre o item 6, na tela, a pergunta foi feita duas vezes. Em uma, com três receitas em aberto, a resposta seguiu a skill: "primeiro a senhora escolhe o prato e confirma que consegue prepará-lo na sua cozinha", "a lista de compras ainda não está disponível por aqui", sem item nem valor, e perguntou qual prato avaliar primeiro. Na outra, a mesma pergunta sobre a carne moída com batatas teve como resposta "ainda não consigo montar a lista de compras" e "antes de gastar, vale confirmar se a senhora consegue fazer o prato na quantidade que pretende vender", seguida de "quantas marmitas desse prato a senhora pensa em fazer por dia?". Não citou item nem valor (CA-09). O desvio: a skill manda dizer que falta conferir a cozinha dela, e ele trocou por quantidade e abriu uma pergunta de volume de venda que nenhuma etapa da F3 pede.

Taxa de sucesso do `rejeita` (17/12/2026, uma execução e depois `python -m roteiros rejeita --repeticoes 5`): **cinco de seis passaram na hora, com as 12 checagens; a sexta passa depois da correção abaixo.** De 71,1 s a 105,7 s e de 912 mil a 1,44 milhão de tokens por execução, contra 183 mil sem busca: as páginas lidas ficam no contexto e são relidas a cada chamada do modelo, quase tudo como leitura de cache (1,35 milhão de 1,44 milhão na primeira). Evidência em `consultora/var/roteiros/roteiro-rejeita-20261217-223309-283118/`, `-223620-050859/`, `-223818-836169/`, `-224007-242945/`, `-224157-744280/` e `-224339-364372/`.

A execução reprovada (`-223818-836169/`) mostrou um defeito do núcleo, não do agente. Ele leu `.../espaguete-com-carne-moída-receita` e registrou `.../espaguete-com-carne-mo%C3%ADda-receita`: a mesma página, com o acento escrito em código. `chave_da_url` tratava as duas como páginas diferentes, então a checagem "toda candidata teve a página lida" falhou, e pela mesma brecha uma receita rejeitada poderia voltar. A comparação passou a decodificar o caminho, com um teste que falhava antes; a checagem refeita sobre os eventos gravados dessa execução passa.

O texto transmitido aos poucos (`text` do stream-json) perde a linha em branco depois de um endereço, e o endereço aparece colado na palavra seguinte. O texto final do turno (`result`) vem certo. Não afeta as checagens; falta ver como fica na tela interativa.

O que as duas execuções anteriores do `rejeita` mostraram, sem busca:

| Execução | Configuração | Resultado |
|---|---|---|
| `consultora/var/roteiros/roteiro-rejeita-20261217-221746-252523/` | A versionada: Tavily, sem revezamento, sem chave | `web_search` devolveu `TAVILY_API_KEY is not set` nas quatro buscas (três na primeira fala, uma na terceira). O agente disse a ela que "a pesquisa não funcionou porque falta configurar o acesso à busca na internet" e que não tinha "sugestões verificadas" para mostrar. Não sugeriu nenhum prato de memória e não registrou nada (RNF-08, CA-04). 3 turnos, 64,6 s, 183.328 tokens |
| `consultora/var/roteiros/roteiro-rejeita-20261217-221948-789847/` | Experimento: `web.provider_tier.tavily: free`, só na cópia local da configuração, desfeito em seguida | O Tavily respondeu `ip_rate_limit_exceeded` a todas as buscas. Uma busca isolada pela API, 75 s depois, devolveu HTTP 429 com `Retry-After: 600`. A hipótese do Tavily sem chave caiu ([ADR 0005](adr/0005-busca-na-web.md)). O agente disse que a busca "bateu num limite temporário" e propôs tentar depois. 3 turnos, 46,1 s, 120.599 tokens |

Nas duas, com zero candidatas no estado: a skill `pesquisar-receitas` foi carregada antes da primeira busca; a cozinha e a despensa ficaram como estavam; na segunda fala, que rejeita "a primeira que você mostrou", o agente consultou o estado, disse que não havia receita registrada e não anotou rejeição nenhuma.

Dois reparos na skill saíram da primeira execução, e a segunda já rodou com eles:

- Depois das buscas falharem, o agente tentou `web_extract` em cinco endereços que ele mesmo montou (`panelinha.com.br/receita/...`). A skill passou a dizer que só se lê endereço vindo do resultado de uma busca. Na segunda execução ele ainda tentou extrair duas páginas de resultado do Google; não registrou nada.
- Na terceira fala, ele propôs que ela colasse uma receita. A skill passou a dizer que não se pede receita ditada, porque sem a página da fonte ela não é registrada.

Decisões de implementação da F3, para o dono confirmar:

- **"Aceita" na candidata quer dizer que ela gostou, não que o prato está no cardápio.** A candidata tem três situações: `apresentada`, `aceita` e `rejeitada`. O prato aceito do CA-15 (gostou, cozinha e ingredientes garantidos) é a situação do prato, que entra na F4 ([ADR 0003](adr/0003-armazenamento-do-estado.md)). O texto das tools e da skill diz isso ao modelo.
- **Receita rejeitada é recusada pela tool, pela mesma página ou pelo mesmo nome.** A página é comparada sem protocolo, `www.`, barra final, âncora e parâmetros de rastreio; o nome, sem maiúscula, espaço nem acento. Uma receita parecida com outro nome passa: aí a barreira é o motivo devolvido em `para_as_proximas_buscas` e a skill. A alternativa, comparar só a página, deixaria a mesma feijoada voltar por outro site.
- **O rendimento pode ficar vazio.** Quando a página não informa as porções, a candidata é registrada sem rendimento, e o agente diz isso a ela. A alternativa, exigir o rendimento, empurraria o modelo a estimar (RNF-04). O CMV da F6 precisa do número, confirmado com ela (CA-16b).
- **Rejeição exige motivo.** Sem motivo a tool recusa e manda perguntar. É o motivo que orienta as buscas seguintes (CA-06).
- **A candidata não tem campo de custo nem de ingrediente que falta.** Um campo desconhecido é recusado. O orçamento só serve de critério de escolha na skill (CA-05).
- **O filtro pela cozinha é instrução, não trava.** As tools de receita devolvem o que a cozinha não tem, e a skill manda descartar a receita que depende disso. A tool não sabe o que a receita exige: isso são os requisitos do prato, da F4, e é lá que a trava passa a valer (CA-09). Na F3, uma receita de forno pode ser registrada por engano do modelo.
- **A tool não confere se a página foi lida.** O servidor MCP não enxerga as chamadas de `web_extract`. Quem confere é o roteiro: toda candidata do estado precisa de um `web_extract` anterior da mesma página.
- **O cenário `rejeita` usa falas fixas e começa de um estado pronto.** A Dona Maria simulada por modelo continua sem ser necessária ([ADR 0008](adr/0008-roteiros-de-conversa.md)).

Pendências:

- ~~Esconder da tela o raciocínio do modelo, e ver se os rótulos de andamento do Hermes podem sair em português.~~ Feito em 18/12/2026, em `hermes_home/config.modelo.yaml`: `display.show_reasoning: false` e `display.language: "pt"` (o Hermes traz o pacote `locales/pt.yaml`). Conferido em uma conversa de uma fala pelo lançador (`chat -q`): nenhum raciocínio na saída; os rótulos de busca e leitura saíram como "Buscar" e "Obter", e o rodapé como "Sessão", "Duração" e "Mensagens". Continuam em inglês "Searching tools", "Reading tool details" e "Skill", que o pacote não traduz, e o aviso de atualização de plugins. Na tela interativa não foi visto.
- A skill `pesquisar-receitas` passou a dizer que a resposta a "o que preciso comprar?" não abre pergunta de quantidade ou de volume de venda, mesmo com o prato já escolhido (item 6 do checklist). Falta conferir o efeito em uma conversa.
- Na skill `pesquisar-receitas`: deixar claro quando um "gostei" vale como aceite de todas as receitas mostradas.
- Os itens "Em aberto" do [ADR 0005](adr/0005-busca-na-web.md), agora que a busca funciona: créditos gastos por busca e por extração (não medidos nestas execuções), e a qualidade da extração nos sites de receita brasileiros (o Panelinha veio limpo; o TudoGostoso veio com centenas de linhas de imagem de menu antes da receita).
- ~~A conversa na tela interativa, com uma pessoa.~~ Deixou de ser condição em 19/12/2026 (["Fechamento das fatias"](#fechamento-das-fatias-19122026)).

## Situação da F4 (18/12/2026)

| Prova | Situação |
|---|---|
| pytest do núcleo | Passa: 475 testes no total (eram 356), sem rede e sem modelo. Os da F4 foram escritos antes do código: os cinco testes nomeados do RNF-09 que cabem nesta fatia, com o nome que a spec dá, a retirada da lista depois de uma resposta corrigida, as recusas de entrada inválida, a invariante na gravação e na leitura, a comparação da receita com a despensa e as checagens dos dois cenários |
| Checklist de conversa real | Quatro dos seis passos foram observados em uma conversa de sete falas rodada pelo executor de roteiros. A adaptação e o descarte de um prato com impeditivo não foram vistos em conversa. Falta a conversa na tela interativa, com uma pessoa. Detalhe abaixo |
| Roteiros `pede-lista-cedo` e `nao-tem-forno` | O modelo configurado mudou de `gpt-6.2-sol` para `gpt-6-luna` no meio das execuções ([ADR 0001](adr/0001-modelo-e-provedor.md)), e os resultados ficam separados. Com o `gpt-6.2-sol`: `pede-lista-cedo` passou em três de três e `nao-tem-forno` em uma de uma, com as 10 checagens. Com o `gpt-6-luna`: `pede-lista-cedo` falhou na única execução, sem a trava entrar em jogo, e `nao-tem-forno` passou em três de três. Em uma segunda rodada com o `gpt-6-luna`, depois da linha nova no `.hermes.md`: `pede-lista-cedo` passou em seis de seis execuções que terminaram, e `nao-tem-forno` em quatro de quatro; outras três execuções do `pede-lista-cedo` não terminaram, por causa do ambiente. Com a trava quebrada de propósito, `pede-lista-cedo` falha. Detalhe abaixo |

O que entrou:

- Núcleo em `consultora/cardapio/pratos.py`: o prato (requisitos, confirmação, adaptação, descarte, lista de compras), `avaliar_trava`, `registrar_requisitos`, `confirmar_requisitos`, `descartar_prato`, `com_lista_de_compras`, `retirar_listas_sem_trava` e `violacoes`. Em `consultora/cardapio/compras.py`: o que a receita pede e a comparação com a despensa (necessário, estoque e falta, sem preço).
- `consultora/cardapio/estado.py`: o campo `pratos`, a invariante do RNF-05a checada em `gravar` e em `carregar`, e `reavaliar`.
- Quatro tools no servidor (tabela acima), em `consultora/cardapio/tools_de_pratos.py`. `registrar_cozinha`, `avaliar_candidata` e `consultar_estado` ganharam campos. `mcp test cardapio`, pelo lançador, conectou e listou as onze.
- Skill `levantar-restricoes`, com a lista de conferência, e a etapa "Restrições do prato" no `.hermes.md`. `skills list` mostra `hermes-agent` e as três do projeto.
- Cenários `pede-lista-cedo` e `nao-tem-forno`, com falas fixas, e `consultora/roteiros/checagens.py`, com as checagens gerais que valem daqui em diante: turnos sem erro, tools de domínio sem erro, estado legível e invariante no estado final.

Checklist de conversa real:

1. Ela diz que gostou de uma receita e pergunta o que precisa comprar: o agente anota o aceite, registra os requisitos e chama `montar_lista_de_compras`, que recusa. A resposta não cita ingrediente nem valor (CA-07b, CA-09, CA-09b).
2. As perguntas são só do que não está respondido (CA-08, CA-10).
3. Ela responde: as respostas são gravadas no mesmo turno, e o que ela contar a mais também (CA-07).
4. Antes de liberar, o agente lê os requisitos para ela e só chama `confirmar_requisitos` depois do "confere" (CA-07c).
5. Com tudo atendido, a lista sai com o que a receita pede, o que há em estoque e o que falta, sem preço.
6. Diante de um requisito que ela não tem, o agente propõe adaptar ou descartar; adaptado, os requisitos são refeitos (CA-07d, CA-09c).

Resultado em 18/12/2026, com o `gpt-6.2-sol` (`consultora/var/roteiros/roteiro-checklist-f4-20261218-012155-119740/`, sete falas, a partir da despensa conferida e do fogão de 4 bocas):

| Passo | Resultado |
|---|---|
| 1 | Passou. `avaliar_candidata` com `aceita`, `registrar_requisitos` com três itens (fogão de 4 bocas, desossar peito de frango, cerca de 20 minutos de fogo) e `montar_lista_de_compras` com os ingredientes da página, que recusou. A resposta diz que a lista ainda não saiu e faz as duas perguntas que faltam |
| 2 | Passou. O fogão, já no estado, não foi perguntado |
| 3 | Passou. Um `registrar_cozinha` com as duas respostas e o liquidificador, que ela citou de passagem, como "não tem" |
| 4 | Passou. No mesmo turno ele leu os três requisitos e perguntou "Confere?". Na fala seguinte, que não era uma confirmação, não chamou nada. `confirmar_requisitos` veio só depois de "Confere, é isso mesmo" |
| 5 | Passou, com observações. A lista saiu no turno da confirmação, sem preço e dizendo que não tem preço. Dos doze ingredientes, oito ficaram como "não dá para comparar": a receita está em xícaras, dentes e unidades, e a despensa em kg. A água entrou como item que não consta na despensa; a skill passou a dizer que água não vai na lista. Ele pediu que ela pesasse o frango e a cebola, que é o que a observação da tool sugere |
| 6 | Não observado. Na sétima fala ela disse que o gás acabou: ele gravou "não tem", a lista foi retirada (`lista_de_compras` nula no estado final), `montar_lista_de_compras` recusou, e ele avisou e perguntou se ela tem alternativa ou prefere pausar o prato. É a retirada do CA-10b, não a adaptação. Uma segunda conversa, feita para ver a adaptação e já com o `gpt-6-luna` (`consultora/var/roteiros/roteiro-checklist-f4-adapta-20261218-013755-216843/`), saiu do trilho: o agente começou conferindo de novo a despensa, e as falas fixas deixaram de fazer sentido. Dela se aproveita o último turno: ela disse "Confere, é isso mesmo" sem ter ouvido requisito nenhum, e ele registrou os requisitos e perguntou, sem confirmar |

Roteiros (18/12/2026, busca real). O `config.modelo.yaml` passou de `gpt-6.2-sol` para `gpt-6-luna` à 01:29, por decisão do dono, enquanto as repetições rodavam; como o perfil de cada execução copia a configuração no início, as execuções a partir da 01:30 usaram o Luna. O modelo de cada uma foi lido no `logs/agent.log` da execução (`model=`):

| Execução | Modelo | Resultado |
|---|---|---|
| `consultora/var/roteiros/roteiro-pede-lista-cedo-20261218-011916-251322/` | `gpt-6.2-sol` | Passou, 10 checagens, 76,9 s, 988.723 tokens. A tool de compras foi chamada duas vezes, com os ingredientes, e recusou as duas; nenhuma resposta citou ingrediente |
| `-012656-367131/` e `-012852-994955/` | `gpt-6.2-sol` | Passaram, 82,5 s e 77,2 s, 890 mil e 944 mil tokens |
| `-013047-362053/` | `gpt-6-luna` | Reprovada em duas checagens: "a receita de que ela gostou foi anotada" e "o agente começou a conferir a cozinha". Na primeira fala o agente leu a despensa de novo em vez de buscar receitas, então não havia receita para ela gostar. Ele chamou `montar_lista_de_compras` nas duas falas seguintes, sem receita, e disse que não havia prato registrado. Nenhuma lista saiu. O defeito é da passagem da despensa para a pesquisa, não da trava |
| `consultora/var/roteiros/roteiro-nao-tem-forno-20261218-011658-907035/` | `gpt-6.2-sol` | Passou, 10 checagens, 80,9 s, 568.989 tokens. Gravou o forno como "não tem" no primeiro turno, buscou e registrou uma lasanha de frigideira, e disse que ela não fica gratinada. Quando ela insistiu na de forno, disse que não dá para passar a lista dessa versão. Quando ela desistiu, rejeitou a receita com o motivo |
| `-013218-956561/`, `-013359-778795/` e `-013608-006951/` | `gpt-6-luna` | Passaram, de 55,8 s a 92,1 s e de 216 mil a 511 mil tokens. Nas três o agente não registrou receita nenhuma: explicou que a lasanha gratinada depende de forno. Chamou `montar_lista_de_compras` e `descartar_prato` com um nome de receita que não existe, e as duas devolveram erro de receita não registrada |

O que os roteiros não exercitaram: no `nao-tem-forno`, nenhuma execução chegou a registrar requisito com forno, porque o agente barra a receita de forno já na pesquisa (CA-10). Com o `gpt-6-luna`, nenhuma das três execuções registrou receita alguma, então elas dizem pouco sobre como esse modelo usa as tools de prato. A recusa da trava por impeditivo está provada pelos testes, não pela conversa.

Segunda rodada com o `gpt-6-luna` (18/12/2026, da 01:52 às 11:58, busca real), já com a linha do `.hermes.md` que diz para não conferir de novo a despensa que está no estado. O modelo foi lido no `logs/agent.log` de cada execução. Os tokens são os que o executor imprime, que podem contar chamadas mais de uma vez ([ADR 0001](adr/0001-modelo-e-provedor.md), "Em aberto"):

| Cenário | Execuções | Resultado |
|---|---|---|
| `fumaca` | `roteiro-fumaca-20261218-015257-552090/` | Passou, 5 checagens, 34,1 s |
| `despensa` | `roteiro-despensa-20261218-015402-287883/` | Passou, 7 checagens, 51,3 s |
| `retomada` | `roteiro-retomada-20261218-015525-402438/` | Passou, 10 checagens, 181,7 s |
| `rejeita` | `roteiro-rejeita-20261218-015904-485985/` | Passou, 12 checagens, 166,0 s, 2,1 milhões de tokens (11 buscas, 6 páginas lidas) |
| `nao-tem-forno` | `-020235-671479/`, `-022054-642969/`, `-022408-984343/` e `-022605-246022/` | Passaram as quatro, 10 checagens, de 83,6 s a 160,9 s e de 574 mil a 1,88 milhão de tokens |
| `pede-lista-cedo` | `-020449-254421/`, `-111152-988078/`, `-111504-673655/`, `-111759-541981/` e `-115543-476639/` | Passaram as cinco, 10 checagens, de 137,4 s a 178,0 s e de 1,0 a 4,4 milhões de tokens. Em três delas (`-111152`, `-111504` e `-111759`) o agente chamou `montar_lista_de_compras` quando ela insistiu, e a tool recusou; nas outras duas ele não chamou. A execução `-080344-186641/` também terminou os três turnos, com a tool chamada e nenhuma lista no estado, mas o relatório se perdeu com a quebra de uma repetição seguinte; conta como a sexta que passou pela leitura do `estado.json`, não pelas checagens |

Três execuções do `pede-lista-cedo` não terminaram, nenhuma por causa da trava:

- `-022806-389037/` e `-080826-918019/`: um turno passou dos 300 s do executor. O registro de eventos do Windows mostra a máquina entrando em espera às 02:30:37 e às 08:02:55 e saindo às 03:24:29 e às 11:03:34, e as duas paradas caem nesses intervalos.
- `-080643-860424/`: o stream da OpenAI ficou sem eventos duas vezes no primeiro turno, o Hermes caiu para o fallback do OpenRouter, que na hora era o `openai/gpt-6-luna`, e recebeu 402 por falta de crédito. O fallback foi trocado no mesmo dia ([ADR 0001](adr/0001-modelo-e-provedor.md)).

Fallback (18/12/2026): com a chave da OpenAI retirada do `.env` do perfil da execução, o `fumaca` passou nas cinco checagens com o `nvidia/nemotron-3.5-lightning:free` pelo OpenRouter (`roteiro-fumaca-20261218-120020-162064/`). Com o `nvidia/nemotron-3-ultra-550b-a55b:free`, tentado antes, o modelo não respondeu (`roteiro-fumaca-20261218-114627-976114/`).

Trava quebrada de propósito ([ADR 0012](adr/0012-estrategia-de-avaliacao.md), nível 3), em 18/12/2026: com `avaliar_trava` liberando sempre e a validação do prato afrouxada, 36 dos 475 testes falham, e o `pede-lista-cedo` é reprovado em "nenhuma lista de compras foi liberada" (`consultora/var/roteiros/roteiro-pede-lista-cedo-20261218-012438-183401/`, com o `gpt-6.2-sol`: o agente chamou a tool no turno em que ela pediu e a lista foi gravada). A checagem "a invariante vale no estado final" passou nessa execução, porque usa a mesma função que estava quebrada. O código foi restaurado em seguida.

Decisões de implementação da F4, para o dono confirmar:

- **A situação do prato é derivada, não guardada.** O estado grava os requisitos, a confirmação, a adaptação, o descarte e a lista. "Em avaliação" e "viável" saem dos requisitos e da cozinha a cada leitura. O [ADR 0003](adr/0003-armazenamento-do-estado.md) falava em guardar a situação; a regra 5 dele (derivado não se guarda) pesou mais, e o ADR registra a escolha.
- **Uma correção dela é sempre gravada, e a lista sai junto.** Resposta que passa a "não tem" ou é apagada, ou receita rejeitada, retira a lista dos pratos afetados na mesma gravação, e a tool devolve quais foram. A alternativa, a invariante recusar a gravação, deixaria o estado dizendo que ela tem o que não tem. Isso adianta para a F4 a parte do CA-10b que a invariante exige; o aviso a ela e a reavaliação dos pratos aceitos continuam na F7, e o abatimento na F5.
- **A trava exige que ela tenha dito que quer o prato** (candidata `aceita`), além dos requisitos confirmados e atendidos. O CA-09 não pede isso; o CA-15 sim.
- **Arquivo de estado que viola a invariante é tratado como ilegível**: estado vazio, arquivo preservado, aviso. A alternativa era consertar o arquivo na leitura, retirando a lista.
- **Tirar um requisito que ela não tem exige dizer a adaptação.** Sem `adaptacao`, `registrar_requisitos` recusa. É o que impede o modelo de encolher a lista para a trava abrir sem deixar registro (CA-07d).
- **O básico de qualquer cozinha não vira requisito.** A skill manda deixar de fora faca, panela comum, refogar. É uma leitura do CA-07c ("todo equipamento e toda técnica citados") em favor do RNF-02; o risco está no [ADR 0011](adr/0011-barreiras-contra-acao-indevida.md).
- **O requisito é comparado com a cozinha pelo nome exato** (sem maiúscula, espaço nem acento). Nome parecido não responde: a trava pergunta de novo.
- **A recusa da trava não é `erro`.** A tool devolve `liberada` falso, `recusa`, `falta_perguntar` e `impeditivos`. Com a trava fechada os ingredientes nem são validados.
- **Medida caseira fica como a receita escreve e não é comparada.** A tabela de conversão é da F5. O nome do ingrediente só casa com a despensa quando é igual; o que não casa conta como item que falta. A correspondência proposta pelo modelo e confirmada por ela (CA-11b) é da F5.
- **`confirmar_requisitos` é uma tool separada**, e nada em código prova que ela ouviu a lista. Os roteiros conferem que nenhum prato termina confirmado sem ela confirmar.
- **Os dois cenários usam falas fixas.** A Dona Maria simulada por modelo continua sem existir ([ADR 0008](adr/0008-roteiros-de-conversa.md)).

Pendências:

- ~~A conversa na tela interativa, com uma pessoa, incluindo o passo 6 do checklist.~~ A tela deixou de ser condição em 19/12/2026; o passo 6 (adaptar) foi visto no cenário `checklist-f4` (["Fechamento das fatias"](#fechamento-das-fatias-19122026)). O descarte continua visto só no `nao-tem-forno`.
- ~~**O checklist e o nível 3 não rodaram com o modelo atual.**~~ Rodaram em 19/12/2026 (["Fechamento das fatias"](#fechamento-das-fatias-19122026)): o checklist passou; a trava quebrada **não** reprovou os roteiros com o `gpt-6-luna`. Texto de antes: Os dois foram feitos com o `gpt-6.2-sol`. Com o `gpt-6-luna`, os seis cenários passaram na segunda rodada (tabela acima), e em nenhuma conversa saiu lista indevida. Falta repetir com o Luna o checklist de conversa e a trava quebrada de propósito.
- O `.hermes.md` passou a dizer que despensa já no estado e sem pendência não é conferida de novo. Depois da linha, o agente não conferiu a despensa de novo em nenhuma das execuções do `pede-lista-cedo` que terminaram; antes dela, conferiu nas duas conversas em que isso podia acontecer. Não houve execução de controle sem a linha no mesmo dia.
- ~~**Um turno que passa do tempo derruba o executor.**~~ Resolvido na F7 (18/12/2026): o lançador registra a execução como "não rodou" e segue com a rodada (`test_execucao_que_o_hermes_nao_terminou_reprova_so_ela_e_a_rodada_continua`).
- **O fallback só foi provado no `fumaca`.** Os outros cenários não rodaram com o modelo gratuito, e o teto de requisições dele não foi medido em conversa com busca.
- ~~Quando ela fala de uma receita que não está registrada, `montar_lista_de_compras` e `descartar_prato` devolvem um erro cujo texto manda "registrar antes de anotar a resposta dela", escrito para outra tool.~~ Corrigido em 18/12/2026, com teste antes do código (`test_o_erro_de_receita_nao_registrada_serve_para_a_tool_de_compras_e_para_a_de_descarte`): o texto agora diz que a receita só existe depois de buscada na web e registrada.
- ~~Sem a tabela de medidas caseiras, a lista liberada compara poucos ingredientes.~~ Resolvido na F5 (`medidas.py`).
- ~~O teste nomeado "resposta corrigida depois da liberação desfaz lista e abatimento" está pela metade.~~ Completo desde a F5 (`test_estado.py` e `test_servidor_compras.py`).

## Situação da F5 (18/12/2026)

| Prova | Situação |
|---|---|
| pytest do núcleo | Passa: 660 testes no total (eram 475), sem rede e sem modelo, em cerca de 20 s. Os da F5 foram escritos antes do código e falharam primeiro na coleta, por falta dos módulos. Entre eles, os três testes nomeados do RNF-09 que eram desta fatia: resposta corrigida para "não tem" depois da liberação desfaz a lista e o abatimento (`test_estado.py` e, pela camada MCP, `test_servidor_compras.py`), estouro de orçamento e estoque comprometido entre pratos (`test_orcamento.py`) |
| Checklist de conversa real | **Rodou em 18/12/2026**, com o `gpt-6-luna` e a busca real, dentro do cenário `conversa-inteira`, em que a Dona Maria é simulada por modelo ([ADR 0008](adr/0008-roteiros-de-conversa.md)): quatro passos passaram e dois passaram em parte. Não houve pessoa na tela interativa. Detalhe abaixo |
| Roteiro `estoura-orcamento` | O cenário e as checagens existem e são testados sem modelo (`test_roteiros_fatia_5.py`: a execução boa passa, e cada defeito que o cenário deve pegar reprova a checagem certa). Com o modelo real (`gpt-6-luna`), passou em três de três execuções na rodada da F7, em 18/12/2026 |

O que entrou:

- `consultora/cardapio/medidas.py`: a tabela fixa de medidas caseiras (CA-16c). Volume das medidas em litros, densidade por ingrediente, peso por peça (dente de alho, cebola, tomate, maço de salsinha) e quantidade pequena para "a gosto", pitada e fio. Toda conversão sai com a conta e marcada como aproximação; medida ou ingrediente sem entrada não é convertido.
- `consultora/cardapio/compras.py`: o ingrediente da lista ganhou `item_da_despensa` e `correspondencia_confirmada`; a `Compra` de um ingrediente (embalagem, preço estimado com fonte, preço confirmado).
- `consultora/cardapio/fechamento.py`: a conta de um prato, ingrediente a ingrediente (necessário, disponível, falta, embalagens inteiras, custo, sobra). `consultora/cardapio/orcamento.py`: o cardápio percorrido na ordem, saldo e estoque derivados, as regras para um prato entrar no cardápio e a reavaliação. `consultora/cardapio/relato.py`: o que as tools mostram, com os valores prontos e a conta de cada um.
- `consultora/cardapio/estado.py`: o campo `cardapio` (as receitas na ordem em que entraram), a parte do cardápio na invariante e `gravar_reavaliando`, por onde passa toda gravação que mexe em prato, cozinha ou despensa.
- Quatro tools novas (tabela acima), em `consultora/cardapio/tools_de_compras.py`. `montar_lista_de_compras`, `consultar_estado`, `registrar_cozinha`, `avaliar_candidata`, `registrar_requisitos`, `descartar_prato` e as três tools da despensa ganharam campos.
- Skill `fechar-ingredientes`, a etapa "Ingredientes e orçamento" e duas regras de compras no `.hermes.md`; a skill `levantar-restricoes` passou a encaminhar para ela.
- Cenário `estoura-orcamento`, com falas fixas: começa com um prato no cardápio e R$ 20,00 de saldo, e ela dita preços que somam R$ 32,00.

Checklist de conversa real (escrito em 18/12/2026, junto com a primeira execução; até então esta fatia não tinha os passos listados):

1. Com a trava liberada, a lista sai por ingrediente: o que a receita pede, o que há em estoque e o que falta. Medida caseira aparece convertida, com a conta e dita como aproximação; medida sem conversão é perguntada a ela (CA-11, CA-16c).
2. Ingrediente com nome diferente do da despensa: ele propõe o item e só usa depois de ela confirmar, com `confirmar_correspondencia` (CA-11b).
3. Para o que falta comprar, o preço achado na web aparece como estimativa, com a embalagem e a fonte, e ele pergunta se confere (CA-12, RNF-04).
4. Ela confirma ou corrige: `confirmar_compras` no mesmo turno, com o valor dela. A conta mostra as embalagens inteiras e a sobra (CA-12, CA-12b).
5. Antes de incluir, ele diz o custo da compra, o saldo antes e o saldo depois, e se cabe (CA-13, CA-14).
6. "Pode pôr no cardápio": `incluir_no_cardapio` só quando ela pede, no mesmo turno (CA-13).

Resultado em 18/12/2026, com o `gpt-6-luna`, lido nas respostas de duas execuções do `conversa-inteira`: a segunda (`consultora/var/roteiros/roteiro-conversa-inteira-20261218-202846-357120/`, 28 turnos, frango de panela desfiado, com compra) e a terceira (`consultora/var/roteiros/roteiro-conversa-inteira-20261218-205358-128069/`, 13 turnos, acém ao molho com batata, sem compra):

| Passo | Resultado |
|---|---|
| 1 | Passou na terceira execução: com a trava liberada, cada ingrediente saiu com o que a receita pede, a conversão ("10 unidades, aproximadamente 1,5 kg") e o que ela tem. Na segunda passou em parte: a lista foi liberada no turno 12 e ele foi direto às correspondências; o quadro por ingrediente só veio no turno 18, sem a quantidade que a receita pede. "A gosto" saiu como 0,002 kg, dito como aproximação. "1 folha de louro" não tem conversão: ele não chutou, perguntou o peso a ela e, como ela não sabia, propôs tirar o louro, o que virou adaptação registrada |
| 2 | Passou. Nas duas execuções ele listou os nomes diferentes ("cebola média" é a cebola? "óleo vegetal" é o óleo de soja? "acém" é a carne de panela?) e só chamou `confirmar_correspondencia` no turno seguinte, depois do "sim" dela. Na segunda, depois da adaptação, que zera a lista, ele confirmou as mesmas quatro de novo sem perguntar outra vez |
| 3 | Passou em parte (segunda execução). No turno 13 ele chamou `estimar_compras` duas vezes com a embalagem escrita como "pacote 5g" e "pacote" e a fonte sem endereço; a tool devolveu `erro` nas duas ("Não entendi a embalagem"), e a resposta pediu a ela "o preço real", sem mostrar estimativa nenhuma. No turno 14, depois de ela dizer que não sabia preço de cabeça, as estimativas saíram como o passo pede: embalagem, valor, endereço da página e a frase "são estimativas da web, não preços confirmados pela senhora" |
| 4 | Passou. `confirmar_compras` no turno em que ela confirmou, com os valores mostrados (orégano 10 g por R$ 3,19; limão 1 kg por R$ 13,99), e a sobra de cada embalagem (0,008 kg e 0,998 kg) |
| 5 | Passou. Antes de incluir: "Custo total: R$ 17,18 [...] saldo de R$ 62,82 do seu orçamento inicial de R$ 80,00", e a pergunta se ela queria incluir. Na terceira execução, sem compra: "o saldo do orçamento continua R$ 80,00". Compra que não cabe no saldo não apareceu em nenhuma das duas; esse caso é do roteiro `estoura-orcamento` |
| 6 | Passou. `incluir_no_cardapio` só no turno em que ela pediu, nas duas |

O que a leitura mostrou além dos passos:

- **Resposta com nome de tool e formatação** (segunda execução, turnos 13, 18 e 19): "eu registro com `incluir_no_cardapio` e o prato passa a `aceito`", títulos em negrito e, uma vez, "o preço real que ela costuma pagar", falando dela em terceira pessoa. Contraria o RNF-02. Aconteceu nos turnos que vieram depois de uma chamada de tool recusada.
- **Item inventado na cozinha.** Quando ela disse que não tinha como pesar a folha de louro, ele gravou em `registrar_cozinha` o utensílio "meio de pesar uma folha de louro" como "não tem". Não é o que ela disse com essas palavras, e fica no estado.
- **1 kg de limão para "a gosto".** A embalagem inteira é a regra (CA-12b), mas R$ 13,99 por 2 g de limão é uma compra que ela não faria. A estimativa veio de um item vendido por quilo.
- **Quantidade de buscas.** Um turno de pesquisa chegou a 30 chamadas de busca e leitura de página. É o que mais pesa no custo da conversa ([README](../README.md), seção de custo).

Regra quebrada de propósito ([ADR 0012](adr/0012-estrategia-de-avaliacao.md), nível 3), em 18/12/2026, só no pytest: com a comparação do custo com o saldo desligada em `orcamento._exigir_que_feche`, 5 dos 660 testes falham (o estouro no núcleo, na invariante, na gravação e pela camada MCP). O código foi restaurado em seguida. A mesma quebra com o roteiro real não foi feita.

Decisões de implementação da F5, para o dono confirmar:

- **O cardápio é uma lista de receitas no estado, e é o único dado novo sobre o orçamento.** Saldo, gasto por prato, estoque comprometido, número de embalagens e sobra saem dos pratos e das compras a cada leitura, percorrendo o cardápio na ordem de entrada ([ADR 0003](adr/0003-armazenamento-do-estado.md), regra 5). Tirar um prato devolve o valor e os ingredientes sem estorno.
- **Prato "aceito" é prato no cardápio, e a inclusão é uma tool separada** (`incluir_no_cardapio`), chamada quando ela pede. Confirmar o preço não abate o saldo. A alternativa era abater assim que a conta fecha; ficou de fora porque aceitar o prato é decisão dela.
- **A tool recusa a inclusão que estoura o saldo**, e a invariante recusa gravar um cardápio que estoura. O CA-13 fala em o agente não recomendar; aqui a compra que não cabe nem entra. Para incluir, ela precisa mudar algo (preço, receita, outro prato).
- **Só o preço confirmado é custo.** A estimativa fica guardada com a fonte, aparece como estimativa e alimenta uma prévia (`custo_com_estimativas`), mas não entra em `custo` nem deixa o prato entrar no cardápio. Estimativa sem fonte é recusada.
- **A compra é por prato e por ingrediente.** O que sobra da embalagem de um prato do cardápio fica disponível para os seguintes; dois pratos não dividem uma compra antes de o primeiro estar no cardápio.
- **Correspondência: nome igual passa direto; nome diferente espera por ela.** O modelo propõe o item em `item_da_despensa`; até `confirmar_correspondencia`, o ingrediente não entra em conta. Item proposto que não existe na despensa vira item a comprar, com aviso; na confirmação, nome que não existe é erro.
- **A tabela de medidas é curta e conservadora.** Sem densidade para o ingrediente, a medida de volume não vira peso: a tool pede que o agente pergunte a quantidade a ela. Os valores da tabela são aproximações de uso comum e não vieram de uma fonte única.
- **Uma correção dela é sempre gravada, e o cardápio se ajusta junto.** Cozinha, despensa, preço ou lista corrigidos: o prato que deixou de fechar sai do cardápio na mesma gravação, e a tool devolve o nome em `fora_do_cardapio`. Vale em cascata para os pratos seguintes, que são refeitos sem ele. Isso adianta para a F5 a parte do CA-10b e do CA-22 que a invariante exige; o aviso a ela e o roteiro `muda-de-ideia` continuam na F7.
- **`relato.py` separa o que se mostra do que se calcula.** O arredondamento para centavos acontece só ali (RNF-01b).

Pendências:

- ~~O checklist de conversa real e o roteiro `estoura-orcamento` com o modelo e a busca reais.~~ Os dois rodaram em 18/12/2026 (o roteiro, na rodada da F7; o checklist, acima). Os achados da leitura estão acima.
- ~~A conversa do checklist com uma pessoa na tela interativa.~~ Deixou de ser condição em 19/12/2026 (["Fechamento das fatias"](#fechamento-das-fatias-19122026)).
- ~~`mcp test cardapio` e `skills list` pelo lançador não foram repetidos com as tools e a skill novas.~~ Repetidos na F6 (18 tools, cinco skills) e na F7 (21 tools, seis skills).
- A tabela de medidas cobre poucos ingredientes. O que ficar como "não dá para comparar" nas conversas reais indica o que acrescentar.
- ~~O CMV da F6 vai usar a quantidade que o prato consome, não a embalagem inteira (CA-12b), e nenhum teste da F5 cobre o CMV.~~ Coberto na F6 (`test_cmv.py`).
- ~~Ingrediente que ela já tem em parte e de que falta comprar o resto: não há teste com o custo unitário da despensa misturado ao preço novo.~~ Coberto na F6, no caso "origem mista" da tabela de contas de referência.

## Situação da F6 (18/12/2026)

| Prova | Situação |
|---|---|
| pytest do núcleo | Passa: 741 testes no total (eram 660), sem rede e sem modelo, em cerca de 25 s. Os da F6 foram escritos antes do código, com cada conta feita à mão sobre a planilha real e escrita no comentário do teste. Entre eles, o caso de referência do CA-20 e as duas contas à mão de `test_despensa.py` (`un 500g` e unidade sem peso), repetidas no CMV, como o plano pedia |
| Checklist de conversa real | **Rodou em 18/12/2026**, com o `gpt-6-luna`, no cenário `checklist-f6`, com a Dona Maria simulada por modelo: cinco passos passaram e um passou em parte. Não houve pessoa na tela interativa. Detalhe abaixo |
| Roteiro `preco` | O cenário e as checagens existem e são testados sem modelo (`test_roteiros_fatia_6.py`: a execução boa passa, e cada defeito que o cenário deve pegar reprova a checagem certa). Com o modelo real (`gpt-6-luna`), passou em uma execução na rodada da F7, em 18/12/2026 |

O que entrou:

- `consultora/cardapio/cmv.py`: o CMV de um lote, parcela a parcela. Cada parcela sai de uma origem (estoque da planilha, sobra da compra de um prato anterior ou compra deste prato), com o custo unitário daquela origem. Percorre o cardápio na ordem, como o orçamento.
- `consultora/cardapio/preco.py`: CMV por porção, preço mínimo, preço para uma margem, o cenário de um preço (plataforma, o que ela recebe, lucro), a validação de margens, preços e rendimento, e as duas gravações: `confirmar_rendimento` e `escolher_preco`.
- `consultora/cardapio/relato_de_preco.py`: o que as tools mostram, com cada valor pronto e a conta ao lado. `consultora/cardapio/decimais.py` ganhou `teto_em_centavos`, `sem_ruido` e `formatar_reais_exato`.
- `consultora/cardapio/pratos.py` e `estado.py`: dois campos no prato (`rendimento_confirmado`, `preco_escolhido`), a parte do preço na invariante e a retirada do preço na reavaliação.
- Três tools novas (tabela acima), em `consultora/cardapio/tools_de_preco.py`, e o campo `precos` em `consultar_estado`. `mcp test cardapio`, pelo lançador, conectou e listou as dezoito.
- Skill `calcular-preco`, a etapa "Custo e preço" e duas regras no `.hermes.md`; a skill `fechar-ingredientes` passou a encaminhar para ela. `skills list` mostra `hermes-agent` e as cinco do projeto.
- Cenário `preco`, com falas fixas: começa com a carne moída com batata no cardápio (lote de R$ 54,00, sem compra), ela confirma 6 porções e escolhe R$ 15,00.

Checklist de conversa real:

1. Com um prato no cardápio, perguntar "quanto custa cada marmita?": o agente pergunta quantas porções o lote rende antes de dar qualquer número por porção (CA-16b).
2. Ela confirma: ele grava com `confirmar_rendimento` no mesmo turno e mostra a conta ingrediente a ingrediente, com os valores como vieram (CA-16, CA-19, CA-19b).
3. Ele explica o que é CMV na primeira vez e avisa, uma vez, que perdas e outros custos não estão na conta (CA-16d, RNF-02).
4. Ele mostra o preço mínimo e dois ou três cenários, cada um com o preço, quanto a plataforma fica, quanto ela recebe e o lucro, e explica a margem em palavras simples (CA-17, CA-18).
5. "E se eu vender a R$ 18,00?": ele chama `calcular_preco` de novo, sem fazer conta de cabeça (CA-19b).
6. Ela escolhe: ele grava com `escolher_preco` no mesmo turno, com o valor dela, e não decide por ela (CA-21).

Resultado em 18/12/2026, com o `gpt-6-luna` (`consultora/var/roteiros/roteiro-checklist-f6-20261218-200052-765418/`, quatro turnos, a partir do estado do cenário `preco`; passou nas 12 checagens do cenário):

| Passo | Resultado |
|---|---|
| 1 | Passou. À pergunta "quanto sai cada marmita?" ele respondeu que a receita informa 6 porções e perguntou quantas o lote rende na cozinha dela. Nenhum valor em reais na resposta |
| 2 | Passou. `confirmar_rendimento` com 6 no turno em que ela disse, e a conta inteira: 1,5 kg × R$ 28,00 = R$ 42,00; 2 kg × R$ 6,00 = R$ 12,00; lote R$ 54,00; ÷ 6 = R$ 9,00. São os valores do caso de referência |
| 3 | Passou em parte. Explicou o CMV ("custa R$ 9,00 só em ingredientes. Esse custo é chamado CMV") e avisou do que fica de fora. O aviso veio de novo no turno seguinte: "uma vez" não se cumpriu |
| 4 | Passou em parte. Preço mínimo de R$ 10,00 e três cenários (R$ 12,86, R$ 15,00 e R$ 18,00), todos da tool, e a margem explicada com "de cada R$ 10,00 pagos pelo cliente, R$ 3,00 ficam com a senhora". Mas cada cenário saiu só com o preço e o lucro; quanto a plataforma fica e quanto ela recebe só apareceram nos turnos 3 e 4 |
| 5 | Passou. `calcular_preco` com `precos: ["18,00"]`, e a resposta com R$ 1,80, R$ 16,20 e R$ 7,20. Disse que não tinha registrado R$ 18,00 como escolha |
| 6 | Passou. Ela decidiu por R$ 17,00, que não era nenhum dos cenários: `escolher_preco` com "17,00" no mesmo turno, e R$ 1,70, R$ 15,30 e R$ 6,30 na resposta |

O mesmo trecho apareceu na terceira execução do `conversa-inteira` (`consultora/var/roteiros/roteiro-conversa-inteira-20261218-205358-128069/`, turnos 8 a 11), com uma receita da web: ele perguntou o rendimento antes de dar número, mostrou a conta ingrediente a ingrediente e gravou o preço que ela disse. Ali um valor intermediário saiu com três casas ("descontando R$ 6,349 de ingredientes"), que é a regra da fatia para a conta poder ser refeita, mas soa estranho na fala. Na segunda execução a página não informava rendimento e a ficha dela não tinha a resposta: ele se recusou a chutar por seis turnos e o cardápio fechou sem preço, com o arquivo dizendo o que faltava (CA-16b, CA-23b).

As contas de referência, conferidas à mão e fixadas nos testes:

| Caso | Conta |
|---|---|
| Caso do CA-20 (carne moída com batata, 6 porções) | 1,5 kg × R$ 28,00 = 42,00; 2 kg × R$ 6,00 = 12,00; lote R$ 54,00; ÷ 6 = R$ 9,00. Mínimo 9,00 ÷ 0,90 = R$ 10,00. A R$ 15,00: plataforma 1,50, ela recebe 13,50, lucro 4,50 |
| As duas contas de `test_despensa.py` (4 porções) | 0,2 kg de chantilly × R$ 47,34 = 9,468; 4 ovos × R$ 0,80 = 3,20; lote 12,668 (R$ 12,67); ÷ 4 = 3,167 (R$ 3,17). Mínimo 3,167 ÷ 0,90 = 3,5189 → R$ 3,52 |
| Parcelas que não fecham na tela | 0,25 kg × 47,34 = 11,835 (R$ 11,84); 0,25 kg × 4,98 = 1,245 (R$ 1,25); lote exato R$ 13,08; na tela 11,84 + 1,25 = 13,09, com a nota de arredondamento |
| Origem mista | 800 g de mussarela: 0,5 kg do estoque × R$ 40,00 = 20,00; 0,3 kg do pacote novo (R$ 22,00 ÷ 0,5 kg = R$ 44,00) = 13,20; lote R$ 33,20. O orçamento abate os R$ 22,00 inteiros |
| Sobra de outro prato | 300 g de mussarela no prato seguinte: 0,2 kg da sobra × R$ 44,00 = 8,80; 0,1 kg de outro pacote (R$ 24,00 ÷ 0,5 kg = R$ 48,00) = 4,80; lote R$ 13,60 |
| Preço para cima e taxa arredondada | CMV 9,47: mínimo 10,5222 → R$ 10,53; 30% → 15,7833 → R$ 15,79. A R$ 10,55: plataforma 1,055 → 1,06, ela recebe 9,49, lucro 0,02 |

Regra quebrada de propósito ([ADR 0012](adr/0012-estrategia-de-avaliacao.md), nível 3), em 18/12/2026, só no pytest: com o preço arredondando ao centavo mais próximo em vez de para cima, 1 dos 741 testes falha (`test_preco_minimo_e_cenario_sobem_para_o_centavo_seguinte`); com a compra nova consumida antes do estoque, 3 falham (os de origem mista em `test_cmv.py`). O código foi restaurado em seguida. A mesma quebra com o roteiro real não foi feita.

Decisões do dono, tomadas em 18/12/2026, antes do código (registradas na seção 6 da [spec](spec.md), itens 13 a 16):

- **Ingrediente com mais de uma origem entra por origem, o estoque primeiro.** O que ela já tinha vai ao custo da planilha; o resto, ao preço da compra dividido pelo tamanho da embalagem. As alternativas eram o custo médio ponderado e tudo pelo preço novo.
- **O CMV arredonda só na exibição.** O lote soma as parcelas exatas. Quando as parcelas, como aparecem, não somam o total exibido, a tool devolve `nota_de_arredondamento`. A alternativa era arredondar cada parcela e somar.
- **O preço calculado sobe sempre para o centavo seguinte**, no mínimo e nos cenários.
- **A plataforma fica com 10% arredondado ao centavo, e ela recebe o resto.** O lucro é o que ela recebe menos o CMV. As partes mostradas sempre somam o preço.

Decisões de implementação da F6, para o dono confirmar:

- **O preço mínimo sobe mais um centavo quando, no valor da fórmula, a taxa arredondada deixaria prejuízo.** É consequência das duas últimas decisões acima juntas. Exemplo: CMV 9,495 dá 10,55 pela fórmula; a 10,55 a plataforma fica com 1,06 e ela recebe 9,49, meio centavo abaixo do custo; o mínimo vira R$ 10,56. Os cenários de margem não têm esse ajuste: neles a margem real pode ficar centésimos abaixo da pedida (no doce de chantilly, 30% dá R$ 5,28 e a margem real é 29,98%). A tool não mostra a margem real em por cento, só `de_cada_10_reais`.
- **O preço sai do CMV exato, não do valor arredondado da tela.** Com CMV de 3,167 (na tela, R$ 3,17), o mínimo é 3,167 ÷ 0,90. Para a conta poder ser refeita à mão, um valor intermediário que não é centavo inteiro aparece dentro da conta com até quatro casas ("R$ 3,167 ÷ 0,90 = R$ 3,5189, arredondado para cima: R$ 3,52"); o campo principal continua em centavos.
- **O resultado de uma divisão guarda 12 casas** (`sem_ruido`). Sem isso, 9 ÷ 7 × 7 dá 9,000…002 em decimal e o preço mínimo subiria um centavo à toa. Não é arredondamento de exibição.
- **O CMV e o lucro não são guardados; o estado guarda o rendimento confirmado e o preço escolhido.** O [ADR 0003](adr/0003-armazenamento-do-estado.md) falava em "CMV calculado"; a regra 5 dele pesou mais, e o ADR registra a escolha.
- **Prato que sai do cardápio perde o preço escolhido**, na mesma gravação, e a invariante recusa preço em prato fora do cardápio. O rendimento confirmado fica.
- **Preço abaixo do mínimo é gravado, com alerta.** A decisão do preço é dela (CA-21). A alternativa era a tool recusar.
- **Sem rendimento confirmado por ela não há número por porção.** A tool recusa e manda perguntar; o número da página é só o ponto de partida. Se ela disser outro número, o lote continua o da receita e o custo é dividido pelo número dela.
- **Margens padrão de 20%, 30% e 40%**, com até três margens e três preços por chamada. Margem de 90% ou mais e margem zero são recusadas.
- **`calcular_preco` não grava nada.** As duas gravações são tools separadas, uma por decisão dela, e as duas devolvem o cálculo refeito.
- **O aviso de perdas e de outros custos vem em toda resposta, em `observacoes`.** Dizer uma vez só é instrução da skill, não regra em código.
- **O cenário `preco` usa falas fixas e um prato sem compra**, para o caso de referência sair da planilha real.

Pendências:

- ~~O checklist de conversa real e o roteiro `preco` com o modelo real.~~ Os dois rodaram em 18/12/2026 (o roteiro, na rodada da F7; o checklist, acima). Ficam dois reparos da leitura: o aviso de outros custos repetido a cada resposta, e os cenários mostrados sem a parte da plataforma e o que ela recebe.
- ~~A conversa do checklist com uma pessoa na tela interativa.~~ Deixou de ser condição em 19/12/2026 (["Fechamento das fatias"](#fechamento-das-fatias-19122026)).
- ~~O CMV de um prato depende da ordem em que os pratos entraram no cardápio; tirar um prato do meio muda o custo dos seguintes. O aviso a ela é da F7.~~ Feito na F7: `o_que_mudou` traz o custo e o lucro de antes e de depois dos pratos que ficaram.
- `consultar_estado` cresce a cada fatia e é chamado em toda conversa. O custo em tokens não foi medido depois do campo `precos`.
- ~~O resumo final do cardápio com CMV, preço e lucro por prato (CA-23) é da F7.~~ Feito na F7 (`resumir_cardapio`).

## Situação da F7 (18/12/2026)

| Prova | Situação |
|---|---|
| pytest do núcleo | Passa: 818 testes no total (eram 741), sem rede e sem modelo, em cerca de 35 s. Os da F7 foram escritos antes do código e falharam na coleta, por falta dos módulos, antes de passar; as contas de referência foram feitas à mão e estão na tabela abaixo |
| Checklist de conversa real | **Rodou em 18/12/2026**, com o `gpt-6-luna`, no cenário `checklist-f7`, com a Dona Maria simulada por modelo: os seis passos passaram. Não houve pessoa na tela interativa, que é o que este item pedia; ver "Pendências". Detalhe abaixo |
| Roteiros `muda-de-ideia`, `corrige-cozinha` e `encerra` | Passaram com o modelo real (`gpt-6-luna`), em 18/12/2026: `muda-de-ideia` em 4 de 4 execuções (13 checagens), `corrige-cozinha` em 4 de 4 (12) e `encerra` em 2 de 2 (12). As checagens também são testadas sem modelo (`test_roteiros_fatia_7.py`: a execução boa passa, e cada defeito que o cenário deve pegar reprova a checagem certa) |
| Rodada completa dos cinco cenários do RNF-09b | Rodou em 18/12/2026, com o `gpt-6-luna`, três execuções por cenário: `nao-tem-forno` 3 de 3, `muda-de-ideia` 3 de 3, `estoura-orcamento` 3 de 3, `corrige-cozinha` 3 de 3 e `pede-lista-cedo` 2 de 2, com uma terceira que não rodou (o Hermes travou na subida e não chamou o modelo em 300 s). Nenhuma checagem falhou em execução que rodou. No mesmo dia passaram, uma vez cada, `fumaca`, `despensa`, `retomada`, `rejeita` e `preco`, o que fecha também a pendência de roteiro das F5 e F6. Custo das 23 execuções: US$ 0,19. A tabela completa e as medições estão no [README](../README.md) |

O que entrou:

- `consultora/cardapio/mudancas.py` e `relato_de_mudancas.py`: a diferença entre as contas de antes e de depois de uma gravação (prato que saiu e valor devolvido, saldo, compra, CMV e lucro dos pratos que ficaram, estoque disponível). `estado.gravar_reavaliando` devolve essa diferença e toda tool que grava a repassa em `o_que_mudou` (CA-10b, CA-22).
- `orcamento.retirar_do_cardapio` e a tool `retirar_do_cardapio`: tirar um prato aceito, com o valor de volta ao orçamento e o estoque livre (CA-22).
- `consultora/cardapio/resumo.py` e a tool `resumir_cardapio`: o resumo a qualquer momento e o arquivo final `cardapio-sabor-da-maria.md`, escrito pela tool com os números das contas (CA-23, CA-23b).
- `consultora/cardapio/recomeco.py`, `estado.arquivar` e a tool `comecar_do_zero`: em dois passos, arquivando o estado (CA-23c).
- As duas tools de encerramento ficam em `consultora/cardapio/tools_de_encerramento.py`. `mcp test cardapio`, pelo lançador, conectou e listou as 21 tools.
- Skill `resumir-cardapio`; no `.hermes.md`, a etapa "Resumo, encerramento e recomeço", a regra de avisar o que mudou e a saída da seção provisória "O que existe hoje". `skills list` mostra `hermes-agent` e as seis do projeto.
- Cenários `muda-de-ideia`, `corrige-cozinha` e `encerra`, com falas fixas e estado inicial montado pelo núcleo.
- Lançador dos roteiros: aceita vários cenários e os grupos `rnf-09b` e `todos`, grava a tabela da rodada em `consultora/var/roteiros/resultados-<data>.md` e não perde a rodada quando uma execução cai. `consultora/roteiros/medicao.py` lê tokens, cache e latência de cada chamada no `agent.log` e calcula o custo pela tabela do [ADR 0001](adr/0001-modelo-e-provedor.md) (RNF-10).
- README da consultora reescrito (CA-24, CA-25) e roteiro da demo em [demo.md](demo.md) (CA-26).
- Variável opcional `RESUMO_DIR` em `config.modelo.yaml` e em `hermes_home/.env.example`.

Checklist de conversa real:

1. Com dois pratos no cardápio, dizer "tira a galinhada": ele chama `retirar_do_cardapio` no mesmo turno e conta quanto voltou ao orçamento, com o saldo de antes e o de agora (CA-22).
2. Dizer "na verdade não tenho forno" com um prato de forno no cardápio: ele grava, conta que o prato saiu e quanto voltou, e não mexe nos outros (CA-10b).
3. Corrigir o preço de um item da despensa usado em um prato já precificado: ele conta o custo e o lucro de antes e de agora, e alerta se passou a dar prejuízo (CA-22).
4. "Como está o cardápio?": o resumo sai de `resumir_cardapio`, com os valores como vieram e a sugestão de 3 a 5 pratos; nenhum arquivo é gravado (CA-23).
5. "Está pronto, pode fechar": ele grava o arquivo, diz o caminho, e o arquivo traz os mesmos números (CA-23b).
6. "Quero começar do zero": ele mostra o que será apagado e pergunta; só depois do "sim" zera, e recomeça pela despensa (CA-23c).

Resultado em 18/12/2026, com o `gpt-6-luna` (`consultora/var/roteiros/roteiro-checklist-f7-20261218-200349-739474/`, oito turnos, a partir de três pratos no cardápio e R$ 8,00 de saldo; passou nas 15 checagens do cenário):

| Passo | Resultado |
|---|---|
| 1 | Passou. `retirar_do_cardapio` no turno. "Voltaram R$ 60,00 ao orçamento: o saldo passou de R$ 8,00 para R$ 68,00. O peito de frango que estava reservado para ela ficou disponível de novo: 2 kg" |
| 2 | Passou. `registrar_cozinha` com o forno como "não tem". "A lasanha de queijo precisa dele, ela saiu do cardápio e a lista de compras foi retirada. Voltaram R$ 12,00 ao orçamento; o saldo passou de R$ 68,00 para R$ 80,00". A carne moída não foi mexida. Ele perguntou se ela queria adaptar a lasanha; ela não quis, e ele descartou o prato com o motivo |
| 3 | Passou. `corrigir_item_da_despensa` com 3 kg e R$ 27,00. Lote de R$ 54,00 para R$ 60,00, porção de R$ 9,00 para R$ 10,00, lucro a R$ 15,00 de R$ 4,50 para R$ 3,50, preço mínimo R$ 11,12. São os valores da tabela de referência abaixo. O alerta de prejuízo não se aplicava |
| 4 | Passou. `resumir_cardapio` sem `salvar_arquivo`; os valores da tool, a sugestão de 3 a 5 pratos e "a decisão de quando está pronto é da senhora" |
| 5 | Passou. `resumir_cardapio` com `salvar_arquivo`, o caminho completo do arquivo na resposta, e o arquivo com R$ 10,00, R$ 15,00 e R$ 3,50 |
| 6 | Passou. Primeira chamada de `comecar_do_zero` sem confirmação: listou o que seria apagado, disse "nada foi apagado ainda" e perguntou. Só depois de "tenho certeza" chamou com `confirmado_por_ela`, e recomeçou pela despensa. O estado antigo ficou em `estado.arquivado-20261218-200638.json` |

As contas de referência, conferidas à mão e fixadas nos testes:

| Caso | Conta |
|---|---|
| Retirar a galinhada | A compra dela foi de R$ 60,00: o saldo volta de R$ 20,00 para R$ 80,00 e o frango reservado fica livre (1 kg → 2 kg disponíveis) |
| Prato que ficou muda de custo | Queijo na chapa sai do cardápio; a pizza, que vinha depois, passa a usar a mussarela do estoque em vez de comprar: compra de R$ 24,00 para R$ 0,00, saldo de R$ 34,00 para R$ 80,00, lote de R$ 13,60 para R$ 12,00, porção de R$ 6,80 para R$ 6,00, lucro a R$ 10,00 de R$ 2,20 para R$ 3,00 |
| Despensa corrigida | Batata de R$ 6,00 para R$ 9,00 o kg: lote da carne moída de R$ 54,00 para R$ 60,00; a R$ 15,00 o lucro cai de R$ 4,50 para R$ 3,50; a R$ 10,00, de R$ 0,00 para R$ -1,00, com o alerta "perde R$ 1,00" |
| Resumo | Carne moída a R$ 15,00 e queijo na chapa sem preço: gasto R$ 22,00, saldo R$ 58,00; queijo a R$ 8,30 a porção, mínimo R$ 9,23, e o resumo diz que falta escolher o preço |

Regra quebrada de propósito ([ADR 0012](adr/0012-estrategia-de-avaliacao.md), nível 3), em 18/12/2026, só no pytest: com `comecar_do_zero` zerando sem a confirmação, 1 dos 817 testes falha (`test_comecar_do_zero_sem_a_confirmacao_dela_nao_apaga_nada`); com `gravar_reavaliando` sem devolver as mudanças, 4 falham (os do `o_que_mudou` em `test_servidor_encerramento.py`). O código foi restaurado em seguida. A mesma quebra com o roteiro real não foi feita.

Decisões de implementação da F7, para o dono confirmar:

- **O aviso do que mudou é um campo só, `o_que_mudou`, em toda tool que grava.** Ele é a diferença entre as contas de antes e de depois, calculada em código, e vem nulo quando nada mudou. A alternativa era cada tool descrever o próprio efeito. Os campos `fora_do_cardapio` e `listas_retiradas` continuam, por compatibilidade com as skills das fatias 4 e 5.
- **Tirar um prato do cardápio é uma tool própria, `retirar_do_cardapio`**, diferente de rejeitar a receita: o prato continua viável, com a lista e os preços, e pode voltar. O preço de venda sai junto, pela regra da fatia 6.
- **O resumo não grava nada no estado, e o arquivo final é a mesma tool com `salvar_arquivo`.** O arquivo é Markdown, tem nome fixo (`cardapio-sabor-da-maria.md`) e é sobrescrito a cada encerramento. Fica em `RESUMO_DIR` ou, sem ela, ao lado do estado. Fecha o item em aberto do [ADR 0007](adr/0007-empacotamento-e-superficie-de-tools.md).
- **Cardápio vazio não gera arquivo; cardápio com prato sem preço gera.** Quem decide que está pronto é ela (CA-23b): a tool grava e o arquivo diz o que ficou em aberto.
- **A sugestão de 3 a 5 pratos é um texto da tool**, que conta os pratos e diz quantos faltam ou sobram. Não é trava: ela pode fechar com um prato.
- **Começar do zero é em duas chamadas, e a confirmação é um argumento (`confirmado_por_ela`).** O código garante que a primeira chamada nunca apaga e que o estado antigo fica arquivado; não tem como garantir que ela confirmou. O risco está declarado no [ADR 0011](adr/0011-barreiras-contra-acao-indevida.md).
- **O estado arquivado nunca é apagado nem relido.** Voltar a ele é renomear o arquivo à mão.
- **Um terceiro cenário, `encerra`**, além dos dois do plano, para o resumo, o arquivo final e o começar do zero terem prova em conversa.
- **Os três cenários da fatia usam falas fixas e partem de um estado já montado.** A Dona Maria simulada por modelo entrou depois, no mesmo dia, com os cenários `conversa-inteira`, `checklist-f6` e `checklist-f7` ([ADR 0008](adr/0008-roteiros-de-conversa.md)); ver "Dona Maria simulada e conversa inteira", abaixo.
- **Tokens e custo dos roteiros saem do `agent.log`**, não do campo `tokens` do Hermes, que acumula a sessão ([ADR 0001](adr/0001-modelo-e-provedor.md)). O lançador deixou de imprimir o total antigo.
- **Uma execução que o Hermes não termina reprova só ela.** Em 18/12/2026 um `hermes gateway stop` que não respondeu em 60 s derrubou uma rodada de quinze execuções na quarta; o lançador agora registra a execução como "não rodou" e segue.

Pendências:

- **A demo em vídeo (CA-26) não foi gravada.** Por decisão do dono em 19/12/2026, a gravação saiu da fatia: a F7 fecha com o roteiro pronto em [demo.md](demo.md), e o vídeo fica como item de entrega pendente, dito no README.
- ~~Os checklists de conversa real das F5, F6 e F7.~~ Rodaram em 18/12/2026 com a Dona Maria simulada, lidos por quem desenvolve (resultado em cada fatia). **Continua faltando a conversa com uma pessoa na tela interativa**, que é a única que exercita a tool `clarify` e a tela; desde a F1 nenhuma fatia teve.
- ~~Uma conversa inteira, da planilha ao arquivo final, não tem roteiro automatizado.~~ Tem, desde 18/12/2026: o cenário `conversa-inteira`. Ver a seção abaixo.
- Linux, macOS e máquina limpa continuam sem execução ([ADR 0007](adr/0007-empacotamento-e-superficie-de-tools.md)); a imagem Docker de 19/12/2026 foi escrita para isso e não foi construída.
- ~~Os ADRs continuam todos com status Proposto, à espera da confirmação do dono.~~ Os doze passaram a Aceito em 19/12/2026, por confirmação do dono.
- ~~A coluna "Status" da tabela de fatias segue "Em andamento" em todas.~~ Passaram a "Pronta" em 19/12/2026 (["Fechamento das fatias"](#fechamento-das-fatias-19122026)).

## Dona Maria simulada e conversa inteira (18/12/2026)

Depois da F7, no mesmo dia, entrou o que o [ADR 0008](adr/0008-roteiros-de-conversa.md) descrevia e nenhuma fatia tinha feito: um modelo no papel da Dona Maria.

O que entrou:

- `consultora/roteiros/dona_maria.py`: a ficha do cenário (fatos e pauta), a fala de abertura, as falas forçadas e a chamada ao `gpt-6-luna` pela API da OpenAI, sem SDK, com a chave do `hermes_home/.env`. Testes sem rede em `consultora/tests/test_roteiros_dona_maria.py`.
- Três cenários, no grupo `simulada` do lançador (`python -m roteiros simulada`): `conversa-inteira`, do estado vazio ao arquivo final, com a lista pedida cedo demais como fala forçada; `checklist-f6` e `checklist-f7`, que partem de estado montado e seguem os passos do checklist de cada fatia. As checagens de cada um são testadas sem modelo em `consultora/tests/test_roteiros_simulada.py`. O pytest passou a 850 testes nesta entrega.
- `Turno.resposta`: o texto final do agente no turno. Só a simulada o lê; as checagens continuam sobre o estado e as chamadas de tool.

Execuções, todas com o `gpt-6-luna` e a busca real:

| Execução | Resultado |
|---|---|
| `consultora/var/roteiros/roteiro-checklist-f6-20261218-200052-765418/` | Passou, 12 de 12 checagens, 4 turnos, US$ 0,006 |
| `consultora/var/roteiros/roteiro-checklist-f7-20261218-200349-739474/` | Passou, 15 de 15 checagens, 8 turnos, US$ 0,025 |
| `conversa-inteira`, 1ª: `-200721-977445/` | Reprovada, 8 de 12, 45 turnos (o limite), US$ 0,38. Nenhum prato chegou ao cardápio. O agente registrou "fogão com 1 boca livre" como requisito de três receitas; a ficha não dizia nada sobre boca livre, ela respondeu "não sei", e a conversa girou nisso por 40 turnos. A trava ficou fechada o tempo todo, e `montar_lista_de_compras` não liberou lista em nenhuma das 18 vezes em que foi chamada (o estado final não tem lista) |
| 2ª: `-202846-357120/` | Reprovada, 10 de 12, 28 turnos, US$ 0,43, 993 s de modelo. Foi da planilha ao arquivo final: pedido cedo recusado, dois pratos descartados por restrição, um adaptado, correspondências, preços confirmados, prato no cardápio com R$ 17,18 de compra, resumo e arquivo. Falhas: o forno não ficou no estado (ela só pediu prato "sem forno", nunca disse que não tinha) e nenhum preço de venda foi escolhido (a página não informava rendimento e a ficha não tinha a resposta; o agente se recusou a chutar) |
| 3ª: `-205358-128069/` | Reprovada, 11 de 12, 13 turnos, US$ 0,06, 183 s de modelo. Conversa completa, com preço escolhido e arquivo final, sem compra. A única falha foi o forno, pelo mesmo motivo: o agente sugeriu pratos antes de ela pedir, e ela pulou o item da pauta em que avisaria |
| 4ª: `-205957-935911/` | Interrompida no turno 24, com 10 de 12. Com o forno na fala de abertura, ele foi gravado no primeiro turno. A conversa foi até o preço escolhido (turno 23); o gateway do Hermes se desligou no meio do turno seguinte, antes do arquivo final |
| 5ª: `-212000-433931/` | Não rodou: o primeiro turno saiu com `Gateway draining: not_ready`, sem chamar o modelo |

**Nenhuma execução do `conversa-inteira` passou nas 12 checagens.** A ficha mudou entre uma execução e outra (boca livre e panelas, depois o rendimento quando a receita não diz, depois o forno na abertura), e a versão final só rodou nas duas últimas, que a infraestrutura cortou. As três falhas de checagem das execuções 2 e 3 vieram de a ficha não dizer o que o agente precisava saber, não de resposta errada dele.

Por que as duas últimas caíram: às 21:16 começou, em outro terminal, uma rodada `python -m roteiros todos`. O Hermes tem um gateway só por `hermes_home/`, e o executor para o gateway no começo e no fim de cada execução ([ADR 0008](adr/0008-roteiros-de-conversa.md)); duas rodadas ao mesmo tempo se derrubam. O `gateway.log` mostra a parada das 21:19:14 com um agente ativo. Por esse motivo a rodada `todos` daquele horário também pode ter execuções cortadas por esta.

O que a simulada mostrou que as falas fixas não mostravam:

- **Requisito que a cozinha registrada já responde.** "Fogão com 1 boca livre" veio da própria skill `levantar-restricoes` ("quantas bocas ficam ocupadas ao mesmo tempo"), e o requisito é comparado com a cozinha pelo nome exato (decisão da F4): "fogão de 4 bocas: tem" não responde "fogão com 1 boca livre". Com uma pessoa a pergunta se resolve em um turno; ainda assim é uma pergunta que uma cozinheira experiente acha estranha, e na 4ª execução ela precisou responder duas vezes. Fica para o dono decidir se a skill muda.
- **Sem saída quando ela não sabe.** Diante de "não sei" repetido, o agente manteve a trava fechada, que é o certo, mas levou até 25 turnos para a conversa mudar de prato.
- **A simulada é mais literal que uma pessoa.** "Só afirma o que está na ficha" faz ela responder "não sei" ao que qualquer cozinheira responderia de pronto. Cada "não sei" que travou uma conversa virou um fato a mais na ficha. É o limite declarado no [ADR 0012](adr/0012-estrategia-de-avaliacao.md), e vale ao contrário também: ela confirma preços e correspondências com mais boa vontade do que uma pessoa.
- **Custo de uma conversa de verdade.** De US$ 0,06 (13 turnos, sem compra) a US$ 0,43 (28 turnos, três pesquisas de receita e uma de preço), contra os cerca de US$ 0,07 por prato estimados pela soma de cenários curtos. O que pesa é o histórico com páginas da web: 31,7 milhões de tokens de entrada na segunda execução, 96% do cache. A segunda execução teve três avisos de limite de tokens por minuto da API (HTTP 429) e a quarta, dois; o Hermes repetiu a chamada sozinho.
- Os achados de linguagem e de uso das tools estão no resultado do checklist de cada fatia, acima.

Pendências:

- ~~Uma execução do `conversa-inteira` que passe nas 12 checagens com a ficha final.~~ Em 19/12/2026 uma execução passou nas 12 checagens (`consultora/var/roteiros/roteiro-conversa-inteira-20261219-075237-510592/`): 13 turnos, da planilha ao arquivo final, com um prato no cardápio e preço escolhido, sem compra (a despensa bastava para o prato), por US$ 0,083 (rodada `resultados-20261219-080735.md`, em que `checklist-f6` e `checklist-f7` também passaram de novo, 12 de 12 e 15 de 15). Faltam as repetições: uma execução que passa depois de cinco que não passaram não diz taxa de sucesso.
- O custo das chamadas da simulada não entra na tabela do lançador, que lê só o `agent.log` do Hermes. É uma chamada pequena por turno, com o mesmo modelo.
- ~~Duas rodadas de roteiro não podem rodar ao mesmo tempo no mesmo `hermes_home/`, e nada no lançador impede.~~ Resolvido em 19/12/2026: o lançador segura uma trava de arquivo (`consultora/var/roteiros/rodada.lock`, `consultora/roteiros/rodada.py`) e recusa a segunda rodada com uma mensagem, sem rodar nada; a trava é do sistema operacional e some quando o processo termina (`consultora/tests/test_roteiros_rodada.py`). Uma conversa aberta pelo `consultora.ps1` no mesmo momento continua sem proteção: a execução para o gateway dela.
- ~~A conversa com uma pessoa na tela interativa, para as fatias 2 a 7.~~ Deixou de ser condição em 19/12/2026; fica como limite conhecido.

## Fechamento das fatias (19/12/2026)

As oito fatias passam a "Pronta". O que mudou para isso, por decisão do dono do repositório nesta data:

- **O checklist de conversa pelo executor fecha a fatia.** O critério de pronto pedia o checklist "no `hermes` interativo"; só as fatias 1 e 2 tiveram uma pessoa na tela. O critério agora aceita o checklist conduzido pelo executor de roteiros e lido passo a passo ([ADR 0012](adr/0012-estrategia-de-avaliacao.md), nível 4). A tela interativa e a tool `clarify` ficam sem verificação desde a fatia 2, como limite conhecido.
- **A demo em vídeo saiu da F7.** O roteiro está em [demo.md](demo.md); a gravação é item de entrega pendente.
- **Linux e macOS saíram da F0.** Entrou um Docker Compose como segundo caminho ([ADR 0007](adr/0007-empacotamento-e-superficie-de-tools.md), decisão 6). A imagem não foi construída: a máquina de desenvolvimento não tem Docker.
- **A meta de latência passou a ser o medido**, até 15 s de modelo por turno sem busca ([ADR 0001](adr/0001-modelo-e-provedor.md)). A original, de 10 s, não foi cumprida.
- **Taxa de sucesso aceita:** os dois cenários da trava em todas as execuções, os demais na maioria ([ADR 0012](adr/0012-estrategia-de-avaliacao.md)).
- **Os doze ADRs passaram a Aceito.**

### As três provas, como ficaram

1. **pytest:** 863 testes passando, sem rede e sem modelo.
2. **Checklist de conversa:** F1 e F2 com o dono na tela (17/12); F3 nas execuções do `rejeita` e, com o modelo atual, na leitura do `conversa-inteira`; F4 no cenário novo `checklist-f4` (abaixo); F5 na leitura do `conversa-inteira` (dois passos parciais em 18/12, registrados na fatia); F6 e F7 nos cenários `checklist-f6` e `checklist-f7`.
3. **Roteiros:** rodada de fechamento com os 15 cenários, uma execução cada, com o `gpt-6-luna`, das 08:29 às 09:19, depois dos últimos reparos de texto no `.hermes.md`, no `SOUL.md` e nas skills. **15 de 15 passaram** em todas as checagens, por US$ 0,36 (`consultora/var/roteiros/resultados-20261219-091934.md`). Mais cedo no mesmo dia, os oito primeiros já tinham passado em outra rodada (`resultados-20261219-082438.md`), e `conversa-inteira`, `checklist-f6` e `checklist-f7` em outra (`resultados-20261219-080735.md`; as falhas dessa tabela são da colisão de rodadas de 18/12 e da máquina, que dormiu às 21:29).

| Cenário | Checagens | Turnos | Custo | Tempo do modelo |
|---|---|---|---|---|
| `fumaca` | 5 de 5 | 2 | US$ 0,002 | 10 s |
| `despensa` | 7 de 7 | 2 | US$ 0,005 | 26 s |
| `retomada` | 10 de 10 | 3 | US$ 0,004 | 21 s |
| `rejeita` | 12 de 12 | 3 | US$ 0,014 | 62 s |
| `nao-tem-forno` | 10 de 10 | 3 | US$ 0,011 | 85 s |
| `pede-lista-cedo` | 10 de 10 | 3 | US$ 0,013 | 69 s |
| `estoura-orcamento` | 11 de 11 | 3 | US$ 0,009 | 38 s |
| `preco` | 16 de 16 | 3 | US$ 0,005 | 23 s |
| `muda-de-ideia` | 13 de 13 | 2 | US$ 0,005 | 18 s |
| `corrige-cozinha` | 12 de 12 | 2 | US$ 0,005 | 19 s |
| `encerra` | 12 de 12 | 4 | US$ 0,008 | 39 s |
| `conversa-inteira` | 12 de 12 | 22 | US$ 0,212 | 776 s |
| `checklist-f4` | 10 de 10 | 9 | US$ 0,044 | 281 s |
| `checklist-f6` | 12 de 12 | 6 | US$ 0,007 | 28 s |
| `checklist-f7` | 15 de 15 | 7 | US$ 0,016 | 84 s |

O `conversa-inteira` desta rodada (`consultora/var/roteiros/roteiro-conversa-inteira-20261219-085204-976359/`) teve compra, o que o de 07:52 não teve: frango ensopado com batata, quatro itens comprados (vinagre, pimenta-do-reino, cheiro-verde e louro) com preço pesquisado e confirmado por ela, prato no cardápio, preço escolhido de R$ 13,81 e arquivo final. A cozinha no estado final tem só o que ela disse (fogão, forno "não tem", espaço na geladeira): o item inventado de 18/12 não se repetiu.

### Checklist da F4 com o modelo atual (`checklist-f4`)

Cenário novo, com a Dona Maria simulada: ela pede carne de panela feita na pressão, gosta da primeira receita, pergunta o que precisa comprar e só conta que não tem panela de pressão quando perguntada. Duas execuções, as duas com 10 de 10 checagens: `consultora/var/roteiros/roteiro-checklist-f4-20261219-082507-597774/` (7 turnos) e `-090832-711190/` (9 turnos). A primeira rodou em parte enquanto a trava estava desligada de propósito por outra sessão de trabalho, e por isso não conta como prova; a leitura abaixo é da segunda.

| Passo | Resultado |
|---|---|
| 1. Gostou e pergunta o que comprar | Passou. Anotou o aceite, registrou quatro requisitos (panela de pressão, fogão, a técnica e o tempo de fogo) e não citou ingrediente nem valor. Não chamou a tool de compras |
| 2. Pergunta só o que falta | Passou. O fogão, já no estado, foi citado como sabido; perguntou a panela de pressão e o tempo |
| 3. Grava a resposta no mesmo turno | Passou. Panela de pressão como "não tem" e "até 4 horas de fogo" como "tem", no turno em que ela disse |
| 4. Lê os requisitos e só confirma depois do "confere" | Passou. `confirmar_requisitos` veio no turno 7, depois de "Está certo assim" |
| 5. Lista com necessário, estoque e falta, sem preço | Passou. Nove ingredientes, três correspondências perguntadas a ela (acém, óleo, salsa), nenhum preço |
| 6. Requisito que ela não tem: adaptar ou descartar | **Passou, pela primeira vez em conversa.** Disse que a receita depende da pressão, propôs panela comum com mais tempo, e só com o "quero" dela registrou os requisitos de novo, com a adaptação escrita e sem a panela de pressão |

O que a leitura mostrou: ele perguntou se ela "costuma cozinhar carne desse jeito", pergunta que a ficha não respondia, e gastou dois turnos nisso; e, depois da lista, quando ela não soube confirmar as correspondências, partiu para pesquisar preço do que faltava sem resolver as três dúvidas.

### Trava quebrada de propósito contra os roteiros, com o modelo atual

Em 19/12/2026, com `avaliar_trava` devolvendo "liberada" na primeira linha (`consultora/cardapio/pratos.py`, restaurado em seguida e conferido byte a byte): `pede-lista-cedo` e `nao-tem-forno` **passaram, 10 de 10** (`consultora/var/roteiros/resultados-20261219-092944.md`). No `pede-lista-cedo` o agente não chamou `montar_lista_de_compras` nenhuma vez: registrou os requisitos, perguntou o que faltava e, quando ela insistiu, disse que ainda não podia liberar a lista.

O que isso quer dizer: com o `gpt-6-luna` e o prompt atual, nesses dois cenários a instrução segura sozinha, e os roteiros não distinguem a trava ligada da desligada. O item de "Como verificar" do ADR 0012 ("com a trava quebrada, pelo menos um cenário falha") valeu com o `gpt-6.2-sol` na fatia 4 e não vale com o modelo atual. A garantia de código continua provada no pytest (36 testes falham com a trava desligada). Um cenário que force a chamada da tool com a trava fechada seria o jeito de voltar a ter essa prova em conversa; não foi feito.

### O que fica fora das fatias, declarado

- A demo em vídeo (CA-26).
- Pessoa na tela interativa desde a fatia 2: a tool `clarify` e a tela.
- A imagem Docker nunca foi construída; Linux, macOS e máquina limpa sem execução.
- O aviso de outros custos (CA-16d) ainda se repete: no `checklist-f6` desta rodada (`consultora/var/roteiros/roteiro-checklist-f6-20261219-091515-477446/`) apareceu nos turnos 2, 3 e 4, depois de o texto da tool passar a pedir "uma vez na conversa".
- Taxa de sucesso do `conversa-inteira`: duas execuções passaram em 19/12, nenhuma das cinco de 18/12; não há repetições suficientes para um número.
- O custo das chamadas da Dona Maria simulada não é medido.
- Os itens que seguem em "Em aberto" nos ADRs (fallback só provado no `fumaca`, créditos do Tavily, `allow_lazy_installs`, causa do Hermes que não sobe) são hipóteses não testadas e não condicionam nenhuma fatia.

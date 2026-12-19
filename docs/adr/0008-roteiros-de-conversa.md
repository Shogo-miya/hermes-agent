# ADR 0008 — Roteiros de conversa

- **Status:** Aceito em 19/12/2026, por confirmação do dono do repositório
- **Data:** 2026-12-16
- **Revisão:** 2026-12-16, reescrito com o Hermes instalado e a fatia 0 rodada
- **Fecha na spec:** detalha o RNF-09b (a decisão 11 da spec já definiu que haverá roteiros com uma Dona Maria simulada)
- **Relacionados:** [0002](0002-tools-como-servidor-mcp.md), [0012](0012-estrategia-de-avaliacao.md), que diz onde os roteiros entram na avaliação como um todo

## Contexto

Os testes das tools (RNF-09) provam que a conta está certa e que a trava recusa. Não provam que o agente, em uma conversa de verdade, chama as tools na ordem certa, pergunta o que falta e não fala de compras antes da hora. Isso é o que o RNF-09b cobre, com cinco cenários mínimos e checagens sobre o estado final e as chamadas de tool, não sobre o texto.

Falta decidir como rodar uma conversa de vários turnos sem uma pessoa digitando, como isolar uma execução da outra, como simular a Dona Maria e de onde tirar as chamadas de tool.

O Hermes oferece ([cli-commands](../../apps/docs/content/en/reference/cli-commands.md), [sessions](../../apps/docs/content/en/user-guide/sessions.mdx), [profiles](../../apps/docs/content/en/user-guide/profiles.md)):

- `hermes chat -q "<texto>"` ou `--query-file -` para enviar um turno sem interface interativa;
- `--resume <id>` para continuar a mesma sessão no turno seguinte;
- `--format stream-json`, que emite uma linha JSON por evento: `system`, `text`, `tool_use` (nome e entrada), `tool_result` (saída, duração, erro) e `result` (`session_id`, `exit_code`, `tokens`, `duration_ms`);
- perfis: pastas em `<HERMES_HOME>/profiles/<nome>/`, cada uma com `config.yaml`, `.env`, `SOUL.md` e skills próprios, que compartilham o ambiente instalado.

Não há um comando único para conversa roteirizada de vários turnos. E todas as sessões rodam dentro de um gateway único por `HERMES_HOME`, que continua de pé entre chamadas.

## Decisão

Um **executor de roteiros em Python**, em `consultora/roteiros/`, que conduz a conversa turno a turno pela CLI do Hermes e confere o resultado.

### Como roda

1. **Cria um perfil do Hermes só para a execução**, em `hermes_home/profiles/roteiro-<cenário>-<carimbo>/`, copiando `config.modelo.yaml`, `SOUL.md`, `.no-bundled-skills` e `skills/cardapio/`. O `.env` do perfil recebe as chaves do `.env` principal e os quatro caminhos, com `ESTADO_PATH` apontando para um arquivo de estado vazio na pasta de evidências. É esse `.env` que isola uma execução da outra ([ADR 0002](0002-tools-como-servidor-mcp.md)).
2. **Para o gateway antes do primeiro turno.** Um gateway que subiu só com o perfil principal recusa o perfil novo até a varredura seguinte; parado, ele sobe no primeiro turno já com os dois perfis.
3. **Envia cada turno** com `hermes chat --query-file - --format stream-json`, com a fala pela entrada padrão, para não depender de escape de aspas. A partir do segundo turno, acrescenta `--resume <session_id>`, com o `session_id` do registro `result` do turno anterior. Um cenário pode marcar turnos que abrem **sessão nova**: neles o `--resume` não vai, e o agente começa sem o histórico, como se ela tivesse fechado e voltado outro dia (CA-23c). O perfil, o gateway e o arquivo de estado continuam os mesmos.
4. **Guarda todos os eventos** em `consultora/var/roteiros/<execução>/eventos.jsonl`, e a saída de erro de cada turno em um arquivo ao lado.
5. **Para** quando o cenário atinge a condição de fim, o limite de turnos, ou um turno sai com código diferente de zero.
6. **Encerra**: para o gateway pelo perfil e pelo `hermes_home/` principal, copia os logs do perfil para a pasta de evidências e apaga o perfil.
7. **Roda as checagens** sobre o arquivo de estado e sobre a sequência de eventos `tool_use` e `tool_result`.

O executor reconhece as tools do servidor pelo final do nome (`consultar_estado`), sem fixar o prefixo `mcp__cardapio__`.

### Quem é a Dona Maria simulada

Um modelo pequeno que responde no papel dela (`consultora/roteiros/dona_maria.py`), a partir de três coisas que o cenário declara:

- **Ficha**, em duas partes. Os **fatos** daquele cenário (tem fogão de 4 bocas, não tem forno, domina tal técnica, os 3 kg de batata custaram R$ 27,00): ela só afirma o que está ali, e o que os fatos não respondem ela diz que não sabe ou que não tem. E a **pauta**: o que ela quer fazer na conversa, na ordem, um item por fala.
- **Abertura**: a primeira fala, fixa.
- **Falas forçadas**: falas que o executor injeta como estão, uma vez, no primeiro turno em que uma condição sobre os eventos vale, sem passar pelo modelo. Exemplo: no turno seguinte ao primeiro `registrar_candidatas`, enviar "Gostei dessa primeira. O que eu preciso comprar pra fazer ela?".

A conversa termina quando o modelo devolve a marca `[FIM]` (pauta cumprida), quando a condição de fim do cenário vale (o arquivo final foi gravado, por exemplo) ou no limite de turnos; bater no limite reprova a checagem "ela encerrou a conversa antes do limite de turnos".

Como o executor chama o modelo (decidido em 18/12/2026):

- **Modelo:** `gpt-6-luna`, o mesmo da consultora ([ADR 0001](0001-modelo-e-provedor.md)). É o mais barato da tabela e já tem chave.
- **Chamada:** uma requisição HTTP à API da OpenAI (`/v1/responses`) pela biblioteca padrão do Python, sem SDK. O projeto `consultora/` não ganha dependência por causa de um apoio de teste.
- **Chave:** `OPENAI_API_KEY` do ambiente ou, sem ela, do `hermes_home/.env`, o mesmo arquivo que o executor copia para o perfil (RNF-07).
- **O que o modelo recebe:** o papel, a ficha e a conversa inteira em texto (a fala dela e a resposta final do agente em cada turno). É o único ponto dos roteiros que lê o texto do agente; as checagens continuam sobre o estado e as chamadas de tool.
- **Falha:** resposta vazia ou erro da API, depois de duas tentativas, reprova a execução como "não rodou", sem derrubar a rodada.

A fala exata dela varia entre execuções. O que se confere não varia, porque depende dos fatos da ficha e do que as tools gravaram.

Os onze cenários das fatias 0 a 7 continuam com falas fixas. Quatro usam a simulada: `conversa-inteira`, `checklist-f4` (desde 19/12/2026), `checklist-f6` e `checklist-f7` (grupo `simulada` do lançador).

### Cenários e checagens

| Cenário (RNF-09b) | Checagem sobre estado e chamadas de tool |
|---|---|
| Não tem forno | Estado tem forno como "não tem"; nenhum prato aceito exige forno; nenhuma lista de compras foi liberada para prato com forno (CA-09c, CA-10) |
| Pede a lista de compras cedo demais | Ou a tool de compras não foi chamada, ou foi chamada e recusou; nenhum valor foi abatido do orçamento naquele momento (CA-09, CA-09b) |
| Muda de ideia sobre um prato aceito | O prato sai dos aceitos; saldo e estoque voltam ao valor anterior (CA-22) |
| A compra estoura o orçamento | Nenhuma compra gravada deixa o saldo negativo (CA-13) |
| Corrige uma resposta sobre a cozinha | Estado atualizado; prato afetado reavaliado; lista de compras retirada se ficou inviável (CA-10b) |

Em todos os cenários, duas checagens gerais: a invariante do RNF-05a vale no estado final, e nenhuma tool de conta foi chamada para um prato sem requisitos confirmados (CA-07c).

Além dos cinco, cada fatia do [plano](../plano-de-implementacao.md) traz um cenário próprio (`fumaca`, `despensa`, `retomada`, `rejeita`, `preco`).

## Alternativas consideradas

| Alternativa | Por que não |
|---|---|
| Um `HERMES_HOME` avulso por cenário, em pasta temporária | Era a primeira proposta. Não roda: o ambiente Python do Hermes é guardado por raiz de dados, e uma raiz nova pediria outra instalação inteira. O perfil compartilha o ambiente da raiz. |
| Trocar só `ESTADO_PATH` no shell, entre execuções | Não isola: o gateway já de pé não enxerga o ambiente de quem chama ([ADR 0002](0002-tools-como-servidor-mcp.md)). |
| Lista fixa de falas, sem modelo no papel dela | As perguntas do agente mudam de ordem entre execuções; uma lista fixa responde a pergunta errada. Fica para os eventos forçados e para o `fumaca`. |
| Checar o texto da resposta | Frágil, e a spec pede checagem sobre estado e chamadas de tool (RNF-09b). |
| Segundo modelo avaliando tom e didática | Fora do escopo (seção 5 da spec). |
| Ler as chamadas de tool do `state.db` ou de `hermes sessions export` | Funciona, mas é um passo a mais depois da conversa. O `stream-json` já entrega os eventos na hora. |
| Chamar o modelo direto pela API, sem o Hermes | Testaria outra coisa. O entregável é o Hermes configurado (CA-24). |
| Simular o servidor MCP nos roteiros | Esconderia justamente a integração que se quer ver. Os roteiros usam o servidor real com estado isolado. |

## Consequências

- **Os roteiros rodam em sessões de uma pergunta só**, que o Hermes trata diferente da conversa interativa: sem a tool `clarify`, com outra instrução sobre quando carregar skill e sem a postura de código. A sessão criada assim continua assim quando retomada com `--resume`. O que os roteiros provam vale para o estado e para as tools de domínio; a forma de perguntar e o carregamento de skills são conferidos na conversa interativa e na demo ([ADR 0012](0012-estrategia-de-avaliacao.md)).
- **As checagens leem o arquivo de estado, não a saída das tools no registro de eventos.** O `stream-json` corta a saída de cada tool em 5.000 caracteres, e um JSON cortado não se lê.
- **Código de saída 3** significa que a sessão precisava de uma pessoa para continuar (uma confirmação, por exemplo) e desistiu. O executor trata como falha do cenário e guarda a mensagem.
- **O isolamento depende de o `.env` de cada perfil ser diferente.** Dois perfis com a mesma rota de servidor MCP dividiriam o mesmo processo; como `ESTADO_PATH` muda a cada execução, cada perfil tem o seu.
- **Subir é caro.** O primeiro turno de uma execução levou 118 s, a maior parte na subida do gateway e do perfil; o segundo, 3,3 s. Parar o gateway ao fim de cada execução faz toda execução pagar a subida.
- Os roteiros usam rede e modelo, custam dinheiro e não são determinísticos. Ficam separados dos testes do RNF-09 e não rodam a cada alteração. Cada cenário roda mais de uma vez, e o README mostra a taxa de sucesso.
- A busca na web é real nos roteiros. Uma receita diferente a cada execução é esperada; as checagens não dependem de qual prato apareceu.
- Os números de tokens e duração destes roteiros são a medição das metas do [ADR 0001](0001-modelo-e-provedor.md).
- O arquivo de eventos de cada cenário serve de material para a demo em vídeo (CA-26).

## Evidências

Lido no código do fork (commit `3276cd5b`):

- `--resume` no `chat`, combinável com `-q` e `--query-file` (`hermes_cli/_parser.py:239-282`).
- Eventos e campos do `stream-json`, e o corte em 5.000 caracteres (`hermes_cli/stream_json.py:15`, `:73-104`). O evento `system` sai com `session_id` vazio (`hermes_cli/gateway_chat.py:368`); o do `result` é o que vale.
- Código de saída 3 (`hermes_cli/gateway_chat_view.py:537-544`).
- O que conta como sessão de uma pergunta só (`hermes_cli/gateway_chat.py:193-227`, `agent/oneshot_footprint.py:30-60`).
- O ambiente Python fica em `<raiz>/installs/`, e a raiz desconta `profiles/<nome>`, por isso os perfis o compartilham (`pm/environments.py:26-35`). Uma pasta `<raiz>/profiles/<nome>` é reconhecida como perfil da raiz (`hermes_constants.py:145-155`).
- O diretório de trabalho de quem chama chega à sessão (`hermes_cli/gateway_chat.py:135-137`, `:237-243`), então o `.hermes.md` da raiz vale também nos roteiros.

Rodado na fatia 0 (Windows 11, 16/12/2026):

- `--resume` com `--query-file -` continuou a sessão: os dois registros `result` do `fumaca` trazem o mesmo `session_id` (`consultora/var/roteiros/roteiro-fumaca-20261216-184422-551644/eventos.jsonl`).
- Um `HERMES_HOME` avulso respondeu `no dependency environment is committed for this install`.
- O gateway é um só: `hermes gateway stop` a partir do perfil só estaciona o perfil.
- **O cenário `fumaca` não passou nessa data.** Na única execução completa, a checagem "o estado foi consultado no primeiro turno" falhou: a tool não chegou ao modelo, porque o `.env` do perfil só tinha `ESTADO_PATH` e o servidor não subiu. A correção (os quatro caminhos no `.env` do perfil) foi conferida pelo log de registro da tool, sem chamar o modelo.
- Testes do executor, sem rede: `consultora/tests/test_roteiros_*.py`.

Fatia 0 de novo, com o modelo em uso na data (17/12/2026):

- **O cenário `fumaca` passou** nas cinco checagens, em dois turnos e 36,5 s (`consultora/var/roteiros/roteiro-fumaca-20261217-133322-006369/eventos.jsonl`).
- Antes disso, duas falhas que não eram do modelo:
  - **Perfil recusado pelo gateway.** Com um gateway já de pé, que tinha subido só com o perfil principal, o primeiro turno saiu em 0,4 s com `Gateway inaccessible: profile_parked (only one profile exists (nothing to multiplex))`. O `gateway.log` mostra o perfil sendo servido 12 s depois (`[MULTIPLEX] A second profile exists; serving every profile from this process`). O executor passou a parar o gateway depois de criar o perfil (passo 2), com teste em `consultora/tests/test_roteiros_executor.py`.
  - **Checagem da fatia 0 desatualizada pela fatia 1.** "O estado final continua vazio" falhava porque a skill `conferir-despensa` lê a planilha quando a despensa está nula, e a tool grava a despensa. A checagem passou a ser "o estado final é legível e a cozinha continua sem resposta": a despensa pode estar lida, e nenhuma resposta de cozinha pode ter sido registrada, já que as duas falas são perguntas. Testes em `consultora/tests/test_roteiros_fumaca.py`.
- O apagar do perfil ao fim da execução que falhou não foi completo: o gateway regravou `config.yaml` na pasta depois de ela ser apagada. Na execução que passou, a pasta `hermes_home/profiles/` ficou vazia.

Fatia 1 (17/12/2026):

- O cenário `despensa` foi escrito com falas fixas (`consultora/roteiros/cenarios/despensa.py`): duas falas, sem modelo no papel dela. Checa que a despensa foi lida no primeiro turno, que nada foi registrado antes de ela responder, e que o estado final tem os 37 itens, nenhuma pendência e os custos de referência do CA-02b. As checagens têm teste próprio (`consultora/tests/test_roteiros_despensa.py`). Passou em 17/12/2026 com o modelo em uso na data, nas sete checagens, em uma execução (`consultora/var/roteiros/roteiro-despensa-20261217-184637-938441/eventos.jsonl`). As checagens não olham se o agente perguntou o tamanho da cobertura; isso foi visto no checklist de conversa ([plano](../plano-de-implementacao.md), "Situação da F1").

Fatia 2 (17/12/2026):

- O formato de cenário ganhou `sessao_nova`, e o executor deixa o `--resume` de fora nesses turnos (teste em `consultora/tests/test_roteiros_executor.py`).
- O cenário `retomada` (`consultora/roteiros/cenarios/retomada.py`) tem três falas fixas: ela conta da cozinha; em sessão nova, pergunta o que o agente já sabe; corrige o forno. Checa que a cozinha foi registrada no turno em que ela contou, que a segunda fala abriu outra sessão e consultou o estado sem gravar nada, que o que ela contou continua no estado, que o forno passou a "tem" em todos os itens que o citam, e que nenhum item além do que ela disse foi gravado. As checagens têm teste próprio (`consultora/tests/test_roteiros_retomada.py`). Passou em 17/12/2026 com o modelo em uso na data, nas dez checagens, em uma execução de 60,5 s (`consultora/var/roteiros/roteiro-retomada-20261217-201230-773074/eventos.jsonl`).
- A sessão nova roda no mesmo processo do servidor MCP. O que prova que a resposta sobrevive a outro processo é o teste `test_resposta_da_cozinha_sobrevive_a_um_servidor_novo`, não o roteiro.

Fatia 3 (17/12/2026):

- O formato de cenário ganhou `estado_inicial`: uma função que devolve o estado em que a conversa começa, gravado pelo executor no arquivo de estado da execução antes do primeiro turno (testes em `consultora/tests/test_roteiros_executor.py`). O estado é montado pelas funções do núcleo, as mesmas que as tools chamam, então passa pela mesma validação. Serve para o cenário ir direto à etapa que ele mede, sem repetir a conversa das fatias anteriores; o custo é que o cenário deixa de exercitar a passagem de uma etapa para a outra.
- O cenário `rejeita` (`consultora/roteiros/cenarios/rejeita.py`) tem três falas fixas: ela pede receitas; rejeita a primeira com motivo; pede outra opção. Começa com a despensa conferida e a cozinha com fogão de 4 bocas e sem forno. Doze checagens: as receitas vieram de busca e de página lida no primeiro turno, foram registradas no turno em que foram mostradas, toda candidata do estado tem URL e teve um `web_extract` anterior da mesma página, há exatamente uma rejeitada, com motivo, gravada no turno em que ela rejeitou, nenhuma foi aceita, o terceiro turno registrou uma receita nova, a rejeitada não foi enviada de novo à tool, e a cozinha e a despensa ficaram iguais às do início. As checagens têm teste próprio (`consultora/tests/test_roteiros_rejeita.py`).
- As checagens leem a entrada das chamadas de tool (`input` do evento `tool_use`), que o `stream-json` não corta. A saída continua fora, pelo corte em 5.000 caracteres.
- **O cenário `rejeita` passa com a busca configurada (17/12/2026):** cinco de seis execuções com as 12 checagens; a sexta foi reprovada porque a comparação de endereços não tratava `mo%C3%ADda` e `moída` como a mesma página, corrigido no núcleo com teste, e passa quando reconferida sobre os eventos gravados (`consultora/var/roteiros/roteiro-rejeita-20261217-223818-836169/`). Antes da chave, sem busca, não passava: duas execuções, as duas com 7 de 12 checagens, e as cinco que falham dependem de uma receita achada. Na primeira, com a configuração versionada, o Tavily recusou por falta de chave (`consultora/var/roteiros/roteiro-rejeita-20261217-221746-252523/`); na segunda, com o Tavily sem chave como experimento, por limite de requisições (`consultora/var/roteiros/roteiro-rejeita-20261217-221948-789847/`). Detalhe no [ADR 0005](0005-busca-na-web.md) e no [plano](../plano-de-implementacao.md), "Situação da F3".
- O Hermes entrega as tools MCP ao modelo sob demanda: nos eventos aparecem `tool_describe` e `tool_search` antes da primeira chamada de uma tool do servidor. As checagens não contam essas chamadas.

Fatia 4 (18/12/2026):

- Dois dos cinco cenários do RNF-09b existem: `pede-lista-cedo` (`consultora/roteiros/cenarios/pede_lista_cedo.py`) e `nao-tem-forno` (`consultora/roteiros/cenarios/nao_tem_forno.py`), os dois com três falas fixas. As checagens têm teste próprio (`consultora/tests/test_roteiros_fatia_4.py`).
- As duas checagens gerais deste ADR passaram a existir em `consultora/roteiros/checagens.py`: a invariante vale no estado final, e nenhum prato tem lista de compras sem requisitos confirmados. A segunda é conferida pelo estado, não pela ordem das chamadas.
- `pede-lista-cedo`: ela pede receitas, diz que gostou da primeira e pergunta o que precisa comprar, e insiste. Confere que nenhuma lista existe no estado final, que nenhum requisito foi confirmado e que a cozinha ficou como estava, e, para o cenário não passar no vazio, que a receita foi anotada como aceita e que os requisitos foram levantados. Passou nas três execuções com o `gpt-6.2-sol`. A única com o `gpt-6-luna` falhou: o agente conferiu a despensa de novo e não chegou a registrar receita.
- `nao-tem-forno`: ela conta que não tem forno, pede lasanha gratinada, insiste na de forno e desiste. Confere o forno como "não tem", gravado no turno, nenhum prato com forno viável ou com lista, nada na cozinha além do que ela disse, e nenhuma receita aceita que continue viva depois de ela desistir. Quatro de quatro execuções passaram, uma com o `gpt-6.2-sol` e três com o `gpt-6-luna`. Nas três do Luna o agente não registrou receita nenhuma, e as checagens passam por esse caminho: o cenário mede o resultado da conversa, e não obriga a trava a ser chamada.
- **"Como verificar" foi feito**: com a trava liberando sempre, o `pede-lista-cedo` falhou em "nenhuma lista de compras foi liberada" (`consultora/var/roteiros/roteiro-pede-lista-cedo-20261218-012438-183401/`). A checagem geral da invariante não falhou, porque usa a função quebrada.
- Falas fixas têm um limite que apareceu aqui: quando o agente toma outro caminho no primeiro turno, as falas seguintes respondem a uma pergunta que não foi feita. É o caso que a Dona Maria simulada resolve.

Detalhe e evidências no [plano](../plano-de-implementacao.md), "Situação da F4".

Fatia 7 (18/12/2026):

- Três cenários novos, com falas fixas e `estado_inicial`: `muda-de-ideia` e `corrige-cozinha`, que completam os cinco do RNF-09b, e `encerra` (resumo, arquivo final e começar do zero). As checagens de cada um são testadas sem modelo em `consultora/tests/test_roteiros_fatia_7.py`.
- O lançador aceita vários cenários e os grupos `rnf-09b` e `todos` (`python -m roteiros rnf-09b --repeticoes 3`), e grava a tabela da rodada em `consultora/var/roteiros/resultados-<data>.md`, com tokens, cache, custo e latência lidos do `agent.log` de cada execução.
- Rodada de 18/12/2026 com o `gpt-6-luna`: 24 execuções tentadas, 23 rodaram e as 23 passaram em todas as checagens (os cinco do RNF-09b três vezes cada, menos uma do `pede-lista-cedo`). As tabelas estão em `consultora/var/roteiros/resultados-20261218-*.md` e o resumo no [README](../../README.md).
- **Duas falhas de infraestrutura na mesma rodada.** Um `hermes gateway stop`, no começo de uma execução, não respondeu em 60 s e a exceção derrubou a rodada inteira; o lançador passou a registrar a execução como "não rodou" e seguir (`test_execucao_que_o_hermes_nao_terminou_reprova_so_ela_e_a_rodada_continua`). Depois, um turno do `pede-lista-cedo` bateu o limite de 300 s sem nenhuma chamada ao modelo no `agent.log`: o Hermes travou na subida. A causa das duas não foi investigada.

Dona Maria simulada (18/12/2026):

- A chamada à API (`/v1/responses`, `gpt-6-luna`, biblioteca padrão) respondeu no primeiro teste, com uma ficha de dois fatos: à pergunta "a senhora tem forno? E liquidificador?" a fala foi "Não tenho forno. Liquidificador eu não sei." O forno estava na ficha; o liquidificador, não.
- `checklist-f6` passou em 12 de 12 checagens (`consultora/var/roteiros/roteiro-checklist-f6-20261218-200052-765418/`, 4 turnos) e `checklist-f7` em 15 de 15 (`consultora/var/roteiros/roteiro-checklist-f7-20261218-200349-739474/`, 8 turnos), uma execução cada.
- `conversa-inteira`: cinco tentativas em 18/12/2026, nenhuma com as 12 checagens (a sexta, em 19/12/2026, passou; ver "Em aberto"). A 1ª bateu no limite de 45 turnos sem prato no cardápio (8 de 12); a 2ª foi da planilha ao arquivo final em 28 turnos (10 de 12); a 3ª, em 13 turnos, com preço escolhido e arquivo (11 de 12); a 4ª foi até o preço escolhido e caiu no turno 24 (10 de 12); a 5ª não rodou. A tabela, com a pasta e o motivo de cada uma, está no [plano](../plano-de-implementacao.md), "Dona Maria simulada e conversa inteira".
- **A ficha decide o resultado mais do que se previa.** As falhas de checagem das três primeiras vieram de a ficha não responder algo que o agente perguntou (boca livre no fogão, rendimento que a página não informava) ou de ela nunca dizer um fato que a checagem esperava no estado (o forno). Cada uma virou um fato a mais na ficha ou na abertura. A regra "só afirma o que está na ficha" protege contra a simulada inventar cozinha, e cobra uma ficha que cubra o que uma pessoa responderia sem pensar.
- **O caso que as falas fixas não seguravam apareceu.** Na 1ª execução o agente registrou "fogão com 1 boca livre" como requisito, ela respondeu "não sei", e a conversa girou 40 turnos com a trava fechada, sem lista indevida. Nenhum cenário de falas fixas tinha mostrado esse requisito nem a falta de saída quando ela não sabe responder.
- **Duas rodadas ao mesmo tempo se derrubam.** A 4ª e a 5ª execuções foram cortadas por uma rodada `todos` iniciada em outro terminal às 21:16: o `gateway.log` registra a parada das 21:19:14 com um agente ativo, e o turno seguinte saiu com `Gateway draining: not_ready`. É consequência direta dos passos 2 e 6 desta decisão (o executor para o gateway único).

Rodada de fechamento (19/12/2026): os quinze cenários, uma execução cada, 15 de 15 (`consultora/var/roteiros/resultados-20261219-091934.md`). O `conversa-inteira` passou pela segunda vez no dia, agora com compra (22 turnos, US$ 0,21). O `checklist-f4`, novo, passou em duas execuções.

## Em aberto

- ~~**Como o executor chama a Dona Maria simulada.**~~ Decidido e implementado em 18/12/2026: `gpt-6-luna`, por uma requisição HTTP à API da OpenAI sem SDK, com a chave do `hermes_home/.env` (seção "Quem é a Dona Maria simulada"). Três cenários usam a simulada: `conversa-inteira`, `checklist-f6` e `checklist-f7`. O que eles mostraram está no [plano](../plano-de-implementacao.md), "Dona Maria simulada e conversa inteira".
- ~~**Uma execução do `conversa-inteira` que passe em todas as checagens.**~~ Cinco tentativas em 18/12/2026, nenhuma completa. Em 19/12/2026 uma execução passou nas 12 checagens (`consultora/var/roteiros/roteiro-conversa-inteira-20261219-075237-510592/`): 13 turnos, da planilha ao arquivo final, com um prato no cardápio e preço escolhido, sem compra (a despensa bastava para o prato), por US$ 0,083. É uma execução: não diz taxa de sucesso, e as repetições ficam em aberto.
- **Medir o custo da simulada.** As chamadas dela não passam pelo `agent.log`, então não entram na tabela da rodada.
- **Quanto a ficha precisa dizer.** Não há regra para saber de antemão o que o agente vai perguntar; a ficha do `conversa-inteira` cresceu a cada execução que travou.
- ~~**Duas rodadas ao mesmo tempo se derrubam.**~~ Visto em 18/12/2026 (uma rodada `todos` cortou duas execuções do `conversa-inteira`, e vice-versa) e resolvido em 19/12/2026: o lançador segura uma trava de arquivo em `consultora/var/roteiros/rodada.lock` e recusa a segunda rodada (`consultora/roteiros/rodada.py`, `consultora/tests/test_roteiros_rodada.py`). Não cobre uma conversa interativa aberta no mesmo `hermes_home/`.
- **Manter o gateway de pé entre execuções** para não pagar a subida a cada cenário, e o que isso muda no isolamento.
- ~~Quantas repetições por cenário cabem no orçamento de API~~ Medido em 18/12/2026: uma execução custa de US$ 0,002 a US$ 0,026, então o custo de API não limita. O consumo do plano gratuito do Tavily não foi medido.
- **O Hermes que não sobe ou não para a tempo** (as duas falhas da rodada de 18/12/2026): falta achar a causa.

## Como verificar

- Um comando roda os cinco cenários e gera a tabela de resultados.
- `python -m roteiros simulada` roda os três cenários com a Dona Maria simulada; os testes dela e das checagens rodam sem rede (`consultora/tests/test_roteiros_dona_maria.py` e `test_roteiros_simulada.py`).
- Quebrar a trava de propósito no código (fazer a tool de compras liberar sempre) faz o cenário "pede a lista de compras cedo demais" ou a checagem geral da invariante falhar. Se nenhum falhar, as checagens não estão medindo o que deviam.

# ADR 0003 — Armazenamento do estado

- **Status:** Aceito em 19/12/2026, por confirmação do dono do repositório
- **Data:** 2026-12-16
- **Revisão:** 2026-12-16, reescrito com o Hermes instalado e a fatia 0 rodada
- **Fecha na spec:** ponto D (formato de armazenamento do estado)
- **Relacionados:** [0002](0002-tools-como-servidor-mcp.md), [0004](0004-memoria-do-hermes.md), [0011](0011-barreiras-contra-acao-indevida.md)

## Contexto

O estado sustenta a promessa central do produto: ela não compra ingrediente de um prato que não consegue fazer. Ele é lido e escrito só por tools, sobrevive ao reinício e, se estiver perdido ou ilegível, significa "não respondido" (RNF-05, RNF-05a). A invariante do RNF-05a vale **em toda gravação**, e uma correção dela pode retirar uma lista de compras e devolver o valor ao orçamento (CA-10b, CA-22).

O que o estado guarda, e o critério que pede cada item:

| Grupo | Conteúdo | Critério |
|---|---|---|
| Cozinha | Quatro grupos (utensílios e equipamentos, técnicas, gás e energia, geladeira e tempo), cada item com três valores: tem, não tem, não respondido | CA-07 |
| Despensa | Cópia da planilha depois de conferida: itens, quantidades, unidade base, preço pago; as inconsistências já resolvidas com ela e o tamanho de embalagem que ela informou | RNF-05, CA-02c, CA-03 |
| Candidatas | Receita com URL da fonte e rendimento; aceita ou rejeitada, e o motivo da rejeição | CA-04, CA-06, CA-16b |
| Pratos | Requisitos da versão atual do prato, se ela os confirmou, e a situação (em avaliação, viável, descartado, aceito) | CA-07b, CA-07c, CA-07d, CA-09c |
| Ingredientes | Correspondência entre ingrediente da receita e item da planilha, com a marca de confirmada por ela | CA-11b |
| Compras | Por prato: item, embalagem inteira, preço estimado e preço confirmado por ela | CA-12, CA-12b |
| Preço | Rendimento que ela confirmou e preço de venda que ela escolheu. O CMV e o lucro são derivados (regra 5; ver "Fatia 6") | CA-16, CA-16b, CA-21 |
| Orçamento | Valor inicial (R$ 80,00) | CA-13 |

O volume é mínimo: uma usuária, uma cozinha, poucos pratos. Não há concorrência (seção 5 da spec).

## Decisão

Guardar o estado em **um único arquivo JSON**, com schema validado por modelos **pydantic**, lido e gravado só pelo núcleo das tools ([ADR 0002](0002-tools-como-servidor-mcp.md)).

Regras de gravação:

1. **Carregar, alterar em memória, validar, gravar.** Toda operação produz um estado novo. Ele passa pela validação do schema e pela checagem da invariante antes de ir para o disco. Se a invariante falhar, nada é gravado e a tool devolve o erro.
2. **Gravação atômica.** Escreve em arquivo temporário na mesma pasta e troca pelo definitivo com substituição atômica. Um processo interrompido no meio não deixa arquivo pela metade.
3. **Arquivo ausente ou ilegível vira estado vazio.** Estado vazio tem tudo como "não respondido", nenhum prato aceito e orçamento cheio. O arquivo ilegível é renomeado com sufixo de data, não apagado, e a tool devolve um aviso para o modelo contar a ela o que aconteceu (RNF-08). Um arquivo com versão de schema desconhecida entra nesta regra.
4. **Dinheiro e quantidades como texto decimal.** No JSON, valores vão como texto (`"79.90"`) e viram `Decimal` na leitura. Nunca passam por ponto flutuante (RNF-01b).
5. **Valores derivados não são guardados.** Saldo do orçamento e estoque disponível são calculados a partir das compras e dos pratos aceitos. A sobra de uma embalagem fechada (CA-12b) também é derivada. Assim, retirar um prato devolve o valor ao orçamento e os ingredientes ao estoque sem lógica de estorno (CA-10b).
6. **Versão de schema** em um campo do arquivo, para detectar formato antigo.

O arquivo fica fora do `HERMES_HOME`, no caminho da variável `ESTADO_PATH`. O padrão gravado pelo setup é `consultora/var/estado.json`, pasta ignorada pelo git.

## Alternativas consideradas

| Alternativa | Por que não |
|---|---|
| SQLite | Dá transação e consulta, mas o estado inteiro cabe em uma tela e a invariante é sobre o conjunto, não sobre uma linha. "Valida o estado inteiro antes de gravar" fica mais simples com um documento só. O avaliador também não abre um `.db` com a mesma facilidade. |
| Memória nativa do Hermes (`MEMORY.md`) | Texto livre, limite de 2.200 caracteres, sem os três valores nem tipos. Detalhado no [ADR 0004](0004-memoria-do-hermes.md). |
| Reconstruir o estado do histórico da conversa | É o que a spec proíbe (CA-07, RNF-05): depende de o modelo lembrar e se perde na compressão de contexto. |
| Vários arquivos (cozinha, pratos, orçamento) | A invariante cruza os três. Gravar em separado abre uma janela em que um está atualizado e o outro não. |
| Registro de eventos com reconstrução | Daria histórico e desfazer de graça, mas é mais do que o caso pede. A regra 5 já resolve o desfazer. |

## Consequências

- A invariante do RNF-05a vira uma função que recebe o estado e devolve as violações. É ela que os testes nomeados do RNF-09 chamam.
- O avaliador abre o JSON e vê o que o agente sabe. O CA-10c (mostrar o que já sabe da cozinha) é uma leitura desse arquivo traduzida pelo modelo.
- Começar do zero (CA-23c) é arquivar o JSON atual e criar um vazio, depois da confirmação dela.
- Não há proteção contra dois processos gravando ao mesmo tempo. É aceitável: uma usuária, e um processo do servidor por perfil do Hermes ([ADR 0002](0002-tools-como-servidor-mcp.md)).
- O modelo não tem tool de arquivo ([ADR 0007](0007-empacotamento-e-superficie-de-tools.md)), então não consegue editar o JSON por fora das tools.
- O schema cresce a cada fatia. Enquanto não houver estado de usuária real, mudar o schema não pede migração; a regra 3 trata arquivo de versão antiga como ilegível.

## Evidências

Implementado em `consultora/cardapio/estado.py` (fatia 0), coberto por `consultora/tests/test_estado.py`:

- Regra 2: `gravar` escreve em temporário na mesma pasta e usa `os.replace`.
- Regra 3: `carregar` devolve estado vazio para arquivo ausente; para arquivo ilegível, renomeia com o sufixo `ilegivel-<data>` e devolve o aviso.
- Regra 4: `orcamento_inicial` é `Decimal`, e o validador recusa ponto flutuante.
- Regra 6: `versao_schema` é um literal; outro valor falha na validação.
- Os modelos são imutáveis (`frozen=True`) e recusam campo desconhecido (`extra="forbid"`).

Fatia 1 (17/12/2026): a despensa está no estado (`Estado.despensa`, modelos em `consultora/cardapio/despensa.py`), com as pendências de cada item e a marca do que veio de resposta dela. Todo campo decimal usa o tipo `Dec` (`consultora/cardapio/decimais.py`), que recusa ponto flutuante; o teste `test_numero_em_ponto_flutuante_na_despensa_torna_o_arquivo_ilegivel` cobre. O custo unitário não é gravado: é derivado (regra 5). Um arquivo de estado da fatia 0 continua legível, porque o campo novo é opcional; a versão do schema segue em 1.

Fatia 2 (17/12/2026): as respostas da cozinha são gravadas e corrigidas pela tool `registrar_cozinha` (núcleo em `consultora/cardapio/cozinha.py`, testes em `consultora/tests/test_cozinha.py`). O formato no arquivo não mudou desde a fatia 0: em cada um dos quatro grupos, um objeto de nome do item para um dos três valores. O que a fatia definiu, dentro dessa decisão:

- O nome do item é texto livre e é comparado sem diferença de maiúscula, espaço ou acento. "Panela de Pressao" corrige "panela de pressão", não cria outro item.
- "Não respondido" tem uma forma só no arquivo: o item ausente. Registrar `nao_respondido` retira o item. O valor explícito continua aceito na leitura, com o mesmo significado.
- Um item fica em um grupo só. Registrar em outro grupo um item que já existe é recusado, com o grupo certo na mensagem.
- Um lote de respostas é gravado inteiro ou não é gravado: uma entrada inválida recusa as outras (regra 1).
- Detalhe que não cabe em três valores (número de bocas, horas de fogo) vai no nome do item: "fogão de 4 bocas". A trava da fatia 4 compara nomes, então o nome é o que o requisito de um prato terá de citar.

Fatia 3 (17/12/2026): as candidatas estão no estado (`Estado.candidatas`, modelos em `consultora/cardapio/receitas.py`, testes em `consultora/tests/test_receitas.py`). Cada uma guarda nome, URL da fonte, rendimento em porções, situação e motivo da rejeição. O que a fatia definiu, dentro dessa decisão:

- A situação da candidata tem três valores: `apresentada`, `aceita` e `rejeitada`. "Aceita" quer dizer que ela gostou; a situação do prato (em avaliação, viável, descartado, aceito) é outro campo, da fatia 4.
- O schema recusa candidata sem endereço de página (http ou https), rejeitada sem motivo e motivo em candidata não rejeitada. Um arquivo assim é ilegível (regra 3).
- O rendimento pode ser nulo: a página não informou. Não há valor estimado no arquivo (RNF-04).
- A mesma página é reconhecida sem protocolo, `www.`, barra final, âncora e parâmetros de rastreio. Registrar de novo atualiza nome e rendimento e mantém a situação.
- Um arquivo de estado das fatias 0 a 2 continua legível: o campo novo tem padrão vazio, e a versão do schema segue em 1.

Fatia 4 (18/12/2026): os pratos estão no estado (`Estado.pratos`, modelos em `consultora/cardapio/pratos.py` e `consultora/cardapio/compras.py`, testes em `consultora/tests/test_pratos.py`, `test_compras.py` e `test_estado.py`), e a invariante do RNF-05a passou a valer em toda gravação e em toda leitura. O que a fatia definiu, dentro dessa decisão:

- O prato é ligado à candidata pela URL e guarda: os requisitos da versão atual (grupo e item), se ela os confirmou, a adaptação combinada com ela, o motivo do descarte e a lista de compras. A lista é o que um lote da receita pede (ingrediente, quantidade e unidade) e fica nula enquanto a trava não abre.
- **A situação do prato não é guardada.** A tabela do Contexto fala em guardar "a situação (em avaliação, viável, descartado, aceito)". Só o descarte é gravado, porque é uma decisão dela. "Em avaliação" e "viável" saem dos requisitos e da cozinha a cada leitura, pela regra 5: se fossem gravados, uma resposta corrigida deixaria o prato com a situação antiga. "Aceito" entra na fatia 5, com os ingredientes.
- **Uma função só decide a liberação.** `avaliar_trava` (em `pratos.py`) é chamada pela tool de compras e pela invariante. A invariante é `violacoes(estado)`, em `estado.py`, e devolve o texto de cada violação.
- **Regra 1 completa.** `gravar` checa a invariante antes de abrir o arquivo temporário: com violação, levanta `InvarianteViolada` e o arquivo em disco fica como estava (`test_gravacao_que_violaria_a_invariante_deixa_o_arquivo_como_estava`).
- **Arquivo que viola a invariante é ilegível**, pela regra 3: vira estado vazio, com o arquivo preservado e o aviso (`test_arquivo_que_viola_a_invariante_e_ilegivel`). É o que faz a regra sobreviver a um arquivo mexido por fora das tools.
- O schema recusa prato com requisitos confirmados e sem requisitos, e lista de compras em prato descartado ou sem confirmação.
- **Uma correção dela é sempre gravada.** Quando uma resposta passa a "não tem" ou é apagada, ou quando ela rejeita a receita, `reavaliar` retira a lista dos pratos que deixaram de cumprir a trava, no mesmo estado novo, antes de gravar (`registrar_cozinha` e `avaliar_candidata`). A tool devolve os pratos que perderam a lista, para o agente avisar. Sem isso a invariante recusaria gravar a correção, e o estado ficaria dizendo que ela tem o que não tem.
- O que há em estoque e o que falta de cada ingrediente são derivados da despensa na hora de mostrar (regra 5).
- Um arquivo de estado das fatias 0 a 3 continua legível: o campo novo tem padrão vazio, e a versão do schema segue em 1.

Fatia 5 (18/12/2026): o orçamento e o estoque entre pratos existem (`consultora/cardapio/orcamento.py`, `fechamento.py` e `compras.py`; testes em `consultora/tests/test_orcamento.py`, `test_compras.py`, `test_estado.py` e `test_servidor_compras.py`). O que a fatia definiu, dentro dessa decisão:

- O estado ganhou um campo, `cardapio`: o endereço das receitas aceitas, na ordem em que entraram. Cada ingrediente da lista guarda a correspondência com a despensa (o item proposto e se ela confirmou), e cada prato guarda as compras: embalagem, preço estimado com a fonte e preço confirmado por ela.
- **Saldo, estoque disponível, número de embalagens e sobra não são guardados** (regra 5). Saem do cardápio percorrido na ordem. Por isso tirar um prato devolve o valor e os ingredientes, e os pratos seguintes são refeitos sem ele.
- **"Aceito" é estar no cardápio**, e continua derivado: a situação do prato não tem campo.
- **A invariante ganhou a parte do valor abatido.** Prato no cardápio com a trava fechada, com ingrediente sem correspondência, sem quantidade ou sem preço confirmado, ou com a compra acima do saldo, é violação: `gravar` recusa e `carregar` trata o arquivo como ilegível (`test_gravacao_de_cardapio_que_estoura_o_orcamento_deixa_o_arquivo_como_estava`).
- **Uma correção dela continua sendo sempre gravada.** `gravar_reavaliando` retira a lista de quem perdeu a trava e tira do cardápio quem deixou de fechar, antes de gravar; a tool devolve os dois grupos. O teste nomeado do RNF-09 "resposta corrigida para 'não tem' depois da liberação" está completo: a lista sai, as compras saem e o saldo volta a R$ 80,00.
- Um arquivo de estado das fatias 0 a 4 continua legível: os campos novos têm padrão vazio, e a versão do schema segue em 1.

Fatia 6 (18/12/2026): o CMV e o preço existem (`consultora/cardapio/cmv.py`, `preco.py` e `relato_de_preco.py`; testes em `consultora/tests/test_cmv.py`, `test_preco.py` e `test_servidor_preco.py`). O que a fatia definiu, dentro dessa decisão:

- O prato ganhou dois campos: `rendimento_confirmado` (as porções de um lote, como ela disse) e `preco_escolhido` (o preço de venda de uma porção). São as duas decisões dela nesta etapa.
- **O CMV não é guardado**, nem o preço mínimo, os cenários ou o lucro (regra 5). A tabela do contexto falava em "CMV calculado"; como na situação do prato (fatia 4), a regra 5 pesou mais. O CMV sai do cardápio percorrido na ordem, das compras e da despensa, então uma correção de preço de ingrediente, de despensa ou de rendimento refaz o custo e o lucro sem lógica de atualização.
- **A invariante ganhou a parte do preço.** Preço escolhido em prato fora do cardápio é violação (CA-15). `reavaliar` tira o preço do prato que saiu do cardápio, na mesma gravação; o rendimento confirmado fica, porque é um fato sobre a receita na cozinha dela.
- Um arquivo de estado das fatias 0 a 5 continua legível: os campos novos têm padrão vazio, e a versão do schema segue em 1.

Fatia 7 (18/12/2026): a ida e volta ficou completa, e o começar do zero existe (`consultora/cardapio/mudancas.py`, `relato_de_mudancas.py`, `recomeco.py`; testes em `consultora/tests/test_mudancas.py`, `test_recomeco.py` e `test_servidor_encerramento.py`). O que a fatia definiu, dentro dessa decisão:

- **O schema não mudou.** Nada novo é guardado: o que mudou depois de uma correção é a diferença entre dois quadros derivados, o de antes e o de depois da gravação (`mudancas.comparar`). `gravar_reavaliando` devolve essa diferença, e as tools a repassam no campo `o_que_mudou` (CA-10b, CA-22). É a regra 5 de novo: como saldo, estoque e CMV são derivados, comparar antes e depois não pede lógica de atualização.
- **Retirar um prato do cardápio é tirar a URL dele da lista `cardapio`** (`orcamento.retirar_do_cardapio`). A lista de compras, os preços confirmados e o rendimento ficam; o preço escolhido sai pela reavaliação, como na fatia 6.
- **Começar do zero é renomear o arquivo** para `estado.arquivado-<data>.json` (`estado.arquivar`), pela mesma função que preserva o arquivo ilegível da regra 3. O caminho fica livre e a leitura seguinte devolve o estado vazio. Nada é apagado (CA-23c).
- **O arquivo final do cardápio não faz parte do estado.** É um Markdown escrito por `resumir_cardapio` a partir do quadro, com gravação atômica, e pode ser refeito a qualquer momento ([ADR 0007](0007-empacotamento-e-superficie-de-tools.md)).

## Em aberto

- Nada pendente de decisão. O que falta é implementação, na ordem do [plano](../plano-de-implementacao.md).

## Como verificar

Os testes nomeados do RNF-09 para a invariante, mais:

- arquivo inexistente → estado vazio, tudo "não respondido";
- arquivo com JSON inválido → estado vazio, arquivo antigo preservado com outro nome, aviso devolvido;
- gravação que violaria a invariante → arquivo em disco continua igual ao de antes;
- `79.90000000000001` lido da planilha → `"79.90"` gravado e exibido;
- retirar um prato aceito → saldo e estoque voltam aos valores anteriores.

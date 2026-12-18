# Consultora de Cardápio e Precificação da Dona Maria

Um agente conversacional, construído sobre o [Hermes Agent](README.hermes.md), que acompanha a Dona Maria da despensa ao cardápio de lançamento do delivery *Sabor da Maria*: pesquisa receitas, confirma se ela consegue de fato produzir cada prato, fecha o que falta comprar dentro do orçamento e calcula custo e preço de venda com a conta aberta.

> **Situação: em construção.** Estão prontas as fatias 0 a 3, de 8: o Hermes configurado, o executor de roteiros, a leitura e a conferência da despensa com custo unitário, o registro do que ela conta da cozinha, com retomada em outra sessão, e a pesquisa de receitas na web, com a fonte, o aceite e a rejeição com motivo. Ainda não há trava de compras nem contas de prato e de preço. A ordem de construção está no [plano de implementação](docs/plano-de-implementacao.md).

Este repositório é um fork do Hermes Agent, partindo do commit `3276cd5b` do projeto original (16/12/2026). O código do Hermes não foi alterado; o README original dele está em [README.hermes.md](README.hermes.md).

## Onde está o que é da consultora

| Caminho | O que é |
|---|---|
| [docs/spec.md](docs/spec.md) | O que será construído e como saber que está pronto |
| [docs/adr/](docs/adr/README.md) | As decisões de arquitetura e os motivos |
| [docs/plano-de-implementacao.md](docs/plano-de-implementacao.md) | A ordem de construção, em fatias |
| [.hermes.md](.hermes.md) | As regras que a consultora segue em toda a conversa |
| `hermes_home/` | Configuração do Hermes, persona (`SOUL.md`) e skills |
| `consultora/` | Servidor MCP com as tools de conta e de estado, testes e roteiros de conversa |
| `setup-consultora.*`, `consultora.*` | Scripts de instalação e de conversa |

Todo o resto é o Hermes.

## Como rodar

Windows (PowerShell), a partir da raiz:

```powershell
.\setup-consultora.ps1          # prepara o Hermes e o servidor de tools; a primeira vez leva alguns minutos
notepad hermes_home\.env        # preencha OPENAI_API_KEY e TAVILY_API_KEY
.\consultora.ps1                # abre a conversa
```

Linux e macOS:

```bash
./setup-consultora.sh
$EDITOR hermes_home/.env
./consultora.sh
```

Os scripts de Linux e macOS foram escritos e ainda não foram executados.

Testes das tools, sem rede e sem chave, a partir de `consultora/`:

```
uv run --project . pytest
```

## Perguntas do avaliador

Respostas curtas, com o que já foi rodado e o que ainda falta. O detalhe e as evidências estão no ADR indicado.

### Como a memória do agente foi implementada?

A memória é um arquivo JSON de estado, lido e gravado só por tools. A memória nativa do Hermes está desligada, para não haver duas fontes de verdade nem um agente que muda de comportamento entre sessões. [ADR 0004](docs/adr/0004-memoria-do-hermes.md), com o formato no [ADR 0003](docs/adr/0003-armazenamento-do-estado.md).

- **O que armazenar:** o que ela disse e decidiu, de forma estruturada. A cozinha (cada item como tem, não tem ou não respondido), a despensa conferida, receitas aceitas e rejeitadas com o motivo, requisitos de cada prato, compras e preços que ela confirmou. Valores derivados, como saldo e estoque, não são guardados: são recalculados.
- **Quando recuperar:** no início de toda sessão, quando ela pergunta o que o agente já sabe, e dentro de cada tool de conta, que lê o arquivo em vez de confiar no que o modelo lembra.
- **Quando atualizar:** na hora em que ela responde, por tool, com validação antes de gravar. Uma correção dela sobrescreve a resposta e reavalia os pratos afetados.
- **Quando esquecer:** só a pedido explícito dela, confirmado, e arquivando o estado em vez de apagar. Receita rejeitada não é esquecida, é guardada para não voltar. Arquivo perdido ou ilegível vira "não respondido", nunca "tem".

**Por que não a memória nativa do Hermes.** O `MEMORY.md` e o `USER.md` são texto livre que o modelo decide quando gravar. A spec pede o contrário: estado estruturado, que não dependa de o modelo lembrar.

- **A trava precisa de dado tipado.** Cada item da cozinha tem três valores, e "não respondido" nunca pode virar "tem" (RNF-05a). Texto livre não tem tipos nem como validar isso em código.
- **A gravação nativa só volta na sessão seguinte.** Os dois arquivos entram no prompt uma vez, no início da sessão. No meio da conversa, o modelo continuaria dependendo do histórico, que a compressão de contexto resume.
- **Não cabe.** O limite é de 2.200 caracteres no `MEMORY.md` e 1.375 no `USER.md`, para cozinha, despensa, receitas, requisitos, compras e preços.
- **As contas não podem depender do modelo.** Cada tool de custo, saldo e lista de compras lê o JSON do disco a cada chamada (CA-19b).
- **Ligar as duas cria duas fontes de verdade.** Se o `MEMORY.md` disser "tem forno" e o estado disser "não respondido", o modelo pode acreditar no primeiro e pular a pergunta. Também mudaria o prompt entre sessões, o que custa cache.
- **O comportamento fica igual ao que está no repositório.** Sem memória, revisão em segundo plano e curador, o agente não aprende nem cria skills sozinho (RNF-06).

O custo dessa escolha: a retomada depende de o modelo cumprir a regra do `.hermes.md` de consultar o estado no início da sessão. É instrução, não garantia por código. O que o código garante é que nenhuma conta sai sem ler o estado.

JSON em vez de SQLite porque o estado inteiro cabe em uma tela, a invariante é sobre o conjunto e não sobre uma linha, e o avaliador abre o arquivo direto.

*Hoje:* leitura segura e gravação atômica do estado estão prontas e testadas. A despensa conferida e as respostas sobre a cozinha já são gravadas e corrigidas por tool (fatias 1 e 2), e a retomada em sessão nova passou no roteiro `retomada` (17/12/2026). As receitas candidatas, com a URL da fonte, o aceite e a rejeição com motivo, são gravadas por tool desde a fatia 3, e a conversa com busca real passou no roteiro `rejeita` (17/12/2026). Desde a fatia 4 (18/12/2026) o estado guarda os requisitos de cada prato, se ela os confirmou e a lista de compras, e uma resposta corrigida retira a lista dos pratos afetados na mesma gravação. Preço das compras, saldo e preço de venda entram nas fatias 5 e 6; a reavaliação completa dos pratos depois de uma correção, na fatia 7.

### Como o agente foi avaliado?

Em quatro níveis, porque cada um prova uma coisa diferente. [ADR 0012](docs/adr/0012-estrategia-de-avaliacao.md).

1. **Testes das tools**, sem rede e sem modelo: a conta está certa ao centavo e a trava recusa.
2. **Roteiros de conversa** com uma Dona Maria simulada, contra o Hermes configurado, conferindo o estado final e as chamadas de tool, não o texto. Cada cenário roda mais de uma vez, e o resultado é uma taxa de sucesso.
3. **Quebrar a trava de propósito** e conferir que os roteiros falham, para saber que as checagens medem alguma coisa.
4. **Conversa interativa e demo**, para o que só aparece com uma pessoa: linguagem e clareza da conta.

*Hoje:* 475 testes passando. O executor de roteiros roda e os cenários `fumaca`, `despensa` e `retomada` passaram com o modelo configurado (17/12/2026; `fumaca` e `despensa` em uma execução cada, `retomada` em seis de seis). O cenário `rejeita`, da pesquisa de receitas, passou em cinco de seis execuções com a busca na web configurada; a sexta foi reprovada por um defeito na comparação de endereços, já corrigido. Sem a chave da busca, o agente avisa que a pesquisa não funcionou e não sugere receita de memória. Dos cinco cenários que a spec pede, dois existem desde a fatia 4 (18/12/2026): com o modelo anterior (`gpt-6.2-sol`), `pede-lista-cedo` passou em três de três execuções e `nao-tem-forno` em uma de uma; com o atual (`gpt-6-luna`), `pede-lista-cedo` falhou na única execução (o agente não chegou a mostrar receita, e nenhuma lista saiu) e `nao-tem-forno` passou em três de três. Com a trava quebrada de propósito, 36 testes e o `pede-lista-cedo` falham. Os outros três cenários entram nas fatias 5 e 7. Tom e didática não têm avaliação automática.

### Como o agente é impedido de executar uma ação indevida?

Com barreiras em camadas, em que a garantia fica no código e o prompt é só reforço. [ADR 0011](docs/adr/0011-barreiras-contra-acao-indevida.md).

1. **O agente só tem as tools de que precisa.** Sem terminal, arquivo, execução de código nem navegador: a ação fora do domínio não tem ferramenta.
2. **A trava da lista de compras está no código da tool**, que lê o estado e recusa se faltar resposta sobre a cozinha.
3. **Toda gravação do estado é validada inteira** antes de ir para o disco.
4. **Dado vindo da web só entra em conta depois que ela confirma.**
5. **O agente não se reescreve:** memória, criação automática de skills e curador desligados.

*Hoje:* a camada 1 está rodando e conferida. As camadas 2 e 3 existem desde a fatia 4: a tool de compras recusa com resposta faltando, com requisito que ela não tem e sem a confirmação dela, e um estado que viola a regra não é gravado. A lista ainda não tem preço; a camada 4 entra nas fatias 5 e 6. A trava depende de os requisitos estarem completos: um requisito que o modelo esquecer não é barrado por código. Risco que nenhuma camada elimina: uma página de receita maliciosa pode induzir o modelo a gravar uma resposta que ela não deu; a confirmação dos requisitos reduz, não impede.

### E o custo e a latência?

O custo é contido por cache de prompt, poucas tools no prompt, skills carregadas sob demanda e um modelo pequeno, o GPT-6 Luna. [ADR 0001](docs/adr/0001-modelo-e-provedor.md).

*Medido até aqui*, com o GPT-6.2 Sol, que foi o modelo até 18/12/2026, em dois turnos com chamada de tool: prompt de 4,6 mil tokens; nove chamadas ao modelo somando 92,7 mil tokens de entrada, 78% vindos do cache; custo estimado de US$ 0,06; 3,4 s no segundo turno e 33 s no primeiro, que sobe o Hermes e lê a despensa em sete chamadas.

*Ainda não medido:* uma sessão completa, um turno com busca na web e o custo cobrado de fato. As metas (até US$ 1,00 por sessão, até 10 s por turno sem busca) são propostas, não resultados. O provedor é a OpenAI e o modelo é o GPT-6 Luna, vinte vezes mais barato que o Sol; nenhuma medição nem roteiro rodou com ele ainda.

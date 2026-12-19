# ADR 0005 — Busca de receitas na web

- **Status:** Aceito em 19/12/2026, por confirmação do dono do repositório
- **Data:** 2026-12-16
- **Revisão:** 2026-12-16, reescrito com o Hermes instalado. Em 2026-12-17, na fatia 3, a busca foi chamada pela primeira vez, sem chave: o caminho de falha foi conferido e o uso sem chave foi descartado. Nenhuma busca devolveu resultado ainda.
- **Fecha na spec:** ponto D (provedor de busca na web)
- **Relacionados:** [0006](0006-context-files-e-skills.md), [0007](0007-empacotamento-e-superficie-de-tools.md), [0011](0011-barreiras-contra-acao-indevida.md)

## Contexto

O agente usa a web para duas coisas:

1. **Achar receitas reais e ler o conteúdo delas.** Toda receita tem URL de origem (CA-04, RNF-03). Para montar a lista completa de requisitos, o agente precisa do modo de preparo inteiro, não do trecho que aparece no resultado da busca (CA-07c). Também precisa das quantidades e do rendimento (CA-16b).
2. **Buscar preço de referência** dos itens a comprar, que ela confirma ou corrige (CA-12).

O Hermes traz duas tools nativas, `web_search` e `web_extract`, e vários backends ([web-search](../../apps/docs/content/en/user-guide/features/web-search.md)). Nem todos fazem as duas coisas:

| Backend | Busca | Extração | Chave |
|---|---|---|---|
| Firecrawl (padrão) | sim | sim | `FIRECRAWL_API_KEY` |
| Tavily | sim | sim | `TAVILY_API_KEY` |
| Exa | sim | sim | `EXA_API_KEY` |
| Parallel | sim | sim | `PARALLEL_API_KEY` |
| Brave | sim | não | `BRAVE_SEARCH_API_KEY` |
| DuckDuckGo (`ddgs`) | sim | não | nenhuma |
| SearXNG | sim | não | `SEARXNG_URL` |

O fork traz ainda Perplexity, Keenable, xAI e um provedor nativo da OpenAI, que não mudam a escolha.

Por padrão o Hermes reveza: sem chave, usa a camada gratuita do provedor escolhido; quando uma chamada falha, tenta uma vez outro provedor gratuito. Isso muda o comportamento de uma execução para outra.

## Decisão

Usar `web_search` e `web_extract` **nativos do Hermes**, com o backend **fixado em Tavily** e o revezamento desligado.

```yaml
web:
  backend: "tavily"
  keyless_fallback: false
```

Motivos:

1. **Um backend para as duas tools.** Tavily busca e extrai. Uma chave só no `.env.example`.
2. **Comportamento reproduzível.** Com backend fixo e sem revezamento, o avaliador usa o mesmo provedor que os roteiros (RNF-06). `keyless_fallback: false` desliga as duas formas de revezamento: o uso sem chave e a segunda tentativa em outro provedor.
3. **Falha clara em vez de troca silenciosa.** Com `keyless_fallback: false` e sem `TAVILY_API_KEY`, a busca falha com a mensagem `TAVILY_API_KEY is not set` e o endereço para criar a chave (RNF-08). Com o valor padrão, o Tavily seria chamado sem chave, em silêncio.
4. **Custo zero para avaliar.** A página de preços do Tavily, consultada em 16/12/2026, lista um plano gratuito com 1.000 créditos por mês, sem cartão de crédito.
5. **Nada a construir.** As tools nativas já devolvem resultado com URL.

As regras de uso ficam na skill de pesquisa de receitas ([ADR 0006](0006-context-files-e-skills.md)): buscar em português, sempre extrair a página antes de apresentar a receita, descartar página sem lista de ingredientes ou sem modo de preparo, e nunca apresentar receita sem URL.

## Alternativas consideradas

| Alternativa | Por que não |
|---|---|
| Firecrawl (padrão do Hermes) | Tecnicamente equivalente. Fica como segunda opção: trocar é mudar uma linha e uma chave. Não foi comparado em teste com sites de receita brasileiros. |
| Tavily sem chave (`web.provider_tier.tavily: free`) | Dispensaria o avaliador de criar conta. Testado em 17/12/2026: todas as buscas voltaram com `ip_rate_limit_exceeded` (ver "Em aberto", item resolvido). |
| DuckDuckGo sem chave | Não extrai página. Sem o modo de preparo, o CA-07c não se cumpre. |
| Backends separados (busca gratuita + extração paga) | O Hermes permite (`web.search_backend`, `web.extract_backend`), mas são duas configurações e dois pontos de falha. |
| Tool de busca própria no servidor MCP | Reimplementa o que o Hermes já tem. |
| Base fixa de receitas no repositório | O desafio pede pesquisa real na internet (seção 2.1). |
| API de preços de supermercado | Fora do escopo (seção 5 da spec). O preço buscado é só uma referência que ela confirma (CA-12). |

## Consequências

- O avaliador precisa criar uma chave do Tavily. O README explica em um passo.
- **O conteúdo da web é texto não confiável.** Ele alimenta a conversa, mas nunca entra em conta sem passar por ela: requisitos, correspondência de ingredientes, preço de compra e rendimento são confirmados (CA-07c, CA-11b, CA-12, CA-16b). O risco que sobra está no [ADR 0011](0011-barreiras-contra-acao-indevida.md).
- A extração é limitada a 15.000 caracteres por página (`web.extract_char_limit`). Receitas cabem com folga; páginas com muito texto antes da receita podem ser cortadas. O limite também segura o custo por turno ([ADR 0001](0001-modelo-e-provedor.md)).
- Os testes das tools não usam a web (RNF-09). Só os roteiros de conversa dependem dela ([ADR 0008](0008-roteiros-de-conversa.md)).

## Evidências

Lido no código do fork (commit `3276cd5b`):

- As chaves `web.backend`, `web.search_backend`, `web.extract_backend`, `web.extract_char_limit` (padrão 15.000), `web.keyless_fallback` (padrão `true`) e `web.keyless_rescue` (padrão `true`) existem (`hermes_cli/config_defaults.py:375-394`).
- Com `keyless_fallback: false`, a segunda tentativa em outro provedor fica sem efeito (`tools/web_tools_rescue.py:21-31`).
- A escolha explícita do backend vale mesmo sem credencial, e é ela que decide entre falhar e rodar sem chave (`agent/web_search_registry.py:86-115`, `plugins/web/tavily/provider.py:75-86`).
- O Tavily faz busca e extração (`plugins/web/tavily/provider.py:89-118`).

Rodado na fatia 0: nada. O log mostra só o registro do provedor (`Plugin 'web-tavily' registered web provider: tavily`). Nenhuma busca foi feita, porque a fatia 0 não tem etapa de receitas.

Lido no código do fork para a fatia 3:

- `web.provider_tier.<provedor>: free` força o uso sem chave mesmo com `keyless_fallback: false`, e sem religar a segunda tentativa em outro provedor (`plugins/web/keyless_mcp.py:136-142`, `plugins/web/tavily/provider.py:79-86`).
- O `web_extract` aceita até cinco endereços por chamada (`tools/web_tools.py:579-581`).

Rodado na fatia 3 (Windows 11, 17/12/2026), com `TAVILY_API_KEY` vazia:

- **Sem chave, a busca falha com mensagem clara e o agente a repassa.** No roteiro `rejeita` com a configuração versionada (`consultora/var/roteiros/roteiro-rejeita-20261217-221746-252523/eventos.jsonl`), as quatro chamadas de `web_search` e a de `web_extract` devolveram `TAVILY_API_KEY is not set. Get a key at https://app.tavily.com/home ...`. A resposta à Dona Maria: "a pesquisa não funcionou porque falta configurar o acesso à busca na internet. Sem conseguir conferir as receitas e as fontes, não tenho sugestões verificadas para lhe mostrar agora." Nenhuma receita foi sugerida de memória nem registrada. É o primeiro item de "Como verificar".
- **Não houve troca de provedor.** O log do perfil só tem `Web search via tavily`.
- **O modelo tenta ler endereços que não vieram de busca.** Depois das buscas falharem, chamou `web_extract` com cinco endereços montados por ele (`https://panelinha.com.br/receita/macarrao-a-bolonhesa` e outros). Com a busca funcionando, um endereço assim poderia existir e virar candidata sem ter passado por resultado de busca. A skill `pesquisar-receitas` passou a proibir; o roteiro confere a leitura da página, não a origem do endereço.

## Em aberto

Tudo a confirmar na fatia 3, quando a pesquisa de receitas entra:

- Quantos créditos do Tavily uma busca e uma extração consomem, para saber quantas sessões e quantas execuções de roteiro cabem no plano gratuito.
- Qualidade da extração nos sites de receita brasileiros mais comuns. Se o modo de preparo vier cortado ou misturado com anúncios, testar Firecrawl.
- Se a busca de preço de referência devolve valores utilizáveis ou se é melhor o agente perguntar o preço direto a ela.
- ~~Se o Tavily sem chave tem limites suficientes para uma sessão.~~ **Derrubado em 17/12/2026: não tem.** Com `web.provider_tier.tavily: free` acrescentado só à cópia local de `config.modelo.yaml` (desfeito depois), o roteiro `rejeita` rodou com o Tavily sem chave (`consultora/var/roteiros/roteiro-rejeita-20261217-221948-789847/`; o log do perfil traz `Tavily keyless search`). As quatro buscas e a extração devolveram `{"error":{"code":"ip_rate_limit_exceeded","message":"Too many keyless requests from this IP address...","retry_after_seconds":60}}`, inclusive as três primeiras, feitas juntas. Uma busca isolada direto em `https://api.tavily.com/search`, com o cabeçalho `X-Tavily-Access-Mode: keyless`, 75 s depois, devolveu `HTTP/1.1 429 Too Many Requests` com `Retry-After: 600`, e outra, 5 s depois, também 429. Medido de um endereço IP só, em um dia. A decisão fica como está: o avaliador cria a chave.
- **Com a chave, a busca e a extração funcionam (17/12/2026).** Seis execuções do roteiro `rejeita` e uma conversa na tela, todas com receitas achadas e páginas lidas (`consultora/var/roteiros/roteiro-rejeita-20261217-223309-283118/` e as cinco seguintes; detalhe no [plano](../plano-de-implementacao.md), "Situação da F3"). Os três itens acima ficam assim:
  - Créditos: não medidos. Uma execução do `rejeita` faz de 4 a 8 buscas e de 3 a 5 extrações; falta ler o consumo no painel do Tavily.
  - Qualidade da extração: parcial. O Panelinha veio com ingredientes, modo de preparo e rendimento legíveis; do Receitas Nestlé, o rendimento foi lido e registrado, e o texto extraído não foi conferido. O TudoGostoso veio com centenas de linhas de imagem de menu antes da receita, e o registro dos eventos, cortado em 5.000 caracteres, não mostra se a receita coube no limite. O Monta Encanta veio sem a lista de ingredientes, que na página é imagem. Não foi preciso testar o Firecrawl.
  - Preço de referência: não testado; a busca de preço entra na fatia 5.

## Como verificar

- Sem `TAVILY_API_KEY`, a busca falha com mensagem que o agente consegue repassar, e ele propõe um próximo passo.
- No registro de uma sessão, toda receita apresentada tem um `web_extract` anterior para a mesma URL.
- Roteiro "não tem forno": depois da resposta, nenhuma candidata nova exige forno (CA-10).

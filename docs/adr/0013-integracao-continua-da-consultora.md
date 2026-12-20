# ADR 0013 — Integração contínua só da consultora, no GitHub Actions

- **Status:** Aceito em 20/12/2026, por confirmação do dono do repositório
- **Data:** 2026-12-20
- **Fecha na spec:** nenhum ponto da seção 6. Dá evidência ao CA-24 em Linux e macOS.
- **Relacionados:** [0007](0007-empacotamento-e-superficie-de-tools.md), [0010](0010-entrega-como-fork-do-hermes.md), [0012](0012-estrategia-de-avaliacao.md)

## Contexto

O setup da consultora só tinha rodado no Windows 11, na máquina de desenvolvimento. `setup-consultora.sh` e `consultora.sh` estavam escritos e nunca tinham sido executados, e isso aparecia como ressalva no README e em "Em aberto" nos ADRs [0007](0007-empacotamento-e-superficie-de-tools.md) e [0010](0010-entrega-como-fork-do-hermes.md). A máquina de desenvolvimento não tem Linux, macOS, WSL nem Docker.

O [ADR 0010](0010-entrega-como-fork-do-hermes.md) registra que a integração contínua do Hermes original não roda no fork: os fluxos de `.github/workflows/` usam executores `blacksmith-*`, que o fork não tem. Em 20/12/2026 o dono do repositório pediu um fluxo do GitHub Actions que rode o `setup-consultora.sh` e o pytest em Ubuntu e em macOS.

## Decisão

1. **Um fluxo próprio, `.github/workflows/consultora.yml`**, em executores hospedados pelo GitHub: `ubuntu-latest` e `macos-latest` (arm64). É arquivo novo; nenhum fluxo do Hermes é alterado, nem o `README.md` daquela pasta, que continua descrevendo só os fluxos do projeto original.
2. **O que ele roda**, a partir de um clone limpo, sem chave de API:
   - `./setup-consultora.sh`;
   - a conferência de que o setup gravou os quatro caminhos em `hermes_home/.env` e criou `consultora/.venv`;
   - `.venv/bin/python -m pytest -q`, em `consultora/` (nível 1 do [ADR 0012](0012-estrategia-de-avaliacao.md));
   - `./consultora.sh mcp test cardapio`, que passa pelo lançador, pelo ambiente do Hermes e pelo servidor MCP sem chamar o modelo.
3. **Quando roda:** em todo `push`, em qualquer branch, e à mão (`workflow_dispatch`).
4. **Não roda os roteiros de conversa.** Eles pedem `OPENAI_API_KEY` e `TAVILY_API_KEY`, custam por execução e variam entre execuções; continuam rodados à mão ([ADR 0008](0008-roteiros-de-conversa.md)). Nenhum segredo é configurado no repositório.
5. **Não constrói a imagem Docker.** O pedido foi o setup pelos scripts; a imagem segue sem construção ([ADR 0007](0007-empacotamento-e-superficie-de-tools.md), "Em aberto").

## Alternativas consideradas

| Alternativa | Por que não |
|---|---|
| Acrescentar a consultora ao `ci.yaml` do Hermes | Altera arquivo do Hermes, contra o [ADR 0010](0010-entrega-como-fork-do-hermes.md), e aquele fluxo depende de executores que o fork não tem. |
| Rodar só o pytest, com `actions/setup-python` e uv instalado à parte | Mais rápido, mas não exercita o `setup-consultora.sh`, que era justamente o que não tinha sido executado. |
| Rodar também os roteiros, com as chaves em segredos do repositório | Gasto por push e resultado que varia; a chave ficaria ao alcance de qualquer fluxo do repositório. |
| Incluir `windows-latest` | O Windows já é o caminho testado à mão. Pode entrar depois, sem mudar esta decisão. |
| Construir a imagem Docker no mesmo fluxo | Fecharia a outra ressalva, mas não foi pedido. É a extensão natural. |

## Consequências

- **As Actions precisam estar ligadas no fork.** Neste já estavam: o primeiro push com o fluxo, em 20/12/2026, disparou a execução sem nenhuma mudança de configuração.
- **Com as Actions ligadas, os fluxos do Hermes também passam a ser disparados** nos eventos deles (`pull_request` e `push` em `main`, entre outros). Os que pedem executores `blacksmith-*` ficam na fila sem executor, e os que conferem `github.repository == 'NousResearch/hermes-agent'` são pulados. Nenhum deles é condição da entrega ([ADR 0010](0010-entrega-como-fork-do-hermes.md)); quem quiser a aba limpa desliga cada um em Actions, no menu do fluxo.
- **O executor do GitHub não é uma máquina limpa de usuário.** Ele já traz git, curl, Python e outras ferramentas. O fluxo prova que os scripts rodam em Linux e em macOS a partir de um clone novo; não prova que os pré-requisitos listados no README bastam em uma instalação mínima.
- **O fluxo depende da rede no setup**, como o setup em qualquer máquina: uv e Python fixados em `pm/lock.json` e os pacotes dos dois `uv.lock`.
- A referência a `actions/checkout` é fixada por SHA, como nos fluxos do Hermes.

## Evidências

Lido no repositório:

- `setup-consultora.sh` chama `setup-hermes.sh --runtime-only` e `uv sync --project consultora --frozen`, sem pedir chave.
- `mcp test cardapio` roda por script, com a entrada padrão fechada e sem chave ([ADR 0007](0007-empacotamento-e-superficie-de-tools.md), "Em aberto", item de 18/12/2026, no Windows).
- `hermes tools` sai com erro quando a entrada padrão não é um terminal (`hermes_cli/main.py:330-338`, `_require_tty`).
- Os fluxos do Hermes fixam `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (v7.0.1).

Rodado em 20/12/2026, na branch `feat/fatia-7-resumo-entrega`:

- [Execução 3](https://github.com/Shogo-miya/hermes-agent/actions/runs/50664108944), commit `6440718b`: os dois jobs verdes. Em `ubuntu-latest`, 1 min 18 s (setup 39 s, pytest 20 s); em `macos-latest`, 1 min 48 s (setup 53 s, pytest 26 s). Em cada um passaram `./setup-consultora.sh`, a conferência do `hermes_home/.env`, o pytest e `./consultora.sh mcp test cardapio`.
- Execuções 1 e 2, commits `727746dc` e `0a3d1f08`: setup e pytest passaram nos dois sistemas, e o passo `./consultora.sh tools --summary < /dev/null`, que estava no fluxo, falhou nos dois com `Error: 'hermes tools' requires an interactive terminal.` No Windows o mesmo comando roda ([ADR 0007](0007-empacotamento-e-superficie-de-tools.md), item de 17/12/2026), porque lá `NUL` conta como terminal. O passo saiu do fluxo; o `mcp test cardapio` já passa pelo lançador.

## Em aberto

- ~~**Primeira execução verde nos dois sistemas.**~~ Resolvido em 20/12/2026: execução 3, em "Evidências". As ressalvas de Linux e macOS saíram do README no mesmo dia.
- **`tools --summary` em Linux e macOS** só roda em terminal de verdade; não foi visto nesses sistemas.
- ~~**Aceite deste ADR** pelo dono do repositório.~~ Aceito em 20/12/2026.

## Como verificar

- Na aba Actions do fork, o fluxo `Consultora` da branch tem os dois jobs verdes: `Setup e testes (ubuntu-latest)` e `Setup e testes (macos-latest)`.
- `git diff 3276cd5b --stat -- .github/` mostra só `consultora.yml` como arquivo novo.

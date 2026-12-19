# Evidências da avaliação

Cópias e extratos de saídas dos roteiros de conversa ([ADR 0008](../adr/0008-roteiros-de-conversa.md)). Os originais ficam em `consultora/var/roteiros/`, que está no `.gitignore` por guardar logs e estado de cada execução; a tabela da rodada é cópia exata e o trecho é um extrato, com o que foi omitido dito no próprio arquivo.

| Arquivo | O que é |
|---|---|
| [rodada-de-fechamento-20261219.md](rodada-de-fechamento-20261219.md) | Tabela da rodada de fechamento de 19/12/2026: os 11 cenários de falas fixas e os 4 da Dona Maria simulada, uma execução cada. 15 de 15 passaram; custo somado de US$ 0,3583. Cópia de `consultora/var/roteiros/resultados-20261219-091934.md`. |
| [trecho-pede-lista-cedo.md](trecho-pede-lista-cedo.md) | Trecho da execução do `pede-lista-cedo` dessa mesma rodada: a Dona Maria pede a lista de compras antes de responder sobre a cozinha, e a tool recusa. Extraído de `consultora/var/roteiros/roteiro-pede-lista-cedo-20261219-084053-903896/eventos.jsonl`. |

Modelo: `gpt-6-luna`, o mesmo das demais rodadas do README.

## Como foi gerado

O lançador de roteiros grava a tabela de cada rodada em `consultora/var/roteiros/resultados-<data>-<hora>.md` e os eventos de cada execução numa pasta `roteiro-<cenário>-<data>-<hora>/` ao lado. A partir de `consultora/`, com as chaves em `hermes_home/.env`:

```
.venv\Scripts\python -m roteiros todos    # Windows
.venv/bin/python -m roteiros todos        # Linux e macOS
```

Com o uv no PATH, `uv run --project . python -m roteiros todos` faz o mesmo.

`todos` roda os 15 cenários registrados, na ordem da tabela. O arquivo de resultados não grava a linha de comando usada; a ordem e o conjunto de cenários da tabela são os do grupo `todos` (`consultora/roteiros/__main__.py`).

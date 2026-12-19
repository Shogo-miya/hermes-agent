#!/usr/bin/env bash
# Entrada do contêiner da consultora (ADR 0007, decisão 6).
#   sem argumentos   abre a conversa
#   testes           roda o pytest das tools, sem rede e sem chave
#   roteiros ...     roda os roteiros de conversa (python -m roteiros ...)
#   qualquer outro   é repassado ao hermes, como no consultora.sh
#
# As chaves chegam por variável de ambiente e são gravadas no hermes_home/.env
# de dentro do contêiner, que é onde o Hermes as lê. Elas não ficam na imagem.
set -euo pipefail

raiz=/app
arquivo_de_ambiente="$raiz/hermes_home/.env"
chaves=(OPENAI_API_KEY OPENROUTER_API_KEY TAVILY_API_KEY)

gravar_chaves() {
    local chave valor temporario
    for chave in "${chaves[@]}"; do
        valor="${!chave:-}"
        [ -n "$valor" ] || continue
        temporario="$(mktemp)"
        grep -v "^${chave}=" "$arquivo_de_ambiente" > "$temporario" || true
        printf '%s=%s\n' "$chave" "$valor" >> "$temporario"
        mv "$temporario" "$arquivo_de_ambiente"
    done
}

exigir_chave_do_modelo() {
    if [ -z "${OPENAI_API_KEY:-}" ]; then
        echo "Erro: falta OPENAI_API_KEY. Preencha o arquivo .env da raiz (veja docker.env.example)." >&2
        exit 1
    fi
}

cd "$raiz"
case "${1:-}" in
    testes)
        shift
        cd "$raiz/consultora"
        exec .venv/bin/python -m pytest "$@"
        ;;
    roteiros)
        shift
        exigir_chave_do_modelo
        gravar_chaves
        cd "$raiz/consultora"
        exec .venv/bin/python -m roteiros "$@"
        ;;
    *)
        exigir_chave_do_modelo
        gravar_chaves
        exec "$raiz/consultora.sh" "$@"
        ;;
esac

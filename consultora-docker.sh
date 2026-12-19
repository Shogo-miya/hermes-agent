#!/usr/bin/env bash
# Sobe a Consultora de Cardápio em Docker com um comando, em Linux ou macOS
# (ADR 0007, decisão 6). Da raiz do repositório:
#
#   ./consultora-docker.sh             confere o Docker, prepara o .env, constrói a imagem e abre a conversa
#   ./consultora-docker.sh testes      constrói a imagem e roda os testes das tools, sem chave
#   ./consultora-docker.sh roteiros …  roda os roteiros de conversa
#
# Qualquer outro argumento é repassado à entrada do contêiner (consultora/docker/entrada.sh).
# O script não instala o Docker: se faltar, diz como instalar e para.
set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
arquivo_compose="$raiz/docker-compose.consultora.yml"
arquivo_env="$raiz/.env"
modelo_env="$raiz/docker.env.example"
pasta_estado="$raiz/consultora/var/docker"

falhar() {
    echo "Erro: $*" >&2
    exit 1
}

como_instalar_docker() {
    case "$(uname -s)" in
        Darwin) echo "No macOS, instale o Docker Desktop (https://docs.docker.com/desktop/setup/install/mac-install/ ou 'brew install --cask docker') e abra o app uma vez." ;;
        Linux) echo "No Linux, instale o Docker Engine com o plugin compose (https://docs.docker.com/engine/install/)." ;;
        *) echo "Este script é para Linux e macOS; no Windows, siga o README." ;;
    esac
}

conferir_docker() {
    command -v docker >/dev/null 2>&1 \
        || falhar "Docker não encontrado. $(como_instalar_docker)"
    docker compose version >/dev/null 2>&1 \
        || falhar "Falta o 'docker compose' (plugin v2). $(como_instalar_docker)"
    docker info >/dev/null 2>&1 \
        || falhar "O Docker está instalado mas não respondeu. No macOS, abra o Docker Desktop; no Linux, inicie o serviço ('sudo systemctl start docker') e confira se seu usuário está no grupo docker."
}

valor_no_env() {
    grep -E "^$1=" "$arquivo_env" | tail -n 1 | cut -d= -f2- || true
}

gravar_no_env() {
    local chave="$1" valor="$2" temporario
    temporario="$(mktemp)"
    grep -v -E "^$chave=" "$arquivo_env" > "$temporario" || true
    printf '%s=%s\n' "$chave" "$valor" >> "$temporario"
    mv "$temporario" "$arquivo_env"
    chmod 600 "$arquivo_env"
}

# Ordem de onde a chave vem: o .env da raiz, a variável já exportada no shell,
# e por último a pergunta no terminal. A digitação não aparece na tela.
garantir_chave() {
    local chave="$1" obrigatoria="$2" descricao="$3" valor
    [ -n "$(valor_no_env "$chave")" ] && return 0

    valor="${!chave:-}"
    if [ -z "$valor" ] && [ -t 0 ]; then
        if [ "$obrigatoria" = sim ]; then
            read -r -s -p "$chave ($descricao): " valor
        else
            read -r -s -p "$chave ($descricao; Enter para pular): " valor
        fi
        echo
    fi

    if [ -z "$valor" ]; then
        [ "$obrigatoria" = sim ] && falhar "falta $chave. Preencha no arquivo .env da raiz e rode de novo."
        return 0
    fi
    gravar_no_env "$chave" "$valor"
}

preparar_env() {
    if [ ! -f "$arquivo_env" ]; then
        cp "$modelo_env" "$arquivo_env"
        chmod 600 "$arquivo_env"
        echo "Criei o .env a partir do docker.env.example."
    fi
    garantir_chave OPENAI_API_KEY sim "o modelo, obrigatória"
    garantir_chave TAVILY_API_KEY nao "a busca de receitas; sem ela a consultora não pesquisa receitas"
    garantir_chave OPENROUTER_API_KEY nao "fallback do modelo, opcional"
}

main() {
    cd "$raiz"
    conferir_docker

    # Os testes não precisam de chave; a conversa e os roteiros precisam.
    [ "${1:-}" = testes ] || preparar_env

    # A pasta do estado é criada aqui para que, no Linux, não nasça do Docker como root.
    mkdir -p "$pasta_estado"

    echo "Construindo a imagem (a primeira vez leva alguns minutos)..."
    docker compose -f "$arquivo_compose" build
    exec docker compose -f "$arquivo_compose" run --rm consultora "$@"
}

main "$@"

# Imagem da Consultora de Cardápio (ADR 0007, decisão 6).
# Roda, em Linux, o mesmo setup-consultora.sh que o README manda rodar à mão,
# e abre a conversa pelo mesmo consultora.sh. Não usa o Dockerfile do Hermes.
#
# Construir e conversar, da raiz do repositório:
#   docker compose -f docker-compose.consultora.yml run --rm consultora
FROM debian:bookworm-slim

ENV LANG=C.UTF-8 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HERMES_RUNTIME_DIR=/opt/consultora-runtime

# O que o setup do Hermes usa antes de ter Python: bash, curl, tar, awk e sha256sum.
RUN apt-get update && \
    apt-get install -y --no-install-recommends bash ca-certificates curl git gawk tar gzip unzip xz-utils && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . /app

# Um clone feito no Windows pode trazer os scripts com CRLF; o bash do contêiner não aceita.
RUN sed -i 's/\r$//' setup-consultora.sh consultora.sh setup-hermes.sh consultora/docker/entrada.sh && \
    chmod +x setup-consultora.sh consultora.sh setup-hermes.sh consultora/docker/entrada.sh && \
    ./setup-consultora.sh

ENTRYPOINT ["/app/consultora/docker/entrada.sh"]

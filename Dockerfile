FROM python:3.12-slim

LABEL org.opencontainers.image.title="siconfi-mcp" \
      org.opencontainers.image.description="Servidor MCP para as finanças de estados e municípios do SICONFI, em linguagem cidadã" \
      org.opencontainers.image.source="https://github.com/gersonfreire/siconfi-mcp" \
      org.opencontainers.image.licenses="MIT"

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . \
 && useradd --create-home --uid 10001 appuser
USER appuser

# Servidor stdio: rode com -i, sem -p. Sem chave nem cadastro: a API de
# dados abertos do SICONFI é consultada ao vivo, sem base local.
CMD ["siconfi-mcp"]

# Imagem de producao do backend DetoNOTE (API + portal web + backoffice).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencias primeiro: aproveita o cache de camadas do Docker.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Codigo da aplicacao.
COPY . .

# Roda sem privilegios. As pastas dos volumes nomeados (capas dos jogos, anexos
# de suporte e APK publicado pelo backoffice) sao criadas aqui para que os
# volumes herdem as permissoes do usuario sem privilegios (uid 1000) no primeiro
# uso, permitindo escrita/leitura sem ajuste manual no host.
RUN useradd --create-home --uid 1000 detonote \
    && mkdir -p app/static/img/games app/static/img/support app/static/downloads \
    && chown -R detonote:detonote /app
USER detonote

EXPOSE 8000

# Sem `curl` na imagem: o proprio Python faz a checagem.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]

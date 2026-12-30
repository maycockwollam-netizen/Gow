FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

COPY . /opt/gow
RUN pip install --no-cache-dir "/opt/gow[server,llm,tokens]"

RUN useradd --create-home --shell /bin/bash gow \
    && mkdir -p /workspace \
    && chown -R gow:gow /workspace /opt/gow

USER gow
WORKDIR /workspace
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

ENTRYPOINT ["gow-server", "--host", "0.0.0.0", "--port", "8000", "--workspace", "/workspace"]

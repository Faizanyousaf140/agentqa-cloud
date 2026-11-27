FROM node:22-bookworm-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers \
    QA_NODE_MODULES=/opt/frontend/node_modules QA_RUNNER_BIND=0.0.0.0 HOME=/tmp

RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv \
    && python3 -m venv /opt/qa && /opt/qa/bin/pip install --no-cache-dir pytest==9.2.0 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund \
    && ./node_modules/.bin/playwright install --with-deps chromium \
    && chmod -R a+rX /opt/browsers \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/runner
COPY backend/apps/executions/catalog.json /opt/backend/apps/executions/catalog.json
COPY runner/demo.py runner/server.py runner/checks_api.py runner/browser.config.cjs runner/checks.browser.cjs ./
USER node
EXPOSE 8090
CMD ["/opt/qa/bin/python", "server.py"]

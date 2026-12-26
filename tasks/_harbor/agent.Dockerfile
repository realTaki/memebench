# Build one harness layer once for the whole batch. The common runtime does not
# preload unrelated CLIs. All images are local-only and credentials/data mount
# at runtime.
FROM node:22.22.1-bookworm-slim@sha256:4f77a690f2f8946ab16fe1e791a3ac0667ae1c3575c3e4d0d4589e9ed5bfaf3d AS node
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS common
RUN pip install --no-cache-dir mcp==1.30.0 pyarrow==26.0.1 Pillow \
    numpy==2.5.5 pandas==3.1.2 scikit-learn==1.8.0
ARG AGENT_UID=1000
ARG AGENT_GID=1000
RUN groupadd -o -g "$AGENT_GID" agent && useradd -o -u "$AGENT_UID" -g agent -m agent \
 && mkdir -p /work /home/agent/.pi/agent /home/agent/.codex \
 && chown -R agent:agent /work /home/agent
ENV PYTHON=/usr/local/bin/python3 PYTHONPATH=/opt/memebench PYTHONDONTWRITEBYTECODE=1
WORKDIR /opt/memebench

FROM common AS oracle
COPY --chown=agent:agent . .
WORKDIR /work

FROM common AS node-runtime
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm
COPY package.json package-lock.json ./

# Simple and Pi use the same pinned Pi SDK transport; no Codex CLI here.
FROM node-runtime AS pi-deps
RUN npm pkg delete dependencies.@openai/codex-sdk \
 && npm ci --omit=dev --no-audit --no-fund
FROM pi-deps AS luna-simple
LABEL org.memebench.harness=simple-agent
# Preserve the actual qualified Simple native environment across rebuilds.
RUN pip install --no-cache-dir --no-deps python-dotenv==1.2.4 rpds-py==2026.9.1 sse-starlette==4.0.1 \
 && pip check
COPY --chown=agent:agent . .
WORKDIR /work

FROM pi-deps AS luna-pi
LABEL org.memebench.harness=pi-agent-session
# Preserve the actual qualified Pi native environment across rebuilds.
RUN pip install --no-cache-dir --no-deps python-dotenv==1.2.4 rpds-py==2026.9.1 sse-starlette==4.0.1 \
 && pip check
COPY --chown=agent:agent . .
WORKDIR /work

FROM node-runtime AS luna-codex
LABEL org.memebench.harness=codex-sdk
RUN npm pkg delete dependencies.@earendil-works/pi-ai dependencies.@earendil-works/pi-coding-agent \
 && npm ci --omit=dev --no-audit --no-fund \
 && ln -s /usr/local/bin/python3 /usr/bin/python3 \
 && apt-get update && apt-get install -y --no-install-recommends bubblewrap git ca-certificates \
 && rm -rf /var/lib/apt/lists/*
# Keep the Codex participant's transitive MCP support packages reproducible
# across rebuilds of the pinned native environment.
RUN pip install --no-cache-dir --no-deps python-dotenv==1.2.4 rpds-py==2026.9.1 sse-starlette==4.0.1 \
 && pip check
COPY --chown=agent:agent . .
WORKDIR /work

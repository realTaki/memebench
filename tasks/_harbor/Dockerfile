FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
WORKDIR /opt/memebench
RUN install -d -m 1777 /evidence
ENV PYTHONPATH=/opt/memebench PYTHONDONTWRITEBYTECODE=1
COPY tasks/copy_trading_zeroshot/agent/requirements-mcp.txt /tmp/mcp.txt
# Preserve the actual qualified MCP transitive environment across rebuilds.
RUN pip install --no-cache-dir -r /tmp/mcp.txt pyarrow==26.0.1 Pillow \
    python-dotenv==1.2.4 sse-starlette==4.0.1 \
 && pip check
COPY . .

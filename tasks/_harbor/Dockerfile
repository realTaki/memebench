FROM python:3.12-slim
WORKDIR /opt/memebench
RUN install -d -m 1777 /evidence
ENV PYTHONPATH=/opt/memebench PYTHONDONTWRITEBYTECODE=1
COPY tasks/copy_trading_zeroshot/agent/requirements-mcp.txt /tmp/mcp.txt
RUN pip install --no-cache-dir -r /tmp/mcp.txt pyarrow==26.0.1 Pillow
COPY . .

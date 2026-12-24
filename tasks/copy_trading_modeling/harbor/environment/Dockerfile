FROM python:3.12-slim
RUN pip install --no-cache-dir mcp==1.30.0
RUN useradd -m agent && mkdir -p /work && chown agent /work
WORKDIR /work

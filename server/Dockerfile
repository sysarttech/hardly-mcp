FROM docker.io/library/python:3.13-slim
WORKDIR /srv
COPY pyproject.toml ./
# pinned: the server is small and a silent SDK change should not reach production with a rebuild
RUN pip install --no-cache-dir "mcp==2.3.0" "httpx==0.28.1" "uvicorn==0.34.0"
COPY hardly_mcp ./hardly_mcp
RUN useradd -r -u 10001 app
USER app
EXPOSE 8080
CMD ["uvicorn", "hardly_mcp.app:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]

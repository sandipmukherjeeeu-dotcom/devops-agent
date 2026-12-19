FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN groupadd --gid 10001 agent && useradd --uid 10001 --gid 10001 --no-create-home agent && mkdir /data && chown 10001:10001 /data
COPY pyproject.toml .
COPY devops_agent ./devops_agent
RUN pip install --no-cache-dir .
USER 10001:10001
ENV DEVOPS_DB_PATH=/data/devops.sqlite3
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health',timeout=3).close()"]
CMD ["uvicorn","devops_agent.api:app","--host","0.0.0.0","--port","8080"]

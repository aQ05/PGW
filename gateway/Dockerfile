FROM python:3.12-slim-bookworm
WORKDIR /app
COPY gateway/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY gateway /app/gateway
COPY tools /app/tools
USER 10001:10001
CMD ["uvicorn","gateway.main:app_factory","--factory","--host","0.0.0.0","--port","8000","--workers","1","--no-access-log"]

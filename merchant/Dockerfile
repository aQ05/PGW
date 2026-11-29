FROM python:3.12-slim-bookworm
WORKDIR /app
COPY merchant/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY merchant /app/merchant
USER 10001:10001
CMD ["uvicorn","merchant.main:app_factory","--factory","--host","0.0.0.0","--port","4000","--workers","1","--no-access-log","--ssl-certfile","/certs/server.crt","--ssl-keyfile","/certs/server.key"]

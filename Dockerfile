FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core tzdata && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir -r requirements.txt && mkdir data && chown 10001 data
COPY assets/logo.svg assets/
COPY static static
COPY main.py hub_login.py render.py sheets.py connectors.py ./
USER 10001
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8100","--no-proxy-headers","--no-access-log"]

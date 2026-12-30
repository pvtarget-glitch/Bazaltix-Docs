FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-writer fonts-liberation fonts-dejavu-core fonts-crosextra-carlito && rm -rf /var/lib/apt/lists/*
COPY server.py /app/server.py
ENV HOME=/tmp
USER 10002
CMD ["python", "/app/server.py"]

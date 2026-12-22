FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY servidor/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY servidor /app/servidor
COPY panel /app/panel
COPY visualizador /app/visualizador
COPY cpp /app/cpp
WORKDIR /app/servidor
CMD ["python", "cloud_start.py"]

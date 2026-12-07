FROM python:3.15-slim

WORKDIR /app

# Instalar dependencias
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar el código
COPY . .

# Ejecutar el agente por defecto
CMD ["python3", "agent/executor.py"]

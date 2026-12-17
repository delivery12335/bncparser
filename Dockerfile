FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m scanner && mkdir data && chown scanner data
COPY scanner scanner
USER scanner
CMD ["python", "-m", "scanner"]

FROM python:3.12-slim
WORKDIR /app
COPY requirements-v2.txt .
RUN pip install --no-cache-dir -r requirements-v2.txt
COPY backend/ backend/
COPY dataset/ dataset/
COPY frontend/genie_v2.html frontend/genie_v2.html
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh","-c","uvicorn backend.secure_api:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]

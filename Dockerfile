FROM node:22-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 RENTIQ_DB=/app/data/history.sqlite3 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY House_Rent_Dataset.csv .
RUN python -m backend.train
COPY --from=frontend /app/frontend/dist frontend/dist
RUN useradd --create-home --uid 10001 rentiq && mkdir /app/data && chown rentiq:rentiq /app/data
USER rentiq
EXPOSE 8000
CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8000"]

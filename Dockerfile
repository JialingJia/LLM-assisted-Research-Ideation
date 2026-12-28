# One image serves both the site and its API
FROM node:22-slim AS site
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=site /app/frontend/dist /app/frontend/dist
# One worker: the log panel and the library's file lock live in its memory.
# Cloud Run ends requests that take too long, so gunicorn doesn't need to.
CMD exec gunicorn --bind :$PORT --workers 1 --threads 8 --timeout 0 app:app

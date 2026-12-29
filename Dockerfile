FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends git libglib2.0-0 libgl1 libgomp1 && rm -rf /var/lib/apt/lists/*
COPY BRANDING.json LICENSE README.md requirements.txt ./
COPY backend/ ./backend/
COPY --from=web /web/dist ./frontend/dist
RUN pip install --no-cache-dir -r requirements.txt
WORKDIR /app/backend
EXPOSE 8000
CMD ["python", "-m", "app.cli", "serve", "--host", "0.0.0.0", "--port", "8000"]

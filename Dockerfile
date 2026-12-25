FROM node:22-bookworm-slim AS client
WORKDIR /client
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATABASE_PATH=/data/krikbuzz.db PORT=8000 APP_ENV=production
WORKDIR /srv
COPY backend/requirements*.txt ./backend/
RUN pip install --no-cache-dir -r backend/requirements-extra.txt && useradd -m -u 10001 cricket && mkdir /data && chown cricket /data
COPY backend/__init__.py ./backend/
COPY backend/app ./backend/app
COPY --from=client /client/dist ./frontend/dist
USER cricket
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/api/ready',timeout=3)"
CMD ["sh", "-c", "exec python -m uvicorn backend.app.main:app --host 0.0.0.0 --port \"$PORT\" --ws-per-message-deflate false"]

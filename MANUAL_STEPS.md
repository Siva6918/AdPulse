# Manual Deployment Steps for AdPulse

## 1. Backend Deployment (Railway / Docker)
1. Create a new Railway project and provision a **PostgreSQL** service.
2. Connect the GitHub repository (`Siva6918/AdPulse`) and set the root/config to `backend/railway.json` (uses `backend/Dockerfile`).
3. Configure the following environment variables on the backend service:
   - `DATABASE_URL`: Set to Railway's `postgresql+psycopg://...` connection string (ensure `+psycopg` driver prefix).
   - `INGEST_INTERVAL_SECONDS`: `300`
   - `CORS_ORIGINS`: Your deployed Vercel frontend URL (e.g., `https://adpulse.vercel.app`)
   - `DEMO_API_KEY_ACME`: Custom or demo key for Acme Retail
   - `DEMO_API_KEY_NOVA`: Custom or demo key for Nova SaaS
4. Railway will automatically run `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

## 2. Frontend Deployment (Vercel)
1. Import the GitHub repository into Vercel and set **Root Directory** to `frontend`.
2. Vercel detects `frontend/vercel.json` (`npm run build`, output `dist/frontend/browser`).
3. Point the frontend to your deployed backend URL by setting `window.__ADPULSE_API_URL__` in `frontend/src/index.html` or proxying `/api/*` in `vercel.json` rewrites.

## 3. Local Docker Compose
Run the full stack (PostgreSQL + FastAPI + Angular/Nginx):
```bash
docker compose up --build
```
- Frontend: `http://localhost:4200`
- Backend API & Swagger Docs: `http://localhost:8000/docs`

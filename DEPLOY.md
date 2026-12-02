# Deploying LedgerFX Online (Keeping API Keys Private)

All sensitive credentials (`GEMINI_API_KEY`, `OPEN_EXCHANGE_RATES_APP_ID`, `EXCHANGE_RATE_API_KEY`, `DATABASE_URL`) live **only on the backend** as environment variables.
`.gitignore` prevents `.env` files from ever being pushed to GitHub, and `render.yaml` marks all secret keys with `sync: false` so you enter them privately in your hosting dashboard.

---

## Option 1: One-Click Blueprint on Render (Recommended)

1. **Push this folder to a GitHub repository**
   - Verify `backend/.env` is **not** tracked (`git status` should not list `backend/.env`).
2. **Deploy via Render Blueprint**
   - Go to [Render Dashboard](https://dashboard.render.com/) → **New +** → **Blueprint**.
   - Select your GitHub repository containing `render.yaml`.
   - Render will prompt you for the private keys (`sync: false`):
     - `GEMINI_API_KEY` *(required)*
     - `OPEN_EXCHANGE_RATES_APP_ID` *(or `EXCHANGE_RATE_API_KEY` depending on `EXCHANGE_RATE_PROVIDER`)*
   - Click **Apply**.
3. **Verify URLs (if Render adds a random suffix)**
   - If your backend URL is e.g. `https://ledgerfx-backend-xxxx.onrender.com`, update:
     - `VITE_API_URL` on `ledgerfx-frontend` → `https://ledgerfx-backend-xxxx.onrender.com/api/v1` (then trigger a manual redeploy of `ledgerfx-frontend`)
     - `ALLOWED_ORIGINS` on `ledgerfx-backend` → `https://ledgerfx-frontend-xxxx.onrender.com`

---

## Option 2: Vercel (Frontend) + Render/Railway (Backend + Postgres)

1. Deploy `backend/` + PostgreSQL on **Render** or **Railway** (set `GEMINI_API_KEY`, `DATABASE_URL`, and `ALLOWED_ORIGINS=https://your-app.vercel.app`).
2. Import `frontend/` in **Vercel**:
   - `vercel.json` is already included for React Router SPA routing.
   - Add Environment Variable in Vercel: `VITE_API_URL=https://your-backend-url/api/v1`.
   - Deploy.

---

## Option 3: Docker Production Build (VPS / Cloud Run / Railway)

- Backend production image: `backend/Dockerfile.prod`
- Frontend production image (Nginx + static build): `frontend/Dockerfile.prod`
  ```bash
  docker build -f backend/Dockerfile.prod -t ledgerfx-backend ./backend
  docker build -f frontend/Dockerfile.prod --build-arg VITE_API_URL=https://api.yourdomain.com/api/v1 -t ledgerfx-frontend ./frontend
  ```

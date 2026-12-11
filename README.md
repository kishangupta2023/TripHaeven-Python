# QuickStay Full-Stack (React + Python FastAPI)

## Project Structure
```
quickStay-python/
├── frontend/   # React + Vite + Tailwind + Clerk
└── backend/    # Python FastAPI + Motor (MongoDB) + Stripe + Cloudinary + Brevo SMTP
```

## Running Locally

### 1. Start the Python Backend (`http://localhost:8000`)
```powershell
cd quickStay-python/backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Start the React Frontend (`http://localhost:5173`)
```powershell
cd quickStay-python/frontend
npm install
npm run dev
```

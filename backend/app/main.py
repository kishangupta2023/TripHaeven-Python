from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from app.core.auth import AuthError
from app.core.config import get_settings
from app.core.database import close_db, connect_db
from app.routers import (
    booking_router,
    hotel_router,
    room_router,
    user_router,
    webhook_router,
)
from app.services.cloudinary_service import configure_cloudinary


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    configure_cloudinary()
    yield
    await close_db()


app = FastAPI(title="QuickStay Python API", version="1.0.0", lifespan=lifespan)

settings = get_settings()
origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AuthError)
async def auth_error_handler(request: Request, exc: AuthError):
    return JSONResponse(status_code=200, content={"success": False, "message": exc.message})


@app.get("/", response_class=PlainTextResponse)
async def root():
    return "API is working"


@app.get("/api/health")
async def health():
    return {"success": True, "status": "ok"}


app.include_router(user_router.router)
app.include_router(hotel_router.router)
app.include_router(room_router.router)
app.include_router(booking_router.router)
app.include_router(webhook_router.router)

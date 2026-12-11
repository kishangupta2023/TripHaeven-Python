from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.auth import get_current_user
from app.core.database import get_db

router = APIRouter(prefix="/api/user", tags=["user"])


class RecentSearchRequest(BaseModel):
    recentSearchedCity: str


@router.get("")
@router.get("/")
async def get_user_data(user: dict[str, Any] = Depends(get_current_user)):
    """Get authenticated user's role and recent searched cities."""
    try:
        return {
            "success": True,
            "role": user.get("role", "user"),
            "recentSearchedCities": user.get("recentSearchedCities", []),
        }
    except Exception as exc:
        return {"success": False, "message": str(exc)}


@router.post("/store-recent-search")
async def store_recent_searched_cities(
    body: RecentSearchRequest,
    user: dict[str, Any] = Depends(get_current_user),
):
    """Store up to 3 recent searched cities for the authenticated user."""
    try:
        db = get_db()
        cities: list[str] = list(user.get("recentSearchedCities") or [])
        if len(cities) >= 3:
            cities.pop(0)
        cities.append(body.recentSearchedCity)

        await db["users"].update_one(
            {"_id": user["_id"]},
            {"$set": {"recentSearchedCities": cities, "updatedAt": datetime.now(timezone.utc)}},
        )
        return {"success": True, "message": "City added"}
    except Exception as exc:
        return {"success": False, "message": str(exc)}

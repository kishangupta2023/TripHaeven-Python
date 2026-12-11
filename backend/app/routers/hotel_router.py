from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.auth import get_current_user
from app.core.database import get_db

router = APIRouter(prefix="/api/hotels", tags=["hotels"])


class RegisterHotelRequest(BaseModel):
    name: str
    address: str
    contact: str
    city: str


@router.post("")
@router.post("/")
async def register_hotel(
    body: RegisterHotelRequest,
    user: dict[str, Any] = Depends(get_current_user),
):
    """Register a new hotel for the authenticated user and upgrade role to hotelOwner."""
    try:
        db = get_db()
        owner_id = user["_id"]

        existing = await db["hotels"].find_one({"owner": owner_id})
        if existing:
            return {"success": False, "message": "Hotel Already Registered"}

        now = datetime.now(timezone.utc)
        await db["hotels"].insert_one(
            {
                "name": body.name,
                "address": body.address,
                "contact": body.contact,
                "city": body.city,
                "owner": owner_id,
                "createdAt": now,
                "updatedAt": now,
            }
        )

        await db["users"].update_one(
            {"_id": owner_id},
            {"$set": {"role": "hotelOwner", "updatedAt": now}},
        )
        return {"success": True, "message": "Hotel Registered Successfully"}
    except Exception as exc:
        return {"success": False, "message": str(exc)}

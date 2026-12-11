import json
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel

from app.core.auth import get_current_user
from app.core.database import get_db
from app.core.serializers import field_filter, id_filter, serialize_doc
from app.services.cloudinary_service import upload_images

router = APIRouter(prefix="/api/rooms", tags=["rooms"])


class ToggleAvailabilityRequest(BaseModel):
    roomId: str


async def _batch_lookup(
    collection_name: str,
    raw_ids: list[Any],
    projection: dict[str, int] | None = None,
) -> dict[str, dict[str, Any]]:
    """Fetch documents by string or ObjectId _ids in one query, keyed by str(_id)."""
    db = get_db()
    candidates: list[Any] = []
    for raw in raw_ids:
        if not raw:
            continue
        s = str(raw)
        candidates.append(s)
        if ObjectId.is_valid(s):
            candidates.append(ObjectId(s))
    if not candidates:
        return {}
    cursor = db[collection_name].find({"_id": {"$in": candidates}}, projection)
    docs = await cursor.to_list(length=None)
    return {str(doc["_id"]): serialize_doc(doc) for doc in docs if doc}


@router.post("")
@router.post("/")
async def create_room(
    roomType: str = Form(...),
    pricePerNight: float = Form(...),
    amenities: str = Form(...),
    images: list[UploadFile] = File(default=[]),
    user: dict[str, Any] = Depends(get_current_user),
):
    """Create a new room for the authenticated owner's hotel."""
    try:
        db = get_db()
        hotel = await db["hotels"].find_one({"owner": user["_id"]})
        if not hotel:
            return {"success": False, "message": "No Hotel found"}

        image_urls = await upload_images(images[:5]) if images else []
        now = datetime.now(timezone.utc)
        await db["rooms"].insert_one(
            {
                "hotel": str(hotel["_id"]),
                "roomType": roomType,
                "pricePerNight": float(pricePerNight),
                "amenities": json.loads(amenities),
                "images": image_urls,
                "isAvailable": True,
                "createdAt": now,
                "updatedAt": now,
            }
        )
        return {"success": True, "message": "Room created successfully"}
    except Exception as exc:
        return {"success": False, "message": str(exc)}


@router.get("")
@router.get("/")
async def get_rooms():
    """Get all available rooms populated with hotel and hotel owner's image."""
    try:
        db = get_db()
        rooms = (
            await db["rooms"]
            .find({"isAvailable": True})
            .sort("createdAt", -1)
            .to_list(length=None)
        )

        hotels_map = await _batch_lookup("hotels", [r.get("hotel") for r in rooms])
        owners_map = await _batch_lookup(
            "users",
            [h.get("owner") for h in hotels_map.values()],
            projection={"image": 1},
        )

        populated: list[dict[str, Any]] = []
        for room in rooms:
            s_room = serialize_doc(room)
            hotel = hotels_map.get(str(room.get("hotel")))
            if hotel:
                hotel_copy = dict(hotel)
                owner_doc = owners_map.get(str(hotel_copy.get("owner")))
                if owner_doc:
                    hotel_copy["owner"] = owner_doc
                s_room["hotel"] = hotel_copy
            populated.append(s_room)

        return {"success": True, "rooms": populated}
    except Exception as exc:
        return {"success": False, "message": str(exc)}


@router.get("/owner")
async def get_owner_rooms(user: dict[str, Any] = Depends(get_current_user)):
    """Get all rooms belonging to the authenticated owner's hotel."""
    try:
        db = get_db()
        hotel = await db["hotels"].find_one({"owner": user["_id"]})
        if not hotel:
            return {"success": True, "rooms": []}

        hotel_serialized = serialize_doc(hotel)
        rooms = (
            await db["rooms"]
            .find({"hotel": field_filter(str(hotel["_id"]))})
            .to_list(length=None)
        )

        populated = []
        for room in rooms:
            s_room = serialize_doc(room)
            s_room["hotel"] = hotel_serialized
            populated.append(s_room)

        return {"success": True, "rooms": populated}
    except Exception as exc:
        return {"success": False, "message": str(exc)}


@router.post("/toggle-availability")
async def toggle_room_availability(
    body: ToggleAvailabilityRequest,
    user: dict[str, Any] = Depends(get_current_user),
):
    """Toggle isAvailable flag for a room."""
    try:
        db = get_db()
        room = await db["rooms"].find_one({"_id": id_filter(body.roomId)})
        if not room:
            return {"success": False, "message": "Room not found"}

        new_state = not bool(room.get("isAvailable", True))
        await db["rooms"].update_one(
            {"_id": room["_id"]},
            {"$set": {"isAvailable": new_state, "updatedAt": datetime.now(timezone.utc)}},
        )
        return {"success": True, "message": "Room availability Updated"}
    except Exception as exc:
        return {"success": False, "message": str(exc)}

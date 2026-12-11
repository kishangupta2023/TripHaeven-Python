import math
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.core.auth import get_current_user
from app.core.database import get_db
from app.core.serializers import field_filter, id_filter, serialize_doc
from app.routers.room_router import _batch_lookup
from app.services.email_service import send_booking_confirmation_email
from app.services.stripe_service import create_checkout_session

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


class CheckAvailabilityRequest(BaseModel):
    room: str
    checkInDate: str
    checkOutDate: str


class CreateBookingRequest(BaseModel):
    room: str
    checkInDate: str
    checkOutDate: str
    guests: int
    paymentMethod: str = "Pay At Hotel"


class StripePaymentRequest(BaseModel):
    bookingId: str


def _parse_date(value: str) -> datetime:
    """Parse an ISO date or YYYY-MM-DD string into a UTC datetime."""
    cleaned = value.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


async def _check_availability(room_id: str, check_in: datetime, check_out: datetime) -> bool:
    db = get_db()
    overlapping = await db["bookings"].find_one(
        {
            "room": field_filter(room_id),
            "checkInDate": {"$lte": check_out},
            "checkOutDate": {"$gte": check_in},
        }
    )
    return overlapping is None


@router.post("/check-availability")
async def check_availability_api(body: CheckAvailabilityRequest):
    """Check whether a room is available for the given date range."""
    try:
        check_in = _parse_date(body.checkInDate)
        check_out = _parse_date(body.checkOutDate)
        is_available = await _check_availability(body.room, check_in, check_out)
        return {"success": True, "isAvailable": is_available}
    except Exception as exc:
        return {"success": False, "message": str(exc)}


@router.post("/book")
async def create_booking(
    body: CreateBookingRequest,
    user: dict[str, Any] = Depends(get_current_user),
):
    """Create a new booking and send confirmation email."""
    try:
        db = get_db()
        check_in = _parse_date(body.checkInDate)
        check_out = _parse_date(body.checkOutDate)

        if not await _check_availability(body.room, check_in, check_out):
            return {"success": False, "message": "Room is not available"}

        room_doc = await db["rooms"].find_one({"_id": id_filter(body.room)})
        if not room_doc:
            return {"success": False, "message": "Room not found"}

        hotel_doc = await db["hotels"].find_one({"_id": id_filter(str(room_doc["hotel"]))})
        if not hotel_doc:
            return {"success": False, "message": "Hotel not found"}

        nights = max(1, math.ceil((check_out - check_in).total_seconds() / 86400))
        total_price = float(room_doc["pricePerNight"]) * nights
        now = datetime.now(timezone.utc)

        result = await db["bookings"].insert_one(
            {
                "user": user["_id"],
                "room": str(room_doc["_id"]),
                "hotel": str(hotel_doc["_id"]),
                "guests": int(body.guests),
                "checkInDate": check_in,
                "checkOutDate": check_out,
                "totalPrice": total_price,
                "status": "pending",
                "paymentMethod": body.paymentMethod or "Pay At Hotel",
                "isPaid": False,
                "createdAt": now,
                "updatedAt": now,
            }
        )

        try:
            await send_booking_confirmation_email(
                to_email=user.get("email", ""),
                username=user.get("username", "Guest"),
                booking_id=str(result.inserted_id),
                hotel_name=hotel_doc.get("name", ""),
                hotel_address=hotel_doc.get("address", ""),
                check_in_str=check_in.strftime("%a %b %d %Y"),
                total_price=total_price,
            )
        except Exception as mail_exc:
            print(f"Email send warning: {mail_exc}")

        return {"success": True, "message": "Booking created successfully"}
    except Exception as exc:
        print(f"create_booking error: {exc}")
        return {"success": False, "message": "Failed to create booking"}


@router.get("/user")
async def get_user_bookings(user: dict[str, Any] = Depends(get_current_user)):
    """Get all bookings for the authenticated user."""
    try:
        db = get_db()
        bookings = (
            await db["bookings"]
            .find({"user": user["_id"]})
            .sort("createdAt", -1)
            .to_list(length=None)
        )
        rooms_map = await _batch_lookup("rooms", [b.get("room") for b in bookings])
        hotels_map = await _batch_lookup("hotels", [b.get("hotel") for b in bookings])

        populated = []
        for booking in bookings:
            s_booking = serialize_doc(booking)
            s_booking["room"] = rooms_map.get(str(booking.get("room"))) or s_booking.get("room")
            s_booking["hotel"] = hotels_map.get(str(booking.get("hotel"))) or s_booking.get("hotel")
            populated.append(s_booking)

        return {"success": True, "bookings": populated}
    except Exception as exc:
        print(f"get_user_bookings error: {exc}")
        return {"success": False, "message": "Failed to fetch bookings"}


@router.get("/hotel")
async def get_hotel_bookings(user: dict[str, Any] = Depends(get_current_user)):
    """Get all bookings and dashboard totals for the authenticated owner's hotel."""
    try:
        db = get_db()
        hotel = await db["hotels"].find_one({"owner": user["_id"]})
        if not hotel:
            return {"success": False, "message": "No Hotel found"}

        bookings = (
            await db["bookings"]
            .find({"hotel": field_filter(str(hotel["_id"]))})
            .sort("createdAt", -1)
            .to_list(length=None)
        )
        rooms_map = await _batch_lookup("rooms", [b.get("room") for b in bookings])
        users_map = await _batch_lookup("users", [b.get("user") for b in bookings])
        hotel_serialized = serialize_doc(hotel)

        populated = []
        total_revenue = 0.0
        for booking in bookings:
            total_revenue += float(booking.get("totalPrice", 0))
            s_booking = serialize_doc(booking)
            s_booking["room"] = rooms_map.get(str(booking.get("room"))) or s_booking.get("room")
            s_booking["hotel"] = hotel_serialized
            s_booking["user"] = users_map.get(str(booking.get("user"))) or s_booking.get("user")
            populated.append(s_booking)

        return {
            "success": True,
            "dashboardData": {
                "totalBookings": len(populated),
                "totalRevenue": total_revenue,
                "bookings": populated,
            },
        }
    except Exception as exc:
        print(f"get_hotel_bookings error: {exc}")
        return {"success": False, "message": "Failed to fetch bookings"}


@router.post("/stripe-payment")
async def stripe_payment(
    body: StripePaymentRequest,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
):
    """Create a Stripe Checkout Session for a booking."""
    try:
        db = get_db()
        booking = await db["bookings"].find_one({"_id": id_filter(body.bookingId)})
        if not booking:
            return {"success": False, "message": "Booking not found"}

        room_doc = await db["rooms"].find_one({"_id": id_filter(str(booking["room"]))})
        hotel_doc = (
            await db["hotels"].find_one({"_id": id_filter(str(room_doc["hotel"]))})
            if room_doc
            else None
        )
        hotel_name = hotel_doc.get("name", "Hotel Booking") if hotel_doc else "Hotel Booking"
        origin = request.headers.get("origin") or "http://localhost:5173"

        url = await create_checkout_session(
            booking_id=str(booking["_id"]),
            hotel_name=hotel_name,
            total_price=float(booking["totalPrice"]),
            origin=origin,
        )
        return {"success": True, "url": url}
    except Exception as exc:
        print(f"stripe_payment error: {exc}")
        return {"success": False, "message": "Payment Failed"}

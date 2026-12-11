import asyncio
from datetime import datetime, timezone

import stripe
from fastapi import APIRouter, HTTPException, Request
from svix.webhooks import Webhook

from app.core.config import get_settings
from app.core.database import get_db
from app.core.serializers import id_filter

router = APIRouter(tags=["webhooks"])


async def _handle_clerk_webhook(request: Request):
    settings = get_settings()
    try:
        raw_body = await request.body()
        headers = {
            "svix-id": request.headers.get("svix-id", ""),
            "svix-timestamp": request.headers.get("svix-timestamp", ""),
            "svix-signature": request.headers.get("svix-signature", ""),
        }
        wh = Webhook(settings.clerk_webhook_secret)
        payload = wh.verify(raw_body.decode("utf-8"), headers)

        event_type = payload.get("type")
        data = payload.get("data", {})
        emails = data.get("email_addresses") or []
        email = emails[0].get("email_address", "") if emails else ""
        first = data.get("first_name") or ""
        last = data.get("last_name") or ""
        now = datetime.now(timezone.utc)

        user_doc = {
            "_id": data.get("id"),
            "email": email,
            "username": f"{first} {last}".strip(),
            "image": data.get("image_url") or "",
        }

        db = get_db()
        if event_type == "user.created":
            await db["users"].update_one(
                {"_id": user_doc["_id"]},
                {
                    "$setOnInsert": {
                        **user_doc,
                        "role": "user",
                        "recentSearchedCities": [],
                        "createdAt": now,
                    },
                    "$set": {"updatedAt": now},
                },
                upsert=True,
            )
        elif event_type == "user.updated":
            await db["users"].update_one(
                {"_id": user_doc["_id"]},
                {"$set": {**user_doc, "updatedAt": now}},
            )
        elif event_type == "user.deleted":
            await db["users"].delete_one({"_id": user_doc["_id"]})

        return {"success": True, "message": "Webhook Received"}
    except Exception as exc:
        return {"success": False, "message": str(exc)}


@router.post("/api/clerk")
@router.post("/api/webhooks/clerk")
async def clerk_webhook(request: Request):
    return await _handle_clerk_webhook(request)


async def _mark_booking_paid(booking_id: str) -> None:
    db = get_db()
    await db["bookings"].update_one(
        {"_id": id_filter(booking_id)},
        {
            "$set": {
                "isPaid": True,
                "paymentMethod": "Stripe",
                "status": "confirmed",
                "updatedAt": datetime.now(timezone.utc),
            }
        },
    )


async def _handle_stripe_webhook(request: Request):
    settings = get_settings()
    stripe.api_key = settings.stripe_secret_key
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")

    try:
        event = stripe.Webhook.construct_event(payload, sig, settings.stripe_webhook_secret)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Webhook Error: {exc}")

    event_type = event.get("type")
    obj = event.get("data", {}).get("object", {})

    if event_type == "checkout.session.completed":
        booking_id = (obj.get("metadata") or {}).get("bookingId")
        if booking_id:
            await _mark_booking_paid(booking_id)
    elif event_type == "payment_intent.succeeded":
        booking_id = (obj.get("metadata") or {}).get("bookingId")
        if not booking_id and obj.get("id"):
            try:
                sessions = await asyncio.to_thread(
                    stripe.checkout.Session.list, payment_intent=obj["id"]
                )
                if sessions.data:
                    booking_id = (sessions.data[0].get("metadata") or {}).get("bookingId")
            except Exception as exc:
                print(f"Could not retrieve session for payment intent: {exc}")
        if booking_id:
            await _mark_booking_paid(booking_id)

    return {"received": True}


@router.post("/api/stripe")
@router.post("/api/webhooks/stripe")
async def stripe_webhook(request: Request):
    return await _handle_stripe_webhook(request)

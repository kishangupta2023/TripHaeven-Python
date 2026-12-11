import asyncio
import stripe

from app.core.config import get_settings


async def create_checkout_session(
    booking_id: str,
    hotel_name: str,
    total_price: float,
    origin: str,
) -> str:
    """Create a Stripe Checkout Session and return the session URL."""
    settings = get_settings()
    stripe.api_key = settings.stripe_secret_key

    def _create() -> str:
        session = stripe.checkout.Session.create(
            line_items=[
                {
                    "price_data": {
                        "currency": "usd",
                        "product_data": {"name": hotel_name},
                        "unit_amount": round(total_price * 100),
                    },
                    "quantity": 1,
                }
            ],
            mode="payment",
            payment_intent_data={"metadata": {"bookingId": booking_id}},
            success_url=f"{origin}/loader/my-bookings",
            cancel_url=f"{origin}/my-bookings",
            metadata={"bookingId": booking_id},
        )
        return session.url

    return await asyncio.to_thread(_create)

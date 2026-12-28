from decimal import Decimal

from django.conf import settings
from django.utils import timezone
from stripe import StripeClient

from users.models import Payment

client = StripeClient(settings.STRIPE_SECRET_KEY)


def create_stripe_product(course):
    return client.v1.products.create({"name": course.name})


def create_stripe_price(product, amount_in_cents):
    return client.v1.prices.create({"product": product.id,
                                    "currency": "usd",
                                    "unit_amount": amount_in_cents})


def create_stripe_session(price, success_url, cancel_url, user_id, course_id):
    return client.v1.checkout.sessions.create(
        {"mode": "payment",
         "line_items": [{"price": price.id,
                         "quantity": 1}],
         "success_url": success_url,
         "cancel_url": cancel_url,
         "metadata": {"user_id": str(user_id),
                      "course_id": str(course_id)}})


def save_stripe_payment(session):
    if not isinstance(session, dict):
        raise ValueError("Некорректные данные сессии")

    if session.get("payment_status") != "paid":
        return
    else:
        if session.get("mode") != "payment" or session.get("currency") != "usd":
            return

        metadata = session.get("metadata") or {}
        if not isinstance(metadata, dict):
            raise ValueError("Некорректные данные пользователя и курса")

        user_id = metadata.get("user_id")
        course_id = metadata.get("course_id")
        if not user_id or not course_id:
            return

        amount_total = session.get("amount_total")
        if not session.get("id") or not isinstance(amount_total, int) or amount_total < 0:
            raise ValueError("В сессии отсутствуют или некорректны данные оплаты")

        amount = Decimal(amount_total) / 100

        defaults = {
            "user_id": user_id,
            "payed_course_id": course_id,
            "amount": amount,
            "payment_type": "cashless",
            "date": timezone.localdate()
        }

        payment, created = Payment.objects.get_or_create(stripe_session_id=session["id"], defaults=defaults)

        return payment

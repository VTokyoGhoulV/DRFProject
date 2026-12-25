from django.conf import settings
from stripe import StripeClient

client = StripeClient(settings.STRIPE_SECRET_KEY)


def create_stripe_product(course):
    return client.v1.products.create({"name": course.name})


def create_stripe_price(product, amount_in_cents):
    return client.v1.prices.create({"product": product.id,
                                    "currency": "usd",
                                    "unit_amount": amount_in_cents})


def create_stripe_session(price, success_url, cancel_url):
    return client.v1.checkout.sessions.create(
        {"mode": "payment",
         "line_items": [{"price": price.id,
                         "quantity": 1}],
         "success_url": success_url,
         "cancel_url": cancel_url})

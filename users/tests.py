import hashlib
import hmac
import json
import time
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.db import DatabaseError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from material.models import Course
from users.models import User, Payment


@override_settings(STRIPE_WEBHOOK_SECRET='local-webhook-test-secret')
class StripePaymentTestCase(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='buyer', email='buyer@example.com')
        self.course = Course.objects.create(name='test', preview='test', description='test',
                                            owner=self.user, price=Decimal('100.10'))
        self.url = reverse('stripe_webhook')
        self.event = {
            'id': 'evt_test_payment',
            'object': 'event',
            'type': 'checkout.session.completed',
            'data': {
                'object': {
                    'id': 'cs_test_payment',
                    'object': 'checkout.session',
                    'mode': 'payment',
                    'payment_status': 'paid',
                    'currency': 'usd',
                    'amount_total': 10010,
                    'metadata': {'user_id': str(self.user.pk), 'course_id': str(self.course.pk)},
                },
            },
        }

    def send_event(self, payload=None, signature=None, timestamp=None):
        if payload is None:
            payload = json.dumps(self.event)
        if timestamp is None:
            timestamp = int(time.time())
        if signature is None:
            # Подписываем тестовое уведомление известным тестовым секретом.
            signed_payload = f'{timestamp}.{payload}'.encode()
            digest = hmac.new(settings.STRIPE_WEBHOOK_SECRET.encode(), signed_payload, hashlib.sha256).hexdigest()
            signature = f't={timestamp},v1={digest}'

        return self.client.post(self.url, data=payload, content_type='application/json',
                                HTTP_STRIPE_SIGNATURE=signature)

    def test_paid_session_creates_payment_without_jwt(self):
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.count(), 1)
        payment = Payment.objects.get()
        self.assertEqual(payment.user, self.user)
        self.assertEqual(payment.payed_course, self.course)
        self.assertIsNone(payment.payed_lesson)
        self.assertEqual(payment.amount, Decimal('100.10'))
        self.assertEqual(payment.date, timezone.localdate())
        self.assertEqual(payment.payment_type, 'cashless')
        self.assertEqual(payment.stripe_session_id, 'cs_test_payment')

    def test_repeated_session_does_not_create_duplicate(self):
        first_response = self.send_event()
        payment = Payment.objects.get()
        self.event['id'] = 'evt_test_repeat'
        second_response = self.send_event()

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(Payment.objects.get().pk, payment.pk)

    def test_different_sessions_create_separate_payments(self):
        self.send_event()
        self.event['data']['object']['id'] = 'cs_test_second_payment'
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.filter(user=self.user, payed_course=self.course).count(), 2)

    def test_payment_uses_session_amount_after_course_price_changes(self):
        self.course.price = Decimal('200.00')
        self.course.save(update_fields=['price'])
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.get().amount, Decimal('100.10'))

    def test_unpaid_session_does_not_create_payment(self):
        self.event['data']['object']['payment_status'] = 'unpaid'
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.count(), 0)

    def test_delayed_payment_is_saved_after_success(self):
        self.event['data']['object']['payment_status'] = 'unpaid'
        self.send_event()
        self.assertEqual(Payment.objects.count(), 0)

        self.event['type'] = 'checkout.session.async_payment_succeeded'
        self.event['data']['object']['payment_status'] = 'paid'
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.count(), 1)

    def test_other_events_are_ignored(self):
        self.event['type'] = 'payment_intent.succeeded'
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.count(), 0)

    def test_session_without_course_metadata_is_ignored(self):
        self.event['data']['object']['metadata'] = {}
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.count(), 0)

    def test_other_currency_is_not_saved_as_usd(self):
        self.event['data']['object']['currency'] = 'eur'
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.count(), 0)

    def test_subscription_session_is_ignored(self):
        self.event['data']['object']['mode'] = 'subscription'
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Payment.objects.count(), 0)

    def test_invalid_signature_is_rejected(self):
        response = self.send_event(signature='incorrect-signature')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Payment.objects.count(), 0)

    def test_missing_signature_is_rejected(self):
        response = self.client.post(self.url, data=self.event, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Payment.objects.count(), 0)

    def test_expired_signature_is_rejected(self):
        response = self.send_event(timestamp=int(time.time()) - 600)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Payment.objects.count(), 0)

    def test_invalid_json_is_rejected(self):
        response = self.send_event(payload='{invalid json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Payment.objects.count(), 0)

    def test_missing_session_data_is_rejected(self):
        self.event['data'] = {}
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Payment.objects.count(), 0)

    def test_missing_payment_fields_are_rejected(self):
        for field in ('id', 'amount_total'):
            with self.subTest(field=field):
                value = self.event['data']['object'].pop(field)
                response = self.send_event()

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(Payment.objects.count(), 0)
                self.event['data']['object'][field] = value

    @override_settings(STRIPE_WEBHOOK_SECRET='')
    def test_missing_webhook_secret_returns_unavailable(self):
        response = self.client.post(self.url, data=self.event, format='json')

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(Payment.objects.count(), 0)

    @patch('users.views.save_stripe_payment', side_effect=DatabaseError('Temporary database error'))
    def test_storage_failure_is_not_acknowledged(self, save_payment):
        self.client.raise_request_exception = False
        response = self.send_event()

        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        save_payment.assert_called_once()
        self.assertEqual(Payment.objects.count(), 0)

    @patch('users.services.client')
    def test_checkout_sends_metadata_and_waits_for_payment(self, stripe_client):
        stripe_client.v1.products.create.return_value = SimpleNamespace(id='prod_test_course')
        stripe_client.v1.prices.create.return_value = SimpleNamespace(id='price_test_course')
        stripe_client.v1.checkout.sessions.create.return_value = SimpleNamespace(
            url='https://checkout.stripe.com/c/pay/test_session'
        )
        self.client.force_authenticate(user=self.user)
        response = self.client.post(reverse('course-checkout', kwargs={'pk': self.course.pk}))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['payment_url'], 'https://checkout.stripe.com/c/pay/test_session')
        self.assertEqual(Payment.objects.count(), 0)
        stripe_client.v1.prices.create.assert_called_once_with({
            'product': 'prod_test_course', 'currency': 'usd', 'unit_amount': 10010,
        })
        session_data = stripe_client.v1.checkout.sessions.create.call_args.args[0]
        self.assertEqual(session_data['metadata'], {'user_id': str(self.user.pk), 'course_id': str(self.course.pk)})
        self.assertEqual(session_data['line_items'], [{'price': 'price_test_course', 'quantity': 1}])

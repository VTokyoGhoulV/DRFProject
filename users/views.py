from django.conf import settings
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, inline_serializer, extend_schema_view, OpenApiParameter, OpenApiResponse
from rest_framework import generics, permissions, serializers
from rest_framework.filters import OrderingFilter
from rest_framework.response import Response
from rest_framework.status import HTTP_400_BAD_REQUEST, HTTP_503_SERVICE_UNAVAILABLE
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from stripe import Webhook, SignatureVerificationError

from users.models import User, Payment
from users.serializers import UserSerializer, PaymentSerializer, UserTokenObtainPairSerializer, \
    UserRegistrationSerializer, UserResponseSerializer
from users.services import save_stripe_payment


@extend_schema_view(
    get=extend_schema(responses={200: UserResponseSerializer}),
    put=extend_schema(request={'multipart/form-data': UserSerializer}, responses={200: UserResponseSerializer}),
    patch=extend_schema(responses={200: UserResponseSerializer}),
)
class UserUpdateAPIView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer

    def get_queryset(self):
        queryset = User.objects.filter(pk=self.request.user.pk)

        return queryset


class UserRegistrationAPIView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]


class UserDeleteAPIView(generics.DestroyAPIView):
    serializer_class = UserSerializer

    def get_queryset(self):
        queryset = User.objects.filter(pk=self.request.user.pk)

        return queryset


@extend_schema(summary='Получение JWT-токенов', responses={
    200: inline_serializer(name='TokenResponse',
                           fields={'refresh': serializers.CharField(), 'access': serializers.CharField()}), })
class UserTokenObtainPairView(TokenObtainPairView):
    serializer_class = UserTokenObtainPairSerializer


class PaymentListAPIView(generics.ListAPIView):
    serializer_class = PaymentSerializer
    queryset = Payment.objects.all()
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ('payed_lesson', 'payed_course', 'payment_type',)
    ordering_fields = ('date',)


class StripeWebhookAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        summary="Получение уведомления об оплате от Stripe",
        description="JWT не требуется. Подлинность уведомления проверяется по заголовку Stripe-Signature. "
                    "Оплата сохраняется только для оплаченной сессии курса в USD. "
                    "Повторное уведомление не создаёт вторую запись.",
        parameters=[OpenApiParameter(name="Stripe-Signature", type=str,
                                     location=OpenApiParameter.HEADER, required=True)],
        request={"application/json": inline_serializer(name="StripeWebhookRequest", fields={
            "id": serializers.CharField(),
            "type": serializers.CharField(),
            "data": serializers.JSONField(),
        })},
        responses={
            200: inline_serializer(name="StripeWebhookResponse", fields={"message": serializers.CharField()}),
            400: inline_serializer(name="StripeWebhookError", fields={"detail": serializers.CharField()}),
            503: inline_serializer(name="StripeWebhookUnavailable", fields={"detail": serializers.CharField()}),
            500: OpenApiResponse(description="Ошибка сохранения. Stripe сможет повторить уведомление."),
        },
    )
    def post(self, request):
        if not settings.STRIPE_WEBHOOK_SECRET:
            return Response({"detail": "Приём уведомлений Stripe не настроен"},
                            status=HTTP_503_SERVICE_UNAVAILABLE)

        signature = request.headers.get("Stripe-Signature", "")
        try:
            event = Webhook.construct_event(request.body, signature, settings.STRIPE_WEBHOOK_SECRET).to_dict()
        except (ValueError, SignatureVerificationError):
            return Response({"detail": "Некорректное уведомление или подпись Stripe"},
                            status=HTTP_400_BAD_REQUEST)

        if event.get("type") in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
            try:
                session = event["data"]["object"]
                save_stripe_payment(session)
            except (KeyError, TypeError, ValueError):
                return Response({"detail": "Некорректные данные оплаты"}, status=HTTP_400_BAD_REQUEST)

        return Response({"message": "Уведомление принято"})

from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, inline_serializer, extend_schema_view
from rest_framework import generics, permissions, serializers
from rest_framework.filters import OrderingFilter
from rest_framework_simplejwt.views import TokenObtainPairView

from users.models import User, Payment
from users.serializers import UserSerializer, PaymentSerializer, UserTokenObtainPairSerializer, \
    UserRegistrationSerializer, UserResponseSerializer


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

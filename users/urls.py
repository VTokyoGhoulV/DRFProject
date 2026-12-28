from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from users.views import UserUpdateAPIView, PaymentListAPIView, UserTokenObtainPairView, UserRegistrationAPIView, \
    UserDeleteAPIView, StripeWebhookAPIView

urlpatterns = [
    path('update/<int:pk>/', UserUpdateAPIView.as_view(), name='user_update'),
    path('payments/', PaymentListAPIView.as_view(), name='payment_list'),
    path('token/', UserTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('register/', UserRegistrationAPIView.as_view(), name='user_register'),
    path('delete/<int:pk>/', UserDeleteAPIView.as_view(), name='user_delete'),
    path('stripe/webhook/', StripeWebhookAPIView.as_view(), name='stripe_webhook'),
]

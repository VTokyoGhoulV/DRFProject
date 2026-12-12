from django.urls import path

from users.views import UserUpdateAPIView, PaymentListAPIView

urlpatterns = [
    path('update/<int:pk>/', UserUpdateAPIView.as_view(), name='user_update'),
    path('payments/', PaymentListAPIView.as_view(), name='payment_list'),
]

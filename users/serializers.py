from rest_framework import serializers
from rest_framework.fields import SerializerMethodField

from users.models import User, Payment


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'


class UserSerializer(serializers.ModelSerializer):
    payment_history = SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'email', 'username', 'first_name', 'last_name', 'mobile', 'city', 'avatar', 'payment_history'
        )

    def get_payment_history(self, user):
        payment_history = user.payments.all().order_by('-date')

        return PaymentSerializer(payment_history, many=True, context=self.context).data

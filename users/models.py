from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField(unique=True)
    mobile = models.CharField()
    city = models.CharField()
    avatar = models.ImageField(upload_to='avatars/%Y/%m')

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    def __str__(self):
        return self.username

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'


class Payment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payments')
    date = models.DateField()
    payed_lesson = models.OneToOneField('material.Lesson', on_delete=models.CASCADE, blank=True, null=True)
    payed_course = models.OneToOneField('material.Course', on_delete=models.CASCADE, blank=True, null=True)
    payment_type = models.CharField()

    def __str__(self):
        return self.user.username

    class Meta:
        verbose_name = 'Платеж'
        verbose_name_plural = 'Платежи'

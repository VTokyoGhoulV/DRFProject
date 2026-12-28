from celery import shared_task

from material.models import Course, Subscription
from django.core.mail import send_mail
from django.conf import settings


@shared_task
def send_course_update(course_id):
    course = Course.objects.get(id=course_id)
    subscriptions = Subscription.objects.filter(course=course)

    for subscription in subscriptions:
        send_mail(subject='New course update',
                  message=course.name,
                  from_email=settings.DEFAULT_FROM_EMAIL,
                  recipient_list=[subscription.user.email],
                  fail_silently=False,)
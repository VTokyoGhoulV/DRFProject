from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from users.models import User

@shared_task
def block_inactive_users():
    cutoff_date = timezone.now() - timedelta(days=30)
    users = User.objects.filter(is_active=True, last_login__lt=cutoff_date)
    blocked_users = users.update(is_active=False)

    return blocked_users
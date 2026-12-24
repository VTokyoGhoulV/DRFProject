import re
from urllib.parse import urlparse

from django.core.exceptions import ValidationError


class UrlValidator():

    def __init__(self, field):
        self.field = field

    def __call__(self, value):

        if not value.get(self.field):
            return

        video_url = value.get(self.field)

        if urlparse(video_url).hostname not in ["www.youtube.com", "youtube.com"]:
            raise ValidationError("Введена не правильная ссылка для видео. Доступный источник: YouTube")


class DescriptionValidator():

    def __init__(self, field):
        self.field = field

    def __call__(self, value):

        if not value.get(self.field):
            return

        description = value.get(self.field)

        try:
            urls = re.findall(r'https?://\S+', description, re.IGNORECASE)

            for url in urls:
                if urlparse(url).hostname not in ["www.youtube.com", "youtube.com"]:
                    raise ValidationError("Введена не правильная ссылка для видео. Доступный источник: YouTube")

        except ValueError:
            raise ValidationError("Не удалось проверить прикрепленные ссылки, проверьте данные и попробуйте снова.")

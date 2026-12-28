from io import BytesIO

from PIL import Image
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from material.models import Course, Lesson, Subscription
from users.models import User


class MaterialTestCase(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(username='owner', email='owner@example.com')
        self.other_user = User.objects.create_user(username='other', email='other@example.com')
        self.moderator = User.objects.create_user(username='moderator', email='moderator@example.com')
        self.course = Course.objects.create(name='test', preview='test', description='test', owner=self.user, price=100)
        group = Group.objects.create(name='moderators')
        self.moderator.groups.add(group)


@override_settings(
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    }
)
class LessonTestCase(MaterialTestCase):
    def setUp(self):
        super().setUp()
        self.lesson = Lesson.objects.create(
            course=self.course, name='test', description='test', preview_image='test.png',
            video_url='https://www.youtube.com/test', owner=self.user,
        )

    def lesson_data(self):
        buffer = BytesIO()
        image = Image.new('RGB', (100, 100), 'red')
        image.save(buffer, format='PNG')
        preview = SimpleUploadedFile('preview.png', buffer.getvalue(), content_type='image/png')
        return {
            'name': 'New lesson',
            'description': 'Introduction to Python',
            'video_url': 'https://www.youtube.com/watch?v=123',
            'course': self.course.pk,
            'preview_image': preview,
        }

    def test_lesson_list_unauthorized(self):
        url = reverse('lesson-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_lesson_list_authorized(self):
        url = reverse('lesson-list')
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], self.lesson.pk)

    def test_lesson_list_other_user(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(reverse('lesson-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 0)
        self.assertEqual(response.data['results'], [])

    def test_lesson_list_moderator(self):
        self.client.force_authenticate(user=self.moderator)
        response = self.client.get(reverse('lesson-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['results'][0]['id'], self.lesson.pk)

    def test_lesson_retrieve(self):
        url = reverse('lesson-detail', kwargs={'pk': self.lesson.pk})
        self.client.force_authenticate(user=self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.lesson.pk)
        self.assertEqual(response.data['name'], self.lesson.name)

    def test_lesson_retrieve_other_user(self):
        url = reverse('lesson-detail', kwargs={'pk': self.lesson.pk})
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_lesson_retrieve_moderator(self):
        url = reverse('lesson-detail', kwargs={'pk': self.lesson.pk})
        self.client.force_authenticate(user=self.moderator)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.lesson.pk)

    def test_lesson_create_moderator(self):
        url = reverse('lesson-create')
        self.client.force_authenticate(user=self.moderator)
        response = self.client.post(url, self.lesson_data(), format='multipart')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Lesson.objects.count(), 1)

    def test_lesson_create(self):
        url = reverse('lesson-create')
        self.client.force_authenticate(user=self.user)
        data = self.lesson_data()
        response = self.client.post(url, data, format='multipart')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(Lesson.objects.count(), 2)
        created = Lesson.objects.get(pk=response.data['id'])
        self.assertNotEqual(created.pk, self.lesson.pk)
        self.assertEqual(created.owner, self.user)
        self.assertEqual(created.course, self.course)
        self.assertEqual(created.name, data['name'])
        self.assertEqual(created.description, data['description'])
        self.assertEqual(created.video_url, data['video_url'])
        self.assertTrue(created.preview_image.storage.exists(created.preview_image.name))

    def test_lesson_create_in_other_users_course(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.post(reverse('lesson-create'), self.lesson_data(), format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('course', response.data)
        self.assertEqual(Lesson.objects.count(), 1)

    def test_lesson_create_rejects_external_video(self):
        self.client.force_authenticate(user=self.user)
        data = self.lesson_data()
        data['video_url'] = 'https://youtube.com.example.org/video'
        response = self.client.post(reverse('lesson-create'), data, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Lesson.objects.count(), 1)

    def test_lesson_update(self):
        url = reverse('lesson-update', kwargs={'pk': self.lesson.pk})
        self.client.force_authenticate(user=self.user)
        data = {'name': 'Updated lesson', 'description': 'Video https://www.youtube.com/watch?v=456'}
        response = self.client.patch(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.name, data['name'])
        self.assertEqual(self.lesson.description, data['description'])

    def test_lesson_update_other_user(self):
        url = reverse('lesson-update', kwargs={'pk': self.lesson.pk})
        self.client.force_authenticate(user=self.other_user)
        old_name = self.lesson.name
        response = self.client.patch(url, {'name': 'Changed by another user'})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.name, old_name)

    def test_lesson_update_moderator(self):
        url = reverse('lesson-update', kwargs={'pk': self.lesson.pk})
        self.client.force_authenticate(user=self.moderator)
        data = {'name': 'Edited by moderator', 'course': self.course.pk, 'owner': self.moderator.pk}
        response = self.client.patch(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.name, data['name'])
        self.assertEqual(self.lesson.owner, self.user)

    def test_lesson_update_rejects_external_link_in_description(self):
        url = reverse('lesson-update', kwargs={'pk': self.lesson.pk})
        self.client.force_authenticate(user=self.user)
        old_description = self.lesson.description
        data = {'description': 'Video https://youtube.com/watch?v=123 and https://example.org/course'}
        response = self.client.patch(url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.description, old_description)

    def test_lesson_delete(self):
        url = reverse('lesson-delete', kwargs={'pk': self.lesson.pk})
        self.client.force_authenticate(user=self.user)
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_lesson_delete_other_user(self):
        url = reverse('lesson-delete', kwargs={'pk': self.lesson.pk})
        self.client.force_authenticate(user=self.other_user)
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_lesson_delete_moderator(self):
        url = reverse('lesson-delete', kwargs={'pk': self.lesson.pk})
        self.client.force_authenticate(user=self.moderator)
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_lesson_actions_require_authentication(self):
        kwargs = {'pk': self.lesson.pk}
        requests = [
            (self.client.get, reverse('lesson-detail', kwargs=kwargs)),
            (self.client.post, reverse('lesson-create')),
            (self.client.patch, reverse('lesson-update', kwargs=kwargs)),
            (self.client.delete, reverse('lesson-delete', kwargs=kwargs)),
        ]
        for request, url in requests:
            with self.subTest(url=url):
                response = request(url)
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class SubscriptionTestCase(MaterialTestCase):
    def setUp(self):
        super().setUp()
        self.subscribe_url = reverse('course-subscribe', kwargs={'pk': self.course.pk})
        self.course_url = reverse('course-detail', kwargs={'pk': self.course.pk})

    def test_subscribe(self):
        self.client.force_authenticate(user=self.user)
        before = self.client.get(self.course_url)
        self.assertEqual(before.status_code, status.HTTP_200_OK)
        self.assertIs(before.data['is_subscribed'], False)

        response = self.client.post(self.subscribe_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Subscription.objects.filter(user=self.user, course=self.course).count(), 1)
        after = self.client.get(self.course_url)
        self.assertEqual(after.status_code, status.HTTP_200_OK)
        self.assertIs(after.data['is_subscribed'], True)

    def test_second_post_unsubscribes(self):
        self.client.force_authenticate(user=self.user)
        first = self.client.post(self.subscribe_url)
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertTrue(Subscription.objects.filter(user=self.user, course=self.course).exists())

        second = self.client.post(self.subscribe_url)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertFalse(Subscription.objects.filter(user=self.user, course=self.course).exists())
        detail = self.client.get(self.course_url)
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertIs(detail.data['is_subscribed'], False)

    def test_course_list_shows_subscription_for_each_course(self):
        other_course = Course.objects.create(
            name='Second course', owner=self.user, description='test', preview='test.png', price=100
        )
        Subscription.objects.create(user=self.user, course=self.course)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(reverse('course-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        flags = {course['id']: course['is_subscribed'] for course in response.data['results']}
        self.assertIs(flags[self.course.pk], True)
        self.assertIs(flags[other_course.pk], False)

    def test_moderator_subscription_is_independent_of_owner(self):
        owner_subscription = Subscription.objects.create(user=self.user, course=self.course)
        self.client.force_authenticate(user=self.moderator)
        detail = self.client.get(self.course_url)
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertIs(detail.data['is_subscribed'], False)

        response = self.client.post(self.subscribe_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Subscription.objects.filter(user=self.moderator, course=self.course).exists())
        response = self.client.post(self.subscribe_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(Subscription.objects.filter(user=self.moderator, course=self.course).exists())
        self.assertTrue(Subscription.objects.filter(pk=owner_subscription.pk).exists())

    def test_cannot_subscribe_to_another_users_course(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.post(self.subscribe_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(Subscription.objects.exists())

    def test_subscription_requires_authentication(self):
        response = self.client.post(self.subscribe_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(Subscription.objects.exists())

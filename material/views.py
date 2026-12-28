from django.db.models import Model
from django.urls import reverse
from drf_spectacular.utils import extend_schema, inline_serializer, extend_schema_view
from rest_framework import viewsets, generics, serializers
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.status import HTTP_502_BAD_GATEWAY
from stripe import StripeError

from material.models import Course, Lesson, Subscription
from material.paginators import MaterialPaginator
from material.serializers import CourseSerializer, LessonSerializer
from material.tasks import send_course_update
from users.permissions import IsModerator
from users.services import create_stripe_price, create_stripe_product, create_stripe_session


@extend_schema_view(create=extend_schema(request={'multipart/form-data': CourseSerializer}),
                    update=extend_schema(request={'multipart/form-data': CourseSerializer}), )
class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    pagination_class = MaterialPaginator

    def get_permissions(self):
        if self.action in ['create', 'destroy']:
            permission_classes = [IsAuthenticated(), (~IsModerator)()]
        else:
            permission_classes = [IsAuthenticated()]

        return permission_classes

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def get_queryset(self):
        if self.request.user.groups.filter(name='moderators').exists():
            return Course.objects.all().order_by('id')
        else:
            return Course.objects.filter(owner=self.request.user).order_by('id')

    @extend_schema(summary="Получение ссылки на оплату курса", request=None, responses={
        200: inline_serializer(name="CheckoutResponse", fields={"payment_url": serializers.URLField()})})
    @action(detail=True, methods=["post"])
    def checkout(self, request, pk=None):
        course = self.get_object()
        amount_in_cents = int(course.price * 100)
        if amount_in_cents < 50:
            raise ValidationError("Цена курса не может быть ниже 50 центов")
        else:
            swagger_path = reverse("schema-swagger-ui")
            redirect_url = request.build_absolute_uri(swagger_path)
            try:
                product = create_stripe_product(course)
                price = create_stripe_price(product, amount_in_cents)
                session = create_stripe_session(price, redirect_url, redirect_url, request.user.id, course.pk)
            except StripeError:
                return Response({"detail": "Не удалось создать ссылку на оплату"}, status=HTTP_502_BAD_GATEWAY)

        return Response({"payment_url": session.url})

    @extend_schema(summary='Подписка и отписка от курса', request=None, responses={
        200: inline_serializer(name='SubscriptionResponse', fields={'message': serializers.CharField()}), })
    @action(detail=True, methods=['post'])
    def subscribe(self, request, pk=None):
        user = self.request.user
        course = self.get_object()

        subscription = Subscription.objects.filter(user=user, course=course)

        if subscription.exists():
            subscription.delete()

            return Response({"message": "Подписка удалена"})

        else:
            Subscription.objects.create(user=user, course=course)

            return Response({"message": "Подписка добавлена"})

    def perform_update(self, serializer):
        course = serializer.save()
        send_course_update.delay_on_commit(course.pk)


@extend_schema_view(post=extend_schema(request={'multipart/form-data': LessonSerializer}), )
class LessonCreateView(generics.CreateAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer
    permission_classes = [IsAuthenticated, ~IsModerator]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class LessonListView(generics.ListAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer
    pagination_class = MaterialPaginator

    def get_queryset(self):
        if self.request.user.groups.filter(name='moderators').exists():
            return Lesson.objects.all().order_by('id')
        else:
            return Lesson.objects.filter(owner=self.request.user).order_by('id')


class LessonDetailView(generics.RetrieveAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer

    def get_queryset(self):
        if self.request.user.groups.filter(name='moderators').exists():
            return Lesson.objects.all()
        else:
            return Lesson.objects.filter(owner=self.request.user)


@extend_schema_view(put=extend_schema(request={'multipart/form-data': LessonSerializer}), )
class LessonUpdateView(generics.UpdateAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer

    def get_queryset(self):
        if self.request.user.groups.filter(name='moderators').exists():
            return Lesson.objects.all()
        else:
            return Lesson.objects.filter(owner=self.request.user)

    def perform_update(self, serializer):
        lesson = serializer.save()
        send_course_update.delay_on_commit(lesson.course_id)


class LessonDeleteView(generics.DestroyAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer
    permission_classes = [IsAuthenticated, ~IsModerator]

    def get_queryset(self):
        if self.request.user.groups.filter(name='moderators').exists():
            return Lesson.objects.all()
        else:
            return Lesson.objects.filter(owner=self.request.user)

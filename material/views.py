from drf_spectacular.utils import extend_schema, inline_serializer, extend_schema_view
from rest_framework import viewsets, generics, serializers
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from material.models import Course, Lesson, Subscription
from material.paginators import MaterialPaginator
from material.serializers import CourseSerializer, LessonSerializer
from users.permissions import IsModerator


@extend_schema_view(create=extend_schema(request={'multipart/form-data': CourseSerializer}),
                    update=extend_schema(request={'multipart/form-data': CourseSerializer}),)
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


class LessonDeleteView(generics.DestroyAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer
    permission_classes = [IsAuthenticated, ~IsModerator]

    def get_queryset(self):
        if self.request.user.groups.filter(name='moderators').exists():
            return Lesson.objects.all()
        else:
            return Lesson.objects.filter(owner=self.request.user)

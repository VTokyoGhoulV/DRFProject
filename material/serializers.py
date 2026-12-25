from rest_framework import serializers

from material.models import Lesson, Course, Subscription
from material.validators import UrlValidator, DescriptionValidator


class LessonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = '__all__'
        validators = [UrlValidator(field="video_url"), DescriptionValidator(field="description")]

        extra_kwargs = {'owner': {'read_only': True}}

    def validate_course(self, course):

        if self.instance:
            lesson_owner = self.instance.owner
        else:
            lesson_owner = self.context['request'].user

        if course.owner != lesson_owner:
            raise serializers.ValidationError('Владелец курса не совпадает с владельцем урока')

        return course


class CourseSerializer(serializers.ModelSerializer):
    lesson_count = serializers.IntegerField(read_only=True, source='lesson_set.all.count')
    lessons = LessonSerializer(many=True, read_only=True, source='lesson_set')
    is_subscribed = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = '__all__'
        validators = [DescriptionValidator(field="description")]

        extra_kwargs = {'owner': {'read_only': True}}

    def get_is_subscribed(self, course) -> bool:
        user = self.context['request'].user

        subscription = Subscription.objects.filter(user=user, course=course)
        return subscription.exists()

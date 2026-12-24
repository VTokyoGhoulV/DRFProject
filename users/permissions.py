from rest_framework import permissions


class IsModerator(permissions.BasePermission):
    def has_permission(self, request, view):
        group = request.user.groups.filter(name='moderators').exists()

        return group

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)
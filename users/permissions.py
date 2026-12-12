from rest_framework import permissions


class IsModerator(permissions.BasePermission):
    def has_permission(self, request, view):
        group = request.user.groups.filter(name='moderators').exists()

        return group
from rest_framework import permissions


class IsAdminOrStaff(permissions.BasePermission):
    """
    Permission for admin or staff users only
    """
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.role in ['ADMIN', 'STAFF']
        )


class IsVerifiedCitizen(permissions.BasePermission):
    """
    Permission for verified citizens only
    """
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.role == 'CITIZEN' and
            request.user.is_verified
        )


class IsRedemptionOwner(permissions.BasePermission):
    """
    Permission to check if user is the owner of the redemption
    """
    def has_object_permission(self, request, view, obj):
        return obj.citizen == request.user

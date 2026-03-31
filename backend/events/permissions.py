from rest_framework import permissions

class CanManageEvents(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return request.user and request.user.is_authenticated
        return request.user and request.user.is_authenticated and request.user.role in ['ADMIN', 'STAFF']

class CanScanEvents(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'CITIZEN' and request.user.is_verified and request.user.verification_status == 'VERIFIED'
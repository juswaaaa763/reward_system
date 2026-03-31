from rest_framework import permissions
from django.shortcuts import redirect
from django.urls import reverse

class IsAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'ADMIN'

class IsStaff(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'STAFF'

class IsAdminOrStaff(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.role in ['ADMIN', 'STAFF']
        )

class IsCitizen(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'CITIZEN'

class IsVerifiedCitizen(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.role == 'CITIZEN' and 
            request.user.is_verified and
            request.user.verification_status == 'VERIFIED'
        )

class IsStaffOrAdmin(permissions.BasePermission):
    """Staff can manage redemptions, verifications, and citizen accounts"""
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.role in ['STAFF', 'ADMIN']
        )


class IsBarangayStaff(permissions.BasePermission):
    """Staff can only access their assigned barangay's data"""
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.role == 'STAFF'
        )
    
    def has_object_permission(self, request, view, obj):
        # For User objects
        if hasattr(obj, 'barangay'):
            if hasattr(request.user, 'staff_profile') and request.user.staff_profile.assigned_barangay:
                return obj.barangay == request.user.staff_profile.assigned_barangay
        
        # For Event objects
        if hasattr(obj, 'location_barangay'):
            if hasattr(request.user, 'staff_profile') and request.user.staff_profile.assigned_barangay:
                return obj.location_barangay == request.user.staff_profile.assigned_barangay
        
        return False


class CanViewStaffPerformance(permissions.BasePermission):
    """Admins and supervisors can view staff performance"""
    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        
        if request.user.role == 'ADMIN':
            return True
        
        if request.user.role == 'STAFF':
            if hasattr(request.user, 'staff_profile'):
                return request.user.staff_profile.specialization == 'SUPERVISOR'
        
        return False


class IsMayor(permissions.BasePermission):
    """Mayor can view the executive overview of the system (read-only)"""
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'MAYOR'


class IsMayorOrAdmin(permissions.BasePermission):
    """Mayor and Admin can both access executive overview data"""
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.role in ['MAYOR', 'ADMIN']
        )


# Mixins for template-based views to enforce role-based access control
class AdminOnlyMixin:
    """Mixin to restrict access to Admin users only for template-based views"""
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('index')
        
        if request.user.role != 'ADMIN':
            # Redirect to appropriate dashboard based on role
            if request.user.role == 'STAFF':
                return redirect('staff-dashboard')
            elif request.user.role == 'CITIZEN':
                return redirect('citizen-dashboard')
            else:
                return redirect('index')
        
        return super().dispatch(request, *args, **kwargs)


class StaffOnlyMixin:
    """Mixin to restrict access to Staff users only for template-based views"""
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('index')
        
        if request.user.role != 'STAFF':
            # Redirect to appropriate dashboard based on role
            if request.user.role == 'ADMIN':
                return redirect('admin-dashboard')
            elif request.user.role == 'CITIZEN':
                return redirect('citizen-dashboard')
            else:
                return redirect('index')
        
        return super().dispatch(request, *args, **kwargs)


class AdminOrStaffMixin:
    """Mixin to restrict access to Admin or Staff users only for template-based views"""
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('index')
        
        if request.user.role not in ['ADMIN', 'STAFF']:
            # Redirect citizens to their dashboard
            if request.user.role == 'CITIZEN':
                return redirect('citizen-dashboard')
            else:
                return redirect('index')
        
        return super().dispatch(request, *args, **kwargs)


class CitizenOnlyMixin:
    """Mixin to restrict access to Citizen users only for template-based views"""
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('index')
        
        if request.user.role != 'CITIZEN':
            # Redirect to appropriate dashboard based on role
            if request.user.role == 'ADMIN':
                return redirect('admin-dashboard')
            elif request.user.role == 'STAFF':
                return redirect('staff-dashboard')
            else:
                return redirect('index')
        
        return super().dispatch(request, *args, **kwargs)


class MayorOnlyMixin:
    """Mixin to restrict access to Mayor users only for template-based views"""
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('index')

        if request.user.role != 'MAYOR':
            if request.user.role == 'ADMIN':
                return redirect('admin-dashboard')
            elif request.user.role == 'STAFF':
                return redirect('staff-dashboard')
            elif request.user.role == 'CITIZEN':
                return redirect('citizen-dashboard')
            else:
                return redirect('index')

        return super().dispatch(request, *args, **kwargs)
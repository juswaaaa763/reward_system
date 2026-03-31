from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.shortcuts import render, redirect
from django.views import View
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.db.models import Q, Count
from django.views.decorators.csrf import csrf_exempt
from datetime import timedelta
from . import models
from .models import User
from .serializers import (
    UserRegistrationSerializer,
    UserProfileSerializer,
    UserListSerializer,
    UserVerificationSerializer,
    StaffCreationSerializer,
    BarangaySerializer,
    AddressSerializer,
    AddressListSerializer,
    StaffProfileSerializer,
    ShiftSerializer,
    StaffPerformanceSerializer,
    BulkOperationSerializer,
    ActivityLogSerializer
)
from .email_utils import send_verification_email, send_rejection_email
from django.http import HttpResponse
from .permissions import IsAdminOrStaff, IsAdmin, IsMayor, CanViewStaffPerformance, AdminOnlyMixin, StaffOnlyMixin, AdminOrStaffMixin, CitizenOnlyMixin, MayorOnlyMixin

# API Views (existing)
@method_decorator(csrf_exempt, name='dispatch')
class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = [permissions.AllowAny]
    serializer_class = UserRegistrationSerializer
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        return Response({
            'message': 'Registration successful. Your account is pending verification.',
            'user': UserProfileSerializer(user).data
        }, status=status.HTTP_201_CREATED)

@method_decorator(csrf_exempt, name='dispatch')
class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')
        
        if not email or not password:
            return Response(
                {'error': 'Please provide both email and password'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user = authenticate(email=email, password=password)
        
        if user is None:
            return Response(
                {'error': 'Invalid credentials'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        if not user.is_active:
            return Response(
                {'error': 'Account is disabled'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Create Django session for template-based views
        from django.contrib.auth import login as django_login
        django_login(request, user)
        
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'message': 'Login successful',
            'user': UserProfileSerializer(user).data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }
        })


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_object(self):
        return self.request.user

class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        current_password = request.data.get('current_password')
        new_password = request.data.get('new_password')
        
        if not current_password or not new_password:
            return Response(
                {'error': 'Please provide both current and new password'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user = request.user
        
        # Verify current password
        if not user.check_password(current_password):
            return Response(
                {'error': 'Current password is incorrect'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Check password strength (optional)
        if len(new_password) < 8:
            return Response(
                {'error': 'New password must be at least 8 characters long'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Set new password
        user.set_password(new_password)
        user.save()
        
        return Response({
            'message': 'Password changed successfully'
        }, status=status.HTTP_200_OK)

class UserListView(generics.ListAPIView):
    serializer_class = UserListSerializer
    permission_classes = [IsAdminOrStaff]
    
    def get_queryset(self):
        queryset = User.objects.all()
        role = self.request.query_params.get('role', None)
        if role:
            queryset = queryset.filter(role=role)
        verification_status = self.request.query_params.get('verification_status', None)
        if verification_status:
            queryset = queryset.filter(verification_status=verification_status)
        is_active = self.request.query_params.get('is_active', None)
        if is_active is not None:
            # Convert string 'true'/'false' to boolean
            is_active_bool = is_active.lower() == 'true'
            queryset = queryset.filter(is_active=is_active_bool)
        return queryset


class PendingUsersView(generics.ListAPIView):
    serializer_class = UserListSerializer
    permission_classes = [IsAdminOrStaff]
    
    def get_queryset(self):
        return User.objects.filter(
            role='CITIZEN',
            verification_status='PENDING'
        )

class VerifyUserView(generics.UpdateAPIView):
    queryset = User.objects.filter(role='CITIZEN')
    serializer_class = UserVerificationSerializer
    permission_classes = [IsAdminOrStaff]
    
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        
        if instance.verification_status != 'PENDING':
            return Response(
                {'error': 'This user has already been verified or rejected'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        # Send email notification based on verification status
        email_sent = False
        if user.verification_status == 'VERIFIED':
            email_sent = send_verification_email(user)
            status_text = 'verified'
        elif user.verification_status == 'REJECTED':
            email_sent = send_rejection_email(user, reason=user.verification_notes or '')
            status_text = 'rejected'
        else:
            status_text = user.verification_status.lower()
        
        message = f'User account has been {status_text}'
        if email_sent:
            message += f' and email has been sent to {user.email}'
        else:
            message += ' but email could not be sent'
        
        return Response({
            'message': message,
            'email_sent': email_sent,
            'user': UserProfileSerializer(user).data
        })

class CreateStaffView(generics.CreateAPIView):
    serializer_class = StaffCreationSerializer
    permission_classes = [IsAdmin]
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        return Response({
            'message': 'Staff account created successfully',
            'user': UserProfileSerializer(user).data
        }, status=status.HTTP_201_CREATED)

class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()

            return Response({'message': 'Logout successful'})
        except Exception:
            return Response(
                {'error': 'Invalid token'},
                status=status.HTTP_400_BAD_REQUEST
            )


# Bulk Operations API
class BulkAwardPointsView(APIView):
    """
    Bulk award points to multiple users
    Admin/Staff only
    """
    permission_classes = [IsAdminOrStaff]

    def post(self, request):
        user_ids = request.data.get('user_ids', [])
        points = request.data.get('points', 0)
        reason = request.data.get('reason', 'Bulk points award')

        if not user_ids:
            return Response(
                {'error': 'Please provide user_ids'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if points <= 0:
            return Response(
                {'error': 'Points must be greater than 0'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Get citizens from the provided IDs
        users = User.objects.filter(
            id__in=user_ids,
            role='CITIZEN'
        )

        if not users.exists():
            return Response(
                {'error': 'No citizens found with the provided IDs'},
                status=status.HTTP_404_NOT_FOUND
            )

        success_count = 0
        for user in users:
            try:
                user.add_points(points)
                success_count += 1

                # Send notification
                from notifications.models import Notification
                Notification.objects.create(
                    user=user,
                    notification_type='POINTS_AWARDED',
                    title='Points Awarded',
                    body=f'You have been awarded {points} points. Reason: {reason}'
                )
            except Exception as e:
                continue

        return Response({
            'message': f'Successfully awarded {points} points to {success_count} users',
            'success_count': success_count
        })


class UserManagementView(APIView):
    """
    Bulk user management operations
    Admin only
    """
    permission_classes = [IsAdmin]

    def post(self, request):
        """
        Handle various user management actions
        """
        action = request.data.get('action')
        user_ids = request.data.get('user_ids', [])

        if not user_ids:
            return Response(
                {'error': 'Please provide user_ids'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if action == 'suspend':
            count = User.objects.filter(
                id__in=user_ids,
                role='CITIZEN'
            ).update(is_active=False)
            return Response({
                'message': f'{count} users suspended successfully'
            })

        elif action == 'activate':
            count = User.objects.filter(
                id__in=user_ids,
                role='CITIZEN'
            ).update(is_active=True)
            return Response({
                'message': f'{count} users activated successfully'
            })

        elif action == 'change_role':
            new_role = request.data.get('new_role')
            if new_role not in ['CITIZEN', 'STAFF']:
                return Response(
                    {'error': 'Invalid role. Must be CITIZEN or STAFF'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            count = User.objects.filter(
                id__in=user_ids
            ).update(role=new_role)
            return Response({
                'message': f'{count} users updated to {new_role} role'
            })

        else:
            return Response(
                {'error': 'Invalid action. Must be: suspend, activate, or change_role'},
                status=status.HTTP_400_BAD_REQUEST
            )


class UserStatsView(APIView):
    """
    Get statistics for user management dashboard
    Admin/Staff only
    """
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        total_users = User.objects.filter(role='CITIZEN').count()
        verified_users = User.objects.filter(role='CITIZEN', verification_status='VERIFIED').count()
        pending_users = User.objects.filter(role='CITIZEN', verification_status='PENDING').count()
        suspended_users = User.objects.filter(role='CITIZEN', is_active=False).count()

        return Response({
            'total_users': total_users,
            'verified_users': verified_users,
            'pending_users': pending_users,
            'suspended_users': suspended_users
        })


class MayorOverviewAPIView(APIView):
    """
    Read-only executive overview for the Mayor role.
    Provides comprehensive system statistics for high-level governance visibility.
    GET /api/mayor/overview/
    """
    permission_classes = [IsMayor]

    def get(self, request):
        from events.models import Event, EventAttendance
        from rewards.models import Item, Redemption
        from gamification.models import Achievement, UserAchievement
        from django.db.models import Sum, Avg

        now = timezone.now()
        today = now.date()
        thirty_days_ago = now - timedelta(days=30)
        ninety_days_ago = now - timedelta(days=90)

        # Citizens
        citizen_qs = User.objects.filter(role='CITIZEN')
        total_citizens = citizen_qs.count()
        verified_citizens = citizen_qs.filter(verification_status='VERIFIED').count()
        pending_citizens = citizen_qs.filter(verification_status='PENDING').count()
        rejected_citizens = citizen_qs.filter(verification_status='REJECTED').count()
        suspended_citizens = citizen_qs.filter(is_active=False).count()
        new_this_month = citizen_qs.filter(date_joined__gte=thirty_days_ago).count()

        # Staff
        total_staff = User.objects.filter(role='STAFF').count()

        # Points economy
        points_agg = citizen_qs.aggregate(total=Sum('points_balance'), avg=Avg('points_balance'))
        total_points = points_agg['total'] or 0
        avg_points = round(points_agg['avg'] or 0, 1)

        total_points_redeemed = Redemption.objects.filter(
            status__in=['APPROVED', 'CLAIMED']
        ).aggregate(total=Sum('total_points'))['total'] or 0

        top_earners = list(
            citizen_qs.filter(verification_status='VERIFIED')
            .order_by('-points_balance')
            .values('id', 'first_name', 'last_name', 'barangay', 'points_balance')[:10]
        )

        barangay_points = list(
            citizen_qs.filter(barangay__isnull=False)
            .values('barangay')
            .annotate(
                total_points=Sum('points_balance'),
                citizen_count=Count('id'),
            )
            .order_by('-total_points')
        )

        # Events
        total_events = Event.objects.count()
        upcoming_events = Event.objects.filter(event_date__gt=today, is_active=True).count()
        past_events = Event.objects.filter(event_date__lt=today).count()
        events_this_month = Event.objects.filter(event_date__gte=thirty_days_ago.date()).count()
        total_attendances = EventAttendance.objects.filter(is_verified=True).count()

        recent_events = list(
            Event.objects.filter(event_date__gte=ninety_days_ago.date())
            .annotate(attendance_count=Count('attendances', filter=Q(attendances__is_verified=True)))
            .order_by('-event_date')
            .values('id', 'title', 'event_date', 'location', 'reward_points', 'attendance_count')[:10]
        )

        # Rewards & Redemptions
        total_active_items = Item.objects.filter(is_active=True).count()
        total_redemptions = Redemption.objects.count()
        pending_redemptions = Redemption.objects.filter(status='PENDING').count()
        approved_redemptions = Redemption.objects.filter(status='APPROVED').count()
        claimed_redemptions = Redemption.objects.filter(status='CLAIMED').count()

        most_redeemed = list(
            Item.objects.annotate(
                times_redeemed=Count(
                    'redemptions',
                    filter=Q(redemptions__status__in=['APPROVED', 'CLAIMED'])
                )
            )
            .order_by('-times_redeemed')
            .values('id', 'name', 'category', 'points_cost', 'times_redeemed')[:5]
        )

        # Achievements
        total_achievements_unlocked = UserAchievement.objects.count()
        citizens_with_achievements = UserAchievement.objects.values('user').distinct().count()

        # Barangay engagement breakdown
        barangay_engagement = list(
            citizen_qs.filter(barangay__isnull=False)
            .values('barangay')
            .annotate(
                citizen_count=Count('id'),
                verified_count=Count('id', filter=Q(verification_status='VERIFIED')),
                total_points=Sum('points_balance'),
            )
            .order_by('-citizen_count')
        )

        return Response({
            'citizens': {
                'total': total_citizens,
                'verified': verified_citizens,
                'pending': pending_citizens,
                'rejected': rejected_citizens,
                'suspended': suspended_citizens,
                'new_this_month': new_this_month,
                'verification_rate': round(verified_citizens / total_citizens * 100, 1) if total_citizens else 0,
            },
            'staff': {
                'total': total_staff,
            },
            'points': {
                'total_in_circulation': total_points,
                'average_per_citizen': avg_points,
                'total_redeemed': total_points_redeemed,
                'top_earners': top_earners,
                'by_barangay': barangay_points,
            },
            'events': {
                'total': total_events,
                'upcoming': upcoming_events,
                'past': past_events,
                'this_month': events_this_month,
                'total_attendances': total_attendances,
                'recent': recent_events,
            },
            'rewards': {
                'active_items': total_active_items,
                'total_redemptions': total_redemptions,
                'pending': pending_redemptions,
                'approved': approved_redemptions,
                'claimed': claimed_redemptions,
                'total_points_redeemed': total_points_redeemed,
                'most_redeemed': most_redeemed,
            },
            'achievements': {
                'total_unlocked': total_achievements_unlocked,
                'citizens_with_achievements': citizens_with_achievements,
            },
            'community': {
                'barangay_engagement': barangay_engagement,
            },
            'generated_at': now.isoformat(),
        })


class UserDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a specific user
    Admin can do everything
    Staff can view and update citizen profiles
    Users can view their own profile
    """
    queryset = User.objects.all()
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        """Allow users to view their own profile, admins can do everything"""
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        if self.request.method in ['PUT', 'PATCH']:
            # Staff can update, admins can do everything
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsAdmin()]
    
    def get_object(self):
        obj = super().get_object()
        # Allow users to view their own profile
        if self.request.method == 'GET':
            if self.request.user == obj:
                return obj
            # Allow staff and admin to view any profile
            if self.request.user.role in ['ADMIN', 'STAFF']:
                return obj
        
        # Allow staff to edit citizens and admins to edit anyone
        if self.request.method in ['PUT', 'PATCH']:
            if self.request.user.role == 'ADMIN':
                return obj
            # Staff can only update citizen profiles
            if self.request.user.role == 'STAFF' and obj.role == 'CITIZEN':
                return obj
            self.permission_denied(self.request)
        
        # Only admins can delete
        if self.request.user.role != 'ADMIN':
            self.permission_denied(self.request)
        return obj


class UserSuspendView(APIView):
    """
    Suspend a user account (admin and staff can suspend citizens)
    POST /api/users/{id}/suspend/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, pk):
        # Check if user is admin or staff
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'You do not have permission to suspend users'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            user = User.objects.get(pk=pk, role='CITIZEN')
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        user.is_active = False
        user.save()
        
        # Log suspension reason if provided
        reason = request.data.get('reason', '') if request.data else ''
        
        return Response({
            'message': f'User {user.email} has been suspended',
            'user': {
                'id': user.id,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'is_active': user.is_active
            }
        })


class UserUnsuspendView(APIView):
    """
    Unsuspend a user account (admin and staff can unsuspend citizens)
    POST /api/users/{id}/unsuspend/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, pk):
        # Check if user is admin or staff
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'You do not have permission to unsuspend users'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            user = User.objects.get(pk=pk, role='CITIZEN')
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        user.is_active = True
        user.save()
        
        return Response({
            'message': f'User {user.email} has been unsuspended',
            'user': {
                'id': user.id,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'is_active': user.is_active
            }
        })


# Duplicate Detection and Verification Views
class CheckDuplicateView(APIView):
    """Check for potential duplicate registrations based on identification"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """
        Check for duplicates based on:
        - Email
        - Voter ID
        - National ID
        - Name + Birthdate combination
        """
        email = request.data.get('email', '').strip()
        voter_id = request.data.get('voter_id', '').strip()
        national_id = request.data.get('national_id', '').strip()
        first_name = request.data.get('first_name', '').strip()
        last_name = request.data.get('last_name', '').strip()
        birthdate = request.data.get('birthdate')
        
        duplicates = {
            'email': [],
            'voter_id': [],
            'national_id': [],
            'name_birthdate': [],
            'has_duplicates': False
        }
        
        # Check email (exact match)
        if email:
            existing = User.objects.filter(email=email).exclude(id=request.user.id if request.user.is_authenticated else None)
            if existing.exists():
                duplicates['email'] = [{
                    'id': u.id,
                    'name': u.get_full_name(),
                    'email': u.email,
                    'registered': u.date_joined.strftime('%Y-%m-%d')
                } for u in existing]
                duplicates['has_duplicates'] = True
        
        # Check voter ID
        if voter_id:
            existing = User.objects.filter(voter_id=voter_id).exclude(id=request.user.id if request.user.is_authenticated else None)
            if existing.exists():
                duplicates['voter_id'] = [{
                    'id': u.id,
                    'name': u.get_full_name(),
                    'voter_id': u.voter_id,
                    'registered': u.date_joined.strftime('%Y-%m-%d')
                } for u in existing]
                duplicates['has_duplicates'] = True
        
        # Check national ID
        if national_id:
            existing = User.objects.filter(national_id=national_id).exclude(id=request.user.id if request.user.is_authenticated else None)
            if existing.exists():
                duplicates['national_id'] = [{
                    'id': u.id,
                    'name': u.get_full_name(),
                    'national_id': u.national_id,
                    'registered': u.date_joined.strftime('%Y-%m-%d')
                } for u in existing]
                duplicates['has_duplicates'] = True
        
        # Check name + birthdate combination
        if first_name and last_name and birthdate:
            existing = User.objects.filter(
                first_name__iexact=first_name,
                last_name__iexact=last_name,
                birthdate=birthdate
            ).exclude(id=request.user.id if request.user.is_authenticated else None)
            if existing.exists():
                duplicates['name_birthdate'] = [{
                    'id': u.id,
                    'name': u.get_full_name(),
                    'birthdate': u.birthdate.strftime('%Y-%m-%d'),
                    'registered': u.date_joined.strftime('%Y-%m-%d')
                } for u in existing]
                duplicates['has_duplicates'] = True
        
        return Response(duplicates, status=status.HTTP_200_OK)


class VerificationDataCheckView(APIView):
    """Verify citizen is from Naval, Biliran"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """Check if user provided proper Naval, Biliran location data"""
        barangay = request.data.get('barangay', '').strip()
        purok = request.data.get('purok', '').strip()
        
        # List of valid barangays in Naval, Biliran
        valid_barangays = [
            'Bairan', 'Caibiran', 'Cabugao', 'Caraycaray', 'Catayeran', 'Dalahican',
            'Ginanuran', 'Higatangan', 'Lambujon', 'Lambug', 'Lipata', 'Mahayag',
            'Nabuas', 'Palangian', 'Poblacion', 'San Fernando', 'San Vicente'
        ]
        
        errors = []
        
        if not barangay:
            errors.append('Barangay is required')
        elif barangay.title() not in [b.title() for b in valid_barangays]:
            errors.append(f'Invalid barangay. Must be one of: {", ".join(valid_barangays)}')
        
        if not purok:
            errors.append('Purok/Subdivision is required')
        
        return Response({
            'is_valid': len(errors) == 0,
            'errors': errors,
            'valid_barangays': valid_barangays
        }, status=status.HTTP_200_OK)


# Web Views (NEW)
class IndexView(View):
    def get(self, request):
        # Check if user is authenticated via Authorization header or cookies
        auth_header = request.META.get('HTTP_AUTHORIZATION', '')
        token = None
        
        # Try to get token from Authorization header
        if auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]
        else:
            # Try to get token from cookies
            token = request.COOKIES.get('access_token')
        
        if token:
            # User is logged in, redirect to appropriate dashboard
            try:
                from rest_framework_simplejwt.tokens import AccessToken
                decoded_token = AccessToken(token)
                user_id = decoded_token['user_id']
                user = User.objects.get(id=user_id)
                
                # Redirect based on user role
                if user.role == 'ADMIN':
                    return redirect('admin-dashboard')
                elif user.role == 'STAFF':
                    return redirect('staff-dashboard')
                elif user.role == 'MAYOR':
                    return redirect('mayor-dashboard')
                else:  # CITIZEN
                    return redirect('citizen-dashboard')
            except Exception as e:
                # Token is invalid, proceed to show landing page
                pass
        
        return render(request, 'index.html')

class RegisterPageView(View):
    def get(self, request):
        return render(request, 'register.html')

class AdminDashboardView(AdminOnlyMixin, View):
    def get(self, request):
        return render(request, 'admin/dashboard_modern.html')

class AdminEventsView(AdminOnlyMixin, View):
    def get(self, request):
        return render(request, 'admin/events.html')

class AdminCreateEventView(AdminOnlyMixin, View):
    def get(self, request):
        return render(request, 'admin/create-event.html')

class AdminVerifyCitizensView(AdminOnlyMixin, View):
    def get(self, request):
        return render(request, 'admin/verify-citizens.html')

class AdminManageItemsView(AdminOnlyMixin, View):
    def get(self, request):
        return render(request, 'admin/manage_items.html')

class AdminManageRedemptionsView(AdminOnlyMixin, View):
    def get(self, request):
        return render(request, 'admin/manage_redemptions.html')

class AdminScanQRView(AdminOnlyMixin, View):
    def get(self, request):
        return render(request, 'admin/scan_qr.html')

class AdminAnalyticsView(AdminOnlyMixin, View):
    def get(self, request):
        return render(request, 'admin/analytics.html')

@method_decorator(login_required(login_url='/login/'), name='dispatch')
class CitizenDashboardView(CitizenOnlyMixin, View):
    def get(self, request):
        return render(request, 'citizen/dashboard.html')

@method_decorator(login_required(login_url='/login/'), name='dispatch')
class CitizenEventsView(CitizenOnlyMixin, View):
    def get(self, request):
        return render(request, 'citizen/events.html')

@method_decorator(login_required(login_url='/login/'), name='dispatch')
class CitizenAttendanceView(CitizenOnlyMixin, View):
    def get(self, request):
        return render(request, 'citizen/attendance.html')

@method_decorator(login_required(login_url='/login/'), name='dispatch')
class CitizenRewardsView(CitizenOnlyMixin, View):
    def get(self, request):
        return render(request, 'citizen/rewards.html')

@method_decorator(login_required(login_url='/login/'), name='dispatch')
class CitizenRedemptionsView(CitizenOnlyMixin, View):
    def get(self, request):
        return render(request, 'citizen/redemptions.html')

@method_decorator(login_required(login_url='/login/'), name='dispatch')
class CitizenProfileView(CitizenOnlyMixin, View):
    def get(self, request):
        return render(request, 'citizen/profile.html')

@method_decorator(login_required(login_url='/login/'), name='dispatch')
class CitizenNotificationsView(CitizenOnlyMixin, View):
    def get(self, request):
        return render(request, 'citizen/notifications.html')

class AdminManageUsersView(AdminOnlyMixin, View):
    def get(self, request):
        return render(request, 'admin/manage_users.html')

class AdminManageSuspensionsView(AdminOnlyMixin, View):
    """Admin management of user suspensions"""
    def get(self, request):
        return render(request, 'admin/manage_suspensions.html')

class AdminManageLocationsView(AdminOnlyMixin, View):
    """Admin management of barangays and addresses/puroks"""
    def get(self, request):
        return render(request, 'admin/manage_locations.html')

class MayorDashboardView(MayorOnlyMixin, View):
    """Mayor executive overview dashboard — read-only system overview"""
    def get(self, request):
        return render(request, 'mayor/dashboard.html')


class StaffDashboardView(StaffOnlyMixin, View):
    """Staff dashboard for managing redemptions and citizen verification"""
    def get(self, request):
        return render(request, 'staff/dashboard.html')

class StaffManageRedemptionsView(StaffOnlyMixin, View):
    """Staff can manage reward redemptions"""
    def get(self, request):
        return render(request, 'staff/manage_redemptions.html')

class StaffManageCitizensView(StaffOnlyMixin, View):
    """Staff can manage and verify citizen registrations"""
    def get(self, request):
        return render(request, 'staff/staff_citizens.html')

class StaffVerifyCitizensView(StaffOnlyMixin, View):
    """Alias for StaffManageCitizensView - redirects to unified citizens management page"""
    def get(self, request):
        return render(request, 'staff/staff_citizens.html')

class StaffAccountsView(StaffOnlyMixin, View):
    """Manage staff accounts and permissions"""
    def get(self, request):
        return render(request, 'staff/staff_accounts.html')

class StaffEventsView(StaffOnlyMixin, View):
    """Staff can manage events and attendance"""
    def get(self, request):
        return render(request, 'staff/staff_events.html')

class StaffCreateEventView(StaffOnlyMixin, View):
    """Staff interface for creating new events"""
    def get(self, request):
        return render(request, 'staff/create-event.html')

class StaffEditEventView(StaffOnlyMixin, View):
    """Staff interface for editing events"""
    def get(self, request, event_id):
        return render(request, 'staff/edit-event.html', {'event_id': event_id})

class StaffAnalyticsView(StaffOnlyMixin, View):
    """Staff dashboard for viewing system analytics"""
    def get(self, request):
        return render(request, 'staff/analytics.html')

class StaffBulkOperationsView(StaffOnlyMixin, View):
    """Staff interface for bulk operations"""
    def get(self, request):
        return render(request, 'staff/bulk_operations.html')

class StaffScanQRView(StaffOnlyMixin, View):
    """Staff interface for scanning redemption QR codes"""
    def get(self, request):
        return render(request, 'staff/staff_scan_qr.html')

# Barangay and Address API Views
class BarangayListCreateView(generics.ListCreateAPIView):
    "List and create barangays"
    queryset = models.Barangay.objects.filter(is_active=True).order_by('name')
    serializer_class = BarangaySerializer
    
    def get_permissions(self):
        if self.request.method == 'GET':
            return [AllowAny()]  # Allow public access to list barangays
        if self.request.method in ['POST', 'PUT', 'DELETE']:
            return [IsAuthenticated(), IsAdmin()]
        return [IsAuthenticated()]
    
    def get_queryset(self):
        if self.request.user.is_authenticated:
            if self.request.user.is_superuser or self.request.user.role == 'ADMIN':
                return models.Barangay.objects.all().order_by('name')
        return models.Barangay.objects.filter(is_active=True).order_by('name')


class BarangayDetailView(generics.RetrieveUpdateDestroyAPIView):
    "Retrieve, update, or delete a barangay"
    queryset = models.Barangay.objects.all()
    serializer_class = BarangaySerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsAdmin()]


class AddressListCreateView(generics.ListCreateAPIView):
    "List and create addresses/puroks by barangay"
    serializer_class = AddressListSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        barangay_id = self.request.query_params.get('barangay_id')
        queryset = models.Address.objects.filter(is_active=True).order_by('barangay', 'purok')
        
        if barangay_id:
            queryset = queryset.filter(barangay_id=barangay_id)
        
        if not (self.request.user.is_superuser or self.request.user.role == 'ADMIN'):
            queryset = queryset.filter(is_active=True)
        
        return queryset
    
    def get_permissions(self):
        if self.request.method in ['POST', 'PUT', 'DELETE']:
            return [IsAuthenticated(), IsAdmin()]
        return [IsAuthenticated()]


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    "Retrieve, update, or delete an address"
    queryset = models.Address.objects.all()
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsAdmin()]


# ============================================================================
# STAFF MANAGEMENT VIEWS - Barangay Access, Shifts, Performance, Bulk Ops
# ============================================================================

class StaffProfileView(generics.RetrieveUpdateAPIView):
    """Get/update staff member's profile and barangay assignment (admin only)"""
    queryset = models.StaffProfile.objects.all()
    permission_classes = [IsAdmin]
    
    def get_object(self):
        staff_id = self.kwargs.get('staff_id')
        return models.StaffProfile.objects.get(user_id=staff_id)


class ShiftListCreateView(generics.ListCreateAPIView):
    """List and create shifts for staff members"""
    queryset = models.Shift.objects.all()
    permission_classes = [IsAdmin]
    
    def get_queryset(self):
        queryset = models.Shift.objects.all().order_by('-start_time')
        
        # Filter by staff if querying
        staff_id = self.request.query_params.get('staff_id')
        if staff_id:
            queryset = queryset.filter(staff_id=staff_id)
        
        # Filter by barangay
        barangay_id = self.request.query_params.get('barangay_id')
        if barangay_id:
            queryset = queryset.filter(barangay_id=barangay_id)
        
        # Filter by status
        status = self.request.query_params.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        return queryset
    
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class ShiftDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a shift"""
    queryset = models.Shift.objects.all()
    permission_classes = [IsAdmin]


class StaffPerformanceDashboardView(APIView):
    """Get performance metrics for a staff member"""
    permission_classes = [CanViewStaffPerformance]
    
    def get(self, request, staff_id):
        staff = User.objects.get(id=staff_id, role='STAFF')
        
        # Check if user can view this staff's performance
        if not request.user.is_superuser and not request.user.role == 'ADMIN':
            if hasattr(request.user, 'staff_profile'):
                if request.user.staff_profile.assigned_barangay != staff.staff_profile.assigned_barangay:
                    return Response(
                        {'detail': 'You can only view performance for staff in your barangay'},
                        status=status.HTTP_403_FORBIDDEN
                    )
        
        try:
            profile = staff.staff_profile
            
            # Get recent performance records (last 7 days)
            from datetime import timedelta
            from django.utils import timezone
            seven_days_ago = timezone.now() - timedelta(days=7)
            recent_performance = models.StaffPerformance.objects.filter(
                staff=staff,
                date__gte=seven_days_ago
            ).values('date').annotate(
                total_verifications=models.Sum('verifications_completed'),
                total_attendances=models.Sum('attendances_processed'),
                total_points=models.Sum('points_awarded')
            )
            
            return Response({
                'staff': UserProfileSerializer(staff).data,
                'profile': {
                    'specialization': profile.get_specialization_display(),
                    'assigned_barangay': profile.assigned_barangay.name if profile.assigned_barangay else None,
                    'is_on_duty': profile.is_on_duty,
                    'total_verifications': profile.total_verifications,
                    'total_attendances': profile.total_attendances,
                    'total_points_awarded': profile.total_points_awarded,
                    'performance_percentage': profile.get_performance_percentage(),
                },
                'recent_performance': list(recent_performance),
                'current_shifts': ShiftSerializer(
                    models.Shift.objects.filter(staff=staff, status__in=['SCHEDULED', 'ACTIVE']),
                    many=True
                ).data,
            })
        except models.StaffProfile.DoesNotExist:
            return Response(
                {'detail': 'Staff profile not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class StaffListView(generics.ListCreateAPIView):
    """List all staff members or create a new staff member"""
    permission_classes = [IsAdminOrStaff]
    serializer_class = UserListSerializer
    
    def get_queryset(self):
        return User.objects.filter(role__in=['STAFF', 'MANAGER']).order_by('-date_joined')
    
    def perform_create(self, serializer):
        user = serializer.save(role='STAFF')
        models.StaffProfile.objects.create(user=user)


class StaffDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a staff member"""
    permission_classes = [IsAdminOrStaff]
    serializer_class = UserListSerializer
    queryset = User.objects.filter(role__in=['STAFF', 'MANAGER'])
    
    def perform_destroy(self, instance):
        # Instead of deleting, deactivate the user
        instance.is_active = False
        instance.save()


class StaffDeactivateView(APIView):
    """Deactivate a staff member"""
    permission_classes = [IsAdmin]
    
    def post(self, request, pk):
        try:
            staff = User.objects.get(id=pk, role__in=['STAFF', 'MANAGER'])
            staff.is_active = False
            staff.save()
            return Response(
                {'detail': 'Staff member deactivated successfully'},
                status=status.HTTP_200_OK
            )
        except User.DoesNotExist:
            return Response(
                {'detail': 'Staff member not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class BulkAwardPointsView(APIView):
    """Award points to multiple users at once"""
    permission_classes = [IsAdminOrStaff]
    
    def post(self, request):
        user_ids = request.data.get('user_ids', [])
        points = request.data.get('points', 0)
        reason = request.data.get('reason', 'Bulk award')
        
        if not user_ids or not points:
            return Response(
                {'detail': 'user_ids and points are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create bulk operation record
        bulk_op = models.BulkOperation.objects.create(
            operation_type='AWARD_POINTS',
            status='PROCESSING',
            performed_by=request.user,
            total_records=len(user_ids),
            parameters={'points': points, 'reason': reason},
            selected_users=user_ids
        )
        
        try:
            successful = 0
            failed = 0
            
            for user_id in user_ids:
                try:
                    user = User.objects.get(id=user_id)
                    user.points_balance += points
                    user.save()
                    
                    # Log activity
                    from notifications.utils import notify_points_awarded
                    try:
                        notify_points_awarded(user, points, reason)
                    except:
                        pass
                    
                    successful += 1
                except User.DoesNotExist:
                    failed += 1
            
            bulk_op.successful_records = successful
            bulk_op.failed_records = failed
            bulk_op.status = 'COMPLETED'
            bulk_op.completed_at = timezone.now()
            bulk_op.save()
            
            # Update staff performance
            if hasattr(request.user, 'staff_profile'):
                request.user.staff_profile.total_points_awarded += (successful * points)
                request.user.staff_profile.save()
            
            return Response({
                'bulk_operation_id': bulk_op.id,
                'successful': successful,
                'failed': failed,
                'total': len(user_ids),
            }, status=status.HTTP_200_OK)
        
        except Exception as e:
            bulk_op.status = 'FAILED'
            bulk_op.error_details = str(e)
            bulk_op.save()
            return Response(
                {'detail': f'Bulk operation failed: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )


class BulkVerifyUsersView(APIView):
    """Verify multiple users at once"""
    permission_classes = [IsAdminOrStaff]
    
    def post(self, request):
        user_ids = request.data.get('user_ids', [])
        verification_status = request.data.get('status', 'VERIFIED')
        notes = request.data.get('notes', '')
        
        if not user_ids:
            return Response(
                {'detail': 'user_ids is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if verification_status not in ['VERIFIED', 'REJECTED']:
            return Response(
                {'detail': 'status must be VERIFIED or REJECTED'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        bulk_op = models.BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PROCESSING',
            performed_by=request.user,
            total_records=len(user_ids),
            parameters={'status': verification_status},
            selected_users=user_ids
        )
        
        try:
            successful = 0
            failed = 0
            
            for user_id in user_ids:
                try:
                    user = User.objects.get(id=user_id)
                    user.verification_status = verification_status
                    if verification_status == 'VERIFIED':
                        user.is_verified = True
                    else:
                        user.is_verified = False
                    user.verified_by = request.user
                    user.verified_at = timezone.now()
                    user.save()
                    successful += 1
                except User.DoesNotExist:
                    failed += 1
            
            bulk_op.successful_records = successful
            bulk_op.failed_records = failed
            bulk_op.status = 'COMPLETED'
            bulk_op.completed_at = timezone.now()
            bulk_op.save()
            
            # Update staff performance
            if hasattr(request.user, 'staff_profile'):
                request.user.staff_profile.total_verifications += successful
                request.user.staff_profile.save()
            
            return Response({
                'bulk_operation_id': bulk_op.id,
                'successful': successful,
                'failed': failed,
                'total': len(user_ids),
            }, status=status.HTTP_200_OK)
        
        except Exception as e:
            bulk_op.status = 'FAILED'
            bulk_op.error_details = str(e)
            bulk_op.save()
            return Response(
                {'detail': f'Bulk operation failed: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )


class BulkOperationHistoryView(generics.ListAPIView):
    """View history of bulk operations"""
    queryset = models.BulkOperation.objects.all()
    permission_classes = [IsAdminOrStaff]
    
    def get_queryset(self):
        queryset = models.BulkOperation.objects.all().order_by('-created_at')
        
        if not self.request.user.is_superuser and self.request.user.role != 'ADMIN':
            # Non-admins can only see their own bulk operations
            queryset = queryset.filter(performed_by=self.request.user)
        
        return queryset


# ============================================================================
# ACTIVITY LOGGING VIEWS - Audit trails and compliance
# ============================================================================

class ActivityLogListView(generics.ListAPIView):
    """List activity logs with filtering and search"""
    queryset = models.ActivityLog.objects.all()
    serializer_class = ActivityLogSerializer
    permission_classes = [IsAdminOrStaff]
    
    def get_queryset(self):
        queryset = models.ActivityLog.objects.all().order_by('-created_at')
        
        # Filter by action
        action = self.request.query_params.get('action')
        if action:
            queryset = queryset.filter(action=action)
        
        # Filter by resource type
        resource_type = self.request.query_params.get('resource_type')
        if resource_type:
            queryset = queryset.filter(resource_type=resource_type)
        
        # Filter by status
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        # Filter by user
        user_id = self.request.query_params.get('user_id')
        if user_id:
            queryset = queryset.filter(performed_by_id=user_id)
        
        # Date range filter
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)
        
        # Search in description
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(Q(description__icontains=search) | Q(error_details__icontains=search))
        
        # Only admins can see all logs, staff only see logs they performed
        if not self.request.user.is_superuser and self.request.user.role != 'ADMIN':
            queryset = queryset.filter(performed_by=self.request.user)
        
        return queryset


class ActivityLogDetailView(generics.RetrieveAPIView):
    """Get detailed activity log entry"""
    queryset = models.ActivityLog.objects.all()
    serializer_class = ActivityLogSerializer
    permission_classes = [IsAdminOrStaff]


class ActivityLogStatsView(APIView):
    """Get activity statistics and summary"""
    permission_classes = [IsAdmin]
    
    def get(self, request):
        try:
            # Time filters
            today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
            week_ago = today - timedelta(days=7)
            month_ago = today - timedelta(days=30)
            
            # Get stats
            stats = {
                'today': {
                    'total_actions': models.ActivityLog.objects.filter(created_at__gte=today).count(),
                    'successful': models.ActivityLog.objects.filter(created_at__gte=today, status='SUCCESS').count(),
                    'failed': models.ActivityLog.objects.filter(created_at__gte=today, status='FAILURE').count(),
                },
                'week': {
                    'total_actions': models.ActivityLog.objects.filter(created_at__gte=week_ago).count(),
                    'by_action': list(
                        models.ActivityLog.objects.filter(created_at__gte=week_ago)
                        .values('action')
                        .annotate(count=Count('id'))
                        .order_by('-count')[:10]
                    ),
                },
                'month': {
                    'total_actions': models.ActivityLog.objects.filter(created_at__gte=month_ago).count(),
                    'by_user': list(
                        models.ActivityLog.objects.filter(created_at__gte=month_ago)
                        .values('performed_by_id', 'performed_by__first_name', 'performed_by__last_name')
                        .annotate(count=Count('id'))
                        .order_by('-count')[:10]
                    ),
                    'by_resource_type': list(
                        models.ActivityLog.objects.filter(created_at__gte=month_ago)
                        .values('resource_type')
                        .annotate(count=Count('id'))
                        .order_by('-count')
                    ),
                },
                'failed_actions': list(
                    models.ActivityLog.objects.filter(status='FAILURE')
                    .order_by('-created_at')[:10]
                    .values('id', 'action', 'resource_type', 'error_details', 'created_at')
                ),
            }
            
            return Response(stats)
        except Exception as e:
            return Response(
                {'detail': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class UserActivityLogView(generics.ListAPIView):
    """Get activity logs for a specific user"""
    serializer_class = ActivityLogSerializer
    permission_classes = [IsAdminOrStaff]
    
    def get_queryset(self):
        user_id = self.kwargs.get('user_id')
        queryset = models.ActivityLog.objects.filter(performed_by_id=user_id).order_by('-created_at')
        
        # Only admins can view other users' logs
        if not self.request.user.is_superuser and self.request.user.role != 'ADMIN':
            if self.request.user.id != user_id:
                return models.ActivityLog.objects.none()
        
        return queryset


class ResourceActivityLogView(generics.ListAPIView):
    """Get activity logs for a specific resource (user, event, etc.)"""
    serializer_class = ActivityLogSerializer
    permission_classes = [IsAdminOrStaff]
    
    def get_queryset(self):
        resource_type = self.kwargs.get('resource_type')
        resource_id = self.kwargs.get('resource_id')
        
        return models.ActivityLog.objects.filter(
            resource_type=resource_type,
            resource_id=resource_id
        ).order_by('-created_at')

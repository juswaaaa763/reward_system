from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from django.db.models import Count, Sum, Q
from django.utils import timezone
from . import models
from .models import User
from .email_utils import send_verification_email, send_rejection_email
from rewards.models import Redemption
from events.models import EventAttendance


# Custom Filters
class VerificationStatusFilter(admin.SimpleListFilter):
    title = 'Verification Status'
    parameter_name = 'verification_status'
    
    def lookups(self, request, model_admin):
        return [
            ('PENDING', 'Pending Verification'),
            ('VERIFIED', 'Verified'),
            ('REJECTED', 'Rejected'),
        ]
    
    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(verification_status=self.value())
        return queryset


class PointsRangeFilter(admin.SimpleListFilter):
    title = 'Points Balance Range'
    parameter_name = 'points_range'
    
    def lookups(self, request, model_admin):
        return [
            ('0-100', '0-100 points'),
            ('101-500', '101-500 points'),
            ('501-1000', '501-1000 points'),
            ('1000+', '1000+ points'),
        ]
    
    def queryset(self, request, queryset):
        if self.value() == '0-100':
            return queryset.filter(points_balance__range=(0, 100))
        elif self.value() == '101-500':
            return queryset.filter(points_balance__range=(101, 500))
        elif self.value() == '501-1000':
            return queryset.filter(points_balance__range=(501, 1000))
        elif self.value() == '1000+':
            return queryset.filter(points_balance__gte=1000)
        return queryset


# Bulk Actions - WITH EMAIL NOTIFICATIONS
def bulk_verify_users_with_email(modeladmin, request, queryset):
    """Bulk verify multiple pending users and send verification emails"""
    users_to_verify = queryset.filter(verification_status='PENDING')
    verified_count = 0
    email_count = 0
    failed_emails = 0
    
    for user in users_to_verify:
        user.verification_status = 'VERIFIED'
        user.is_verified = True
        user.verified_by = request.user
        user.verified_at = timezone.now()
        user.save()
        verified_count += 1
        
        # Send verification email
        if send_verification_email(user):
            email_count += 1
        else:
            failed_emails += 1
    
    message = f'✓ {verified_count} users verified successfully.'
    if email_count > 0:
        message += f' ✉ {email_count} verification emails sent.'
    if failed_emails > 0:
        message += f' ⚠ {failed_emails} emails failed to send.'
    
    modeladmin.message_user(request, message)

bulk_verify_users_with_email.short_description = '✓ Verify selected users & send verification emails'


def bulk_reject_users_with_email(modeladmin, request, queryset):
    """Bulk reject multiple pending users and send rejection emails"""
    users_to_reject = queryset.filter(verification_status='PENDING')
    rejected_count = 0
    email_count = 0
    failed_emails = 0
    
    for user in users_to_reject:
        user.verification_status = 'REJECTED'
        user.is_verified = False
        user.verified_by = request.user
        user.verified_at = timezone.now()
        user.save()
        rejected_count += 1
        
        # Send rejection email (without specific reason in bulk action)
        if send_rejection_email(user, reason=user.verification_notes or ''):
            email_count += 1
        else:
            failed_emails += 1
    
    message = f'✗ {rejected_count} users rejected successfully.'
    if email_count > 0:
        message += f' ✉ {email_count} rejection emails sent.'
    if failed_emails > 0:
        message += f' ⚠ {failed_emails} emails failed to send.'
    
    modeladmin.message_user(request, message)

bulk_reject_users_with_email.short_description = '✗ Reject selected users & send rejection emails'


def bulk_verify_users(modeladmin, request, queryset):
    """Bulk verify multiple pending users (without email)"""
    count = queryset.filter(verification_status='PENDING').update(
        verification_status='VERIFIED',
        is_verified=True,
        verified_by=request.user,
        verified_at=timezone.now()
    )
    modeladmin.message_user(request, f'✓ {count} users verified (no emails sent).')
bulk_verify_users.short_description = '✓ Verify selected users (no email)'


def bulk_reject_users(modeladmin, request, queryset):
    """Bulk reject multiple pending users (without email)"""
    count = queryset.filter(verification_status='PENDING').update(
        verification_status='REJECTED',
        verified_by=request.user,
        verified_at=timezone.now()
    )
    modeladmin.message_user(request, f'✗ {count} users rejected (no emails sent).')
bulk_reject_users.short_description = '✗ Reject selected users (no email)'


def bulk_activate_users(modeladmin, request, queryset):
    """Activate selected users"""
    count = queryset.update(is_active=True)
    modeladmin.message_user(request, f'✓ {count} users activated.')
bulk_activate_users.short_description = 'Activate selected users'


def bulk_deactivate_users(modeladmin, request, queryset):
    """Deactivate selected users"""
    count = queryset.update(is_active=False)
    modeladmin.message_user(request, f'✗ {count} users deactivated.')
bulk_deactivate_users.short_description = 'Deactivate selected users'


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        'email', 'get_full_name', 'role', 'verification_status_colored',
        'events_attended', 'points_display', 'is_active', 'date_joined'
    )
    list_filter = (
        'role',
        VerificationStatusFilter,
        PointsRangeFilter,
        'is_active',
        'is_staff',
        'is_superuser',
        ('date_joined', admin.DateFieldListFilter),
    )
    search_fields = ('email', 'first_name', 'last_name', 'phone_number')
    ordering = ('-date_joined',)
    
    fieldsets = (
        ('Authentication', {
            'fields': ('email', 'password')
        }),
        ('Personal Information', {
            'fields': (
                'first_name', 'middle_name', 'last_name',
                'age', 'birthdate', 'address', 'phone_number',
                'profile_picture'
            )
        }),
        ('Location', {
            'fields': ('barangay', 'purok')
        }),
        ('Identification', {
            'fields': ('id_type', 'voter_id', 'national_id')
        }),
        ('Role & Verification', {
            'fields': (
                'role', 'verification_status', 'is_verified',
                'verified_by', 'verified_at', 'verification_notes',
                'is_duplicate_flagged', 'duplicate_flagged_reason'
            ),
            'description': 'Manage user role and verification status'
        }),
        ('Statistics', {
            'fields': ('points_balance', 'get_events_attended', 'get_items_redeemed'),
            'classes': ('collapse',),
            'description': 'User activity statistics (read-only)'
        }),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')
        }),
        ('Important Dates', {
            'fields': ('last_login', 'date_joined'),
            'classes': ('collapse',)
        }),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': (
                'email', 'password1', 'password2', 'first_name', 'last_name',
                'role', 'is_staff', 'is_superuser'
            ),
        }),
    )
    
    readonly_fields = (
        'date_joined', 'last_login', 'verified_at',
        'get_events_attended', 'get_items_redeemed'
    )
    
    actions = [
        bulk_verify_users_with_email,
        bulk_reject_users_with_email,
        bulk_verify_users,
        bulk_reject_users,
        bulk_activate_users,
        bulk_deactivate_users,
    ]
    
    def get_queryset(self, request):
        """Optimize queries"""
        queryset = super().get_queryset(request)
        return queryset.select_related('verified_by')
    
    def get_full_name(self, obj):
        return obj.get_full_name()
    get_full_name.short_description = 'Full Name'
    
    def verification_status_colored(self, obj):
        """Color-coded verification status"""
        colors = {
            'VERIFIED': 'green',
            'PENDING': 'orange',
            'REJECTED': 'red'
        }
        color = colors.get(obj.verification_status, 'gray')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 8px; '
            'border-radius: 3px; font-weight: bold;">{}</span>',
            color, obj.get_verification_status_display()
        )
    verification_status_colored.short_description = 'Verification'
    
    def points_display(self, obj):
        """Display points with color coding"""
        if obj.points_balance == 0:
            color = 'gray'
        elif obj.points_balance < 100:
            color = 'red'
        elif obj.points_balance < 500:
            color = 'orange'
        else:
            color = 'green'
        
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color, obj.points_balance
        )
    points_display.short_description = 'Points'
    
    def events_attended(self, obj):
        """Show number of events attended"""
        count = EventAttendance.objects.filter(
            citizen=obj,
            is_verified=True
        ).count()
        return count
    events_attended.short_description = 'Events'
    
    def get_events_attended(self, obj):
        """For readonly field"""
        return self.events_attended(obj)
    get_events_attended.short_description = 'Events Attended'
    
    def get_items_redeemed(self, obj):
        """Show number of items redeemed"""
        count = Redemption.objects.filter(
            citizen=obj,
            status__in=['APPROVED', 'CLAIMED']
        ).count()
        return count
    get_items_redeemed.short_description = 'Items Redeemed'
    
    def get_readonly_fields(self, request, obj=None):
        """Prevent non-superusers from changing critical fields"""
        readonly = list(self.readonly_fields)
        if obj and not request.user.is_superuser:
            readonly.extend(['email', 'role'])
        return readonly
    
    def save_model(self, request, obj, form, change):
        """Override save to send emails when verification status changes"""
        if change:  # If editing existing user
            try:
                # Get the original user object to check if status changed
                original = User.objects.get(pk=obj.pk)
                status_changed = original.verification_status != obj.verification_status
                
                super().save_model(request, obj, form, change)
                
                # Send email only if status was changed
                if status_changed:
                    if obj.verification_status == 'VERIFIED' and original.verification_status != 'VERIFIED':
                        send_verification_email(obj)
                    elif obj.verification_status == 'REJECTED' and original.verification_status != 'REJECTED':
                        send_rejection_email(obj, reason=obj.verification_notes or '')
            except User.DoesNotExist:
                super().save_model(request, obj, form, change)
        else:
            super().save_model(request, obj, form, change)

# Barangay and Address Admin
class BarangayAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'population', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('name', 'code')
    list_editable = ('is_active',)
    ordering = ('name',)
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'code')
        }),
        ('Details', {
            'fields': ('population', 'description') if hasattr(models.Barangay, 'description') else ('population',)
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
    )
    
    def get_readonly_fields(self, request, obj=None):
        if obj:
            return ('created_at', 'updated_at')
        return ()


class AddressInline(admin.TabularInline):
    model = models.Address
    extra = 1
    fields = ('purok', 'street', 'description', 'is_active')


class AddressAdmin(admin.ModelAdmin):
    list_display = ('get_full_address', 'barangay', 'is_active', 'created_at')
    list_filter = ('barangay', 'is_active', 'created_at')
    search_fields = ('purok', 'street', 'barangay__name')
    list_editable = ('is_active',)
    ordering = ('barangay', 'purok')
    
    fieldsets = (
        ('Location', {
            'fields': ('barangay', 'purok')
        }),
        ('Details', {
            'fields': ('street', 'description')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
    )
    
    def get_full_address(self, obj):
        return f"{obj.barangay.name} - {obj.purok}"
    get_full_address.short_description = 'Full Address'
    
    def get_readonly_fields(self, request, obj=None):
        if obj:
            return ('created_at', 'updated_at')
        return ()


# Register models
admin.site.register(models.Barangay, BarangayAdmin)
admin.site.register(models.Address, AddressAdmin)

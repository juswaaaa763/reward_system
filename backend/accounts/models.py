from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)

class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Users must have an email address')
        
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user
    
    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', 'ADMIN')
        extra_fields.setdefault('is_verified', True)
        
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        return self.create_user(email, password, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = (
        ('ADMIN', 'Admin'),
        ('STAFF', 'Staff'),
        ('CITIZEN', 'Citizen'),
        ('MAYOR', 'Mayor'),
    )
    
    VERIFICATION_STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('VERIFIED', 'Verified'),
        ('REJECTED', 'Rejected'),
    )
    
    # Authentication fields
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=128)
    
    # Role and verification
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='CITIZEN')
    is_verified = models.BooleanField(default=False)
    verification_status = models.CharField(
        max_length=10, 
        choices=VERIFICATION_STATUS_CHOICES, 
        default='PENDING'
    )
    
    # Personal information
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True, null=True)
    last_name = models.CharField(max_length=100)
    age = models.IntegerField(null=True, blank=True)
    birthdate = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    
    # Location verification (Naval, Biliran)
    barangay = models.CharField(max_length=100, blank=True, null=True, help_text='Barangay in Naval, Biliran')
    purok = models.CharField(max_length=100, blank=True, null=True, help_text='Purok/Subdivision')
    
    # Identification for duplicate prevention
    voter_id = models.CharField(max_length=50, blank=True, null=True, unique=True, help_text='Voter ID number')
    national_id = models.CharField(max_length=50, blank=True, null=True, unique=True, help_text='National ID (PhilID, SSS, etc.)')
    id_type = models.CharField(
        max_length=20,
        choices=[
            ('VOTER_ID', 'Voter ID'),
            ('PHILID', 'PhilID'),
            ('SSS', 'SSS ID'),
            ('PASSPORT', 'Passport'),
            ('DRIVER_LICENSE', "Driver's License"),
            ('OTHER', 'Other'),
        ],
        blank=True,
        null=True,
        help_text='Type of national ID'
    )
    
    # Points system
    points_balance = models.IntegerField(default=0)
    
    # Profile picture
    profile_picture = models.ImageField(
        upload_to='profile_pictures/',
        blank=True,
        null=True,
        help_text='User profile picture'
    )
    
    # Django required fields
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    last_login = models.DateTimeField(null=True, blank=True)
    
    # Verification tracking
    verified_by = models.ForeignKey(
        'self', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='verified_users'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_notes = models.TextField(blank=True, null=True)
    is_duplicate_flagged = models.BooleanField(default=False, help_text='Flag if potential duplicate detected')
    duplicate_flagged_reason = models.TextField(blank=True, null=True, help_text='Reason for duplicate flag')
    
    objects = UserManager()
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']
    
    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['-date_joined']
    
    def __str__(self):
        return f"{self.get_full_name()} ({self.email})"
    
    def get_full_name(self):
        if self.middle_name:
            return f"{self.first_name} {self.middle_name} {self.last_name}"
        return f"{self.first_name} {self.last_name}"
    
    def get_short_name(self):
        return self.first_name

    def add_points(self, points, reason='Points earned'):
        """Add points to user's balance and notify user"""
        self.points_balance += points
        self.save()
        
        # Send notification about instant points award
        from notifications.utils import notify_points_awarded
        try:
            notify_points_awarded(self, points, reason)
        except Exception as e:
            # Don't fail the whole operation if notification fails
            logger.warning(f'Failed to send points awarded notification: {str(e)}')
class Barangay(models.Model):
    "Barangays in Naval, Biliran for easy selection"
    name = models.CharField(max_length=100, unique=True, help_text='Barangay name')
    code = models.CharField(max_length=10, unique=True, help_text='Barangay code (abbreviation)')
    population = models.IntegerField(default=0, blank=True, help_text='Estimated population')
    is_active = models.BooleanField(default=True, help_text='Enable/disable this barangay')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Barangay'
        verbose_name_plural = 'Barangays'
        ordering = ['name']
    
    def __str__(self):
        return self.name


class Address(models.Model):
    "Predefined addresses/Puroks within barangays for easy selection"
    barangay = models.ForeignKey(Barangay, on_delete=models.CASCADE, related_name='addresses', help_text='Associated barangay')
    purok = models.CharField(max_length=100, help_text='Purok/Subdivision/Sitio name')
    street = models.CharField(max_length=200, blank=True, null=True, help_text='Street name if applicable')
    description = models.TextField(blank=True, null=True, help_text='Description of location')
    is_active = models.BooleanField(default=True, help_text='Enable/disable this address')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Address'
        verbose_name_plural = 'Addresses'
        ordering = ['barangay', 'purok']
        unique_together = ['barangay', 'purok']
    
    def __str__(self):
        return f"{self.barangay.name} - {self.purok}"


class StaffProfile(models.Model):
    """Extended profile for staff members with barangay assignment and specialization"""
    
    SPECIALIZATION_CHOICES = (
        ('GENERAL', 'General Staff'),
        ('VERIFIER', 'Verification Specialist'),
        ('EVENT_COORDINATOR', 'Event Coordinator'),
        ('SUPPORT', 'Support Staff'),
        ('SUPERVISOR', 'Supervisor'),
    )
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='staff_profile')
    assigned_barangay = models.ForeignKey(
        Barangay,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text='Barangay the staff member is assigned to manage'
    )
    specialization = models.CharField(
        max_length=20,
        choices=SPECIALIZATION_CHOICES,
        default='GENERAL',
        help_text='Role/specialization of staff member'
    )
    is_on_duty = models.BooleanField(default=False, help_text='Currently on duty')
    total_verifications = models.IntegerField(default=0, help_text='Total users verified')
    total_attendances = models.IntegerField(default=0, help_text='Total attendance records processed')
    total_points_awarded = models.IntegerField(default=0, help_text='Total points awarded to citizens')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Staff Profile'
        verbose_name_plural = 'Staff Profiles'
    
    def __str__(self):
        return f"{self.user.get_full_name()} - {self.get_specialization_display()}"
    
    def get_performance_percentage(self):
        """Calculate performance score based on activities"""
        if not self.total_verifications and not self.total_attendances:
            return 0
        total_actions = self.total_verifications + self.total_attendances
        return min(100, int((total_actions / 100) * 100))


class Shift(models.Model):
    """Manage staff work shifts and schedules"""
    
    STATUS_CHOICES = (
        ('SCHEDULED', 'Scheduled'),
        ('ACTIVE', 'Active'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    )
    
    staff = models.ForeignKey(User, on_delete=models.CASCADE, related_name='shifts', limit_choices_to={'role': 'STAFF'})
    barangay = models.ForeignKey(Barangay, on_delete=models.CASCADE, related_name='staff_shifts')
    start_time = models.DateTimeField(help_text='Shift start date and time')
    end_time = models.DateTimeField(help_text='Shift end date and time')
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='SCHEDULED')
    notes = models.TextField(blank=True, null=True, help_text='Special notes about the shift')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_shifts', limit_choices_to={'role': 'ADMIN'})
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Staff Shift'
        verbose_name_plural = 'Staff Shifts'
        ordering = ['-start_time']
    
    def __str__(self):
        return f"{self.staff.get_full_name()} - {self.start_time.strftime('%Y-%m-%d %H:%M')}"
    
    def is_active_now(self):
        """Check if shift is currently active"""
        now = timezone.now()
        return self.start_time <= now <= self.end_time and self.status == 'ACTIVE'


class StaffPerformance(models.Model):
    """Track staff member's daily/weekly performance metrics"""
    
    staff = models.ForeignKey(User, on_delete=models.CASCADE, related_name='performance_records')
    date = models.DateField(auto_now_add=True)
    verifications_completed = models.IntegerField(default=0, help_text='Number of user verifications done')
    attendances_processed = models.IntegerField(default=0, help_text='Number of attendance records processed')
    points_awarded = models.IntegerField(default=0, help_text='Total points awarded')
    issues_resolved = models.IntegerField(default=0, help_text='Number of issues resolved')
    citizen_feedback_score = models.FloatField(default=0, help_text='Average citizen rating (0-5)')
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Staff Performance'
        verbose_name_plural = 'Staff Performance Records'
        ordering = ['-date']
        unique_together = ['staff', 'date']
    
    def __str__(self):
        return f"{self.staff.get_full_name()} - {self.date}"


class BulkOperation(models.Model):
    """Track bulk operations performed by staff"""
    
    OPERATION_TYPE_CHOICES = (
        ('AWARD_POINTS', 'Award Points'),
        ('VERIFY_USERS', 'Verify Users'),
        ('SUSPEND_USERS', 'Suspend Users'),
        ('AWARD_ATTENDANCE', 'Award Attendance Points'),
    )
    
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('PROCESSING', 'Processing'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
    )
    
    operation_type = models.CharField(max_length=20, choices=OPERATION_TYPE_CHOICES)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='PENDING')
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='bulk_operations')
    total_records = models.IntegerField(default=0, help_text='Total records to process')
    successful_records = models.IntegerField(default=0, help_text='Successfully processed')
    failed_records = models.IntegerField(default=0, help_text='Failed to process')
    parameters = models.JSONField(default=dict, help_text='Operation parameters (points amount, verification status, etc.)')
    selected_users = models.JSONField(default=list, help_text='List of user IDs affected')
    error_details = models.TextField(blank=True, null=True, help_text='Error details if operation failed')
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        verbose_name = 'Bulk Operation'
        verbose_name_plural = 'Bulk Operations'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_operation_type_display()} - {self.get_status_display()}"
    
    def completion_percentage(self):
        """Calculate completion percentage"""
        if self.total_records == 0:
            return 0
        return int(((self.successful_records + self.failed_records) / self.total_records) * 100)


class ActivityLog(models.Model):
    """Comprehensive activity logging for audit trails and compliance"""
    
    ACTION_TYPES = (
        ('LOGIN', 'User Login'),
        ('LOGOUT', 'User Logout'),
        ('REGISTER', 'User Registration'),
        ('VERIFY_USER', 'User Verification'),
        ('SUSPEND_USER', 'User Suspension'),
        ('UNSUSPEND_USER', 'User Unsuspension'),
        ('AWARD_POINTS', 'Award Points'),
        ('BULK_AWARD_POINTS', 'Bulk Award Points'),
        ('BULK_VERIFY_USERS', 'Bulk Verify Users'),
        ('CREATE_EVENT', 'Create Event'),
        ('UPDATE_EVENT', 'Update Event'),
        ('DELETE_EVENT', 'Delete Event'),
        ('SCAN_QR', 'QR Code Scan'),
        ('REDEEM_REWARD', 'Redeem Reward'),
        ('CREATE_SHIFT', 'Create Shift'),
        ('UPDATE_SHIFT', 'Update Shift'),
        ('DELETE_SHIFT', 'Delete Shift'),
        ('PROFILE_UPDATE', 'Profile Update'),
        ('PASSWORD_CHANGE', 'Password Change'),
        ('CREATE_STAFF', 'Create Staff Member'),
        ('UPDATE_STAFF_PROFILE', 'Update Staff Profile'),
        ('VIEW_REPORT', 'View Report'),
        ('EXPORT_DATA', 'Export Data'),
        ('OTHER', 'Other Action'),
    )
    
    RESOURCE_TYPES = (
        ('USER', 'User'),
        ('EVENT', 'Event'),
        ('REWARD', 'Reward'),
        ('SHIFT', 'Shift'),
        ('STAFF', 'Staff'),
        ('BULK_OPERATION', 'Bulk Operation'),
        ('SYSTEM', 'System'),
    )
    
    STATUS_CHOICES = (
        ('SUCCESS', 'Success'),
        ('FAILURE', 'Failure'),
        ('PENDING', 'Pending'),
    )
    
    # Action information
    action = models.CharField(max_length=30, choices=ACTION_TYPES, help_text='Type of action performed')
    resource_type = models.CharField(max_length=20, choices=RESOURCE_TYPES, help_text='Type of resource affected')
    resource_id = models.IntegerField(null=True, blank=True, help_text='ID of the affected resource')
    
    # User information
    performed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='activity_logs',
        help_text='User who performed the action'
    )
    
    # Request information
    ip_address = models.GenericIPAddressField(null=True, blank=True, help_text='IP address of request')
    user_agent = models.TextField(blank=True, help_text='Browser/client user agent')
    http_method = models.CharField(max_length=10, blank=True, help_text='HTTP method (GET, POST, PUT, DELETE)')
    endpoint = models.CharField(max_length=255, blank=True, help_text='API endpoint accessed')
    
    # Status and details
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='SUCCESS', help_text='Action status')
    description = models.TextField(blank=True, help_text='Human-readable description of action')
    changes = models.JSONField(default=dict, help_text='What was changed (old_value -> new_value)')
    error_details = models.TextField(blank=True, help_text='Error message if action failed')
    
    # Metadata
    metadata = models.JSONField(default=dict, help_text='Additional context information')
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    
    class Meta:
        verbose_name = 'Activity Log'
        verbose_name_plural = 'Activity Logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['performed_by', '-created_at']),
            models.Index(fields=['action', '-created_at']),
            models.Index(fields=['resource_type', '-created_at']),
            models.Index(fields=['-created_at']),
        ]
    
    def __str__(self):
        return f"{self.get_action_display()} - {self.performed_by} - {self.created_at.strftime('%Y-%m-%d %H:%M:%S')}"
    
    @classmethod
    def log_action(cls, action, performed_by, resource_type=None, resource_id=None,
                   status='SUCCESS', description='', changes=None, error_details='',
                   ip_address=None, user_agent='', http_method='', endpoint='', metadata=None):
        """
        Helper method to create an activity log entry
        Usage: ActivityLog.log_action('AWARD_POINTS', request.user, 'USER', 5, description='Awarded 50 points')
        """
        return cls.objects.create(
            action=action,
            performed_by=performed_by,
            resource_type=resource_type,
            resource_id=resource_id,
            status=status,
            description=description,
            changes=changes or {},
            error_details=error_details,
            ip_address=ip_address,
            user_agent=user_agent,
            http_method=http_method,
            endpoint=endpoint,
            metadata=metadata or {}
        )

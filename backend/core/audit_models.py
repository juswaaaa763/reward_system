"""
Audit logging models to track all sensitive operations and data changes.
Provides complete transparency and compliance tracking.
"""

from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
import json

User = get_user_model()


class AuditLog(models.Model):
    """
    Comprehensive audit log for tracking all sensitive operations.
    """
    
    # Operation categories
    OPERATION_CHOICES = [
        ('CREATE', 'Create'),
        ('UPDATE', 'Update'),
        ('DELETE', 'Delete'),
        ('APPROVE', 'Approve'),
        ('REJECT', 'Reject'),
        ('CLAIM', 'Claim'),
        ('VERIFY', 'Verify'),
        ('AWARD_POINTS', 'Award Points'),
        ('DEDUCT_POINTS', 'Deduct Points'),
        ('SCAN_EVENT', 'Scan Event'),
        ('GENERATE_RECEIPT', 'Generate Receipt'),
        ('EXPORT_DATA', 'Export Data'),
        ('BULK_OPERATION', 'Bulk Operation'),
        ('LOGIN', 'Login'),
        ('LOGOUT', 'Logout'),
        ('PASSWORD_CHANGE', 'Password Change'),
        ('PERMISSION_CHANGE', 'Permission Change'),
        ('ACCESS_DENIED', 'Access Denied'),
    ]
    
    # Entity types
    ENTITY_CHOICES = [
        ('USER', 'User'),
        ('EVENT', 'Event'),
        ('EVENT_ATTENDANCE', 'Event Attendance'),
        ('ITEM', 'Item'),
        ('REDEMPTION', 'Redemption'),
        ('NOTIFICATION', 'Notification'),
        ('ACHIEVEMENT', 'Achievement'),
        ('LEADERBOARD', 'Leaderboard'),
        ('FCM_TOKEN', 'FCM Token'),
        ('SYSTEM', 'System'),
    ]
    
    # Severity levels
    SEVERITY_CHOICES = [
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
        ('CRITICAL', 'Critical'),
    ]
    
    # Core fields
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs_created'
    )
    operation = models.CharField(
        max_length=20,
        choices=OPERATION_CHOICES,
        db_index=True
    )
    entity_type = models.CharField(
        max_length=20,
        choices=ENTITY_CHOICES,
        db_index=True
    )
    entity_id = models.IntegerField(null=True, blank=True, db_index=True)
    entity_identifier = models.CharField(
        max_length=255,
        blank=True,
        help_text="Human-readable identifier (e.g., event title, user email)"
    )
    
    # Change tracking
    changes = models.JSONField(
        default=dict,
        blank=True,
        help_text="JSON object tracking what changed: {field: {old: value, new: value}}"
    )
    change_summary = models.TextField(
        blank=True,
        help_text="Human-readable summary of changes"
    )
    
    # Request context
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        db_index=True
    )
    user_agent = models.TextField(blank=True)
    
    # Status tracking
    status = models.CharField(
        max_length=20,
        choices=[
            ('SUCCESS', 'Success'),
            ('FAILED', 'Failed'),
            ('PARTIAL', 'Partial'),
        ],
        default='SUCCESS'
    )
    error_message = models.TextField(blank=True)
    
    # Risk assessment
    severity = models.CharField(
        max_length=10,
        choices=SEVERITY_CHOICES,
        default='MEDIUM',
        db_index=True
    )
    
    # Metadata
    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional context data"
    )
    
    # Timestamps
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )
    timestamp = models.DateTimeField(
        default=timezone.now,
        db_index=True
    )
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['actor', '-created_at']),
            models.Index(fields=['operation', '-created_at']),
            models.Index(fields=['entity_type', 'entity_id']),
            models.Index(fields=['severity', '-created_at']),
        ]
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'
    
    def __str__(self):
        return f"{self.actor} - {self.operation} on {self.entity_type} #{self.entity_id} ({self.created_at})"
    
    @classmethod
    def log_operation(cls, actor, operation, entity_type, entity_id=None,
                     entity_identifier='', changes=None, change_summary='',
                     severity='MEDIUM', ip_address=None, user_agent='',
                     status='SUCCESS', error_message='', metadata=None):
        """
        Create audit log entry
        """
        return cls.objects.create(
            actor=actor,
            operation=operation,
            entity_type=entity_type,
            entity_id=entity_id,
            entity_identifier=entity_identifier,
            changes=changes or {},
            change_summary=change_summary,
            severity=severity,
            ip_address=ip_address,
            user_agent=user_agent,
            status=status,
            error_message=error_message,
            metadata=metadata or {}
        )


class AuditLogSensitiveDataAccess(models.Model):
    """
    Track access to sensitive data (PII, financial data, etc.)
    """
    
    DATA_TYPE_CHOICES = [
        ('PERSONAL_INFO', 'Personal Information'),
        ('FINANCIAL', 'Financial Data'),
        ('HEALTH', 'Health Information'),
        ('VERIFICATION', 'Verification Data'),
        ('POINTS', 'Points/Rewards Data'),
        ('LOCATION', 'Location Data'),
    ]
    
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='sensitive_data_accesses'
    )
    data_type = models.CharField(
        max_length=20,
        choices=DATA_TYPE_CHOICES,
        db_index=True
    )
    affected_users = models.ManyToManyField(
        User,
        related_name='sensitive_data_accesses_against',
        help_text="Users whose data was accessed"
    )
    action = models.CharField(
        max_length=20,
        choices=[
            ('READ', 'Read'),
            ('EXPORT', 'Export'),
            ('MODIFY', 'Modify'),
            ('DELETE', 'Delete'),
        ],
        db_index=True
    )
    record_count = models.IntegerField(
        default=1,
        help_text="Number of records accessed"
    )
    purpose = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['actor', '-created_at']),
            models.Index(fields=['data_type', '-created_at']),
        ]
        verbose_name = 'Sensitive Data Access Log'
        verbose_name_plural = 'Sensitive Data Access Logs'
    
    def __str__(self):
        return f"{self.actor} - {self.action} on {self.data_type} ({self.created_at})"


class AuditLogFailedAttempt(models.Model):
    """
    Track failed operations and security incidents
    """
    
    ATTEMPT_TYPE_CHOICES = [
        ('LOGIN', 'Login Attempt'),
        ('PERMISSION_DENIED', 'Permission Denied'),
        ('VALIDATION_FAILED', 'Validation Failed'),
        ('RATE_LIMIT', 'Rate Limit Exceeded'),
        ('SUSPICIOUS_ACTIVITY', 'Suspicious Activity'),
    ]
    
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='failed_attempts'
    )
    attempt_type = models.CharField(
        max_length=20,
        choices=ATTEMPT_TYPE_CHOICES,
        db_index=True
    )
    reason = models.TextField()
    ip_address = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    user_agent = models.TextField(blank=True)
    
    # Pattern detection
    attempt_count = models.IntegerField(
        default=1,
        help_text="Number of failed attempts in timeframe"
    )
    timeframe_minutes = models.IntegerField(
        default=15,
        help_text="Timeframe for counting attempts"
    )
    
    # Risk assessment
    severity = models.CharField(
        max_length=10,
        choices=[
            ('LOW', 'Low'),
            ('MEDIUM', 'Medium'),
            ('HIGH', 'High'),
            ('CRITICAL', 'Critical'),
        ],
        default='MEDIUM'
    )
    requires_investigation = models.BooleanField(
        default=False,
        help_text="Flag for security team review"
    )
    
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['attempt_type', '-created_at']),
            models.Index(fields=['ip_address', '-created_at']),
            models.Index(fields=['requires_investigation', '-created_at']),
        ]
        verbose_name = 'Failed Attempt Log'
        verbose_name_plural = 'Failed Attempt Logs'
    
    def __str__(self):
        return f"{self.attempt_type} - {self.reason} ({self.created_at})"

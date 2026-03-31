"""
Models for bulk operations and tracking
"""
from django.db import models
from django.conf import settings
from django.utils import timezone
import json


class BulkOperation(models.Model):
    """
    Tracks bulk operations submitted by admins
    """
    OPERATION_TYPE_CHOICES = (
        ('VERIFY_USERS', 'Verify Users'),
        ('REJECT_USERS', 'Reject Users'),
        ('APPROVE_ATTENDANCE', 'Approve Event Attendance'),
        ('REJECT_ATTENDANCE', 'Reject Event Attendance'),
        ('APPROVE_REDEMPTIONS', 'Approve Redemptions'),
        ('REJECT_REDEMPTIONS', 'Reject Redemptions'),
        ('CHECK_ACHIEVEMENTS', 'Check and Unlock Achievements'),
        ('AWARD_POINTS', 'Award Points to Users'),
        ('UPDATE_VERIFICATIONS', 'Update User Verifications'),
    )
    
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
        ('PARTIAL', 'Partially Completed'),
    )
    
    operation_type = models.CharField(max_length=50, choices=OPERATION_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    
    # Submitted by
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='submitted_bulk_operations'
    )
    
    # Job metrics
    total_items = models.IntegerField(default=0, help_text="Total items to process")
    processed_items = models.IntegerField(default=0, help_text="Items processed so far")
    successful_items = models.IntegerField(default=0, help_text="Items processed successfully")
    failed_items = models.IntegerField(default=0, help_text="Items that failed")
    
    # Parameters (stored as JSON)
    parameters = models.JSONField(
        default=dict,
        help_text="Operation parameters (e.g., user_ids, note, etc.)"
    )
    
    # Results
    result_summary = models.JSONField(
        default=dict,
        help_text="Summary of results"
    )
    
    # Error tracking
    error_log = models.TextField(
        blank=True,
        help_text="Error messages if operation failed"
    )
    
    # Progress tracking
    progress_percentage = models.IntegerField(
        default=0,
        help_text="Completion percentage 0-100"
    )
    
    estimated_completion_time = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Estimated time of completion"
    )
    
    # Celery task tracking
    task_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Celery task ID for async operation tracking"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Bulk Operation'
        verbose_name_plural = 'Bulk Operations'
        indexes = [
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['operation_type', 'status']),
        ]
    
    def __str__(self):
        return f"{self.get_operation_type_display()} - {self.status}"
    
    @property
    def is_active(self):
        """Check if operation is still running"""
        return self.status in ['PENDING', 'IN_PROGRESS']
    
    @property
    def is_completed(self):
        """Check if operation is finished"""
        return self.status in ['COMPLETED', 'FAILED', 'CANCELLED', 'PARTIAL']
    
    @property
    def duration_seconds(self):
        """Get operation duration in seconds"""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
    
    @property
    def success_rate(self):
        """Calculate success rate as percentage"""
        if self.processed_items == 0:
            return 0
        return (self.successful_items / self.processed_items) * 100


class BulkOperationLog(models.Model):
    """
    Audit log for individual items in a bulk operation
    """
    RESULT_CHOICES = (
        ('SUCCESS', 'Success'),
        ('FAILED', 'Failed'),
        ('SKIPPED', 'Skipped'),
        ('WARNING', 'Warning'),
    )
    
    bulk_operation = models.ForeignKey(
        BulkOperation,
        on_delete=models.CASCADE,
        related_name='item_logs'
    )
    
    # Item being processed
    item_id = models.IntegerField(help_text="ID of the item being processed")
    item_identifier = models.CharField(
        max_length=255,
        help_text="Human-readable identifier (email, name, etc.)"
    )
    
    # Processing result
    result = models.CharField(max_length=20, choices=RESULT_CHOICES)
    message = models.TextField(help_text="Result message or error")
    
    # Additional details
    details = models.JSONField(
        default=dict,
        help_text="Additional details about the operation"
    )
    
    # Timestamps
    processed_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-processed_at']
        verbose_name = 'Bulk Operation Log'
        verbose_name_plural = 'Bulk Operation Logs'
        indexes = [
            models.Index(fields=['bulk_operation', 'result']),
            models.Index(fields=['-processed_at']),
        ]
    
    def __str__(self):
        return f"{self.bulk_operation.id} - {self.item_identifier} ({self.result})"

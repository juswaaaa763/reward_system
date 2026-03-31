"""
Admin configuration for core app, including audit logging models
"""

from django.contrib import admin
from django.utils.html import format_html
from core.audit_models import AuditLog, AuditLogSensitiveDataAccess, AuditLogFailedAttempt
import json


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Admin for AuditLog"""
    
    list_display = [
        'id',
        'get_actor',
        'operation',
        'entity_type',
        'get_severity_color',
        'status',
        'created_at'
    ]
    list_filter = [
        'operation',
        'entity_type',
        'severity',
        'status',
        'created_at'
    ]
    search_fields = [
        'actor__email',
        'entity_identifier',
        'change_summary'
    ]
    readonly_fields = [
        'id',
        'actor',
        'operation',
        'entity_type',
        'entity_id',
        'entity_identifier',
        'changes_display',
        'change_summary',
        'ip_address',
        'user_agent',
        'status',
        'error_message',
        'severity',
        'metadata_display',
        'created_at',
        'timestamp'
    ]
    
    fieldsets = (
        ('Operation', {
            'fields': ('actor', 'operation', 'entity_type', 'entity_id', 'entity_identifier')
        }),
        ('Changes', {
            'fields': ('changes_display', 'change_summary')
        }),
        ('Request Context', {
            'fields': ('ip_address', 'user_agent')
        }),
        ('Status', {
            'fields': ('status', 'error_message', 'severity')
        }),
        ('Metadata', {
            'fields': ('metadata_display',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'timestamp')
        }),
    )
    
    ordering = ['-created_at']
    date_hierarchy = 'created_at'
    
    def get_actor(self, obj):
        return str(obj.actor) if obj.actor else 'System'
    get_actor.short_description = 'Actor'
    
    def get_severity_color(self, obj):
        """Display severity with color coding"""
        colors = {
            'LOW': '#90EE90',
            'MEDIUM': '#FFD700',
            'HIGH': '#FF6347',
            'CRITICAL': '#8B0000',
        }
        color = colors.get(obj.severity, '#808080')
        return format_html(
            '<span style="background-color: {}; padding: 3px 10px; '
            'border-radius: 3px; color: white;">{}</span>',
            color, obj.severity
        )
    get_severity_color.short_description = 'Severity'
    
    def changes_display(self, obj):
        """Display changes as formatted JSON"""
        if obj.changes:
            return format_html('<pre>{}</pre>', json.dumps(obj.changes, indent=2))
        return '-'
    changes_display.short_description = 'Changes'
    
    def metadata_display(self, obj):
        """Display metadata as formatted JSON"""
        if obj.metadata:
            return format_html('<pre>{}</pre>', json.dumps(obj.metadata, indent=2))
        return '-'
    metadata_display.short_description = 'Metadata'
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AuditLogSensitiveDataAccess)
class AuditLogSensitiveDataAccessAdmin(admin.ModelAdmin):
    """Admin for AuditLogSensitiveDataAccess"""
    
    list_display = [
        'id',
        'actor',
        'data_type',
        'action',
        'record_count',
        'created_at'
    ]
    list_filter = [
        'data_type',
        'action',
        'created_at'
    ]
    search_fields = [
        'actor__email',
        'purpose'
    ]
    readonly_fields = [
        'id',
        'actor',
        'data_type',
        'action',
        'affected_users_display',
        'record_count',
        'purpose',
        'ip_address',
        'created_at'
    ]
    
    fieldsets = (
        ('Access Information', {
            'fields': ('actor', 'data_type', 'action', 'record_count')
        }),
        ('Affected Users', {
            'fields': ('affected_users_display',)
        }),
        ('Details', {
            'fields': ('purpose', 'ip_address', 'created_at')
        }),
    )
    
    ordering = ['-created_at']
    date_hierarchy = 'created_at'
    
    def affected_users_display(self, obj):
        """Display affected users"""
        users = obj.affected_users.all()
        if users:
            return ', '.join([f"{u.email}" for u in users])
        return 'None'
    affected_users_display.short_description = 'Affected Users'
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AuditLogFailedAttempt)
class AuditLogFailedAttemptAdmin(admin.ModelAdmin):
    """Admin for AuditLogFailedAttempt"""
    
    list_display = [
        'id',
        'attempt_type',
        'get_actor',
        'get_severity_color',
        'get_investigation_flag',
        'created_at'
    ]
    list_filter = [
        'attempt_type',
        'severity',
        'requires_investigation',
        'created_at'
    ]
    search_fields = [
        'actor__email',
        'ip_address',
        'reason'
    ]
    readonly_fields = [
        'id',
        'actor',
        'attempt_type',
        'reason',
        'ip_address',
        'user_agent',
        'attempt_count',
        'severity',
        'requires_investigation',
        'metadata_display',
        'created_at'
    ]
    
    fieldsets = (
        ('Attempt Information', {
            'fields': ('actor', 'attempt_type', 'reason')
        }),
        ('Request Context', {
            'fields': ('ip_address', 'user_agent')
        }),
        ('Analysis', {
            'fields': ('attempt_count', 'severity', 'requires_investigation')
        }),
        ('Metadata', {
            'fields': ('metadata_display',)
        }),
        ('Timestamp', {
            'fields': ('created_at',)
        }),
    )
    
    ordering = ['-created_at']
    date_hierarchy = 'created_at'
    
    def get_actor(self, obj):
        return str(obj.actor) if obj.actor else 'Unknown'
    get_actor.short_description = 'Actor'
    
    def get_severity_color(self, obj):
        """Display severity with color coding"""
        colors = {
            'LOW': '#90EE90',
            'MEDIUM': '#FFD700',
            'HIGH': '#FF6347',
            'CRITICAL': '#8B0000',
        }
        color = colors.get(obj.severity, '#808080')
        return format_html(
            '<span style="background-color: {}; padding: 3px 10px; '
            'border-radius: 3px; color: white;">{}</span>',
            color, obj.severity
        )
    get_severity_color.short_description = 'Severity'
    
    def get_investigation_flag(self, obj):
        """Display investigation flag"""
        if obj.requires_investigation:
            return format_html(
                '<span style="background-color: #FF0000; padding: 3px 10px; '
                'border-radius: 3px; color: white;">⚠ INVESTIGATE</span>'
            )
        return '-'
    get_investigation_flag.short_description = 'Investigation'
    
    def metadata_display(self, obj):
        """Display metadata as formatted JSON"""
        if obj.metadata:
            return format_html('<pre>{}</pre>', json.dumps(obj.metadata, indent=2))
        return '-'
    metadata_display.short_description = 'Metadata'
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False

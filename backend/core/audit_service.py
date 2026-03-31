"""
Audit logging service for tracking operations, with utilities for extraction and analysis.
"""

from core.audit_models import AuditLog, AuditLogSensitiveDataAccess, AuditLogFailedAttempt
from django.utils import timezone
from datetime import timedelta
from django.db.models import Q, Count
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class AuditService:
    """
    Service for creating and managing audit logs
    """
    
    # Risk severity matrix
    OPERATION_SEVERITY = {
        # High risk operations
        'DELETE': 'HIGH',
        'APPROVE': 'HIGH',
        'REJECT': 'HIGH',
        'VERIFY': 'HIGH',
        'AWARD_POINTS': 'HIGH',
        'DEDUCT_POINTS': 'HIGH',
        'CLAIM': 'HIGH',
        'PERMISSION_CHANGE': 'CRITICAL',
        'PASSWORD_CHANGE': 'HIGH',
        
        # Medium risk operations
        'UPDATE': 'MEDIUM',
        'SCAN_EVENT': 'MEDIUM',
        'GENERATE_RECEIPT': 'MEDIUM',
        'EXPORT_DATA': 'MEDIUM',
        'BULK_OPERATION': 'MEDIUM',
        'ACCESS_DENIED': 'MEDIUM',
        
        # Low risk operations
        'CREATE': 'LOW',
        'LOGIN': 'LOW',
        'LOGOUT': 'LOW',
    }
    
    @staticmethod
    def get_client_ip(request):
        """Extract client IP from request"""
        if not request:
            return None
        
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0]
        return request.META.get('REMOTE_ADDR')
    
    @staticmethod
    def get_user_agent(request):
        """Extract user agent from request"""
        if not request:
            return ''
        return request.META.get('HTTP_USER_AGENT', '')
    
    @staticmethod
    def log_operation(actor, operation, entity_type, entity_id=None,
                     entity_identifier='', changes=None, change_summary='',
                     request=None, status='SUCCESS', error_message='',
                     metadata=None):
        """
        Log an operation with automatic severity determination
        """
        severity = AuditService.OPERATION_SEVERITY.get(operation, 'MEDIUM')
        ip_address = AuditService.get_client_ip(request)
        user_agent = AuditService.get_user_agent(request)
        
        try:
            audit_log = AuditLog.log_operation(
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
            logger.info(
                f"Audit logged: {actor} performed {operation} on {entity_type} #{entity_id}"
            )
            return audit_log
        except Exception as e:
            logger.error(f"Failed to create audit log: {str(e)}")
            return None
    
    @staticmethod
    def log_failed_attempt(attempt_type, reason, request=None, actor=None,
                          severity='MEDIUM', requires_investigation=False,
                          metadata=None):
        """
        Log failed operations and security incidents
        """
        ip_address = AuditService.get_client_ip(request)
        user_agent = AuditService.get_user_agent(request)
        
        # Check for pattern (multiple attempts from same IP)
        recent_attempts = AuditLogFailedAttempt.objects.filter(
            attempt_type=attempt_type,
            ip_address=ip_address,
            created_at__gte=timezone.now() - timedelta(minutes=15)
        ).count()
        
        # Auto-escalate if multiple failures
        if recent_attempts > 5:
            severity = 'CRITICAL'
            requires_investigation = True
        elif recent_attempts > 3:
            severity = 'HIGH'
        
        try:
            failed_attempt = AuditLogFailedAttempt.objects.create(
                actor=actor,
                attempt_type=attempt_type,
                reason=reason,
                ip_address=ip_address,
                user_agent=user_agent,
                attempt_count=recent_attempts + 1,
                severity=severity,
                requires_investigation=requires_investigation,
                metadata=metadata or {}
            )
            logger.warning(
                f"Failed attempt logged: {attempt_type} - {reason} "
                f"(IP: {ip_address}, Attempts: {recent_attempts + 1})"
            )
            return failed_attempt
        except Exception as e:
            logger.error(f"Failed to create failed attempt log: {str(e)}")
            return None
    
    @staticmethod
    def log_sensitive_data_access(actor, data_type, action, affected_users=None,
                                 record_count=1, purpose='', request=None):
        """
        Log access to sensitive data
        """
        ip_address = AuditService.get_client_ip(request)
        
        try:
            log_entry = AuditLogSensitiveDataAccess.objects.create(
                actor=actor,
                data_type=data_type,
                action=action,
                record_count=record_count,
                purpose=purpose,
                ip_address=ip_address
            )
            
            if affected_users:
                log_entry.affected_users.set(affected_users)
            
            logger.info(
                f"Sensitive data access logged: {actor} performed {action} on "
                f"{data_type} affecting {record_count} records"
            )
            return log_entry
        except Exception as e:
            logger.error(f"Failed to create sensitive data access log: {str(e)}")
            return None


class AuditQueryService:
    """
    Service for querying and analyzing audit logs
    """
    
    @staticmethod
    def get_user_activity(user, days=30):
        """Get user's recent activity"""
        since = timezone.now() - timedelta(days=days)
        return AuditLog.objects.filter(
            actor=user,
            created_at__gte=since
        ).order_by('-created_at')
    
    @staticmethod
    def get_operation_timeline(entity_type, entity_id, limit=100):
        """Get all operations on a specific entity"""
        return AuditLog.objects.filter(
            entity_type=entity_type,
            entity_id=entity_id
        ).order_by('-created_at')[:limit]
    
    @staticmethod
    def get_high_risk_operations(days=7, severity='HIGH'):
        """Get high-risk operations"""
        since = timezone.now() - timedelta(days=days)
        return AuditLog.objects.filter(
            severity__in=['HIGH', 'CRITICAL'],
            created_at__gte=since
        ).order_by('-severity', '-created_at')
    
    @staticmethod
    def get_failed_operations(days=7):
        """Get failed operations"""
        since = timezone.now() - timedelta(days=days)
        return AuditLog.objects.filter(
            status='FAILED',
            created_at__gte=since
        ).order_by('-created_at')
    
    @staticmethod
    def get_sensitive_data_access_log(days=30):
        """Get sensitive data access records"""
        since = timezone.now() - timedelta(days=days)
        return AuditLogSensitiveDataAccess.objects.filter(
            created_at__gte=since
        ).order_by('-created_at')
    
    @staticmethod
    def get_suspicious_activity(days=7):
        """Get flagged suspicious activities"""
        since = timezone.now() - timedelta(days=days)
        return AuditLogFailedAttempt.objects.filter(
            requires_investigation=True,
            created_at__gte=since
        ).order_by('-severity', '-created_at')
    
    @staticmethod
    def get_operations_by_actor(actor, days=7):
        """Get all operations by a specific actor"""
        since = timezone.now() - timedelta(days=days)
        logs = AuditLog.objects.filter(
            actor=actor,
            created_at__gte=since
        ).order_by('-created_at')
        
        return {
            'total': logs.count(),
            'by_operation': dict(logs.values('operation').annotate(count=Count('id')).values_list('operation', 'count')),
            'by_severity': dict(logs.values('severity').annotate(count=Count('id')).values_list('severity', 'count')),
            'high_risk': logs.filter(severity__in=['HIGH', 'CRITICAL']).count(),
            'failed': logs.filter(status='FAILED').count(),
        }
    
    @staticmethod
    def get_entity_change_history(entity_type, entity_id, limit=100):
        """Get complete change history for an entity"""
        logs = AuditLog.objects.filter(
            entity_type=entity_type,
            entity_id=entity_id
        ).order_by('-created_at')[:limit]
        
        history = []
        for log in logs:
            history.append({
                'timestamp': log.created_at.isoformat(),
                'actor': str(log.actor) if log.actor else 'System',
                'operation': log.operation,
                'changes': log.changes,
                'summary': log.change_summary,
                'status': log.status,
            })
        
        return history
    
    @staticmethod
    def get_failed_login_attempts(days=7, threshold=5):
        """Get users with excessive failed login attempts"""
        since = timezone.now() - timedelta(days=days)
        
        attempts = AuditLogFailedAttempt.objects.filter(
            attempt_type='LOGIN',
            created_at__gte=since
        ).values('actor').annotate(
            attempt_count=Count('id')
        ).filter(
            attempt_count__gte=threshold
        ).order_by('-attempt_count')
        
        return attempts
    
    @staticmethod
    def get_ips_with_suspicious_activity(days=7, threshold=10):
        """Get IPs with suspicious activity patterns"""
        since = timezone.now() - timedelta(days=days)
        
        ips = AuditLogFailedAttempt.objects.filter(
            created_at__gte=since,
            requires_investigation=True
        ).values('ip_address').annotate(
            incident_count=Count('id')
        ).filter(
            incident_count__gte=threshold
        ).order_by('-incident_count')
        
        return ips
    
    @staticmethod
    def get_export_audit_report(start_date, end_date, entity_type=None,
                                operation=None, severity=None):
        """Export filtered audit logs for reporting"""
        query = AuditLog.objects.filter(
            created_at__gte=start_date,
            created_at__lte=end_date
        )
        
        if entity_type:
            query = query.filter(entity_type=entity_type)
        if operation:
            query = query.filter(operation=operation)
        if severity:
            query = query.filter(severity__in=severity if isinstance(severity, list) else [severity])
        
        return query.order_by('-created_at')
    
    @staticmethod
    def get_compliance_stats(days=30):
        """Get compliance and audit statistics"""
        since = timezone.now() - timedelta(days=days)
        
        logs = AuditLog.objects.filter(created_at__gte=since)
        
        return {
            'total_operations': logs.count(),
            'high_risk_operations': logs.filter(severity__in=['HIGH', 'CRITICAL']).count(),
            'failed_operations': logs.filter(status='FAILED').count(),
            'unique_actors': logs.values('actor').distinct().count(),
            'operations_by_type': dict(
                logs.values('operation').annotate(count=Count('id')).values_list('operation', 'count')
            ),
            'sensitive_data_accesses': AuditLogSensitiveDataAccess.objects.filter(
                created_at__gte=since
            ).count(),
            'failed_attempts': AuditLogFailedAttempt.objects.filter(
                created_at__gte=since
            ).count(),
            'suspicious_activities': AuditLogFailedAttempt.objects.filter(
                created_at__gte=since,
                requires_investigation=True
            ).count(),
        }


class AuditContextManager:
    """
    Context manager for tracking operation details
    """
    
    def __init__(self, actor, operation, entity_type, entity_id=None,
                 entity_identifier='', request=None):
        self.actor = actor
        self.operation = operation
        self.entity_type = entity_type
        self.entity_id = entity_id
        self.entity_identifier = entity_identifier
        self.request = request
        self.changes = {}
        self.change_summary = ''
        self.status = 'SUCCESS'
        self.error_message = ''
        self.metadata = {}
    
    def track_change(self, field_name, old_value, new_value):
        """Track a field change"""
        self.changes[field_name] = {
            'old': old_value,
            'new': new_value
        }
    
    def set_change_summary(self, summary):
        """Set human-readable summary"""
        self.change_summary = summary
    
    def mark_failed(self, error_message):
        """Mark operation as failed"""
        self.status = 'FAILED'
        self.error_message = error_message
    
    def add_metadata(self, key, value):
        """Add metadata"""
        self.metadata[key] = value
    
    def log(self):
        """Create the audit log entry"""
        return AuditService.log_operation(
            actor=self.actor,
            operation=self.operation,
            entity_type=self.entity_type,
            entity_id=self.entity_id,
            entity_identifier=self.entity_identifier,
            changes=self.changes,
            change_summary=self.change_summary,
            request=self.request,
            status=self.status,
            error_message=self.error_message,
            metadata=self.metadata
        )

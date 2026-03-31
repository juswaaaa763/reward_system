"""
Middleware for automatic activity logging
Logs all HTTP requests to provide audit trail
"""
import logging
from django.utils.deprecation import MiddlewareMixin
from django.http import QueryDict
from accounts.models import ActivityLog

logger = logging.getLogger(__name__)



class APICSRFExemptionMiddleware(MiddlewareMixin):
    """
    Middleware to exempt API endpoints from CSRF protection.
    API endpoints use JWT authentication which doesn't require CSRF tokens.
    """
    
    def process_request(self, request):
        """Mark API requests as CSRF-exempt"""
        if request.path.startswith('/api/'):
            request._dont_enforce_csrf_checks = True
        return None


class ActivityLoggingMiddleware(MiddlewareMixin):
    """
    Middleware to log all HTTP requests for audit purposes
    Tracks IP, user agent, endpoint, method, and request details
    """
    
    # Endpoints to skip logging
    SKIP_PATHS = [
        '/admin/login',
        '/admin/logout',
        '/api/auth/token/refresh',
        '/static/',
        '/media/',
        '/health',
    ]
    
    def should_log(self, request):
        """Check if request should be logged"""
        for skip_path in self.SKIP_PATHS:
            if request.path.startswith(skip_path):
                return False
        return True
    
    def process_request(self, request):
        """Store request start time"""
        request._activity_log_start_time = __import__('time').time()
        return None
    
    def process_response(self, request, response):
        """Log the HTTP response after request is processed"""
        if not self.should_log(request):
            return response
        
        # Skip logging for certain response status codes
        if response.status_code in [304, 400, 404]:
            return response
        
        try:
            # Get user info
            user = request.user if request.user.is_authenticated else None
            
            # Get IP address
            ip_address = self.get_client_ip(request)
            
            # Get user agent
            user_agent = request.META.get('HTTP_USER_AGENT', '')[:200]
            
            # Determine action type based on endpoint and method
            action = self.get_action_type(request)
            
            # Get resource info
            resource_type, resource_id = self.get_resource_info(request)
            
            # Determine status
            status_val = 'SUCCESS' if response.status_code < 400 else 'FAILURE'
            
            # Create log entry
            if user:
                ActivityLog.log_action(
                    action=action,
                    performed_by=user,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    status=status_val,
                    ip_address=ip_address,
                    user_agent=user_agent,
                    http_method=request.method,
                    endpoint=request.path[:255],
                    description=f"{request.method} {request.path}",
                    metadata={
                        'status_code': response.status_code,
                        'content_type': response.get('Content-Type', ''),
                    }
                )
        except Exception as e:
            logger.error(f"Error logging activity: {str(e)}")
        
        return response
    
    def get_client_ip(self, request):
        """Extract client IP address from request"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
    
    def get_action_type(self, request):
        """Determine action type from endpoint and method"""
        path = request.path.lower()
        method = request.method.upper()
        
        # Authentication
        if '/auth/login' in path:
            return 'LOGIN'
        elif '/auth/logout' in path:
            return 'LOGOUT'
        elif '/auth/register' in path:
            return 'REGISTER'
        
        # User management
        elif '/users/' in path and '/verify' in path:
            return 'VERIFY_USER'
        elif '/users/' in path and '/suspend' in path:
            return 'SUSPEND_USER'
        elif '/users/' in path and '/unsuspend' in path:
            return 'UNSUSPEND_USER'
        elif '/users/' in path and method == 'POST':
            return 'CREATE_STAFF'
        elif '/users/' in path and method in ['PUT', 'PATCH']:
            return 'PROFILE_UPDATE'
        
        # Events
        elif '/events/' in path and method == 'POST':
            return 'CREATE_EVENT'
        elif '/events/' in path and method in ['PUT', 'PATCH']:
            return 'UPDATE_EVENT'
        elif '/events/' in path and method == 'DELETE':
            return 'DELETE_EVENT'
        elif '/scan' in path:
            return 'SCAN_QR'
        
        # Rewards
        elif '/redemption' in path and method == 'POST':
            return 'REDEEM_REWARD'
        
        # Staff and shifts
        elif '/staff/shifts' in path and method == 'POST':
            return 'CREATE_SHIFT'
        elif '/staff/shifts' in path and method in ['PUT', 'PATCH']:
            return 'UPDATE_SHIFT'
        elif '/staff/shifts' in path and method == 'DELETE':
            return 'DELETE_SHIFT'
        
        # Bulk operations
        elif '/bulk/award-points' in path:
            return 'BULK_AWARD_POINTS'
        elif '/bulk/verify' in path:
            return 'BULK_VERIFY_USERS'
        
        # Password
        elif '/change-password' in path:
            return 'PASSWORD_CHANGE'
        
        # Reports
        elif '/report' in path or '/analytics' in path:
            return 'VIEW_REPORT'
        elif '/export' in path:
            return 'EXPORT_DATA'
        
        return 'OTHER'
    
    def get_resource_info(self, request):
        """Extract resource type and ID from request"""
        path = request.path.lower()
        
        # Try to extract resource ID from path
        parts = path.split('/')
        resource_id = None
        
        try:
            # Look for numeric ID in path
            for part in parts:
                if part.isdigit():
                    resource_id = int(part)
                    break
        except (ValueError, TypeError):
            pass
        
        # Determine resource type
        if '/users' in path:
            return 'USER', resource_id
        elif '/events' in path:
            return 'EVENT', resource_id
        elif '/rewards' in path or '/redemption' in path:
            return 'REWARD', resource_id
        elif '/shifts' in path:
            return 'SHIFT', resource_id
        elif '/staff' in path:
            return 'STAFF', resource_id
        elif '/bulk' in path:
            return 'BULK_OPERATION', resource_id
        
        return 'SYSTEM', None

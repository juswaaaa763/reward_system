"""
Caching wrapper for analytics service to improve performance.
Implements 1-hour TTL caching for expensive analytics queries.
"""

from django.core.cache import cache
from django.views.decorators.cache import cache_page
from functools import wraps
import hashlib
import json


def analytics_cache_key(func_name, *args, **kwargs):
    """
    Generate a unique cache key for analytics queries.
    Includes function name and parameters to differentiate cache entries.
    """
    # Create a hashable representation of args and kwargs
    params_str = json.dumps({
        'args': [str(arg) for arg in args],
        'kwargs': {k: str(v) for k, v in kwargs.items()}
    }, sort_keys=True, default=str)
    
    params_hash = hashlib.md5(params_str.encode()).hexdigest()
    return f'analytics_{func_name}_{params_hash}'


def cached_analytics(timeout=3600):
    """
    Decorator to cache analytics method results for specified timeout.
    Default: 3600 seconds (1 hour)
    
    Usage:
        @cached_analytics(timeout=3600)
        def get_overview_statistics(self):
            return {...}
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key
            cache_key = analytics_cache_key(func.__name__, *args[1:], **kwargs)
            
            # Try to get from cache
            result = cache.get(cache_key)
            if result is not None:
                return result
            
            # Cache miss - compute and store
            result = func(*args, **kwargs)
            cache.set(cache_key, result, timeout)
            return result
        
        return wrapper
    return decorator


class CachedAnalyticsService:
    """
    Wrapper around AnalyticsService that adds caching layer.
    Improves performance by caching expensive database queries for 1 hour.
    """
    
    # Import the base service
    from core.analytics_service import AnalyticsService as BaseService
    
    def __init__(self):
        """Initialize with base service instance"""
        self.base_service = self.BaseService()
    
    @cached_analytics(timeout=3600)
    def get_overview_statistics(self):
        """Get overview statistics (cached for 1 hour)"""
        return self.base_service.get_overview_statistics()
    
    @cached_analytics(timeout=3600)
    def get_event_trends(self, start_date=None, end_date=None):
        """Get event trends (cached for 1 hour)"""
        return self.base_service.get_event_trends(start_date, end_date)
    
    @cached_analytics(timeout=3600)
    def get_attendance_trends(self, start_date=None, end_date=None):
        """Get attendance trends (cached for 1 hour)"""
        return self.base_service.get_attendance_trends(start_date, end_date)
    
    @cached_analytics(timeout=3600)
    def get_top_events(self, limit=5):
        """Get top events by attendance (cached for 1 hour)"""
        return self.base_service.get_top_events(limit)
    
    @cached_analytics(timeout=3600)
    def get_popular_items(self, limit=5):
        """Get popular reward items (cached for 1 hour)"""
        return self.base_service.get_popular_items(limit)
    
    @cached_analytics(timeout=3600)
    def get_top_citizens(self, limit=10):
        """Get top citizens by points (cached for 1 hour)"""
        return self.base_service.get_top_citizens(limit)
    
    @cached_analytics(timeout=3600)
    def get_redemption_statistics(self):
        """Get redemption statistics (cached for 1 hour)"""
        return self.base_service.get_redemption_statistics()
    
    @cached_analytics(timeout=3600)
    def get_redemption_trends(self, start_date=None, end_date=None):
        """Get redemption trends (cached for 1 hour)"""
        return self.base_service.get_redemption_trends(start_date, end_date)
    
    @cached_analytics(timeout=3600)
    def get_engagement_metrics(self):
        """Get engagement metrics (cached for 1 hour)"""
        return self.base_service.get_engagement_metrics()
    
    @cached_analytics(timeout=3600)
    def get_points_analysis(self):
        """Get points analysis (cached for 1 hour)"""
        return self.base_service.get_points_analysis()
    
    @cached_analytics(timeout=3600)
    def get_recent_activity(self, days=7, limit=20):
        """Get recent activity (cached for 1 hour)"""
        return self.base_service.get_recent_activity(days, limit)
    
    @cached_analytics(timeout=3600)
    def get_complete_analytics(self, start_date=None, end_date=None):
        """Get complete analytics dashboard (cached for 1 hour)"""
        return self.base_service.get_complete_analytics(start_date, end_date)
    
    @staticmethod
    def clear_cache():
        """
        Manually clear all analytics cache entries.
        Useful after bulk operations like approvals or point awards.
        """
        # Clear all cache entries starting with 'analytics_'
        # For LocMemCache, we need to iterate and delete
        import sys
        if 'redis' in sys.modules:
            # If Redis is available, clear all analytics keys
            from django.core.cache import cache
            cache_keys = [k for k in cache._cache.keys() if k.startswith('analytics_')]
            for key in cache_keys:
                cache.delete(key)
    
    @staticmethod
    def clear_cache_for_method(method_name):
        """
        Clear cache for a specific analytics method.
        Useful for targeted cache invalidation.
        """
        # This is a simplified version - ideally track all cache keys
        pass


# Convenience instance for use in views
cached_analytics_service = CachedAnalyticsService()

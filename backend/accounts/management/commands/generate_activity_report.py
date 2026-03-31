"""
Management command to generate activity reports
Usage: python manage.py generate_activity_report [--days 30] [--format json|csv|pdf]
"""
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count, Q
from django.utils import timezone
from datetime import timedelta
from accounts.models import ActivityLog
from django.contrib.auth import get_user_model
import json
import csv
from io import StringIO

User = get_user_model()


class Command(BaseCommand):
    help = 'Generate activity reports for audit purposes'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=30,
            help='Number of days to include in report (default: 30)'
        )
        parser.add_argument(
            '--format',
            type=str,
            choices=['json', 'csv', 'summary'],
            default='summary',
            help='Output format for report (default: summary)'
        )
        parser.add_argument(
            '--action',
            type=str,
            help='Filter by specific action (e.g., LOGIN, CREATE_EVENT)'
        )
        parser.add_argument(
            '--user',
            type=int,
            help='Filter by specific user ID'
        )
        parser.add_argument(
            '--status',
            type=str,
            choices=['SUCCESS', 'FAILURE'],
            help='Filter by status'
        )

    def handle(self, *args, **options):
        days = options['days']
        format_type = options['format']
        
        # Calculate date range
        end_date = timezone.now()
        start_date = end_date - timedelta(days=days)
        
        # Build query
        query = ActivityLog.objects.filter(timestamp__gte=start_date)
        
        if options['action']:
            query = query.filter(action=options['action'])
        
        if options['user']:
            query = query.filter(performed_by_id=options['user'])
        
        if options['status']:
            query = query.filter(status=options['status'])
        
        # Generate report based on format
        if format_type == 'summary':
            self._generate_summary(query, start_date, end_date)
        elif format_type == 'json':
            self._generate_json(query)
        elif format_type == 'csv':
            self._generate_csv(query)

    def _generate_summary(self, query, start_date, end_date):
        """Generate a summary report"""
        self.stdout.write(self.style.SUCCESS('=== Activity Report Summary ==='))
        self.stdout.write(f'Period: {start_date.date()} to {end_date.date()}')
        self.stdout.write('')
        
        # Total activities
        total = query.count()
        self.stdout.write(f'Total Activities: {total}')
        self.stdout.write('')
        
        # By status
        self.stdout.write(self.style.WARNING('By Status:'))
        statuses = query.values('status').annotate(count=Count('id')).order_by('-count')
        for item in statuses:
            self.stdout.write(f"  {item['status']}: {item['count']}")
        self.stdout.write('')
        
        # By action
        self.stdout.write(self.style.WARNING('Top Actions:'))
        actions = query.values('action').annotate(count=Count('id')).order_by('-count')[:10]
        for item in actions:
            self.stdout.write(f"  {item['action']}: {item['count']}")
        self.stdout.write('')
        
        # By resource type
        self.stdout.write(self.style.WARNING('By Resource Type:'))
        resources = query.values('resource_type').annotate(count=Count('id')).order_by('-count')
        for item in resources:
            self.stdout.write(f"  {item['resource_type']}: {item['count']}")
        self.stdout.write('')
        
        # Failed activities
        failed = query.filter(status='FAILURE').count()
        if failed > 0:
            self.stdout.write(self.style.ERROR(f'Failed Activities: {failed}'))
            failures = query.filter(status='FAILURE').values('action', 'description').annotate(count=Count('id'))
            for item in failures[:5]:
                self.stdout.write(f"  {item['action']}: {item['description']} ({item['count']})")
        self.stdout.write('')
        
        # Active users
        active_users = query.values('performed_by__username').annotate(count=Count('id')).order_by('-count')[:5]
        self.stdout.write(self.style.WARNING('Most Active Users:'))
        for item in active_users:
            self.stdout.write(f"  {item['performed_by__username']}: {item['count']}")

    def _generate_json(self, query):
        """Generate JSON report"""
        data = list(query.values(
            'id', 'action', 'performed_by__username', 'resource_type', 
            'resource_id', 'status', 'timestamp', 'description', 
            'ip_address', 'http_method'
        ))
        
        output = json.dumps(data, indent=2, default=str)
        self.stdout.write(output)

    def _generate_csv(self, query):
        """Generate CSV report"""
        output = StringIO()
        writer = csv.writer(output)
        
        # Header
        writer.writerow([
            'ID', 'Action', 'User', 'Resource Type', 'Resource ID',
            'Status', 'Timestamp', 'Description', 'IP Address', 'Method'
        ])
        
        # Data
        for log in query.values(
            'id', 'action', 'performed_by__username', 'resource_type',
            'resource_id', 'status', 'timestamp', 'description',
            'ip_address', 'http_method'
        ):
            writer.writerow([
                log['id'],
                log['action'],
                log['performed_by__username'],
                log['resource_type'],
                log['resource_id'],
                log['status'],
                log['timestamp'],
                log['description'],
                log['ip_address'],
                log['http_method']
            ])
        
        self.stdout.write(output.getvalue())

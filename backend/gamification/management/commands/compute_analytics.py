"""
Management command to compute analytics for a specific date or all dates
"""
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from datetime import timedelta
from gamification.analytics_service import AnalyticsService
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Compute analytics for a specific date or date range'

    def add_arguments(self, parser):
        parser.add_argument(
            '--date',
            type=str,
            help='Compute analytics for a specific date (YYYY-MM-DD format)',
        )
        parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='Compute analytics for the last N days (default: 7)',
        )
        parser.add_argument(
            '--all-dates',
            action='store_true',
            help='Compute analytics for all sample data dates',
        )

    def handle(self, *args, **options):
        from events.models import EventAttendance, Event
        from django.db.models import Max, Min
        
        if options['date']:
            # Compute for specific date
            try:
                date_obj = timezone.datetime.strptime(options['date'], '%Y-%m-%d').date()
                self.stdout.write(f'Computing analytics for {date_obj}...')
                AnalyticsService.compute_daily_analytics(date=date_obj)
                self.stdout.write(self.style.SUCCESS(f'Successfully computed analytics for {date_obj}'))
            except ValueError:
                raise CommandError(f'Invalid date format: {options["date"]}. Use YYYY-MM-DD')
        
        elif options['all_dates']:
            # Compute for all event dates that have data
            self.stdout.write('Computing analytics for all dates with data...')
            
            # Find date range from events
            event_dates = Event.objects.all().values_list('event_date', flat=True).distinct()
            attendance_dates = EventAttendance.objects.all().values_list('verified_at__date', flat=True).distinct()
            
            all_dates = set()
            all_dates.update(event_dates)
            all_dates.update(d for d in attendance_dates if d is not None)
            
            if not all_dates:
                self.stdout.write(self.style.WARNING('No data found in events or attendance'))
                return
            
            for date_obj in sorted(all_dates):
                if date_obj:
                    self.stdout.write(f'  Computing for {date_obj}...')
                    AnalyticsService.compute_daily_analytics(date=date_obj)
            
            self.stdout.write(self.style.SUCCESS(f'Successfully computed analytics for {len(all_dates)} dates'))
        
        else:
            # Compute for last N days
            days = options['days']
            self.stdout.write(f'Computing analytics for the last {days} days...')
            
            for i in range(days):
                date_obj = (timezone.now() - timedelta(days=i)).date()
                self.stdout.write(f'  Computing for {date_obj}...')
                AnalyticsService.compute_daily_analytics(date=date_obj)
            
            self.stdout.write(self.style.SUCCESS(f'Successfully computed analytics for {days} days'))

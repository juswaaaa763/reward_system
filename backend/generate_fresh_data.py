import os
import sys
import django
import random
from django.utils import timezone
from datetime import timedelta, time

# Add the current directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Point to config.settings since we are inside the backend folder
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import User
from events.models import Event, EventAttendance
from rewards.models import Item, Redemption
from gamification.analytics_models import DailyAnalytics
from gamification.analytics_service import AnalyticsService

def generate_data():
    print("Generating fresh data for today...")
    today = timezone.now().date()
    
    # Get or create some users
    citizens = User.objects.filter(role='CITIZEN')
    if not citizens.exists():
        print("No citizens found. Creating one.")
        citizen = User.objects.create_user(
            email=f'citizen_fresh_{random.randint(1000,9999)}@example.com',
            password='password123',
            role='CITIZEN',
            first_name='Fresh',
            last_name='Citizen'
        )
        citizens = [citizen]
    else:
        print(f"Found {citizens.count()} citizens.")
    
    staff = User.objects.filter(role='STAFF').first()
    if not staff:
        print("Creating staff user")
        staff = User.objects.create_user(
            email='staff_admin@example.com',
            password='password123',
            role='STAFF',
            first_name='Staff',
            last_name='Admin'
        )

    # Get or create an event
    event = Event.objects.filter(event_date=today).first()
    if not event:
        print("Creating event for today")
        event = Event.objects.create(
            title="Today's Community Gathering",
            description="A fresh event for testing analytics",
            event_date=today,
            start_time=time(9, 0),
            end_time=time(17, 0),
            location="Community Center",
            reward_points=50,
            created_by=staff
        )
    
    # Create attendance
    print(f"Adding attendance for {event.title}")
    for citizen in citizens[:5]: # Add up to 5 attendees
        attendance, created = EventAttendance.objects.get_or_create(
            citizen=citizen,
            event=event,
            defaults={
                'points_awarded': event.reward_points,
                'is_verified': True,
                'verification_status': 'APPROVED',
                'verified_at': timezone.now(),
                'verified_by': staff
            }
        )
        if created:
            print(f"  - Added attendance for {citizen.email}")

    # Get or create a reward item
    item = Item.objects.first()
    if not item:
        print("Creating a reward item")
        item = Item.objects.create(
            name="Coffee Voucher",
            description="Free coffee",
            points_cost=10,
            quantity_available=100,
            created_by=staff
        )

    # Create redemptions
    print(f"Adding redemptions for {item.name}")
    for citizen in citizens[:3]:
        Redemption.objects.create(
            citizen=citizen,
            item=item,
            total_points=item.points_cost,
            status='APPROVED',
            processed_by=staff,
            processed_at=timezone.now()
        )
        print(f"  - Added redemption for {citizen.email}")

    print("Triggering analytics update...")
    # Force update for today
    AnalyticsService.compute_daily_analytics(date=today)
    
    # Verify
    analytics = DailyAnalytics.objects.filter(date=today).first()
    if analytics:
        print(f"SUCCESS: Analytics for {today}:")
        print(f"  - Active Citizens: {analytics.total_active_citizens}")
        print(f"  - Points Awarded: {analytics.total_points_from_events}")
        print(f"  - Points Redeemed: {analytics.total_points_redeemed}")
    else:
        print("WARNING: No analytics record found for today after update.")

if __name__ == '__main__':
    generate_data()

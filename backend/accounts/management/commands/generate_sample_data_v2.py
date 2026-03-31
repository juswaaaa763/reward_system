from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth.models import Group
from accounts.models import User, Barangay, StaffProfile, StaffPerformance
from events.models import Event, EventAttendance
from rewards.models import Item, Redemption
import random
from datetime import timedelta

class Command(BaseCommand):
    help = 'Generate sample data for testing and analytics'

    def add_arguments(self, parser):
        parser.add_argument(
            '--count',
            type=int,
            default=100,
            help='Number of sample records to generate'
        )

    def handle(self, *args, **options):
        count = options['count']
        
        # Get or create groups
        citizen_group, _ = Group.objects.get_or_create(name='Citizens')
        staff_group, _ = Group.objects.get_or_create(name='Staff')
        
        # Get barangay
        barangay, _ = Barangay.objects.get_or_create(
            name='Naval',
            defaults={'code': 'NAV', 'population': 50000, 'is_active': True}
        )
        
        # Generate Citizens
        self.stdout.write('Generating citizen accounts...')
        citizens = []
        for i in range(count):
            user, _ = User.objects.get_or_create(
                email=f'citizen{i+1}@test.com',
                defaults={
                    'password': 'pbkdf2_sha256$600000$test',
                    'role': 'CITIZEN',
                    'is_verified': random.choice([True, True, False]),
                    'verification_status': random.choice(['VERIFIED', 'VERIFIED', 'PENDING']),
                    'first_name': f'Citizen{i+1}',
                    'last_name': 'Test',
                    'age': random.randint(18, 80),
                    'address': f'{random.randint(1, 999)} Sample Street, Naval, Biliran',
                    'phone_number': f'0925{random.randint(1000000, 9999999)}',
                    'barangay': 'Naval',
                    'purok': f'Purok {random.randint(1, 10)}',
                    'points_balance': random.randint(0, 1000)
                }
            )
            user.groups.add(citizen_group)
            citizens.append(user)
        
        self.stdout.write(self.style.SUCCESS(f'[OK] Created {len(citizens)} citizen accounts'))
        
        # Generate Staff Accounts
        self.stdout.write('Generating staff accounts...')
        staff_members = []
        for i in range(count // 5):
            user, _ = User.objects.get_or_create(
                email=f'staff{i+1}@test.com',
                defaults={
                    'password': 'pbkdf2_sha256$600000$test',
                    'role': 'STAFF',
                    'is_verified': True,
                    'verification_status': 'VERIFIED',
                    'first_name': f'Staff{i+1}',
                    'last_name': 'Member',
                    'age': random.randint(25, 60),
                    'address': f'{random.randint(1, 999)} Staff Street, Naval, Biliran',
                    'phone_number': f'0925{random.randint(1000000, 9999999)}',
                    'barangay': 'Naval',
                    'is_active': True,
                    'is_staff': True
                }
            )
            user.groups.add(staff_group)
            
            staff_members.append(user)
            
            # Create staff profile
            StaffProfile.objects.get_or_create(
                user=user,
                defaults={
                    'assigned_barangay': barangay,
                    'specialization': random.choice(['GENERAL', 'VERIFIER', 'EVENT_COORDINATOR', 'SUPPORT', 'SUPERVISOR']),
                    'is_on_duty': random.choice([True, False])
                }
            )
        
        self.stdout.write(self.style.SUCCESS(f'[OK] Created {len(staff_members)} staff accounts'))
        
        # Generate Events
        self.stdout.write('Generating events...')
        events = []
        event_titles = [
            'Community Cleanup Drive',
            'Health Seminar',
            'Youth Sports Tournament',
            'Scholarship Distribution',
            'Skills Training Program',
            'Blood Donation Drive',
            'Educational Summit',
            'Senior Citizen Appreciation Day',
            'Youth Leadership Camp',
            'Environmental Conservation Day',
            'Livelihood Enhancement Program'
        ]
        
        for i in range(count):
            event_date = timezone.now() + timedelta(days=random.randint(-30, 60))
            
            event, _ = Event.objects.get_or_create(
                title=f'{random.choice(event_titles)} #{i+1}',
                event_date=event_date.date(),
                defaults={
                    'description': f'Sample event for testing and analytics. Event #{i+1}',
                    'start_time': f'{random.randint(8, 17):02d}:00:00',
                    'end_time': f'{random.randint(18, 20):02d}:00:00',
                    'location': random.choice(['Community Hall', 'Barangay Park', 'Sports Complex', 'School Grounds', 'Town Center']),
                    'reward_points': random.randint(10, 100),
                    'created_by': random.choice(staff_members) if staff_members else None,
                    'is_active': True
                }
            )
            events.append(event)
        
        self.stdout.write(self.style.SUCCESS(f'[OK] Created {len(events)} events'))
        
        # Generate Event Attendance
        self.stdout.write('Generating event attendance records...')
        attendance_count = 0
        if events and citizens:
            for event in events:
                for _ in range(random.randint(10, 50)):
                    citizen = random.choice(citizens)
                    EventAttendance.objects.get_or_create(
                        citizen=citizen,
                        event=event,
                        defaults={
                            'scanned_at': timezone.now(),
                            'points_awarded': random.randint(5, 50),
                            'is_verified': random.choice([True, False])
                        }
                    )
                    attendance_count += 1
        
        self.stdout.write(self.style.SUCCESS(f'[OK] Created {attendance_count} attendance records'))
        
        # Generate Reward Items
        self.stdout.write('Generating reward items...')
        items = []
        item_names = [
            'Gift Voucher',
            'Phone Load',
            'Rice Subsidy',
            'School Supplies Bundle',
            'First Aid Kit',
            'Fertilizer Pack',
            'Educational Materials',
            'Community Certificate',
            'Health Package',
            'Market Basket'
        ]
        
        for i in range(count // 10):
            item, _ = Item.objects.get_or_create(
                name=f'{random.choice(item_names)} #{i+1}',
                defaults={
                    'description': f'Valuable reward item for community members. Item #{i+1}',
                    'points_cost': random.randint(50, 500),
                    'quantity_available': random.randint(10, 200),
                    'category': random.choice(['FOOD', 'MERCHANDISE', 'VOUCHER', 'SERVICES', 'OTHER']),
                    'is_active': random.choice([True, True, True, False])
                }
            )
            items.append(item)
        
        self.stdout.write(self.style.SUCCESS(f'[OK] Created {len(items)} reward items'))
        
        # Generate Redemptions
        self.stdout.write('Generating redemption records...')
        redemptions_count = 0
        if items:
            for i in range(count):
                citizen = random.choice(citizens)
                
                Redemption.objects.get_or_create(
                    citizen=citizen,
                    item=random.choice(items),
                    defaults={
                        'quantity': random.randint(1, 5),
                        'total_points': random.randint(50, 500),
                        'status': random.choice(['PENDING', 'PENDING', 'APPROVED', 'CLAIMED', 'REJECTED']),
                        'processed_by': random.choice(staff_members) if staff_members else None
                    }
                )
                redemptions_count += 1
        
        self.stdout.write(self.style.SUCCESS(f'[OK] Created {redemptions_count} redemption records'))
        
        # Generate Staff Performance
        self.stdout.write('Generating staff performance records...')
        for staff in staff_members:
            StaffPerformance.objects.get_or_create(
                staff=staff,
                defaults={
                    'verifications_completed': random.randint(2, 100),
                    'attendances_processed': random.randint(20, 500),
                    'points_awarded': random.randint(100, 5000),
                    'issues_resolved': random.randint(5, 50),
                    'citizen_feedback_score': random.uniform(3.0, 5.0)
                }
            )
        
        self.stdout.write(self.style.SUCCESS(f'[OK] Created staff performance records'))
        
        self.stdout.write(self.style.SUCCESS('\nSample data generation complete!'))
        self.stdout.write(self.style.WARNING(f'\nGenerated Summary:'))
        self.stdout.write(f'  * Citizens: {len(citizens)}')
        self.stdout.write(f'  * Staff Members: {len(staff_members)}')
        self.stdout.write(f'  * Events: {len(events)}')
        self.stdout.write(f'  * Event Attendance: {attendance_count}')
        self.stdout.write(f'  * Reward Items: {len(items)}')
        self.stdout.write(f'  * Redemptions: {redemptions_count}')

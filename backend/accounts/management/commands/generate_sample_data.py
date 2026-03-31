from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
import random
from accounts.models import User, Barangay, StaffProfile, StaffPerformance, Shift
from events.models import Event, EventAttendance
from rewards.models import Item, Redemption
from gamification.models import Achievement, UserAchievement, UserStreak
from django.contrib.auth.models import Group

class Command(BaseCommand):
    help = 'Generate sample data for testing and analytics'

    def add_arguments(self, parser):
        parser.add_argument(
            '--count',
            type=int,
            default=100,
            help='Number of sample records to generate for each model'
        )

    def handle(self, *args, **options):
        count = options['count']
        
        self.stdout.write(self.style.SUCCESS(f'Generating {count} sample records for each data type...'))
        
        # Create or get barangay
        barangay, _ = Barangay.objects.get_or_create(
            name='Naval',
            defaults={'code': 'NAV', 'population': 50000, 'is_active': True}
        )
        
        # Create groups
        citizen_group, _ = Group.objects.get_or_create(name='CITIZEN')
        staff_group, _ = Group.objects.get_or_create(name='STAFF')
        
        # Generate Citizens
        self.stdout.write('Generating citizen accounts...')
        citizens = []
        for i in range(count):
            email = f'citizen{i+1}@test.com'
            
            try:
                user = User.objects.get(email=email)
            except User.DoesNotExist:
                user = User.objects.create_user(
                    email=email,
                    password='testpass123',
                    first_name=f'Citizen{i+1}',
                    last_name=f'Test',
                    role='CITIZEN',
                    age=random.randint(18, 80),
                    phone_number=f'09{random.randint(100000000, 999999999)}',
                    address=f'{random.randint(1, 999)} Sample Street, Naval, Biliran',
                    barangay='Naval',
                    purok=f'Purok {random.randint(1, 10)}',
                    is_verified=random.choice([True, True, True, False]),  # 75% verified
                    verification_status=random.choice(['VERIFIED', 'VERIFIED', 'VERIFIED', 'PENDING']),
                    is_active=random.choice([True, True, True, True, False]),  # 80% active
                    points_balance=random.randint(0, 1000)
                )
                user.groups.add(citizen_group)
            
            citizens.append(user)
        
        self.stdout.write(self.style.SUCCESS(f'[OK] Created {len(citizens)} citizen accounts'))
        
        # Generate Staff Accounts
        self.stdout.write('Generating staff accounts...')
        staff_members = []
        for i in range(min(20, count // 5)):
            email = f'staff{i+1}@test.com'
            
            try:
                user = User.objects.get(email=email)
            except User.DoesNotExist:
                user = User.objects.create_user(
                    email=email,
                    password='testpass123',
                    first_name=f'Staff{i+1}',
                    last_name=f'Member',
                    role='STAFF',
                    age=random.randint(25, 60),
                    phone_number=f'09{random.randint(100000000, 999999999)}',
                    address=f'{random.randint(1, 999)} Staff Street, Naval, Biliran',
                    barangay='Naval',
                    is_verified=True,
                    verification_status='VERIFIED',
                    is_active=True,
                    is_staff=True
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
            'Agricultural Training',
            'Environmental Awareness Campaign',
            'Scholarship Distribution',
            'Community Fiesta',
            'Business Development Workshop',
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
        for event in events[:count]:
            num_attendees = random.randint(5, min(50, event.max_attendees))
            
            for citizen in random.sample(citizens, min(num_attendees, len(citizens))):
                EventAttendance.objects.get_or_create(
                    event=event,
                    user=citizen,
                    defaults={
                        'check_in_time': timezone.now(),
                        'check_out_time': timezone.now() + timedelta(hours=random.randint(1, 4)),
                        'attendance_status': random.choice(['PRESENT', 'PRESENT', 'ABSENT', 'LATE']),
                        'points_earned': random.randint(5, 50)
                    }
                )
                attendance_count += 1
        
        self.stdout.write(self.style.SUCCESS(f'✓ Created {attendance_count} attendance records'))
        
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
                    'points_value': random.randint(50, 500),
                    'quantity_available': random.randint(10, 200),
                    'category': random.choice(['UTILITY', 'FOOD', 'HEALTH', 'EDUCATION', 'OTHER']),
                    'is_active': random.choice([True, True, True, False])
                }
            )
            items.append(item)
        
        self.stdout.write(self.style.SUCCESS(f'✓ Created {len(items)} reward items'))
        
        # Generate Redemptions
        self.stdout.write('Generating redemption records...')
        redemptions_count = 0
        if items:
            for i in range(count):
                citizen = random.choice(citizens)
                
                Redemption.objects.get_or_create(
                    user=citizen,
                    item=random.choice(items),
                    requested_at=timezone.now() - timedelta(days=random.randint(0, 60)),
                    defaults={
                        'quantity': random.randint(1, 5),
                        'total_points': random.randint(50, 500),
                        'status': random.choice(['PENDING', 'PENDING', 'APPROVED', 'CLAIMED', 'REJECTED']),
                        'approved_by': random.choice(staff_members) if staff_members else None,
                        'approval_date': timezone.now() - timedelta(days=random.randint(0, 30))
                    }
                )
                redemptions_count += 1
        
        self.stdout.write(self.style.SUCCESS(f'✓ Created {redemptions_count} redemption records'))
        
        # Generate Staff Performance
        self.stdout.write('Generating staff performance records...')
        for staff in staff_members:
            for month in range(6):
                month_date = timezone.now() - timedelta(days=30 * month)
                
                StaffPerformance.objects.get_or_create(
                    staff=staff,
                    month=month_date.date().replace(day=1),
                    defaults={
                        'events_conducted': random.randint(2, 10),
                        'participants_reached': random.randint(20, 500),
                        'points_distributed': random.randint(100, 5000),
                        'redemptions_processed': random.randint(5, 50),
                        'performance_rating': random.uniform(3.0, 5.0),
                        'notes': f'Monthly performance record for {staff.first_name}'
                    }
                )
        
        self.stdout.write(self.style.SUCCESS(f'✓ Created staff performance records'))
        
        # Generate Achievements
        self.stdout.write('Generating achievements and user achievements...')
        achievements = []
        achievement_names = [
            'First Step',
            'Event Enthusiast',
            'Community Champion',
            'Reward Seeker',
            'Dedicated Member',
            'Social Butterfly',
            'Points Master',
            'Consistent Performer'
        ]
        
        for name in achievement_names:
            achievement, _ = Achievement.objects.get_or_create(
                name=name,
                defaults={
                    'description': f'{name} achievement',
                    'icon': 'default_icon',
                    'required_criteria': random.randint(5, 50)
                }
            )
            achievements.append(achievement)
        
        # Assign achievements to random citizens
        user_achievement_count = 0
        for citizen in random.sample(citizens, min(count // 2, len(citizens))):
            for achievement in random.sample(achievements, random.randint(1, len(achievements))):
                UserAchievement.objects.get_or_create(
                    user=citizen,
                    achievement=achievement,
                    defaults={'earned_at': timezone.now()}
                )
                user_achievement_count += 1
        
        self.stdout.write(self.style.SUCCESS(f'✓ Created {len(achievements)} achievements and {user_achievement_count} user achievements'))
        
        # Generate User Streaks
        self.stdout.write('Generating user streaks...')
        streak_count = 0
        for citizen in random.sample(citizens, min(count // 2, len(citizens))):
            UserStreak.objects.get_or_create(
                user=citizen,
                defaults={
                    'current_streak': random.randint(0, 60),
                    'longest_streak': random.randint(0, 365),
                    'last_activity_date': timezone.now() - timedelta(days=random.randint(0, 30))
                }
            )
            streak_count += 1
        
        self.stdout.write(self.style.SUCCESS(f'✓ Created {streak_count} user streak records'))
        
        self.stdout.write(self.style.SUCCESS('\n✅ Sample data generation complete!'))
        self.stdout.write(self.style.WARNING(f'\nGenerated Summary:'))
        self.stdout.write(f'  • Citizens: {len(citizens)}')
        self.stdout.write(f'  • Staff Members: {len(staff_members)}')
        self.stdout.write(f'  • Events: {len(events)}')
        self.stdout.write(f'  • Event Attendance: {attendance_count}')
        self.stdout.write(f'  • Reward Items: {len(items)}')
        self.stdout.write(f'  • Redemptions: {redemptions_count}')
        self.stdout.write(f'  • Achievements: {len(achievements)}')
        self.stdout.write(f'  • User Achievements: {user_achievement_count}')
        self.stdout.write(f'  • User Streaks: {streak_count}')

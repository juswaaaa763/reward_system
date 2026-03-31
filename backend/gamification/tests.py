from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from accounts.models import User
from events.models import Event, EventAttendance
from gamification.models import Achievement, UserAchievement, UserStreak, LeaderboardEntry
from datetime import date, timedelta


class AchievementProgressTestCase(TestCase):
    """Test achievement progress tracking"""

    def setUp(self):
        self.user = User.objects.create_user(
            email='citizen@test.com',
            password='testpass123',
            first_name='Test',
            last_name='Citizen',
            role='CITIZEN',
            verification_status='VERIFIED',
            points_balance=0
        )

    def test_calculate_points_achievement_progress(self):
        """Test progress calculation for points-based achievement"""
        achievement = Achievement.objects.create(
            name='Point Collector',
            description='Earn 100 points',
            criteria_type='POINTS',
            criteria_value=100,
            tier='BRONZE'
        )
        
        # No points yet
        current, target, percentage = achievement.get_progress_for_user(self.user)
        self.assertEqual(current, 0)
        self.assertEqual(target, 100)
        self.assertEqual(percentage, 0)
        
        # Award 50 points
        self.user.points_balance = 50
        self.user.save()
        
        current, target, percentage = achievement.get_progress_for_user(self.user)
        self.assertEqual(current, 50)
        self.assertEqual(target, 100)
        self.assertEqual(percentage, 50)
        
        # Award 100 points
        self.user.points_balance = 100
        self.user.save()
        
        current, target, percentage = achievement.get_progress_for_user(self.user)
        self.assertEqual(current, 100)
        self.assertEqual(target, 100)
        self.assertEqual(percentage, 100)

    def test_calculate_events_achievement_progress(self):
        """Test progress calculation for event attendance achievement"""
        achievement = Achievement.objects.create(
            name='Event Enthusiast',
            description='Attend 5 events',
            criteria_type='EVENTS',
            criteria_value=5,
            tier='SILVER'
        )
        
        # Create events and attendances
        for i in range(3):
            event = Event.objects.create(
                title=f'Event {i+1}',
                description='Test event',
                event_date=date.today(),
                start_time='10:00',
                end_time='12:00',
                location='Test Location',
                reward_points=50,
                created_by=self.user
            )
            
            EventAttendance.objects.create(
                citizen=self.user,
                event=event,
                is_verified=True,
                points_awarded=50
            )
        
        # Should show 3/5 progress
        current, target, percentage = achievement.get_progress_for_user(self.user)
        self.assertEqual(current, 3)
        self.assertEqual(target, 5)
        self.assertEqual(percentage, 60)

    def test_achievement_percentage_caps_at_100(self):
        """Test that progress percentage never exceeds 100%"""
        achievement = Achievement.objects.create(
            name='Elite Performer',
            description='Attend 10 events',
            criteria_type='EVENTS',
            criteria_value=10,
            tier='PLATINUM'
        )
        
        # Create 15 attendances (exceeds target)
        for i in range(15):
            event = Event.objects.create(
                title=f'Event {i+1}',
                description='Test event',
                event_date=date.today(),
                start_time='10:00',
                end_time='12:00',
                location='Test Location',
                reward_points=50,
                created_by=self.user
            )
            
            EventAttendance.objects.create(
                citizen=self.user,
                event=event,
                is_verified=True,
                points_awarded=50
            )
        
        current, target, percentage = achievement.get_progress_for_user(self.user)
        self.assertEqual(current, 15)
        self.assertEqual(target, 10)
        self.assertEqual(percentage, 100)  # Capped at 100


class UserAchievementUnlockTestCase(TestCase):
    """Test achievement unlock mechanics"""

    def setUp(self):
        self.user = User.objects.create_user(
            email='citizen@test.com',
            password='testpass123',
            role='CITIZEN',
            verification_status='VERIFIED',
            points_balance=0
        )

    def test_unlock_achievement(self):
        """Test unlocking an achievement"""
        achievement = Achievement.objects.create(
            name='First Steps',
            description='Earn 10 points',
            criteria_type='POINTS',
            criteria_value=10,
            points_reward=5,
            tier='BRONZE'
        )
        
        # User hasn't unlocked yet
        self.assertFalse(UserAchievement.objects.filter(
            user=self.user,
            achievement=achievement
        ).exists())
        
        # Create unlock
        user_achievement = UserAchievement.objects.create(
            user=self.user,
            achievement=achievement
        )
        
        self.assertTrue(UserAchievement.objects.filter(
            user=self.user,
            achievement=achievement
        ).exists())
        self.assertFalse(user_achievement.notified)

    def test_unique_achievement_per_user(self):
        """Test that user can't unlock same achievement twice"""
        achievement = Achievement.objects.create(
            name='Milestone',
            description='Earn 50 points',
            criteria_type='POINTS',
            criteria_value=50,
            tier='SILVER'
        )
        
        UserAchievement.objects.create(
            user=self.user,
            achievement=achievement
        )
        
        # Try to create duplicate - should fail due to unique constraint
        with self.assertRaises(Exception):
            UserAchievement.objects.create(
                user=self.user,
                achievement=achievement
            )

    def test_achievement_notification_flag(self):
        """Test achievement notification tracking"""
        achievement = Achievement.objects.create(
            name='Achiever',
            description='Earn 100 points',
            criteria_type='POINTS',
            criteria_value=100,
            tier='GOLD'
        )
        
        user_achievement = UserAchievement.objects.create(
            user=self.user,
            achievement=achievement
        )
        
        self.assertFalse(user_achievement.notified)
        
        # Mark as notified
        user_achievement.notified = True
        user_achievement.save()
        
        user_achievement.refresh_from_db()
        self.assertTrue(user_achievement.notified)


class UserStreakTestCase(TestCase):
    """Test streak tracking for event attendance"""

    def setUp(self):
        self.user = User.objects.create_user(
            email='citizen@test.com',
            password='testpass123',
            role='CITIZEN',
            verification_status='VERIFIED'
        )
        # Create streak manually if not auto-created by signal
        UserStreak.objects.get_or_create(user=self.user)

    def test_create_initial_streak(self):
        """Test creating initial streak on first event"""
        streak = self.user.streak
        
        # Attend first event
        today = date.today()
        streak.update_streak(today)
        
        self.assertEqual(streak.current_streak, 1)
        self.assertEqual(streak.longest_streak, 1)
        self.assertEqual(streak.last_event_date, today)

    def test_consecutive_event_streak(self):
        """Test streak continuation with consecutive events (within week)"""
        streak = self.user.streak
        
        # Event 1: today
        today = date.today()
        streak.update_streak(today)
        self.assertEqual(streak.current_streak, 1)
        
        # Event 2: 3 days later (within week)
        event_date_2 = today + timedelta(days=3)
        streak.update_streak(event_date_2)
        self.assertEqual(streak.current_streak, 2)
        self.assertEqual(streak.longest_streak, 2)
        
        # Event 3: 5 days after first (still consecutive)
        event_date_3 = today + timedelta(days=5)
        streak.update_streak(event_date_3)
        self.assertEqual(streak.current_streak, 3)
        self.assertEqual(streak.longest_streak, 3)

    def test_streak_breaks_on_gap(self):
        """Test that streak resets when gap exceeds 7 days"""
        streak = self.user.streak
        
        # Event 1: today
        today = date.today()
        streak.update_streak(today)
        self.assertEqual(streak.current_streak, 1)
        
        # Event 2: 8 days later (breaks streak)
        event_date_2 = today + timedelta(days=8)
        streak.update_streak(event_date_2)
        
        self.assertEqual(streak.current_streak, 1)  # Resets to 1
        self.assertEqual(streak.longest_streak, 1)  # Longest unchanged
        self.assertEqual(streak.last_event_date, event_date_2)

    def test_longest_streak_tracked(self):
        """Test that longest streak is preserved across breaks"""
        streak = self.user.streak
        
        # Build streak of 4
        today = date.today()
        for i in range(4):
            streak.update_streak(today + timedelta(days=i*2))
        
        self.assertEqual(streak.longest_streak, 4)
        
        # Break with 10-day gap
        streak.update_streak(today + timedelta(days=18))
        self.assertEqual(streak.current_streak, 1)
        self.assertEqual(streak.longest_streak, 4)  # Still 4

    def test_reset_streak(self):
        """Test manual streak reset"""
        streak = self.user.streak
        
        today = date.today()
        streak.update_streak(today)
        streak.update_streak(today + timedelta(days=1))
        
        self.assertEqual(streak.current_streak, 2)
        
        streak.reset_streak()
        self.assertEqual(streak.current_streak, 0)


class LeaderboardTestCase(TestCase):
    """Test leaderboard entry generation"""

    def setUp(self):
        # Create multiple users
        self.users = []
        for i in range(5):
            user = User.objects.create_user(
                email=f'citizen{i}@test.com',
                password='testpass123',
                role='CITIZEN',
                verification_status='VERIFIED',
                points_balance=i * 100  # 0, 100, 200, 300, 400
            )
            self.users.append(user)

    def test_leaderboard_entry_creation(self):
        """Test creating leaderboard entries"""
        # Create entries for all-time points
        for rank, user in enumerate(sorted(self.users, key=lambda u: u.points_balance, reverse=True), 1):
            LeaderboardEntry.objects.create(
                user=user,
                leaderboard_type='POINTS_ALL_TIME',
                rank=rank,
                value=user.points_balance
            )
        
        entries = LeaderboardEntry.objects.filter(
            leaderboard_type='POINTS_ALL_TIME'
        ).order_by('rank')
        
        self.assertEqual(entries.count(), 5)
        self.assertEqual(entries[0].rank, 1)
        self.assertEqual(entries[0].value, 400)  # Highest
        self.assertEqual(entries[4].rank, 5)
        self.assertEqual(entries[4].value, 0)   # Lowest

    def test_leaderboard_types(self):
        """Test different leaderboard types"""
        leaderboard_types = [
            'POINTS_ALL_TIME',
            'POINTS_MONTHLY',
            'POINTS_WEEKLY',
            'EVENTS_ALL_TIME',
            'EVENTS_MONTHLY',
            'EVENTS_WEEKLY',
        ]
        
        user = self.users[0]
        for lb_type in leaderboard_types:
            LeaderboardEntry.objects.create(
                user=user,
                leaderboard_type=lb_type,
                rank=1,
                value=100
            )
        
        for lb_type in leaderboard_types:
            self.assertTrue(LeaderboardEntry.objects.filter(
                user=user,
                leaderboard_type=lb_type
            ).exists())

    def test_monthly_leaderboard_with_period(self):
        """Test monthly leaderboard with period dates"""
        from datetime import datetime
        
        user = self.users[0]
        period_start = date(2025, 11, 1)
        period_end = date(2025, 11, 30)
        
        entry = LeaderboardEntry.objects.create(
            user=user,
            leaderboard_type='POINTS_MONTHLY',
            rank=1,
            value=500,
            period_start=period_start,
            period_end=period_end
        )
        
        self.assertEqual(entry.period_start, period_start)
        self.assertEqual(entry.period_end, period_end)

    def test_unique_user_per_leaderboard_period(self):
        """Test that user can only have one entry per leaderboard type per period"""
        user = self.users[0]
        period_start = date(2025, 11, 1)
        period_end = date(2025, 11, 30)
        
        LeaderboardEntry.objects.create(
            user=user,
            leaderboard_type='POINTS_MONTHLY',
            rank=1,
            value=500,
            period_start=period_start,
            period_end=period_end
        )
        
        # Try to create another entry for same user/type/period - should fail
        with self.assertRaises(Exception):
            LeaderboardEntry.objects.create(
                user=user,
                leaderboard_type='POINTS_MONTHLY',
                rank=2,
                value=600,
                period_start=period_start,
                period_end=period_end
            )


class AchievementSecretTestCase(TestCase):
    """Test secret achievement mechanics"""

    def setUp(self):
        self.user = User.objects.create_user(
            email='citizen@test.com',
            password='testpass123',
            role='CITIZEN',
            verification_status='VERIFIED'
        )

    def test_secret_achievement_visibility(self):
        """Test that secret achievements are marked appropriately"""
        secret_achievement = Achievement.objects.create(
            name='Hidden Gem',
            description='???',
            criteria_type='POINTS',
            criteria_value=1000,
            is_secret=True,
            tier='PLATINUM'
        )
        
        public_achievement = Achievement.objects.create(
            name='Public Award',
            description='Earn 50 points',
            criteria_type='POINTS',
            criteria_value=50,
            is_secret=False,
            tier='BRONZE'
        )
        
        self.assertTrue(secret_achievement.is_secret)
        self.assertFalse(public_achievement.is_secret)

    def test_inactive_achievement(self):
        """Test that inactive achievements can exist but not be awarded"""
        inactive = Achievement.objects.create(
            name='Old Achievement',
            description='Legacy achievement',
            criteria_type='POINTS',
            criteria_value=100,
            is_active=False,
            tier='BRONZE'
        )
        
        active = Achievement.objects.create(
            name='Current Achievement',
            description='Active achievement',
            criteria_type='POINTS',
            criteria_value=100,
            is_active=True,
            tier='BRONZE'
        )
        
        self.assertFalse(inactive.is_active)
        self.assertTrue(active.is_active)

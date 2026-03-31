"""
Comprehensive achievement service for automated unlocking and progress tracking
"""
from django.db import transaction
from django.utils import timezone
from django.db.models import Q, Count, F
from datetime import timedelta
from .models import Achievement, UserAchievement, UserStreak
from accounts.models import User
from events.models import EventAttendance
from rewards.models import Redemption
from notifications.models import Notification
from core.audit_service import AuditService
import logging

logger = logging.getLogger(__name__)


class AchievementUnlockService:
    """
    Service for checking and automatically unlocking achievements
    Provides methods for achievement validation, unlocking, and progress tracking
    """

    @staticmethod
    def get_user_achievement_progress(user, achievement):
        """
        Get user's current progress for a specific achievement
        Returns: {
            'current_value': int,
            'target_value': int,
            'percentage': int (0-100),
            'unlocked': bool,
            'unlocked_at': datetime or None
        }
        """
        if user.role != 'CITIZEN':
            return {
                'current_value': 0,
                'target_value': achievement.criteria_value,
                'percentage': 0,
                'unlocked': False,
                'unlocked_at': None,
                'error': 'Only citizens can unlock achievements'
            }

        # Check if already unlocked
        try:
            user_achievement = UserAchievement.objects.get(
                user=user,
                achievement=achievement
            )
            return {
                'current_value': achievement.criteria_value,
                'target_value': achievement.criteria_value,
                'percentage': 100,
                'unlocked': True,
                'unlocked_at': user_achievement.unlocked_at
            }
        except UserAchievement.DoesNotExist:
            pass

        # Calculate progress based on criteria type
        current, target, percentage = achievement.get_progress_for_user(user)

        return {
            'current_value': current,
            'target_value': target,
            'percentage': percentage,
            'unlocked': False,
            'unlocked_at': None
        }

    @staticmethod
    def get_all_achievements_for_user(user):
        """
        Get all achievements with their unlock status and progress
        Categorized by tier
        """
        if user.role != 'CITIZEN':
            return {'BRONZE': [], 'SILVER': [], 'GOLD': [], 'PLATINUM': []}

        achievements_by_tier = {
            'BRONZE': [],
            'SILVER': [],
            'GOLD': [],
            'PLATINUM': []
        }

        # Get all active achievements
        achievements = Achievement.objects.filter(is_active=True).select_related()

        # Get unlocked achievement IDs
        unlocked_ids = set(
            UserAchievement.objects.filter(user=user).values_list(
                'achievement_id', flat=True
            )
        )

        for achievement in achievements:
            progress = AchievementUnlockService.get_user_achievement_progress(
                user, achievement
            )
            achievement_data = {
                'id': achievement.id,
                'name': achievement.name,
                'description': achievement.description,
                'icon': achievement.icon,
                'tier': achievement.tier,
                'criteria_type': achievement.criteria_type,
                'criteria_value': achievement.criteria_value,
                'points_reward': achievement.points_reward,
                'progress': progress,
                'is_secret_unlocked': (achievement.id in unlocked_ids) or not achievement.is_secret
            }

            # Hide secret achievements unless unlocked
            if achievement.is_secret and achievement.id not in unlocked_ids:
                achievement_data['name'] = '???'
                achievement_data['description'] = 'Secret achievement'
                achievement_data['icon'] = 'question-circle'

            achievements_by_tier[achievement.tier].append(achievement_data)

        return achievements_by_tier

    @staticmethod
    @transaction.atomic
    def check_and_unlock_achievements(user, criteria_type=None, request=None):
        """
        Check all achievements and unlock any that the user has earned
        
        Args:
            user: User object
            criteria_type: Optional specific criteria type to check (for efficiency)
            request: Optional HTTP request for audit logging
            
        Returns: {
            'unlocked': [achievement_ids],
            'total_points_awarded': int,
            'notifications_sent': int
        }
        """
        if user.role != 'CITIZEN':
            return {
                'unlocked': [],
                'total_points_awarded': 0,
                'notifications_sent': 0
            }

        result = {
            'unlocked': [],
            'total_points_awarded': 0,
            'notifications_sent': 0
        }

        # Get query for active achievements
        query = Achievement.objects.filter(is_active=True)
        if criteria_type:
            query = query.filter(criteria_type=criteria_type)

        achievements = list(query)

        # Get already unlocked achievement IDs
        unlocked_ids = set(
            UserAchievement.objects.filter(user=user).values_list(
                'achievement_id', flat=True
            )
        )

        for achievement in achievements:
            # Skip if already unlocked
            if achievement.id in unlocked_ids:
                continue

            # Check if user meets criteria
            current, target, percentage = achievement.get_progress_for_user(user)
            logger.debug(f'Achievement {achievement.name}: current={current}, target={target}, percentage={percentage}')

            if current >= target:
                # Unlock achievement
                user_achievement = UserAchievement.objects.create(
                    user=user,
                    achievement=achievement
                )
                result['unlocked'].append(achievement.id)

                # Award bonus points if any
                if achievement.points_reward > 0:
                    # Use update to avoid triggering signals multiple times
                    User.objects.filter(id=user.id).update(
                        points_balance=F('points_balance') + achievement.points_reward
                    )
                    # Refresh from DB to get updated value
                    user.refresh_from_db()
                    result['total_points_awarded'] += achievement.points_reward

                # Send notification
                notification = Notification.objects.create(
                    user=user,
                    notification_type='ACHIEVEMENT_UNLOCKED',
                    title=f'Achievement Unlocked: {achievement.name}',
                    body=f'Congratulations! You\'ve earned the "{achievement.name}" badge!'
                    + (f' You received {achievement.points_reward} bonus points!' 
                       if achievement.points_reward > 0 else '')
                )
                result['notifications_sent'] += 1

                # Log in audit trail
                if request:
                    AuditService.log_operation(
                        actor=user,
                        operation='ACHIEVEMENT_UNLOCKED',
                        entity_type='ACHIEVEMENT',
                        entity_id=achievement.id,
                        changes={
                            'achievement_name': achievement.name,
                            'points_awarded': achievement.points_reward
                        },
                        change_summary=f'Unlocked achievement: {achievement.name}',
                        request=request
                    )

                logger.info(
                    f'Achievement unlocked: {user.email} -> {achievement.name} '
                    f'({achievement.points_reward} points)'
                )

        return result

    @staticmethod
    def get_upcoming_achievements(user, limit=5):
        """
        Get achievements user is closest to unlocking
        Ordered by progress percentage descending
        
        Returns: List of achievements with progress data
        """
        if user.role != 'CITIZEN':
            return []

        # Get unlocked achievement IDs
        unlocked_ids = set(
            UserAchievement.objects.filter(user=user).values_list(
                'achievement_id', flat=True
            )
        )

        achievements = Achievement.objects.filter(is_active=True)
        upcoming = []

        for achievement in achievements:
            # Skip already unlocked
            if achievement.id in unlocked_ids:
                continue

            progress = AchievementUnlockService.get_user_achievement_progress(
                user, achievement
            )

            upcoming.append({
                'achievement': achievement,
                'progress': progress,
                'percentage': progress['percentage']
            })

        # Sort by percentage descending
        upcoming.sort(key=lambda x: x['percentage'], reverse=True)

        return [item for item in upcoming[:limit]]

    @staticmethod
    def get_achievement_stats(user):
        """
        Get achievement statistics for user
        
        Returns: {
            'total_achievements': int,
            'unlocked_count': int,
            'locked_count': int,
            'unlock_percentage': float,
            'points_from_achievements': int,
            'by_tier': {tier: count}
        }
        """
        if user.role != 'CITIZEN':
            return {
                'total_achievements': 0,
                'unlocked_count': 0,
                'locked_count': 0,
                'unlock_percentage': 0,
                'points_from_achievements': 0,
                'by_tier': {}
            }

        total = Achievement.objects.filter(is_active=True).count()
        unlocked_achievements = UserAchievement.objects.filter(
            user=user
        ).select_related('achievement')

        unlocked_count = unlocked_achievements.count()
        points_from_achievements = sum(
            ua.achievement.points_reward for ua in unlocked_achievements
        )

        # Count by tier
        by_tier = {}
        for achievement in Achievement.objects.filter(is_active=True):
            tier = achievement.tier
            if tier not in by_tier:
                by_tier[tier] = {'total': 0, 'unlocked': 0}
            by_tier[tier]['total'] += 1

        for achievement in unlocked_achievements.values_list(
            'achievement__tier', flat=True
        ).distinct():
            by_tier[achievement]['unlocked'] = (
                unlocked_achievements.filter(
                    achievement__tier=achievement
                ).count()
            )

        return {
            'total_achievements': total,
            'unlocked_count': unlocked_count,
            'locked_count': total - unlocked_count,
            'unlock_percentage': (
                (unlocked_count / total * 100) if total > 0 else 0
            ),
            'points_from_achievements': points_from_achievements,
            'by_tier': by_tier
        }

    @staticmethod
    @transaction.atomic
    def handle_event_attendance(attendance):
        """
        Handle achievement checks when event attendance is confirmed
        
        Args:
            attendance: EventAttendance object
        """
        if attendance.verification_status != 'APPROVED':
            return

        user = attendance.citizen

        # Update user streak
        streak, created = UserStreak.objects.get_or_create(user=user)
        event_date = attendance.event.event_date
        streak.update_streak(event_date)

        # Check achievements
        AchievementUnlockService.check_and_unlock_achievements(
            user,
            criteria_type='EVENTS'
        )
        AchievementUnlockService.check_and_unlock_achievements(
            user,
            criteria_type='STREAK'
        )

        logger.info(
            f'Event attendance checked: {user.email} for event {attendance.event.id}'
        )

    @staticmethod
    @transaction.atomic
    def handle_redemption(redemption):
        """
        Handle achievement checks when redemption is approved
        
        Args:
            redemption: Redemption object
        """
        if redemption.status != 'APPROVED':
            return

        user = redemption.citizen

        # Check achievements
        AchievementUnlockService.check_and_unlock_achievements(
            user,
            criteria_type='REDEMPTIONS'
        )

        logger.info(
            f'Redemption checked: {user.email} for redemption {redemption.id}'
        )

    @staticmethod
    @transaction.atomic
    def handle_points_change(user):
        """
        Handle achievement checks when user's points change
        
        Args:
            user: User object
        """
        if user.role != 'CITIZEN':
            return

        # Check only point-based achievements for efficiency
        AchievementUnlockService.check_and_unlock_achievements(
            user,
            criteria_type='POINTS'
        )

        logger.info(f'Points change checked: {user.email}')

    @staticmethod
    def bulk_check_achievements(user_ids=None):
        """
        Bulk check achievements for multiple users (background task)
        Useful for periodic reconciliation or maintenance
        
        Args:
            user_ids: Optional list of user IDs. If None, checks all citizens
            
        Returns: {
            'total_checked': int,
            'total_unlocked': int,
            'total_points_awarded': int
        }
        """
        stats = {
            'total_checked': 0,
            'total_unlocked': 0,
            'total_points_awarded': 0
        }

        if user_ids is None:
            users = User.objects.filter(role='CITIZEN')
        else:
            users = User.objects.filter(id__in=user_ids, role='CITIZEN')

        for user in users:
            result = AchievementUnlockService.check_and_unlock_achievements(user)
            stats['total_checked'] += 1
            stats['total_unlocked'] += len(result['unlocked'])
            stats['total_points_awarded'] += result['total_points_awarded']

        logger.info(
            f'Bulk achievement check completed: '
            f'{stats["total_checked"]} users, '
            f'{stats["total_unlocked"]} achievements unlocked, '
            f'{stats["total_points_awarded"]} points awarded'
        )

        return stats


# Convenience instance
achievement_service = AchievementUnlockService()

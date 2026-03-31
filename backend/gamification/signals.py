from django.db.models.signals import post_save
from django.dispatch import receiver
from events.models import EventAttendance
from rewards.models import Redemption
from accounts.models import User
from .achievement_service import AchievementUnlockService
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=EventAttendance)
def on_event_attendance_verified(sender, instance, created, update_fields, **kwargs):
    """
    When event attendance verification status changes, handle achievements
    Triggered after EventAttendance.save() with verification_status change
    """
    # Only process if verification_status was actually updated
    if update_fields and 'verification_status' not in update_fields:
        return

    if instance.verification_status == 'APPROVED':
        try:
            AchievementUnlockService.handle_event_attendance(instance)
        except Exception as e:
            logger.error(
                f'Error handling event attendance for user {instance.citizen.id}: {str(e)}',
                exc_info=True
            )


@receiver(post_save, sender=Redemption)
def on_redemption_status_changed(sender, instance, created, update_fields, **kwargs):
    """
    When redemption status changes, handle achievements
    Triggered after Redemption.save() with status change
    """
    # Only process if status was actually updated
    if update_fields and 'status' not in update_fields:
        return

    if instance.status == 'APPROVED':
        try:
            AchievementUnlockService.handle_redemption(instance)
        except Exception as e:
            logger.error(
                f'Error handling redemption for user {instance.citizen.id}: {str(e)}',
                exc_info=True
            )


@receiver(post_save, sender=User)
def on_user_points_changed(sender, instance, created, update_fields, **kwargs):
    """
    When user's points balance changes, check point-based achievements
    Triggered after User.save() with points_balance change
    """
    # Don't process on user creation
    if created:
        return

    # Only process if points_balance was actually updated
    if update_fields and 'points_balance' not in update_fields:
        return

    # Only check citizens
    if instance.role != 'CITIZEN':
        return

    try:
        AchievementUnlockService.handle_points_change(instance)
    except Exception as e:
        logger.error(
            f'Error handling points change for user {instance.id}: {str(e)}',
            exc_info=True
        )

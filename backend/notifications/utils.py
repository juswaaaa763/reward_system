from typing import List, Optional
from django.utils import timezone
from .models import Notification, FCMToken, NotificationType, NotificationPreference
from .fcm_service import fcm_service


def send_notification_to_user(
    user,
    notification_type: str,
    title: str,
    body: str,
    screen: Optional[str] = None,
    screen_params: Optional[dict] = None,
    data: Optional[dict] = None
):
    """
    Send notification to a specific user

    Args:
        user: User object
        notification_type: Type of notification (from NotificationType)
        title: Notification title
        body: Notification body
        screen: Screen to navigate to (optional)
        screen_params: Parameters for navigation (optional)
        data: Additional data (optional)

    Returns:
        Notification object
    """
    # Get or create notification preferences
    prefs, created = NotificationPreference.objects.get_or_create(user=user)

    # Check if user wants this notification
    if not prefs.can_send_notification(notification_type):
        print(f"⏭️  Skipping notification for {user.email} (user preference)")
        return None

    # Create notification record
    notification = Notification.objects.create(
        user=user,
        notification_type=notification_type,
        title=title,
        body=body,
        screen=screen or '',
        screen_params=screen_params or {},
        data=data or {}
    )

    # Get active FCM tokens for this user
    tokens = FCMToken.objects.filter(
        user=user,
        is_active=True
    ).values_list('token', flat=True)

    if not tokens:
        print(f"⏭️  No FCM tokens for {user.email}")
        return notification

    # Send to all user's devices
    for token in tokens:
        result = fcm_service.send_notification(
            token=token,
            title=title,
            body=body,
            data=data,
            screen=screen,
            screen_params=screen_params
        )

        if result['success']:
            notification.is_sent = True
            notification.sent_at = timezone.now()
            notification.fcm_message_id = result.get('message_id', '')
            notification.save()
            print(f"✅ Notification sent to {user.email}")
        else:
            notification.error_message = result.get('error', '')
            notification.save()
            print(f"❌ Failed to send to {user.email}: {result.get('error')}")

            # Deactivate invalid tokens
            if result.get('invalid_token'):
                FCMToken.objects.filter(token=token).update(is_active=False)

    return notification


def send_notification_to_users(
    users: List,
    notification_type: str,
    title: str,
    body: str,
    screen: Optional[str] = None,
    screen_params: Optional[dict] = None,
    data: Optional[dict] = None
):
    """
    Send notification to multiple users

    Returns:
        List of Notification objects
    """
    notifications = []

    for user in users:
        notif = send_notification_to_user(
            user=user,
            notification_type=notification_type,
            title=title,
            body=body,
            screen=screen,
            screen_params=screen_params,
            data=data
        )
        if notif:
            notifications.append(notif)

    return notifications


# Event-related notifications

def notify_event_reminder(event, hours_before=24):
    """
    Send event reminder to all verified citizens
    """
    from accounts.models import User

    citizens = User.objects.filter(
        role='CITIZEN',
        is_verified=True
    )

    title = f"📅 Event Tomorrow: {event.title}"
    body = f"Don't forget! {event.title} is happening tomorrow at {event.start_time}. Earn {event.reward_points} points!"

    send_notification_to_users(
        users=citizens,
        notification_type=NotificationType.EVENT_REMINDER,
        title=title,
        body=body,
        screen='event_detail',
        screen_params={'event_id': event.id},
        data={'event_id': str(event.id)}
    )


def notify_event_started(event):
    """
    Notify when event has started
    """
    from accounts.models import User

    citizens = User.objects.filter(
        role='CITIZEN',
        is_verified=True
    )

    title = f"🎉 Event Started: {event.title}"
    body = f"{event.title} is now live! Scan QR code to earn {event.reward_points} points."

    send_notification_to_users(
        users=citizens,
        notification_type=NotificationType.EVENT_STARTED,
        title=title,
        body=body,
        screen='event_detail',
        screen_params={'event_id': event.id},
        data={'event_id': str(event.id)}
    )


# Redemption-related notifications

def notify_redemption_approved(redemption):
    """
    Notify citizen when redemption is approved
    """
    title = "✅ Redemption Approved!"
    body = f"Your redemption of {redemption.item.name} has been approved. You can now claim it!"

    send_notification_to_user(
        user=redemption.citizen,
        notification_type=NotificationType.REDEMPTION_APPROVED,
        title=title,
        body=body,
        screen='redemption_detail',
        screen_params={'redemption_id': redemption.id},
        data={'redemption_id': str(redemption.id)}
    )


def notify_redemption_rejected(redemption):
    """
    Notify citizen when redemption is rejected
    """
    title = "❌ Redemption Rejected"
    body = f"Your redemption of {redemption.item.name} was rejected. {redemption.total_points} points have been refunded."

    if redemption.processing_notes:
        body += f" Reason: {redemption.processing_notes}"

    send_notification_to_user(
        user=redemption.citizen,
        notification_type=NotificationType.REDEMPTION_REJECTED,
        title=title,
        body=body,
        screen='redemption_detail',
        screen_params={'redemption_id': redemption.id},
        data={'redemption_id': str(redemption.id)}
    )


def notify_redemption_claimed(redemption):
    """
    Notify citizen when item is claimed
    """
    title = "📦 Item Claimed!"
    body = f"You have successfully claimed {redemption.item.name}. Enjoy!"

    send_notification_to_user(
        user=redemption.citizen,
        notification_type=NotificationType.REDEMPTION_CLAIMED,
        title=title,
        body=body,
        screen='redemption_detail',
        screen_params={'redemption_id': redemption.id},
        data={'redemption_id': str(redemption.id)}
    )


# Points-related notifications

def notify_points_awarded(user, points, reason):
    """
    Notify when points are awarded
    """
    title = f"⭐ +{points} Points!"
    body = f"You've earned {points} points! {reason}"

    send_notification_to_user(
        user=user,
        notification_type=NotificationType.POINTS_AWARDED,
        title=title,
        body=body,
        screen='profile',
        data={'points': str(points)}
    )


# Item-related notifications

def notify_new_item(item):
    """
    Notify all citizens about new item
    """
    from accounts.models import User

    citizens = User.objects.filter(
        role='CITIZEN',
        is_verified=True
    )

    title = f"🎁 New Reward: {item.name}"
    body = f"A new item is available for {item.points_cost} points. Check it out!"

    send_notification_to_users(
        users=citizens,
        notification_type=NotificationType.NEW_ITEM,
        title=title,
        body=body,
        screen='item_detail',
        screen_params={'item_id': item.id},
        data={'item_id': str(item.id)}
    )


def notify_item_back_in_stock(item):
    """
    Notify users who wishlisted this item (future feature)
    """
    # TODO: Implement wishlist tracking
    title = f"🔄 Back in Stock: {item.name}"
    body = f"{item.name} is back in stock! Only {item.quantity_available} available."

    # For now, notify all citizens
    from accounts.models import User
    citizens = User.objects.filter(role='CITIZEN', is_verified=True)

    send_notification_to_users(
        users=citizens,
        notification_type=NotificationType.ITEM_BACK_IN_STOCK,
        title=title,
        body=body,
        screen='item_detail',
        screen_params={'item_id': item.id},
        data={'item_id': str(item.id)}
    )


def notify_low_stock_alert(item, threshold=10):
    """
    Notify admin/staff about low stock
    """
    from accounts.models import User

    staff = User.objects.filter(role__in=['ADMIN', 'STAFF'])

    title = f"⚠️ Low Stock Alert"
    body = f"{item.name} only has {item.quantity_available} units left!"

    send_notification_to_users(
        users=staff,
        notification_type=NotificationType.LOW_STOCK_ALERT,
        title=title,
        body=body,
        screen='admin_items',
        data={'item_id': str(item.id)}
    )


# General notifications

def notify_achievement_unlocked(user, achievement_name, achievement_description):
    """
    Notify when user unlocks an achievement (future feature)
    """
    title = f"🏆 Achievement Unlocked!"
    body = f"{achievement_name}: {achievement_description}"

    send_notification_to_user(
        user=user,
        notification_type=NotificationType.ACHIEVEMENT_UNLOCKED,
        title=title,
        body=body,
        screen='achievements',
        data={'achievement': achievement_name}
    )


def send_general_announcement(title, body, role=None):
    """
    Send announcement to all users or specific role
    """
    from accounts.models import User

    if role:
        users = User.objects.filter(role=role)
    else:
        users = User.objects.filter(is_active=True)

    send_notification_to_users(
        users=users,
        notification_type=NotificationType.GENERAL,
        title=title,
        body=body,
        screen='dashboard'
    )

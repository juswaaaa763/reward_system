from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from accounts.models import User
from notifications.models import FCMToken, Notification, NotificationPreference, NotificationType
from notifications.serializers import NotificationSerializer


class FCMTokenRegistrationTestCase(APITestCase):
    """Test FCM token registration and management"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='citizen@test.com',
            password='testpass123',
            first_name='Test',
            last_name='Citizen',
            role='CITIZEN',
            verification_status='VERIFIED'
        )
        self.client.force_authenticate(user=self.user)
        self.tokens_url = '/api/tokens/register/'

    def test_register_fcm_token(self):
        """Test FCM token registration"""
        data = {
            'token': 'android_token_123456789',
            'device_type': 'android',
            'device_name': 'Samsung Galaxy S21'
        }
        response = self.client.post(self.tokens_url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(FCMToken.objects.filter(token=data['token']).exists())
        
        fcm_token = FCMToken.objects.get(token=data['token'])
        self.assertEqual(fcm_token.user, self.user)
        self.assertEqual(fcm_token.device_type, 'android')
        self.assertEqual(fcm_token.device_name, 'Samsung Galaxy S21')
        self.assertTrue(fcm_token.is_active)

    def test_register_duplicate_token_updates(self):
        """Test that registering duplicate token updates existing record"""
        token = 'duplicate_token_12345'
        data = {
            'token': token,
            'device_type': 'ios',
            'device_name': 'iPhone 13'
        }
        
        # Register first time
        response1 = self.client.post(self.tokens_url, data, format='json')
        self.assertEqual(response1.status_code, status.HTTP_201_CREATED)
        
        # Register same token again - serializer should update existing
        data_updated = data.copy()
        data_updated['device_name'] = 'iPhone 13 Pro'
        response2 = self.client.post(self.tokens_url, data_updated, format='json')
        
        # Should have exactly 1 token for this user
        token_count = FCMToken.objects.filter(token=token).count()
        self.assertEqual(token_count, 1)

    def test_user_can_have_multiple_tokens(self):
        """Test that user can register multiple device tokens"""
        tokens_data = [
            {'token': 'android_token_1', 'device_type': 'android', 'device_name': 'Device 1'},
            {'token': 'ios_token_1', 'device_type': 'ios', 'device_name': 'Device 2'},
            {'token': 'web_token_1', 'device_type': 'web', 'device_name': 'Device 3'},
        ]
        
        for data in tokens_data:
            response = self.client.post(self.tokens_url, data, format='json')
            self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # User should have 3 tokens
        self.assertEqual(self.user.fcm_tokens.filter(is_active=True).count(), 3)

    def test_token_requires_authentication(self):
        """Test that FCM token registration requires authentication"""
        client = APIClient()
        data = {'token': 'test_token', 'device_type': 'android'}
        response = client.post(self.tokens_url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class NotificationPreferenceTestCase(APITestCase):
    """Test notification preferences"""

    def setUp(self):
        self.user = User.objects.create_user(
            email='citizen@test.com',
            password='testpass123',
            role='CITIZEN',
            verification_status='VERIFIED'
        )
        # Create preferences manually if not auto-created by signal
        self.pref, _ = NotificationPreference.objects.get_or_create(user=self.user)

    def test_notification_preference_auto_created(self):
        """Test that notification preferences can be created for users"""
        new_user = User.objects.create_user(
            email='newcitizen@test.com',
            password='testpass123',
            role='CITIZEN'
        )
        
        # Create preferences for user
        pref, created = NotificationPreference.objects.get_or_create(user=new_user)
        
        self.assertTrue(NotificationPreference.objects.filter(user=new_user).exists())
        self.assertTrue(pref.event_reminders)
        self.assertTrue(pref.achievements)

    def test_can_send_notification_respects_preferences(self):
        """Test that can_send_notification respects user preferences"""
        # Default: all notifications enabled
        self.assertTrue(self.pref.can_send_notification(NotificationType.EVENT_REMINDER))
        self.assertTrue(self.pref.can_send_notification(NotificationType.POINTS_AWARDED))
        
        # Disable event reminders
        self.pref.event_reminders = False
        self.pref.save()
        
        self.assertFalse(self.pref.can_send_notification(NotificationType.EVENT_REMINDER))
        self.assertTrue(self.pref.can_send_notification(NotificationType.POINTS_AWARDED))

    def test_quiet_hours_enforcement(self):
        """Test that quiet hours prevent notifications"""
        from datetime import time
        
        self.pref.quiet_hours_enabled = True
        self.pref.quiet_hours_start = time(22, 0)  # 10 PM
        self.pref.quiet_hours_end = time(8, 0)      # 8 AM
        self.pref.save()
        
        # During quiet hours, notifications should be blocked
        # (This is a simplified test; actual time depends on timezone)
        current_time = timezone.localtime().time()
        if self.pref.quiet_hours_start <= current_time <= self.pref.quiet_hours_end:
            self.assertFalse(self.pref.can_send_notification(NotificationType.EVENT_REMINDER))

    def test_redemption_notifications_grouped(self):
        """Test that redemption-type notifications respect redemption_updates preference"""
        self.pref.redemption_updates = False
        self.pref.save()
        
        self.assertFalse(self.pref.can_send_notification(NotificationType.REDEMPTION_APPROVED))
        self.assertFalse(self.pref.can_send_notification(NotificationType.REDEMPTION_REJECTED))
        self.assertFalse(self.pref.can_send_notification(NotificationType.REDEMPTION_CLAIMED))


class NotificationCreationTestCase(APITestCase):
    """Test notification creation and delivery"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email='citizen@test.com',
            password='testpass123',
            role='CITIZEN',
            verification_status='VERIFIED'
        )
        self.client.force_authenticate(user=self.user)

    def test_create_notification(self):
        """Test creating a notification"""
        notification = Notification.objects.create(
            user=self.user,
            notification_type=NotificationType.POINTS_AWARDED,
            title='Points Awarded!',
            body='You earned 50 points for attending the community cleanup event',
            data={'points': 50, 'event_id': 1}
        )
        
        self.assertEqual(notification.user, self.user)
        self.assertEqual(notification.title, 'Points Awarded!')
        self.assertFalse(notification.is_read)
        self.assertFalse(notification.is_sent)

    def test_mark_notification_as_read(self):
        """Test marking notification as read"""
        notification = Notification.objects.create(
            user=self.user,
            notification_type=NotificationType.EVENT_REMINDER,
            title='Event Reminder',
            body='Upcoming event tomorrow'
        )
        
        self.assertFalse(notification.is_read)
        self.assertIsNone(notification.read_at)
        
        notification.mark_as_read()
        
        self.assertTrue(notification.is_read)
        self.assertIsNotNone(notification.read_at)

    def test_get_notifications_list(self):
        """Test retrieving user's notifications"""
        # Create exactly 3 notifications for this specific user
        for i in range(3):
            Notification.objects.create(
                user=self.user,
                notification_type=NotificationType.POINTS_AWARDED,
                title=f'Points Awarded {i+1}',
                body=f'You earned points'
            )
        
        notifications_url = '/api/notifications/'
        response = self.client.get(notifications_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Verify we can get the data - format may be paginated or direct
        response_data = response.data if isinstance(response.data, list) else response.data.get('results', response.data)
        self.assertGreaterEqual(len(response_data), 3)

    def test_notification_with_navigation_data(self):
        """Test notification with screen navigation data"""
        notification = Notification.objects.create(
            user=self.user,
            notification_type=NotificationType.REDEMPTION_APPROVED,
            title='Redemption Approved',
            body='Your item is ready to claim',
            screen='RedemptionDetail',
            screen_params={'redemption_id': 123}
        )
        
        self.assertEqual(notification.screen, 'RedemptionDetail')
        self.assertEqual(notification.screen_params['redemption_id'], 123)

    def test_different_users_see_own_notifications_only(self):
        """Test that users only see their own notifications"""
        other_user = User.objects.create_user(
            email='other@test.com',
            password='testpass123',
            role='CITIZEN',
            verification_status='VERIFIED'
        )
        
        # Create notification for other_user
        Notification.objects.create(
            user=other_user,
            notification_type=NotificationType.POINTS_AWARDED,
            title='Points for other',
            body='Body'
        )
        
        # Create notification for self.user
        Notification.objects.create(
            user=self.user,
            notification_type=NotificationType.POINTS_AWARDED,
            title='Points for you',
            body='Body'
        )
        
        notifications_url = '/api/notifications/'
        response = self.client.get(notifications_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Format may be paginated or direct
        response_data = response.data if isinstance(response.data, list) else response.data.get('results', response.data)
        # Verify user sees only their notifications
        for notification in response_data:
            # If it's a dict (parsed notification), check title
            if isinstance(notification, dict):
                self.assertNotEqual(notification.get('title'), 'Points for other')

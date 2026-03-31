import os
import json
from typing import List, Dict, Optional
from django.conf import settings
from django.utils import timezone


class FCMService:
    """
    Service for sending Firebase Cloud Messaging notifications
    """

    def __init__(self):
        self.initialized = False
        self.firebase_app = None
        self._initialize_firebase()

    def _initialize_firebase(self):
        """
        Initialize Firebase Admin SDK
        """
        try:
            import firebase_admin
            from firebase_admin import credentials

            # Check if already initialized
            if firebase_admin._apps:
                self.firebase_app = firebase_admin.get_app()
                self.initialized = True
                return

            # Path to service account key
            cred_path = getattr(settings, 'FIREBASE_CREDENTIALS_PATH', None)

            if cred_path and os.path.exists(cred_path):
                cred = credentials.Certificate(cred_path)
                self.firebase_app = firebase_admin.initialize_app(cred)
                self.initialized = True
                print("[SUCCESS] Firebase Admin SDK initialized successfully")
            else:
                print("[WARNING] Firebase credentials not found. Notifications will not be sent.")
                print(f"          Expected path: {cred_path}")
                print("          Set FIREBASE_CREDENTIALS_PATH in settings.py")

        except ImportError:
            print("[WARNING] firebase-admin not installed. Run: pip install firebase-admin")
        except Exception as e:
            print(f"[ERROR] Error initializing Firebase: {e}")

    def send_notification(
        self,
        token: str,
        title: str,
        body: str,
        data: Optional[Dict] = None,
        screen: Optional[str] = None,
        screen_params: Optional[Dict] = None
    ) -> Dict:
        """
        Send a push notification to a single device

        Args:
            token: FCM device token
            title: Notification title
            body: Notification body
            data: Additional data payload
            screen: Screen to navigate to
            screen_params: Parameters for navigation

        Returns:
            Dict with success status and message_id or error
        """
        if not self.initialized:
            return {
                'success': False,
                'error': 'Firebase not initialized'
            }

        try:
            from firebase_admin import messaging

            # Build data payload
            payload_data = data or {}
            if screen:
                payload_data['screen'] = screen
            if screen_params:
                payload_data['screen_params'] = json.dumps(screen_params)

            # Create message
            message = messaging.Message(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data=payload_data,
                token=token,
                android=messaging.AndroidConfig(
                    priority='high',
                    notification=messaging.AndroidNotification(
                        icon='ic_notification',
                        color='#0D6EFD',
                        sound='default',
                    ),
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            sound='default',
                            badge=1,
                        ),
                    ),
                ),
            )

            # Send message
            response = messaging.send(message)

            return {
                'success': True,
                'message_id': response
            }

        except Exception as e:
            error_msg = str(e)
            print(f"❌ Error sending notification: {error_msg}")

            # Check for invalid token
            if 'not-found' in error_msg or 'invalid-registration-token' in error_msg:
                return {
                    'success': False,
                    'error': 'Invalid or expired token',
                    'invalid_token': True
                }

            return {
                'success': False,
                'error': error_msg
            }

    def send_multicast(
        self,
        tokens: List[str],
        title: str,
        body: str,
        data: Optional[Dict] = None,
        screen: Optional[str] = None,
        screen_params: Optional[Dict] = None
    ) -> Dict:
        """
        Send notification to multiple devices

        Returns:
            Dict with success_count, failure_count, and responses
        """
        if not self.initialized:
            return {
                'success': False,
                'error': 'Firebase not initialized'
            }

        if not tokens:
            return {
                'success': False,
                'error': 'No tokens provided'
            }

        try:
            from firebase_admin import messaging

            # Build data payload
            payload_data = data or {}
            if screen:
                payload_data['screen'] = screen
            if screen_params:
                payload_data['screen_params'] = json.dumps(screen_params)

            # Create multicast message
            message = messaging.MulticastMessage(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data=payload_data,
                tokens=tokens,
                android=messaging.AndroidConfig(
                    priority='high',
                    notification=messaging.AndroidNotification(
                        icon='ic_notification',
                        color='#0D6EFD',
                        sound='default',
                    ),
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            sound='default',
                            badge=1,
                        ),
                    ),
                ),
            )

            # Send to multiple devices
            response = messaging.send_multicast(message)

            # Get invalid tokens
            invalid_tokens = []
            if response.failure_count > 0:
                for idx, resp in enumerate(response.responses):
                    if not resp.success:
                        invalid_tokens.append(tokens[idx])

            return {
                'success': True,
                'success_count': response.success_count,
                'failure_count': response.failure_count,
                'invalid_tokens': invalid_tokens
            }

        except Exception as e:
            print(f"❌ Error sending multicast: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def send_to_topic(
        self,
        topic: str,
        title: str,
        body: str,
        data: Optional[Dict] = None
    ) -> Dict:
        """
        Send notification to a topic (e.g., all users, all citizens)
        """
        if not self.initialized:
            return {
                'success': False,
                'error': 'Firebase not initialized'
            }

        try:
            from firebase_admin import messaging

            message = messaging.Message(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data=data or {},
                topic=topic,
            )

            response = messaging.send(message)

            return {
                'success': True,
                'message_id': response
            }

        except Exception as e:
            print(f"❌ Error sending topic notification: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def subscribe_to_topic(self, tokens: List[str], topic: str) -> Dict:
        """
        Subscribe devices to a topic
        """
        if not self.initialized:
            return {'success': False, 'error': 'Firebase not initialized'}

        try:
            from firebase_admin import messaging
            response = messaging.subscribe_to_topic(tokens, topic)
            return {
                'success': True,
                'success_count': response.success_count,
                'failure_count': response.failure_count
            }
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def unsubscribe_from_topic(self, tokens: List[str], topic: str) -> Dict:
        """
        Unsubscribe devices from a topic
        """
        if not self.initialized:
            return {'success': False, 'error': 'Firebase not initialized'}

        try:
            from firebase_admin import messaging
            response = messaging.unsubscribe_from_topic(tokens, topic)
            return {
                'success': True,
                'success_count': response.success_count,
                'failure_count': response.failure_count
            }
        except Exception as e:
            return {'success': False, 'error': str(e)}


# Singleton instance
fcm_service = FCMService()

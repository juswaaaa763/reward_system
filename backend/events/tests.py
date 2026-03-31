from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from core.qr_utils import generate_qr_signature
from .models import Event, EventAttendance


class EventScanTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            email='admin@example.com',
            password='Admin1234!'
        )

        self.citizen = User.objects.create_user(
            email='citizen@example.com',
            password='Citizen123!',
            first_name='Citizen',
            last_name='Tester',
            role='CITIZEN',
            is_verified=True,
            verification_status='VERIFIED'
        )

        now = timezone.now()
        event_start = (now - timedelta(minutes=15)).replace(second=0, microsecond=0)
        event_end = (now + timedelta(hours=1)).replace(second=0, microsecond=0)
        self.event = Event.objects.create(
            title='Test QR Event',
            description='Event for QR testing',
            event_date=event_start.date(),
            start_time=event_start.time(),
            end_time=event_end.time(),
            location='Test Location',
            reward_points=50,
            created_by=self.admin,
            is_active=True
        )

        self.login_url = reverse('login')
        self.scan_url = reverse('scan-qr')

    def authenticate(self, user):
        response = self.client.post(self.login_url, {
            'email': user.email,
            'password': 'Citizen123!' if user.role == 'CITIZEN' else 'Admin1234!'
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        token = response.data['tokens']['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    def test_invalid_signature_is_rejected(self):
        """Verify QR validation checks signature validity"""
        self.authenticate(self.citizen)
        signature = generate_qr_signature(str(self.event.event_uuid), timezone.now().isoformat())
        payload = {
            'event_uuid': str(self.event.event_uuid),
            'event_id': self.event.id,
            'timestamp': timezone.now().isoformat(),
            'signature': 'invalid-signature-here'
        }

        response = self.client.post(self.scan_url, {'qr_data': payload}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from rewards.models import Item, Redemption, RedemptionStatus


class RedemptionWorkflowTests(APITestCase):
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
            verification_status='VERIFIED',
            points_balance=500
        )

        self.item = Item.objects.create(
            name='Test Voucher',
            description='A test voucher',
            points_cost=100,
            quantity_available=10,
            created_by=self.admin,
            is_active=True
        )

        self.login_url = reverse('login')
        self.redemptions_url = '/api/redemptions/'

    def authenticate(self, user, is_admin=False):
        password = 'Admin1234!' if is_admin else 'Citizen123!'
        response = self.client.post(self.login_url, {
            'email': user.email,
            'password': password
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        token = response.data['tokens']['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    def test_citizen_can_request_redemption(self):
        """Citizen can create redemption request and points are deducted"""
        self.authenticate(self.citizen)
        initial_balance = self.citizen.points_balance

        response = self.client.post(self.redemptions_url, {
            'item': self.item.id,
            'quantity': 2
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'PENDING')
        self.assertEqual(response.data['total_points'], self.item.points_cost * 2)

        self.citizen.refresh_from_db()
        expected_balance = initial_balance - (self.item.points_cost * 2)
        self.assertEqual(self.citizen.points_balance, expected_balance)

    def test_admin_can_approve_redemption(self):
        """Admin can approve pending redemption"""
        self.authenticate(self.citizen)
        redemption_response = self.client.post(self.redemptions_url, {
            'item': self.item.id,
            'quantity': 1
        }, format='json')
        redemption_id = redemption_response.data['id']

        self.authenticate(self.admin, is_admin=True)
        process_url = f'/api/redemptions/{redemption_id}/process/'
        response = self.client.post(process_url, {
            'action': 'approve',
            'notes': 'Approved for user'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['redemption']['status'], 'APPROVED')
        self.assertEqual(response.data['redemption']['processed_by'], self.admin.id)

    def test_admin_can_reject_redemption_and_refund_points(self):
        """Admin can reject redemption and refund points to citizen"""
        self.authenticate(self.citizen)
        initial_balance = self.citizen.points_balance
        redemption_response = self.client.post(self.redemptions_url, {
            'item': self.item.id,
            'quantity': 1
        }, format='json')
        redemption_id = redemption_response.data['id']

        self.authenticate(self.admin, is_admin=True)
        process_url = f'/api/redemptions/{redemption_id}/process/'
        response = self.client.post(process_url, {
            'action': 'reject',
            'notes': 'Item out of stock'
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['redemption']['status'], 'REJECTED')

        self.citizen.refresh_from_db()
        self.assertEqual(self.citizen.points_balance, initial_balance)

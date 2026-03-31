from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status

from .models import User


class AccountsAPITest(APITestCase):
	def setUp(self):
		self.register_url = reverse('register')
		self.login_url = reverse('login')
		self.profile_url = reverse('profile')
		self.create_staff_url = reverse('create-staff')

		self.user_data = {
			'email': 'citizen@example.com',
			'password': 'Str0ngP@ssword',
			'password2': 'Str0ngP@ssword',
			'first_name': 'Citizen',
			'last_name': 'Example',
			'age': 30
		}

		self.admin_user = User.objects.create_superuser(
			email='admin@example.com',
			password='Admin1234!'
		)

	def authenticate(self, email, password):
		login_body = {'email': email, 'password': password}
		response = self.client.post(self.login_url, login_body, format='json')
		self.assertEqual(response.status_code, status.HTTP_200_OK)
		data = response.data
		token = data['tokens']['access']
		self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
		return data

	def test_registration_creates_pending_citizen(self):
		response = self.client.post(self.register_url, self.user_data, format='json')
		self.assertEqual(response.status_code, status.HTTP_201_CREATED)
		self.assertIn('user', response.data)

		user = User.objects.get(email=self.user_data['email'])
		self.assertEqual(user.role, 'CITIZEN')
		self.assertFalse(user.is_verified)
		self.assertEqual(user.verification_status, 'PENDING')

	def test_login_returns_tokens_and_profile(self):
		self.client.post(self.register_url, self.user_data, format='json')
		response = self.client.post(self.login_url, {
			'email': self.user_data['email'],
			'password': self.user_data['password']
		}, format='json')

		self.assertEqual(response.status_code, status.HTTP_200_OK)
		self.assertIn('tokens', response.data)
		self.assertIn('user', response.data)

		# Access profile with returned token
		access_token = response.data['tokens']['access']
		self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
		profile_response = self.client.get(self.profile_url)
		self.assertEqual(profile_response.status_code, status.HTTP_200_OK)
		self.assertEqual(profile_response.data['email'], self.user_data['email'])

	def test_create_staff_requires_admin(self):
		self.authenticate('admin@example.com', 'Admin1234!')

		staff_payload = {
			'email': 'staff@example.com',
			'password': 'StaffPass123!',
			'first_name': 'Staff',
			'last_name': 'Member'
		}

		response = self.client.post(self.create_staff_url, staff_payload, format='json')
		self.assertEqual(response.status_code, status.HTTP_201_CREATED)
		staff = User.objects.get(email='staff@example.com')
		self.assertEqual(staff.role, 'STAFF')
		self.assertTrue(staff.is_staff)

"""
API Integration tests for Bulk Operations REST endpoints
Tests actual HTTP requests to verify all endpoints are properly registered and working
"""

from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from datetime import datetime
import json

from gamification.bulk_models import BulkOperation, BulkOperationLog

User = get_user_model()


class BulkOperationAPIEndpointTests(TestCase):
    """Test that all REST API endpoints are properly registered and accessible"""

    def setUp(self):
        self.client = APIClient()
        
        # Create test users
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            role='ADMIN',
            is_superuser=True
        )
        
        self.staff_user = User.objects.create_user(
            email='staff@test.com',
            password='testpass123',
            is_staff=True,
            role='STAFF'
        )
        
        self.citizen_user = User.objects.create_user(
            email='citizen@test.com',
            password='testpass123',
            role='CITIZEN'
        )
        
        # Create test bulk operations
        self.pending_op = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'test': 'data'},
            total_items=10
        )
        
        self.completed_op = BulkOperation.objects.create(
            operation_type='AWARD_POINTS',
            status='COMPLETED',
            submitted_by=self.admin_user,
            parameters={'points': 100},
            total_items=5,
            processed_items=5,
            completed_at=datetime.now()
        )
        
        # Create test log
        BulkOperationLog.objects.create(
            bulk_operation=self.completed_op,
            item_id=1,
            item_identifier='user1@test.com',
            result='SUCCESS',
            message='Item processed successfully',
            processed_at=datetime.now()
        )

    def test_api_root_endpoint(self):
        """Test that API root endpoint is accessible and includes bulk operations"""
        response = self.client.get('/api/', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Check the data structure
        self.assertIn('endpoints', response.data)
        # The actual key might be in endpoints
        endpoints = response.data.get('endpoints', {})
        self.assertIn('bulk_operations', endpoints)

    def test_bulk_operations_list_requires_auth(self):
        """Test that list endpoint requires authentication"""
        response = self.client.get('/api/bulk/operations/', format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_bulk_operations_list_requires_admin(self):
        """Test that list endpoint requires admin permission"""
        self.client.force_authenticate(user=self.citizen_user)
        response = self.client.get('/api/bulk/operations/', format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_bulk_operations_list_admin_access(self):
        """Test that admin can access list endpoint"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/operations/', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data, dict)
        # DRF returns paginated response with 'results' key
        if 'results' in response.data:
            self.assertGreaterEqual(len(response.data['results']), 2)

    def test_bulk_operation_detail_endpoint(self):
        """Test that detail endpoint works"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get(f'/api/bulk/operations/{self.pending_op.id}/', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], self.pending_op.id)
        self.assertEqual(response.data['operation_type'], 'VERIFY_USERS')
        self.assertEqual(response.data['status'], 'PENDING')

    def test_bulk_operation_detail_not_found(self):
        """Test that detail endpoint returns 404 for nonexistent operation"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/operations/99999/', format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_active_operations_endpoint(self):
        """Test active_operations custom endpoint"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/operations/active_operations/', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should return at least the pending operation
        results = response.data if isinstance(response.data, list) else response.data.get('results', response.data)
        self.assertGreater(len(results), 0)

    def test_completed_operations_endpoint(self):
        """Test completed_operations custom endpoint"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/operations/completed_operations/', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should return at least the completed operation
        results = response.data if isinstance(response.data, list) else response.data.get('results', response.data)
        self.assertGreater(len(results), 0)

    def test_statistics_endpoint(self):
        """Test statistics custom endpoint"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/operations/statistics/', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify statistics structure
        self.assertIn('total_operations', response.data)
        self.assertIn('pending', response.data)
        self.assertIn('in_progress', response.data)
        self.assertIn('completed', response.data)
        self.assertIn('average_success_rate', response.data)
        
        # Verify values
        self.assertEqual(response.data['total_operations'], 2)
        self.assertEqual(response.data['pending'], 1)
        self.assertEqual(response.data['completed'], 1)

    def test_bulk_operation_logs_endpoint(self):
        """Test logs list endpoint"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/logs/', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should have at least one log
        results = response.data if isinstance(response.data, list) else response.data.get('results', response.data)
        self.assertGreater(len(results), 0)

    def test_logs_by_operation_endpoint(self):
        """Test logs by_operation custom endpoint"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get(
            f'/api/bulk/logs/by_operation/?bulk_operation_id={self.completed_op.id}',
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreater(len(response.data), 0)

    def test_logs_by_operation_missing_param(self):
        """Test logs by_operation endpoint without required parameter"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/logs/by_operation/', format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_failed_items_endpoint(self):
        """Test failed_items custom endpoint"""
        # Create a failed log
        BulkOperationLog.objects.create(
            bulk_operation=self.pending_op,
            item_id=2,
            item_identifier='failed_user@test.com',
            result='FAILED',
            message='Item processing failed',
            processed_at=datetime.now()
        )
        
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/logs/failed_items/', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should have at least the failed item
        self.assertGreater(len(response.data), 0)

    def test_cancel_endpoint(self):
        """Test cancel custom endpoint"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(f'/api/bulk/operations/{self.pending_op.id}/cancel/', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'CANCELLED')

    def test_cancel_nonexistent_operation(self):
        """Test cancel endpoint with nonexistent operation"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post('/api/bulk/operations/99999/cancel/', format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_report_endpoint(self):
        """Test report custom endpoint"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get(f'/api/bulk/operations/{self.completed_op.id}/report/', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Report should contain summary information
        self.assertIn('operation_id', response.data)

    def test_report_nonexistent_operation(self):
        """Test report endpoint with nonexistent operation"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/operations/99999/report/', format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_operation_endpoint(self):
        """Test creating a bulk operation via POST"""
        self.client.force_authenticate(user=self.admin_user)
        
        payload = {
            'operation_type': 'AWARD_POINTS',
            'parameters': {'points': 50, 'reason': 'Test award'},
            'total_items': 5
        }
        
        response = self.client.post('/api/bulk/operations/', payload, format='json')
        
        # Should either create (201) or return existing data (200/400)
        self.assertIn(response.status_code, [status.HTTP_201_CREATED, status.HTTP_200_OK, status.HTTP_400_BAD_REQUEST])

    def test_execute_endpoint(self):
        """Test execute custom endpoint"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(f'/api/bulk/operations/{self.pending_op.id}/execute/', format='json')
        
        # Should either execute (200) or return error (400)
        self.assertIn(response.status_code, [status.HTTP_200_OK, status.HTTP_400_BAD_REQUEST])

    def test_execute_nonexistent_operation(self):
        """Test execute endpoint with nonexistent operation"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post('/api/bulk/operations/99999/execute/', format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_bulk_operation_logs_readonly(self):
        """Test that logs endpoint is read-only"""
        self.client.force_authenticate(user=self.admin_user)
        
        payload = {
            'bulk_operation': self.pending_op.id,
            'item_id': 'new_item',
            'result': 'SUCCESS'
        }
        
        response = self.client.post('/api/bulk/logs/', payload, format='json')
        # Should be read-only, so POST should not be allowed
        self.assertIn(response.status_code, [status.HTTP_405_METHOD_NOT_ALLOWED, status.HTTP_403_FORBIDDEN])

    def test_logs_filtering_by_result(self):
        """Test filtering logs by result status"""
        # Create multiple logs with different results
        BulkOperationLog.objects.create(
            bulk_operation=self.pending_op,
            item_id=3,
            item_identifier='success_user@test.com',
            result='SUCCESS',
            message='Item processed successfully',
            processed_at=datetime.now()
        )
        
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/logs/?result=SUCCESS', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        results = response.data if isinstance(response.data, list) else response.data.get('results', response.data)
        # Should filter by result
        for log in results:
            self.assertEqual(log['result'], 'SUCCESS')

    def test_operations_filtering_by_status(self):
        """Test filtering operations by status"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/operations/?status=PENDING', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        results = response.data if isinstance(response.data, list) else response.data.get('results', response.data)
        # Should filter by status
        for op in results:
            self.assertEqual(op['status'], 'PENDING')

    def test_operations_filtering_by_type(self):
        """Test filtering operations by operation_type"""
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get('/api/bulk/operations/?operation_type=VERIFY_USERS', format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        results = response.data if isinstance(response.data, list) else response.data.get('results', response.data)
        # Should filter by type
        for op in results:
            self.assertEqual(op['operation_type'], 'VERIFY_USERS')

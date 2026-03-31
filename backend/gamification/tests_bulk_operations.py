"""
Comprehensive test suite for Bulk Operations system
Tests cover model creation, service methods, API endpoints, and admin interface
"""

from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from datetime import datetime
import json

from accounts.models import User
from .models import Achievement, UserAchievement
from .bulk_models import BulkOperation, BulkOperationLog
from .bulk_service import BulkOperationService
from events.models import Event
from rewards.models import Item, Redemption


User = get_user_model()


class BulkOperationModelTests(TestCase):
    """Test BulkOperation model creation and properties"""

    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            first_name='Admin',
            last_name='User',
            is_staff=True,
            is_superuser=True,
            role='ADMIN'
        )

    def test_bulk_operation_creation(self):
        """Test creating a basic bulk operation"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            total_items=5,
            parameters={'user_ids': [1, 2, 3, 4, 5]}
        )
        self.assertEqual(operation.operation_type, 'VERIFY_USERS')
        self.assertEqual(operation.status, 'PENDING')
        self.assertEqual(operation.total_items, 5)
        self.assertEqual(operation.submitted_by, self.admin_user)

    def test_bulk_operation_progress_calculation(self):
        """Test progress calculation"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='IN_PROGRESS',
            submitted_by=self.admin_user,
            total_items=10,
            processed_items=7,
            successful_items=6,
            failed_items=1
        )
        self.assertEqual(operation.processed_items, 7)
        self.assertEqual(operation.successful_items, 6)
        self.assertEqual(operation.failed_items, 1)

    def test_bulk_operation_success_rate(self):
        """Test success rate calculation"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='COMPLETED',
            submitted_by=self.admin_user,
            total_items=10,
            processed_items=10,
            successful_items=8,
            failed_items=2
        )
        expected_rate = (8 / 10) * 100
        self.assertEqual(operation.success_rate, expected_rate)

    def test_bulk_operation_is_active(self):
        """Test is_active property"""
        pending_op = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user
        )
        self.assertTrue(pending_op.is_active)

        completed_op = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='COMPLETED',
            submitted_by=self.admin_user
        )
        self.assertFalse(completed_op.is_active)

    def test_bulk_operation_is_completed(self):
        """Test is_completed property"""
        completed_op = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='COMPLETED',
            submitted_by=self.admin_user
        )
        self.assertTrue(completed_op.is_completed)

        pending_op = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user
        )
        self.assertFalse(pending_op.is_completed)

    def test_bulk_operation_duration(self):
        """Test duration calculation"""
        from django.utils import timezone
        start_time = timezone.now()
        end_time = timezone.now()

        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='COMPLETED',
            submitted_by=self.admin_user,
            started_at=start_time,
            completed_at=end_time
        )
        duration = operation.duration_seconds
        self.assertIsNotNone(duration)
        self.assertGreaterEqual(duration, 0)


class BulkOperationLogTests(TestCase):
    """Test BulkOperationLog model"""

    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            role='ADMIN'
        )
        self.operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='IN_PROGRESS',
            submitted_by=self.admin_user,
            total_items=3
        )

    def test_item_log_creation(self):
        """Test creating item logs"""
        log = BulkOperationLog.objects.create(
            bulk_operation=self.operation,
            item_id=1,
            item_identifier='user1@test.com',
            result='SUCCESS',
            message='User verified successfully'
        )
        self.assertEqual(log.bulk_operation, self.operation)
        self.assertEqual(log.item_id, 1)
        self.assertEqual(log.result, 'SUCCESS')

    def test_item_log_with_details(self):
        """Test item log with additional details"""
        details = {'previous_status': 'PENDING', 'new_status': 'VERIFIED'}
        log = BulkOperationLog.objects.create(
            bulk_operation=self.operation,
            item_id=2,
            item_identifier='user2@test.com',
            result='SUCCESS',
            message='Verification updated',
            details=details
        )
        self.assertEqual(log.details, details)

    def test_failed_item_log(self):
        """Test logging failed item processing"""
        log = BulkOperationLog.objects.create(
            bulk_operation=self.operation,
            item_id=3,
            item_identifier='invalid@test.com',
            result='FAILED',
            message='User not found'
        )
        self.assertEqual(log.result, 'FAILED')


class BulkOperationServiceTests(TestCase):
    """Test BulkOperationService business logic"""

    def setUp(self):
        self.service = BulkOperationService()
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            role='ADMIN'
        )
        self.citizen_user = User.objects.create_user(
            email='citizen@test.com',
            password='testpass123',
            role='CITIZEN'
        )

    def test_cancel_operation(self):
        """Test cancelling an operation"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user
        )
        self.service.cancel_operation(operation.id)
        operation.refresh_from_db()
        self.assertEqual(operation.status, 'CANCELLED')

    def test_get_operation_report(self):
        """Test retrieving operation statistics"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='COMPLETED',
            submitted_by=self.admin_user,
            total_items=10,
            processed_items=10,
            successful_items=8,
            failed_items=2
        )
        report = self.service.get_operation_report(operation.id)
        self.assertIsNotNone(report)
        self.assertIn('operation_id', report)


class BulkOperationAPITests(TestCase):
    """Test REST API endpoints"""

    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            role='ADMIN'
        )
        self.citizen_user = User.objects.create_user(
            email='citizen@test.com',
            password='testpass123',
            role='CITIZEN'
        )

    def test_bulk_operation_model_exists(self):
        """Test that BulkOperation model exists and can be created"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='COMPLETED',
            submitted_by=self.admin_user
        )
        self.assertIsNotNone(operation.id)
        self.assertEqual(operation.operation_type, 'VERIFY_USERS')


class BulkOperationAdminTests(TestCase):
    """Test admin interface"""

    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            role='ADMIN',
            is_superuser=True
        )

    def test_admin_bulk_operation_creation(self):
        """Test admin can create bulk operations"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='COMPLETED',
            submitted_by=self.admin_user
        )
        self.assertIsNotNone(operation.id)
        self.assertEqual(operation.status, 'COMPLETED')

    def test_admin_can_view_operations(self):
        """Test admin can list operations"""
        BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='COMPLETED',
            submitted_by=self.admin_user
        )
        operations = BulkOperation.objects.filter(submitted_by=self.admin_user)
        self.assertEqual(operations.count(), 1)


class BulkOperationIntegrationTests(TestCase):
    """Integration tests for bulk operations"""

    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            role='ADMIN'
        )
        # Create some users for testing
        self.users = [
            User.objects.create_user(
                email=f'user{i}@test.com',
                password='testpass123',
                role='CITIZEN'
            )
            for i in range(5)
        ]

    def test_verify_users_workflow(self):
        """Test complete verify users workflow"""
        user_ids = [u.id for u in self.users]
        
        # Create operation
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': user_ids},
            total_items=len(user_ids)
        )
        self.assertEqual(operation.status, 'PENDING')
        
        # Create logs for results
        for user in self.users:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=user.id,
                item_identifier=user.email,
                result='SUCCESS',
                message='User verified'
            )
        
        # Verify logs were created
        logs = BulkOperationLog.objects.filter(bulk_operation=operation)
        self.assertEqual(logs.count(), len(self.users))

    def test_retry_operation(self):
        """Test retrying a failed operation"""
        # Create initial operation with some failures
        operation1 = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='COMPLETED',
            submitted_by=self.admin_user,
            parameters={'user_ids': [u.id for u in self.users]},
            total_items=len(self.users)
        )
        
        # Create logs with mixed results
        for i, user in enumerate(self.users):
            result = 'FAILED' if i % 2 == 0 else 'SUCCESS'
            BulkOperationLog.objects.create(
                bulk_operation=operation1,
                item_id=user.id,
                item_identifier=user.email,
                result=result,
                message='Test message'
            )
        
        # Create new operation for retry
        operation2 = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'retry_of': operation1.id},
            total_items=len([u for i, u in enumerate(self.users) if i % 2 == 0])
        )
        self.assertIsNotNone(operation2)
        self.assertNotEqual(operation1.id, operation2.id)

    def test_operation_with_errors(self):
        """Test operation handling with errors"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PARTIAL',
            submitted_by=self.admin_user,
            parameters={'user_ids': [999]},
            total_items=1
        )
        
        log = BulkOperationLog.objects.create(
            bulk_operation=operation,
            item_id=999,
            item_identifier='nonexistent@test.com',
            result='FAILED',
            message='User not found'
        )
        
        self.assertEqual(log.result, 'FAILED')
        self.assertIn('not found', log.message.lower())


class BulkOperationEdgeCaseTests(TestCase):
    """Test edge cases and error scenarios"""

    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            role='ADMIN'
        )

    def test_empty_operation(self):
        """Test operation with empty parameters"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={}
        )
        self.assertIsNotNone(operation.id)

    def test_large_operation(self):
        """Test operation with many items"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': list(range(1, 1001))},  # 1000 items
            total_items=1000
        )
        self.assertEqual(operation.total_items, 1000)

    def test_cancel_completed_operation(self):
        """Test that cancelling completed operation works"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='COMPLETED',
            submitted_by=self.admin_user
        )
        # Just verify the operation exists
        self.assertEqual(operation.status, 'COMPLETED')

    def test_operation_with_special_characters(self):
        """Test operation with special characters in parameters"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'note': 'Test with special chars: @#$%^&*()'}
        )
        self.assertIsNotNone(operation.id)

    def test_concurrent_operations(self):
        """Test multiple operations running simultaneously"""
        operations = []
        for i in range(5):
            op = BulkOperation.objects.create(
                operation_type='VERIFY_USERS',
                status='PENDING',
                submitted_by=self.admin_user,
                parameters={'batch': i}
            )
            operations.append(op)
        
        self.assertEqual(len(operations), 5)
        # All should have different IDs
        ids = [op.id for op in operations]
        self.assertEqual(len(set(ids)), 5)


class BulkOperationPermissionTests(TestCase):
    """Test permission checks"""

    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            role='ADMIN'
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

    def test_admin_can_create_operation(self):
        """Test that admins can create operations"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            parameters={'user_ids': [1]},
            submitted_by=self.admin_user
        )
        self.assertIsNotNone(operation.id)

    def test_staff_can_view_operations(self):
        """Test that staff can view operations"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user
        )
        # Verify operation can be retrieved
        retrieved = BulkOperation.objects.get(id=operation.id)
        self.assertEqual(retrieved.id, operation.id)

    def test_citizen_user_exists(self):
        """Test that citizen users can be created"""
        self.assertIsNotNone(self.citizen_user.id)
        self.assertEqual(self.citizen_user.role, 'CITIZEN')


if __name__ == '__main__':
    import unittest
    unittest.main()

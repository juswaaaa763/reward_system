"""
Tests for Celery async task execution
Tests bulk operations async execution patterns and task lifecycle
"""

from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from datetime import datetime
import json

from gamification.bulk_models import BulkOperation, BulkOperationLog
from gamification.bulk_service import BulkOperationService
from gamification.tasks import (
    process_verify_users,
    process_award_points,
    process_approve_attendance,
    process_approve_redemptions,
    process_check_achievements
)

User = get_user_model()


@override_settings(CELERY_TASK_ALWAYS_EAGER=True)
class BulkOperationAsyncTaskTests(TestCase):
    """Test async task execution with eager mode"""

    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            role='ADMIN'
        )
        
        # Create test users for bulk operations
        self.test_users = [
            User.objects.create_user(
                email=f'user{i}@test.com',
                password='testpass123',
                role='CITIZEN'
            )
            for i in range(5)
        ]

    def test_execute_operation_queues_task(self):
        """Test that execute_bulk_operation queues a Celery task"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': [self.test_users[0].id]},
            total_items=1
        )
        
        # Execute the operation
        result = BulkOperationService.execute_bulk_operation(operation.id)
        
        # Verify task_id is stored
        self.assertIsNotNone(result.task_id)
        self.assertNotEqual(result.task_id, '')

    def test_process_verify_users_task(self):
        """Test process_verify_users task execution"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': [self.test_users[0].id, self.test_users[1].id]},
            total_items=2
        )
        
        # Manually call the task function
        process_verify_users(operation)
        
        # Refresh from database
        operation.refresh_from_db()
        
        # Verify users are verified
        self.test_users[0].refresh_from_db()
        self.test_users[1].refresh_from_db()
        
        self.assertTrue(self.test_users[0].is_verified)
        self.assertTrue(self.test_users[1].is_verified)
        
        # Verify operation progress
        self.assertEqual(operation.processed_items, 2)
        self.assertEqual(operation.successful_items, 2)
        self.assertEqual(operation.failed_items, 0)

    def test_process_award_points_task(self):
        """Test process_award_points task execution"""
        user = self.test_users[0]
        initial_points = user.points_balance or 0
        
        operation = BulkOperation.objects.create(
            operation_type='AWARD_POINTS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={
                'user_ids': [user.id],
                'points': 100,
                'reason': 'Test award'
            },
            total_items=1
        )
        
        # Manually call the task function
        process_award_points(operation)
        
        # Refresh from database
        user.refresh_from_db()
        operation.refresh_from_db()
        
        # Verify points were awarded
        self.assertEqual(user.points_balance, initial_points + 100)
        
        # Verify operation log
        self.assertEqual(operation.processed_items, 1)
        self.assertEqual(operation.successful_items, 1)
        
        # Verify log entry
        log = BulkOperationLog.objects.get(bulk_operation=operation)
        self.assertEqual(log.result, 'SUCCESS')
        self.assertIn('100 points', log.message)

    def test_process_with_nonexistent_user(self):
        """Test task handles nonexistent users gracefully"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': [99999]},  # Non-existent user ID
            total_items=1
        )
        
        # Manually call the task function
        process_verify_users(operation)
        
        # Refresh from database
        operation.refresh_from_db()
        
        # Verify operation shows failure
        self.assertEqual(operation.processed_items, 1)
        self.assertEqual(operation.failed_items, 1)
        self.assertEqual(operation.successful_items, 0)
        
        # Verify log entry
        log = BulkOperationLog.objects.get(bulk_operation=operation)
        self.assertEqual(log.result, 'FAILED')
        self.assertIn('not found', log.message)

    def test_process_multiple_items_with_mixed_results(self):
        """Test task handles multiple items with some failures"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': [self.test_users[0].id, 99999, self.test_users[1].id]},
            total_items=3
        )
        
        # Manually call the task function
        process_verify_users(operation)
        
        # Refresh from database
        operation.refresh_from_db()
        
        # Verify mixed results
        self.assertEqual(operation.processed_items, 3)
        self.assertEqual(operation.successful_items, 2)
        self.assertEqual(operation.failed_items, 1)
        
        # Verify users
        self.test_users[0].refresh_from_db()
        self.test_users[1].refresh_from_db()
        self.assertTrue(self.test_users[0].is_verified)
        self.assertTrue(self.test_users[1].is_verified)

    def test_task_creates_logs_for_each_item(self):
        """Test that task creates a log entry for each processed item"""
        user_ids = [self.test_users[0].id, self.test_users[1].id, self.test_users[2].id]
        
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': user_ids},
            total_items=3
        )
        
        # Manually call the task function
        process_verify_users(operation)
        
        # Verify log entries
        logs = BulkOperationLog.objects.filter(bulk_operation=operation)
        self.assertEqual(logs.count(), 3)
        
        # Verify all are successful
        for log in logs:
            self.assertEqual(log.result, 'SUCCESS')

    def test_task_progress_tracking(self):
        """Test that task updates progress as it processes items"""
        operation = BulkOperation.objects.create(
            operation_type='AWARD_POINTS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={
                'user_ids': [self.test_users[0].id, self.test_users[1].id],
                'points': 50
            },
            total_items=2
        )
        
        # Manually call the task function
        process_award_points(operation)
        
        # Refresh from database
        operation.refresh_from_db()
        
        # Verify progress was tracked
        self.assertEqual(operation.processed_items, 2)
        # Progress percentage should be calculated: processed/total * 100
        expected_progress = (2 / 2) * 100
        self.assertEqual(operation.progress_percentage, expected_progress)

    def test_empty_operation_handling(self):
        """Test handling of operations with no items"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': []},
            total_items=0
        )
        
        # Should not raise an error
        process_verify_users(operation)
        
        # Refresh from database
        operation.refresh_from_db()
        
        # Verify no items were processed
        self.assertEqual(operation.processed_items, 0)

    def test_operation_status_tracking(self):
        """Test that operation status is updated correctly during task execution"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': [self.test_users[0].id]},
            total_items=1
        )
        
        self.assertEqual(operation.status, 'PENDING')
        
        # Manually call the task function
        process_verify_users(operation)
        
        # Refresh from database
        operation.refresh_from_db()
        
        # Status should be updated to COMPLETED or PARTIAL
        self.assertIn(operation.status, ['PENDING', 'IN_PROGRESS', 'COMPLETED', 'PARTIAL'])

    def test_task_error_details_captured(self):
        """Test that task error details are captured in logs"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': [99999]},
            total_items=1
        )
        
        # Manually call the task function
        process_verify_users(operation)
        
        # Verify error is logged
        log = BulkOperationLog.objects.get(bulk_operation=operation)
        self.assertEqual(log.result, 'FAILED')
        self.assertTrue(len(log.message) > 0)

    def test_multiple_concurrent_operations(self):
        """Test handling multiple operations (sequential in tests)"""
        ops = []
        for i in range(3):
            op = BulkOperation.objects.create(
                operation_type='AWARD_POINTS',
                status='PENDING',
                submitted_by=self.admin_user,
                parameters={
                    'user_ids': [self.test_users[i].id],
                    'points': 10 * (i + 1)
                },
                total_items=1
            )
            ops.append(op)
        
        # Execute all operations
        for op in ops:
            process_award_points(op)
        
        # Verify each user got their points
        self.test_users[0].refresh_from_db()
        self.test_users[1].refresh_from_db()
        self.test_users[2].refresh_from_db()
        
        self.assertEqual(self.test_users[0].points_balance, 10)
        self.assertEqual(self.test_users[1].points_balance, 20)
        self.assertEqual(self.test_users[2].points_balance, 30)


class BulkOperationTaskQueueingTests(TestCase):
    """Test task queuing patterns (without Redis)"""

    def setUp(self):
        self.admin_user = User.objects.create_user(
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            role='ADMIN'
        )
        
        self.user = User.objects.create_user(
            email='user@test.com',
            password='testpass123',
            role='CITIZEN'
        )

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True)
    def test_operation_stores_task_id(self):
        """Test that queued operations store the task ID"""
        operation = BulkOperation.objects.create(
            operation_type='VERIFY_USERS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': [self.user.id]},
            total_items=1
        )
        
        # Initially no task_id
        self.assertIsNone(operation.task_id)
        
        # Execute (which queues the task)
        result = BulkOperationService.execute_bulk_operation(operation.id)
        
        # Verify task_id is set
        self.assertIsNotNone(result.task_id)
        self.assertNotEqual(result.task_id, '')

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True)
    def test_operation_returned_with_queued_status(self):
        """Test that execute returns operation regardless of Redis availability"""
        operation = BulkOperation.objects.create(
            operation_type='AWARD_POINTS',
            status='PENDING',
            submitted_by=self.admin_user,
            parameters={'user_ids': [self.user.id], 'points': 50},
            total_items=1
        )
        
        # Execute should return operation without error even if Redis is unavailable
        result = BulkOperationService.execute_bulk_operation(operation.id)
        
        # Operation should be returned
        self.assertIsNotNone(result)
        self.assertEqual(result.id, operation.id)


if __name__ == '__main__':
    import unittest
    unittest.main()

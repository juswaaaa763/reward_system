"""
Service for bulk operations
Handles batch processing of users, events, redemptions, and achievements
Uses Celery for async task processing
"""
from django.db import transaction
from django.utils import timezone
from django.conf import settings
from datetime import timedelta
import logging

from accounts.models import User
from events.models import EventAttendance
from rewards.models import Redemption
from gamification.models import Achievement, UserAchievement
from gamification.achievement_service import AchievementUnlockService
from gamification.bulk_models import BulkOperation, BulkOperationLog

logger = logging.getLogger(__name__)


class BulkOperationService:
    """
    Service for managing and executing bulk operations
    """
    
    @staticmethod
    @transaction.atomic
    def create_bulk_operation(operation_type, parameters, submitted_by):
        """
        Create a new bulk operation
        """
        logger.info(f"Creating bulk operation: {operation_type}")
        
        bulk_op = BulkOperation.objects.create(
            operation_type=operation_type,
            parameters=parameters,
            submitted_by=submitted_by
        )
        
        return bulk_op
    
    @staticmethod
    def execute_bulk_operation(bulk_operation_id):
        """
        Execute a bulk operation asynchronously using Celery (or synchronously in DEBUG mode)
        Returns immediately with operation ID for polling
        """
        bulk_op = BulkOperation.objects.get(id=bulk_operation_id)
        
        logger.info(f"Executing bulk operation {bulk_operation_id}: {bulk_op.operation_type}")
        
        # In DEBUG mode, execute synchronously for easier testing
        if settings.DEBUG:
            try:
                from gamification.tasks import execute_bulk_operation_task
                # Execute the task directly (synchronously)
                execute_bulk_operation_task(bulk_operation_id)
                logger.info(f"Executed bulk operation {bulk_operation_id} synchronously in DEBUG mode")
            except Exception as e:
                logger.error(f"Error executing bulk operation synchronously: {str(e)}")
                bulk_op.status = 'FAILED'
                bulk_op.error_message = str(e)
                bulk_op.save()
                raise
        else:
            # In production, queue the task asynchronously via Celery
            # Import here to avoid circular imports at module load time
            from gamification.tasks import execute_bulk_operation_task
            
            # Queue the task asynchronously
            task = execute_bulk_operation_task.delay(bulk_operation_id)
            
            # Store task ID in the operation for tracking
            bulk_op.task_id = task.id
            bulk_op.save()
            
            logger.info(f"Queued task {task.id} for bulk operation {bulk_operation_id}")
        
        return bulk_op
        
        return bulk_op
    
    @staticmethod
    def _verify_users(bulk_op):
        """Verify multiple users at once"""
        user_ids = bulk_op.parameters.get('user_ids', [])
        verified_by = bulk_op.submitted_by
        notes = bulk_op.parameters.get('notes', '')
        
        bulk_op.total_items = len(user_ids)
        
        for idx, user_id in enumerate(user_ids):
            try:
                user = User.objects.get(id=user_id, role='CITIZEN')
                
                user.verification_status = 'VERIFIED'
                user.is_verified = True
                user.verified_by = verified_by
                user.verified_at = timezone.now()
                user.verification_notes = notes
                user.save()
                
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=user.email,
                    result='SUCCESS',
                    message=f"User {user.email} verified",
                    details={'email': user.email, 'name': user.get_full_name()}
                )
                
                bulk_op.successful_items += 1
                
            except User.DoesNotExist:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=f"User {user_id}",
                    result='FAILED',
                    message=f"User {user_id} not found"
                )
            except Exception as e:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=f"User {user_id}",
                    result='FAILED',
                    message=str(e)
                )
            
            bulk_op.processed_items = idx + 1
            bulk_op.progress_percentage = int((bulk_op.processed_items / bulk_op.total_items) * 100)
            bulk_op.save()
    
    @staticmethod
    def _reject_users(bulk_op):
        """Reject multiple users at once"""
        user_ids = bulk_op.parameters.get('user_ids', [])
        notes = bulk_op.parameters.get('notes', '')
        
        bulk_op.total_items = len(user_ids)
        
        for idx, user_id in enumerate(user_ids):
            try:
                user = User.objects.get(id=user_id, role='CITIZEN')
                
                user.verification_status = 'REJECTED'
                user.is_verified = False
                user.verified_by = bulk_op.submitted_by
                user.verified_at = timezone.now()
                user.verification_notes = notes
                user.save()
                
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=user.email,
                    result='SUCCESS',
                    message=f"User {user.email} rejected",
                    details={'email': user.email, 'name': user.get_full_name()}
                )
                
                bulk_op.successful_items += 1
                
            except Exception as e:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=f"User {user_id}",
                    result='FAILED',
                    message=str(e)
                )
            
            bulk_op.processed_items = idx + 1
            bulk_op.progress_percentage = int((bulk_op.processed_items / bulk_op.total_items) * 100)
            bulk_op.save()
    
    @staticmethod
    def _approve_attendance(bulk_op):
        """Approve multiple event attendances"""
        attendance_ids = bulk_op.parameters.get('attendance_ids', [])
        bulk_op.total_items = len(attendance_ids)
        
        for idx, attendance_id in enumerate(attendance_ids):
            try:
                attendance = EventAttendance.objects.get(id=attendance_id)
                
                # Award points if not already done
                if attendance.verification_status != 'APPROVED':
                    if not attendance.is_verified:
                        attendance.is_verified = True
                        attendance.points_awarded = attendance.event.reward_points
                        attendance.citizen.add_points(attendance.points_awarded)
                    
                    attendance.verification_status = 'APPROVED'
                    attendance.verified_by = bulk_op.submitted_by
                    attendance.verified_at = timezone.now()
                    attendance.save()
                
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=attendance_id,
                    item_identifier=f"{attendance.citizen.email} - {attendance.event.title}",
                    result='SUCCESS',
                    message=f"Attendance approved with {attendance.points_awarded} points",
                    details={
                        'citizen': attendance.citizen.email,
                        'event': attendance.event.title,
                        'points': attendance.points_awarded
                    }
                )
                
                bulk_op.successful_items += 1
                
            except Exception as e:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=attendance_id,
                    item_identifier=f"Attendance {attendance_id}",
                    result='FAILED',
                    message=str(e)
                )
            
            bulk_op.processed_items = idx + 1
            bulk_op.progress_percentage = int((bulk_op.processed_items / bulk_op.total_items) * 100)
            bulk_op.save()
    
    @staticmethod
    def _reject_attendance(bulk_op):
        """Reject multiple event attendances"""
        attendance_ids = bulk_op.parameters.get('attendance_ids', [])
        notes = bulk_op.parameters.get('notes', '')
        bulk_op.total_items = len(attendance_ids)
        
        for idx, attendance_id in enumerate(attendance_ids):
            try:
                attendance = EventAttendance.objects.get(id=attendance_id)
                
                attendance.verification_status = 'REJECTED'
                attendance.verification_notes = notes
                attendance.verified_by = bulk_op.submitted_by
                attendance.verified_at = timezone.now()
                attendance.save()
                
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=attendance_id,
                    item_identifier=f"{attendance.citizen.email} - {attendance.event.title}",
                    result='SUCCESS',
                    message=f"Attendance rejected"
                )
                
                bulk_op.successful_items += 1
                
            except Exception as e:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=attendance_id,
                    item_identifier=f"Attendance {attendance_id}",
                    result='FAILED',
                    message=str(e)
                )
            
            bulk_op.processed_items = idx + 1
            bulk_op.progress_percentage = int((bulk_op.processed_items / bulk_op.total_items) * 100)
            bulk_op.save()
    
    @staticmethod
    def _approve_redemptions(bulk_op):
        """Approve multiple redemptions"""
        redemption_ids = bulk_op.parameters.get('redemption_ids', [])
        bulk_op.total_items = len(redemption_ids)
        
        for idx, redemption_id in enumerate(redemption_ids):
            try:
                redemption = Redemption.objects.get(id=redemption_id)
                redemption.approve(bulk_op.submitted_by, "Bulk approved")
                
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=redemption_id,
                    item_identifier=f"{redemption.citizen.email} - {redemption.item.name}",
                    result='SUCCESS',
                    message=f"Redemption approved for {redemption.quantity}x {redemption.item.name}",
                    details={
                        'citizen': redemption.citizen.email,
                        'item': redemption.item.name,
                        'quantity': redemption.quantity,
                        'points': redemption.total_points
                    }
                )
                
                bulk_op.successful_items += 1
                
            except Exception as e:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=redemption_id,
                    item_identifier=f"Redemption {redemption_id}",
                    result='FAILED',
                    message=str(e)
                )
            
            bulk_op.processed_items = idx + 1
            bulk_op.progress_percentage = int((bulk_op.processed_items / bulk_op.total_items) * 100)
            bulk_op.save()
    
    @staticmethod
    def _reject_redemptions(bulk_op):
        """Reject multiple redemptions"""
        redemption_ids = bulk_op.parameters.get('redemption_ids', [])
        bulk_op.total_items = len(redemption_ids)
        
        for idx, redemption_id in enumerate(redemption_ids):
            try:
                redemption = Redemption.objects.get(id=redemption_id)
                redemption.reject(bulk_op.submitted_by, "Bulk rejected")
                
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=redemption_id,
                    item_identifier=f"{redemption.citizen.email} - {redemption.item.name}",
                    result='SUCCESS',
                    message=f"Redemption rejected, {redemption.total_points} points refunded"
                )
                
                bulk_op.successful_items += 1
                
            except Exception as e:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=redemption_id,
                    item_identifier=f"Redemption {redemption_id}",
                    result='FAILED',
                    message=str(e)
                )
            
            bulk_op.processed_items = idx + 1
            bulk_op.progress_percentage = int((bulk_op.processed_items / bulk_op.total_items) * 100)
            bulk_op.save()
    
    @staticmethod
    def _check_achievements(bulk_op):
        """Check and unlock achievements for multiple users"""
        user_ids = bulk_op.parameters.get('user_ids', [])
        bulk_op.total_items = len(user_ids)
        
        total_unlocked = 0
        total_points = 0
        
        for idx, user_id in enumerate(user_ids):
            try:
                user = User.objects.get(id=user_id, role='CITIZEN')
                result = AchievementUnlockService.check_and_unlock_achievements(user)
                
                unlocked_count = len(result.get('unlocked', []))
                points_awarded = result.get('total_points_awarded', 0)
                
                total_unlocked += unlocked_count
                total_points += points_awarded
                
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=user.email,
                    result='SUCCESS',
                    message=f"Checked achievements: {unlocked_count} unlocked, {points_awarded} bonus points",
                    details={
                        'email': user.email,
                        'unlocked': unlocked_count,
                        'points': points_awarded
                    }
                )
                
                bulk_op.successful_items += 1
                
            except User.DoesNotExist:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=f"User {user_id}",
                    result='FAILED',
                    message=f"User {user_id} not found"
                )
            except Exception as e:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=f"User {user_id}",
                    result='FAILED',
                    message=str(e)
                )
            
            bulk_op.processed_items = idx + 1
            bulk_op.progress_percentage = int((bulk_op.processed_items / bulk_op.total_items) * 100)
            bulk_op.save()
        
        bulk_op.result_summary = {
            'total_achievements_unlocked': total_unlocked,
            'total_bonus_points': total_points
        }
    
    @staticmethod
    def _award_points(bulk_op):
        """Award points to multiple users"""
        user_ids = bulk_op.parameters.get('user_ids', [])
        points = bulk_op.parameters.get('points', 0)
        reason = bulk_op.parameters.get('reason', 'Bulk award')
        
        bulk_op.total_items = len(user_ids)
        total_points_awarded = 0
        
        for idx, user_id in enumerate(user_ids):
            try:
                user = User.objects.get(id=user_id, role='CITIZEN')
                user.add_points(points)
                total_points_awarded += points
                
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=user.email,
                    result='SUCCESS',
                    message=f"Awarded {points} points - {reason}",
                    details={
                        'email': user.email,
                        'points': points,
                        'new_balance': user.points_balance
                    }
                )
                
                bulk_op.successful_items += 1
                
            except User.DoesNotExist:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=f"User {user_id}",
                    result='FAILED',
                    message=f"User {user_id} not found"
                )
            except Exception as e:
                bulk_op.failed_items += 1
                BulkOperationLog.objects.create(
                    bulk_operation=bulk_op,
                    item_id=user_id,
                    item_identifier=f"User {user_id}",
                    result='FAILED',
                    message=str(e)
                )
            
            bulk_op.processed_items = idx + 1
            bulk_op.progress_percentage = int((bulk_op.processed_items / bulk_op.total_items) * 100)
            bulk_op.save()
        
        bulk_op.result_summary = {
            'total_points_awarded': total_points_awarded,
            'average_per_user': total_points_awarded / max(1, bulk_op.successful_items)
        }
    
    @staticmethod
    def cancel_operation(bulk_operation_id):
        """Cancel a pending or in-progress bulk operation"""
        bulk_op = BulkOperation.objects.get(id=bulk_operation_id)
        
        if not bulk_op.is_active:
            raise ValueError(f"Cannot cancel operation with status: {bulk_op.status}")
        
        bulk_op.status = 'CANCELLED'
        bulk_op.completed_at = timezone.now()
        bulk_op.save()
        
        logger.info(f"Bulk operation {bulk_operation_id} cancelled")
        return bulk_op
    
    @staticmethod
    def get_operation_report(bulk_operation_id):
        """Generate a detailed report for a bulk operation"""
        bulk_op = BulkOperation.objects.get(id=bulk_operation_id)
        logs = BulkOperationLog.objects.filter(bulk_operation=bulk_op)
        
        report = {
            'operation_id': bulk_op.id,
            'operation_type': bulk_op.get_operation_type_display(),
            'status': bulk_op.status,
            'submitted_by': bulk_op.submitted_by.email if bulk_op.submitted_by else None,
            'created_at': bulk_op.created_at.isoformat(),
            'started_at': bulk_op.started_at.isoformat() if bulk_op.started_at else None,
            'completed_at': bulk_op.completed_at.isoformat() if bulk_op.completed_at else None,
            'duration_seconds': bulk_op.duration_seconds,
            'metrics': {
                'total_items': bulk_op.total_items,
                'processed_items': bulk_op.processed_items,
                'successful_items': bulk_op.successful_items,
                'failed_items': bulk_op.failed_items,
                'success_rate': round(bulk_op.success_rate, 2),
                'progress_percentage': bulk_op.progress_percentage,
            },
            'summary': bulk_op.result_summary,
            'errors': bulk_op.error_log,
            'item_logs': [
                {
                    'item_identifier': log.item_identifier,
                    'result': log.result,
                    'message': log.message,
                    'processed_at': log.processed_at.isoformat(),
                }
                for log in logs[:100]  # Limit to first 100 logs in report
            ]
        }
        
        return report

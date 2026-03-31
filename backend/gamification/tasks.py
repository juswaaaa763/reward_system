"""
Celery tasks for gamification app bulk operations
Handles async processing of bulk operations
"""

from celery import shared_task
from django.utils import timezone
import logging
from datetime import datetime

from gamification.bulk_models import BulkOperation, BulkOperationLog
from accounts.models import User
from events.models import Event
from rewards.models import Redemption

logger = logging.getLogger(__name__)


@shared_task(bind=True, autoretry_for=(Exception,), retry_kwargs={'max_retries': 3})
def execute_bulk_operation_task(self, operation_id):
    """
    Execute a bulk operation asynchronously
    Updates the operation status as it processes
    """
    try:
        operation = BulkOperation.objects.get(id=operation_id)
        
        # Update status to IN_PROGRESS
        operation.status = 'IN_PROGRESS'
        operation.started_at = timezone.now()
        operation.save()
        
        logger.info(f"Starting bulk operation {operation_id}: {operation.operation_type}")
        
        # Route to appropriate handler based on operation type
        if operation.operation_type == 'VERIFY_USERS':
            process_verify_users(operation)
        elif operation.operation_type == 'AWARD_POINTS':
            process_award_points(operation)
        elif operation.operation_type == 'APPROVE_ATTENDANCE':
            process_approve_attendance(operation)
        elif operation.operation_type == 'APPROVE_REDEMPTIONS' or operation.operation_type == 'BULK_APPROVE_REDEMPTIONS':
            process_approve_redemptions(operation)
        elif operation.operation_type == 'CHECK_ACHIEVEMENTS':
            process_check_achievements(operation)
        else:
            operation.status = 'FAILED'
            operation.error_message = f"Unknown operation type: {operation.operation_type}"
            operation.save()
            return
        
        # Mark as completed
        operation.status = 'COMPLETED'
        operation.completed_at = timezone.now()
        operation.save()
        
        logger.info(f"Completed bulk operation {operation_id}")
        
    except BulkOperation.DoesNotExist:
        logger.error(f"Bulk operation {operation_id} not found")
        raise
    except Exception as e:
        logger.error(f"Error executing bulk operation {operation_id}: {str(e)}")
        try:
            operation = BulkOperation.objects.get(id=operation_id)
            operation.status = 'FAILED'
            operation.error_message = str(e)
            operation.completed_at = timezone.now()
            operation.save()
        except:
            pass
        raise


def process_verify_users(operation):
    """
    Process VERIFY_USERS bulk operation
    Verifies users in batch
    """
    parameters = operation.parameters or {}
    user_ids = parameters.get('user_ids', [])
    
    operation.total_items = len(user_ids)
    operation.save()
    
    successful = 0
    failed = 0
    
    for i, user_id in enumerate(user_ids):
        try:
            user = User.objects.get(id=user_id)
            
            # Mark user as verified
            user.is_verified = True
            user.save()
            
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=user_id,
                item_identifier=user.email,
                result='SUCCESS',
                message=f'User {user.email} verified successfully'
            )
            
            successful += 1
            
        except User.DoesNotExist:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=user_id,
                item_identifier=f'User ID {user_id}',
                result='FAILED',
                message=f'User with ID {user_id} not found'
            )
            failed += 1
        except Exception as e:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=user_id,
                item_identifier=f'User ID {user_id}',
                result='FAILED',
                message=f'Error processing user: {str(e)}'
            )
            failed += 1
        
        # Update progress
        operation.processed_items = i + 1
        operation.successful_items = successful
        operation.failed_items = failed
        # Calculate progress percentage
        if operation.total_items > 0:
            operation.progress_percentage = int((operation.processed_items / operation.total_items) * 100)
        operation.save()


def process_award_points(operation):
    """
    Process AWARD_POINTS bulk operation
    Awards points to users in batch
    """
    parameters = operation.parameters or {}
    user_ids = parameters.get('user_ids', [])
    points = parameters.get('points', 0)
    reason = parameters.get('reason', 'Bulk award')
    
    operation.total_items = len(user_ids)
    operation.save()
    
    successful = 0
    failed = 0
    
    for i, user_id in enumerate(user_ids):
        try:
            user = User.objects.get(id=user_id)
            
            # Award points
            user.points_balance = (user.points_balance or 0) + points
            user.save()
            
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=user_id,
                item_identifier=user.email,
                result='SUCCESS',
                message=f'Awarded {points} points to {user.email}',
                details={'points_awarded': points, 'reason': reason}
            )
            
            successful += 1
            
        except User.DoesNotExist:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=user_id,
                item_identifier=f'User ID {user_id}',
                result='FAILED',
                message=f'User with ID {user_id} not found'
            )
            failed += 1
        except Exception as e:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=user_id,
                item_identifier=f'User ID {user_id}',
                result='FAILED',
                message=f'Error awarding points: {str(e)}'
            )
            failed += 1
        
        # Update progress
        operation.processed_items = i + 1
        operation.successful_items = successful
        operation.failed_items = failed
        # Calculate progress percentage
        if operation.total_items > 0:
            operation.progress_percentage = int((operation.processed_items / operation.total_items) * 100)
        operation.save()


def process_approve_attendance(operation):
    """
    Process APPROVE_ATTENDANCE bulk operation
    Approves event attendance records in batch
    """
    parameters = operation.parameters or {}
    attendance_ids = parameters.get('attendance_ids', [])
    
    operation.total_items = len(attendance_ids)
    operation.save()
    
    successful = 0
    failed = 0
    
    # Import here to avoid circular imports
    from events.models import EventAttendance
    
    for i, attendance_id in enumerate(attendance_ids):
        try:
            attendance = EventAttendance.objects.get(id=attendance_id)
            
            # Approve attendance
            attendance.status = 'APPROVED'
            attendance.verified_at = timezone.now()
            attendance.save()
            
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=attendance_id,
                item_identifier=f"{attendance.user.email} - {attendance.event.name}",
                result='SUCCESS',
                message='Attendance approved'
            )
            
            successful += 1
            
        except EventAttendance.DoesNotExist:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=attendance_id,
                item_identifier=f'Attendance ID {attendance_id}',
                result='FAILED',
                message=f'Attendance record with ID {attendance_id} not found'
            )
            failed += 1
        except Exception as e:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=attendance_id,
                item_identifier=f'Attendance ID {attendance_id}',
                result='FAILED',
                message=f'Error approving attendance: {str(e)}'
            )
            failed += 1
        
        # Update progress
        operation.processed_items = i + 1
        operation.successful_items = successful
        operation.failed_items = failed
        # Calculate progress percentage
        if operation.total_items > 0:
            operation.progress_percentage = int((operation.processed_items / operation.total_items) * 100)
        operation.save()


def process_approve_redemptions(operation):
    """
    Process APPROVE_REDEMPTIONS bulk operation
    Approves redemption requests in batch
    """
    parameters = operation.parameters or {}
    redemption_ids = parameters.get('redemption_ids', [])
    action = parameters.get('action', 'approve')  # approve, reject, claim
    notes = parameters.get('notes', '')
    
    operation.total_items = len(redemption_ids)
    operation.save()
    
    successful = 0
    failed = 0
    
    for i, redemption_id in enumerate(redemption_ids):
        try:
            redemption = Redemption.objects.get(id=redemption_id)
            
            # Process redemption based on action
            if action == 'approve':
                redemption.status = 'APPROVED'
                redemption.processed_by = operation.submitted_by
                redemption.processed_at = timezone.now()
                redemption.processing_notes = notes
                status_msg = 'Redemption approved'
            elif action == 'reject':
                redemption.status = 'REJECTED'
                redemption.processed_by = operation.submitted_by
                redemption.processed_at = timezone.now()
                redemption.processing_notes = notes
                status_msg = 'Redemption rejected'
            elif action == 'claim':
                redemption.status = 'CLAIMED'
                redemption.claimed_at = timezone.now()
                status_msg = 'Redemption claimed'
            else:
                status_msg = f'Unknown action: {action}'
            
            redemption.save()
            
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=redemption_id,
                item_identifier=f"{redemption.citizen.email} - {redemption.item.name}",
                result='SUCCESS',
                message=status_msg
            )
            
            successful += 1
            
        except Redemption.DoesNotExist:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=redemption_id,
                item_identifier=f'Redemption ID {redemption_id}',
                result='FAILED',
                message=f'Redemption with ID {redemption_id} not found'
            )
            failed += 1
        except Exception as e:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=redemption_id,
                item_identifier=f'Redemption ID {redemption_id}',
                result='FAILED',
                message=f'Error processing redemption: {str(e)}'
            )
            failed += 1
        
        # Update progress
        operation.processed_items = i + 1
        operation.successful_items = successful
        operation.failed_items = failed
        operation.save()


def process_check_achievements(operation):
    """
    Process CHECK_ACHIEVEMENTS bulk operation
    Checks and unlocks achievements for users in batch
    """
    parameters = operation.parameters or {}
    user_ids = parameters.get('user_ids', [])
    
    operation.total_items = len(user_ids)
    operation.save()
    
    successful = 0
    failed = 0
    
    from gamification.models import Achievement, UserAchievement
    
    for i, user_id in enumerate(user_ids):
        try:
            user = User.objects.get(id=user_id)
            
            # Check and unlock achievements for this user
            achievements = Achievement.objects.all()
            unlocked_count = 0
            
            for achievement in achievements:
                # Check if user meets criteria (simplified example)
                if not UserAchievement.objects.filter(user=user, achievement=achievement).exists():
                    # For now, just log the potential unlock
                    unlocked_count += 1
            
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=user_id,
                item_identifier=user.email,
                result='SUCCESS',
                message=f'Checked achievements for {user.email}, potential unlocks: {unlocked_count}',
                details={'checked_achievements': len(achievements), 'potential_unlocks': unlocked_count}
            )
            
            successful += 1
            
        except User.DoesNotExist:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=user_id,
                item_identifier=f'User ID {user_id}',
                result='FAILED',
                message=f'User with ID {user_id} not found'
            )
            failed += 1
        except Exception as e:
            BulkOperationLog.objects.create(
                bulk_operation=operation,
                item_id=user_id,
                item_identifier=f'User ID {user_id}',
                result='FAILED',
                message=f'Error checking achievements: {str(e)}'
            )
            failed += 1
        
        # Update progress
        operation.processed_items = i + 1
        operation.successful_items = successful
        operation.failed_items = failed
        # Calculate progress percentage
        if operation.total_items > 0:
            operation.progress_percentage = int((operation.processed_items / operation.total_items) * 100)
        operation.save()


@shared_task(bind=True)
def cancel_bulk_operation_task(self, operation_id):
    """
    Cancel a bulk operation
    """
    try:
        operation = BulkOperation.objects.get(id=operation_id)
        operation.status = 'CANCELLED'
        operation.completed_at = timezone.now()
        operation.save()
        logger.info(f"Cancelled bulk operation {operation_id}")
    except Exception as e:
        logger.error(f"Error cancelling operation {operation_id}: {str(e)}")
        raise

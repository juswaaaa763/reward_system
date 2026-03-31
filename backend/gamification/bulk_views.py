"""
API views for bulk operations
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from accounts.permissions import IsAdminOrStaff
import logging
import csv
import io

from gamification.bulk_models import BulkOperation, BulkOperationLog
from gamification.bulk_serializers import (
    BulkOperationSerializer,
    BulkOperationCreateSerializer,
    BulkOperationDetailSerializer,
    BulkOperationReportSerializer,
    BulkOperationLogSerializer
)
from gamification.bulk_service import BulkOperationService

logger = logging.getLogger(__name__)


class BulkOperationViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing bulk operations
    Admins and Staff can access
    """
    permission_classes = [IsAuthenticated, IsAdminOrStaff]
    queryset = BulkOperation.objects.all()
    parser_classes = (MultiPartParser, FormParser, JSONParser)
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'create':
            return BulkOperationCreateSerializer
        elif self.action == 'retrieve':
            return BulkOperationDetailSerializer
        return BulkOperationSerializer
    
    def get_queryset(self):
        """Filter based on query parameters"""
        queryset = super().get_queryset()
        
        operation_type = self.request.query_params.get('operation_type')
        status_filter = self.request.query_params.get('status')
        
        if operation_type:
            queryset = queryset.filter(operation_type=operation_type)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        return queryset.order_by('-created_at')
    
    def _parse_csv_file(self, file_obj):
        """Parse CSV file and return list of rows"""
        try:
            # Read file content
            if hasattr(file_obj, 'read'):
                content = file_obj.read()
            else:
                content = file_obj
            
            # Decode if bytes
            if isinstance(content, bytes):
                content = content.decode('utf-8')
            
            # Parse CSV
            csv_file = io.StringIO(content)
            reader = csv.DictReader(csv_file)
            rows = list(reader)
            
            if not rows:
                raise ValueError("CSV file is empty")
            
            return rows
        except Exception as e:
            logger.error(f"Error parsing CSV file: {str(e)}")
            raise ValueError(f"Invalid CSV file: {str(e)}")
    
    def create(self, request, *args, **kwargs):
        """Create a new bulk operation"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            operation_type = serializer.validated_data['operation_type']
            
            # Handle file upload for IMPORT_USERS operation
            if operation_type == 'IMPORT_USERS':
                if 'file' not in serializer.validated_data or not serializer.validated_data['file']:
                    return Response(
                        {'error': 'CSV file is required for IMPORT_USERS operation'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                try:
                    file_obj = serializer.validated_data['file']
                    csv_rows = self._parse_csv_file(file_obj)
                    
                    # Store CSV data in parameters
                    parameters = {
                        'csv_data': csv_rows,
                        'file_name': file_obj.name,
                        'total_rows': len(csv_rows)
                    }
                    
                    # Validate CSV has required fields
                    if csv_rows:
                        required_fields = [
                            'email', 'first_name', 'last_name', 'age', 'birthdate',
                            'phone_number', 'address', 'barangay', 'purok',
                            'voter_id', 'national_id', 'id_type'
                        ]
                        missing_fields = [field for field in required_fields if field not in csv_rows[0]]
                        if missing_fields:
                            return Response(
                                {'error': f'CSV missing required fields: {", ".join(missing_fields)}'},
                                status=status.HTTP_400_BAD_REQUEST
                            )
                    
                except ValueError as e:
                    return Response(
                        {'error': str(e)},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            else:
                # Build parameters dict from validated data for other operations
                parameters = {}
                for field in ['user_ids', 'attendance_ids', 'redemption_ids', 'points', 'reason', 'notes', 'action']:
                    if field in serializer.validated_data:
                        parameters[field] = serializer.validated_data[field]
            
            # Create bulk operation
            bulk_op = BulkOperationService.create_bulk_operation(
                operation_type=operation_type,
                parameters=parameters,
                submitted_by=request.user
            )
            
            response_serializer = BulkOperationSerializer(bulk_op)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            logger.error(f"Error creating bulk operation: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    
    @action(detail=True, methods=['post'])
    def execute(self, request, pk=None):
        """Execute a bulk operation"""
        try:
            bulk_op = BulkOperationService.execute_bulk_operation(pk)
            serializer = BulkOperationDetailSerializer(bulk_op)
            return Response(serializer.data)
        except BulkOperation.DoesNotExist:
            return Response(
                {'error': 'Bulk operation not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            logger.error(f"Error executing bulk operation: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel a bulk operation"""
        try:
            bulk_op = BulkOperationService.cancel_operation(pk)
            serializer = BulkOperationSerializer(bulk_op)
            return Response(serializer.data)
        except BulkOperation.DoesNotExist:
            return Response(
                {'error': 'Bulk operation not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except ValueError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['get'])
    def report(self, request, pk=None):
        """Get detailed report for a bulk operation"""
        try:
            report = BulkOperationService.get_operation_report(pk)
            serializer = BulkOperationReportSerializer(report)
            return Response(serializer.data)
        except BulkOperation.DoesNotExist:
            return Response(
                {'error': 'Bulk operation not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            logger.error(f"Error generating report: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['get'])
    def active_operations(self, request):
        """Get all active (pending or in-progress) bulk operations"""
        active = BulkOperation.objects.filter(
            status__in=['PENDING', 'IN_PROGRESS']
        ).order_by('-created_at')
        
        serializer = self.get_serializer(active, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def completed_operations(self, request):
        """Get all completed bulk operations"""
        days = int(request.query_params.get('days', 30))
        from django.utils import timezone
        from datetime import timedelta
        
        cutoff_date = timezone.now() - timedelta(days=days)
        completed = BulkOperation.objects.filter(
            status__in=['COMPLETED', 'FAILED', 'CANCELLED', 'PARTIAL'],
            completed_at__gte=cutoff_date
        ).order_by('-completed_at')
        
        serializer = self.get_serializer(completed, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get statistics about bulk operations"""
        total = BulkOperation.objects.count()
        pending = BulkOperation.objects.filter(status='PENDING').count()
        in_progress = BulkOperation.objects.filter(status='IN_PROGRESS').count()
        completed = BulkOperation.objects.filter(status='COMPLETED').count()
        failed = BulkOperation.objects.filter(status='FAILED').count()
        cancelled = BulkOperation.objects.filter(status='CANCELLED').count()
        partial = BulkOperation.objects.filter(status='PARTIAL').count()
        
        # Average success rate for completed operations
        completed_ops = BulkOperation.objects.filter(
            status__in=['COMPLETED', 'PARTIAL']
        )
        avg_success_rate = 0
        if completed_ops.exists():
            total_success_rate = sum(op.success_rate for op in completed_ops)
            avg_success_rate = total_success_rate / completed_ops.count()
        
        stats = {
            'total_operations': total,
            'pending': pending,
            'in_progress': in_progress,
            'completed': completed,
            'failed': failed,
            'cancelled': cancelled,
            'partial': partial,
            'average_success_rate': round(avg_success_rate, 2),
        }
        
        return Response(stats)
    
    @action(detail=True, methods=['get'])
    def task_status(self, request, pk=None):
        """Get the async task status for an operation"""
        try:
            from celery.result import AsyncResult
            
            operation = BulkOperation.objects.get(id=pk)
            
            if not operation.task_id:
                return Response({
                    'operation_id': operation.id,
                    'status': operation.status,
                    'message': 'No async task associated with this operation'
                })
            
            task = AsyncResult(operation.task_id)
            
            return Response({
                'operation_id': operation.id,
                'task_id': operation.task_id,
                'task_status': task.status,
                'operation_status': operation.status,
                'progress': {
                    'total': operation.total_items,
                    'processed': operation.processed_items,
                    'successful': operation.successful_items,
                    'failed': operation.failed_items,
                    'percentage': operation.progress_percentage
                },
                'result': task.result if task.status == 'SUCCESS' else None,
                'error': str(task.info) if task.status == 'FAILURE' else None
            })
        except BulkOperation.DoesNotExist:
            return Response(
                {'error': 'Bulk operation not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            logger.error(f"Error getting task status: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class BulkOperationLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing bulk operation logs
    Admins and Staff can access
    """
    permission_classes = [IsAuthenticated, IsAdminOrStaff]
    serializer_class = BulkOperationLogSerializer
    queryset = BulkOperationLog.objects.all()
    
    def get_queryset(self):
        """Filter logs by bulk operation"""
        queryset = super().get_queryset()
        
        bulk_operation_id = self.request.query_params.get('bulk_operation_id')
        result_filter = self.request.query_params.get('result')
        
        if bulk_operation_id:
            queryset = queryset.filter(bulk_operation_id=bulk_operation_id)
        if result_filter:
            queryset = queryset.filter(result=result_filter)
        
        return queryset.order_by('-processed_at')
    
    @action(detail=False, methods=['get'])
    def by_operation(self, request):
        """Get logs for a specific operation"""
        bulk_operation_id = request.query_params.get('bulk_operation_id')
        
        if not bulk_operation_id:
            return Response(
                {'error': 'bulk_operation_id parameter required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        logs = BulkOperationLog.objects.filter(
            bulk_operation_id=bulk_operation_id
        ).order_by('-processed_at')
        
        serializer = self.get_serializer(logs, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def failed_items(self, request):
        """Get all failed items from bulk operations"""
        bulk_operation_id = request.query_params.get('bulk_operation_id')
        
        logs = BulkOperationLog.objects.filter(result='FAILED')
        
        if bulk_operation_id:
            logs = logs.filter(bulk_operation_id=bulk_operation_id)
        
        logs = logs.order_by('-processed_at')
        serializer = self.get_serializer(logs, many=True)
        return Response(serializer.data)

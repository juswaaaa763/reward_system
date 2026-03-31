from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Sum, Q, Count
from django.utils import timezone
from django.http import HttpResponse
from django.core.cache import cache
from django_filters.rest_framework import DjangoFilterBackend

from .models import Item, Redemption
from .serializers import (
    ItemSerializer,
    ItemListSerializer,
    RedemptionSerializer,
    RedemptionCreateSerializer,
    RedemptionProcessSerializer,
    RedemptionStatsSerializer
)
from .permissions import IsAdminOrStaff, IsVerifiedCitizen, IsRedemptionOwner
from .renderers import PDFRenderer
from accounts.permissions import IsStaffOrAdmin, IsAdmin
from core.throttling import RedemptionThrottle, UserThrottle, BulkOperationThrottle


class ItemViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing reward items

    - Admin can perform all CRUD operations
    - Staff can view items
    - Verified citizens can only view active and available items
    """
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'is_active']
    search_fields = ['name', 'description']
    ordering_fields = ['points_cost', 'created_at', 'quantity_available']
    ordering = ['-created_at']

    def get_permissions(self):
        """
        Admin can create, update, delete
        Staff/Verified citizens can only list and retrieve
        """
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            permission_classes = [IsAuthenticated, IsAdmin]
        else:
            permission_classes = [IsAuthenticated]
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        """
        Use lightweight serializer for list view
        """
        if self.action == 'list':
            return ItemListSerializer
        return ItemSerializer

    def get_queryset(self):
        """
        Filter items based on user role
        - Admin/Staff see all items
        - Citizens see only active items
        """
        queryset = Item.objects.all()

        if self.request.user.role == 'CITIZEN':
            # Citizens only see active items
            queryset = queryset.filter(is_active=True)

            # Add filter for available items (optional query param)
            if self.request.query_params.get('available_only') == 'true':
                queryset = queryset.filter(quantity_available__gt=0)

        return queryset

    def perform_create(self, serializer):
        """
        Set the creator when creating an item
        """
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=['get'])
    def categories(self, request):
        """
        Get list of all available categories
        """
        from .models import ItemCategory
        categories = [
            {'value': choice[0], 'label': choice[1]}
            for choice in ItemCategory.choices
        ]
        return Response(categories)

    @action(detail=True, methods=['get'])
    def redemption_history(self, request, pk=None):
        """
        Get redemption history for a specific item
        Admin/Staff only
        """
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied'},
                status=status.HTTP_403_FORBIDDEN
            )

        item = self.get_object()
        redemptions = item.redemptions.all()
        serializer = RedemptionSerializer(redemptions, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """
        Get overall item statistics
        Admin/Staff only
        """
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied'},
                status=status.HTTP_403_FORBIDDEN
            )

        stats = {
            'total_items': Item.objects.count(),
            'active_items': Item.objects.filter(is_active=True).count(),
            'total_value': Item.objects.filter(is_active=True).aggregate(
                total=Sum('points_cost')
            )['total'] or 0,
            'low_stock_items': Item.objects.filter(
                is_active=True,
                quantity_available__lt=10,
                quantity_available__gt=0
            ).count(),
            'out_of_stock_items': Item.objects.filter(
                is_active=True,
                quantity_available=0
            ).count()
        }
        return Response(stats)


class RedemptionViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing redemptions

    - Citizens can create redemptions and view their own
    - Admin/Staff can view all and process redemptions
    """
    queryset = Redemption.objects.select_related('citizen', 'item', 'processed_by')
    serializer_class = RedemptionSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['status']
    ordering_fields = ['requested_at', 'processed_at']
    ordering = ['-requested_at']
    permission_classes = [IsAuthenticated]
    throttle_classes = [RedemptionThrottle]

    def get_serializer_class(self):
        """
        Use different serializer for creation
        """
        if self.action == 'create':
            return RedemptionCreateSerializer
        return RedemptionSerializer

    def get_queryset(self):
        """
        Filter redemptions based on user role
        - Admin/Staff see all redemptions
        - Citizens see only their own
        """
        queryset = Redemption.objects.select_related('citizen', 'item', 'processed_by')

        if self.request.user.role == 'CITIZEN':
            queryset = queryset.filter(citizen=self.request.user)

        return queryset

    def create(self, request, *args, **kwargs):
        """
        Create a redemption request
        Citizens only
        """
        if request.user.role != 'CITIZEN':
            return Response(
                {'error': 'Only citizens can redeem items'},
                status=status.HTTP_403_FORBIDDEN
            )

        if not request.user.is_verified:
            return Response(
                {'error': 'Only verified citizens can redeem items'},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)

        # Return full redemption details
        redemption = serializer.instance
        response_serializer = RedemptionSerializer(redemption)

        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=['post'])
    def process(self, request, pk=None):
        """
        Process a redemption (approve/reject/claim)
        Admin/Staff only
        """
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied'},
                status=status.HTTP_403_FORBIDDEN
            )

        redemption = self.get_object()
        serializer = RedemptionProcessSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        action_type = serializer.validated_data['action']
        notes = serializer.validated_data.get('notes', '')

        try:
            if action_type == 'approve':
                redemption.approve(processed_by=request.user, notes=notes)
                message = 'Redemption approved successfully'
            elif action_type == 'reject':
                redemption.reject(processed_by=request.user, notes=notes)
                message = 'Redemption rejected and points refunded'
            elif action_type == 'claim':
                redemption.mark_claimed(claimed_by=request.user, notes=notes)
                message = 'Redemption marked as claimed'
            else:
                return Response(
                    {'error': 'Invalid action'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            response_serializer = RedemptionSerializer(redemption)
            
            # Invalidate analytics cache after important operation
            cache.delete_pattern('analytics_*') if hasattr(cache, 'delete_pattern') else None
            
            return Response({
                'message': message,
                'redemption': response_serializer.data
            })

        except ValueError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """
        Cancel a pending redemption
        Citizens can cancel their own pending redemptions
        """
        redemption = self.get_object()

        # Check if user is the owner
        if redemption.citizen != request.user:
            return Response(
                {'error': 'You can only cancel your own redemptions'},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            redemption.cancel()
            response_serializer = RedemptionSerializer(redemption)
            return Response({
                'message': 'Redemption cancelled and points refunded',
                'redemption': response_serializer.data
            })
        except ValueError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=True, methods=['get'], renderer_classes=[PDFRenderer])
    def download_receipt(self, request, pk=None):
        """
        Download PDF receipt for approved or claimed redemption
        Citizens can download their own receipts
        Admin/Staff can download any receipt
        """
        redemption = self.get_object()

        # Check permissions - owner or staff
        if redemption.citizen != request.user and request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied'},
                status=status.HTTP_403_FORBIDDEN
            )

        # Receipt only available for approved or claimed redemptions
        if redemption.status not in ['APPROVED', 'CLAIMED']:
            return Response(
                {'error': 'Receipt is only available for approved or claimed redemptions'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            from .receipt_generator import generate_redemption_receipt

            # Generate PDF
            pdf_buffer, filename = generate_redemption_receipt(redemption)
            
            # Get bytes from buffer
            pdf_bytes = pdf_buffer.getvalue()

            # Return PDF using DRF Response with PDFRenderer
            # This handles content negotiation properly with Accept: application/pdf header
            response = Response(
                pdf_bytes,
                content_type='application/pdf',
                status=status.HTTP_200_OK
            )
            response['Content-Disposition'] = f'inline; filename="{filename}"'
            return response

        except Exception as e:
            return Response(
                {'error': f'Failed to generate receipt: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['post'], throttle_classes=[BulkOperationThrottle])
    def bulk_process(self, request):
        """
        Process multiple redemptions in bulk
        Admin/Staff only
        
        Request body:
        {
            "redemption_ids": [1, 2, 3, ...],
            "action": "approve" | "reject" | "claim",
            "notes": "optional notes for all items"
        }
        """
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied - Admin/Staff only'},
                status=status.HTTP_403_FORBIDDEN
            )

        redemption_ids = request.data.get('redemption_ids', [])
        action_type = request.data.get('action')
        notes = request.data.get('notes', '')

        # Validate input
        if not redemption_ids or not isinstance(redemption_ids, list):
            return Response(
                {'error': 'redemption_ids must be a non-empty list'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not action_type or action_type not in ['approve', 'reject', 'claim']:
            return Response(
                {'error': 'Invalid action. Must be approve, reject, or claim'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Get redemptions
        redemptions = Redemption.objects.filter(id__in=redemption_ids)

        if not redemptions.exists():
            return Response(
                {'error': 'No redemptions found'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Validate all redemptions are in correct status
        invalid_statuses = []
        for redemption in redemptions:
            if action_type == 'approve' and redemption.status != 'PENDING':
                invalid_statuses.append(f"Redemption #{redemption.id} is not in PENDING status")
            elif action_type == 'reject' and redemption.status != 'PENDING':
                invalid_statuses.append(f"Redemption #{redemption.id} is not in PENDING status")
            elif action_type == 'claim' and redemption.status not in ['APPROVED', 'CLAIMED']:
                invalid_statuses.append(f"Redemption #{redemption.id} cannot be claimed")

        if invalid_statuses:
            return Response(
                {
                    'error': 'Some redemptions cannot be processed',
                    'details': invalid_statuses
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Process all redemptions
        processed = []
        failed = []

        for redemption in redemptions:
            try:
                if action_type == 'approve':
                    redemption.approve(processed_by=request.user, notes=notes)
                elif action_type == 'reject':
                    redemption.reject(processed_by=request.user, notes=notes)
                elif action_type == 'claim':
                    redemption.mark_claimed(claimed_by=request.user, notes=notes)

                processed.append(RedemptionSerializer(redemption).data)
            except Exception as e:
                failed.append({
                    'id': redemption.id,
                    'error': str(e)
                })

        # Invalidate cache
        from django.core.cache import cache
        try:
            cache.delete_pattern('analytics_*')
        except:
            pass

        return Response({
            'message': f'{len(processed)} redemptions processed successfully',
            'action': action_type,
            'processed_count': len(processed),
            'failed_count': len(failed),
            'processed': processed,
            'failed': failed
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'])
    def my_redemptions(self, request):
        """
        Get current user's redemption history
        Citizens only
        """
        # Check authentication first
        if not request.user or not request.user.is_authenticated:
            return Response(
                {'error': 'Authentication required'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        # Check if user is a citizen
        user_role = getattr(request.user, 'role', 'CITIZEN')
        if user_role != 'CITIZEN':
            return Response(
                {'error': 'This endpoint is for citizens only'},
                status=status.HTTP_403_FORBIDDEN
            )

        redemptions = self.get_queryset().filter(citizen=request.user)

        # Optional status filter
        status_filter = request.query_params.get('status')
        if status_filter:
            redemptions = redemptions.filter(status=status_filter)

        serializer = self.get_serializer(redemptions, many=True)
        return Response({
            'results': serializer.data,
            'count': redemptions.count()
        })

    @action(detail=False, methods=['get'])
    def pending(self, request):
        """
        Get all pending redemptions
        Admin/Staff only
        """
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied'},
                status=status.HTTP_403_FORBIDDEN
            )

        redemptions = self.get_queryset().filter(status='PENDING')
        serializer = self.get_serializer(redemptions, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """
        Get redemption statistics
        Admin/Staff only
        """
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied'},
                status=status.HTTP_403_FORBIDDEN
            )

        queryset = Redemption.objects.all()

        stats = {
            'total_redemptions': queryset.count(),
            'pending_redemptions': queryset.filter(status='PENDING').count(),
            'approved_redemptions': queryset.filter(status='APPROVED').count(),
            'rejected_redemptions': queryset.filter(status='REJECTED').count(),
            'claimed_redemptions': queryset.filter(status='CLAIMED').count(),
            'total_points_redeemed': queryset.filter(
                status__in=['APPROVED', 'CLAIMED']
            ).aggregate(total=Sum('total_points'))['total'] or 0
        }

        serializer = RedemptionStatsSerializer(stats)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def verify_qr(self, request):
        """
        Verify redemption by QR code UUID
        Admin/Staff only - used at Municipal Hall for claiming items
        """
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied. Admin/Staff access required.'},
                status=status.HTTP_403_FORBIDDEN
            )

        uuid = request.data.get('uuid', '').strip()

        if not uuid:
            return Response(
                {'error': 'UUID is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Find redemption by UUID
            redemption = Redemption.objects.select_related(
                'citizen', 'item', 'processed_by'
            ).get(redemption_uuid=uuid)

            # Check if redemption is in valid state for claiming
            if redemption.status == 'CLAIMED':
                return Response(
                    {
                        'error': 'This redemption has already been claimed',
                        'claimed_at': redemption.claimed_at,
                        'claimed_by': redemption.processed_by.get_full_name() if redemption.processed_by else None
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            if redemption.status == 'REJECTED':
                return Response(
                    {'error': 'This redemption was rejected and cannot be claimed'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if redemption.status == 'CANCELLED':
                return Response(
                    {'error': 'This redemption was cancelled and cannot be claimed'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if redemption.status == 'PENDING':
                return Response(
                    {'error': 'This redemption is still pending approval. It must be approved before claiming.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Return redemption details for APPROVED redemptions
            serializer = RedemptionSerializer(redemption)
            return Response(serializer.data)

        except Redemption.DoesNotExist:
            return Response(
                {'error': 'Invalid QR code. Redemption not found.'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': f'Error verifying redemption: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['post'], throttle_classes=[BulkOperationThrottle])
    def bulk_approve(self, request):
        """
        Bulk approve multiple redemptions
        Admin/Staff only
        """
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied'},
                status=status.HTTP_403_FORBIDDEN
            )

        redemption_ids = request.data.get('redemption_ids', [])
        notes = request.data.get('notes', '')

        if not redemption_ids:
            return Response(
                {'error': 'Please provide redemption_ids'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Get pending redemptions from the provided IDs
        redemptions = Redemption.objects.filter(
            id__in=redemption_ids,
            status='PENDING'
        )

        if not redemptions.exists():
            return Response(
                {'error': 'No pending redemptions found with the provided IDs'},
                status=status.HTTP_404_NOT_FOUND
            )

        success_count = 0
        failed_count = 0
        errors = []

        for redemption in redemptions:
            try:
                redemption.approve(processed_by=request.user, notes=notes)
                success_count += 1
            except Exception as e:
                failed_count += 1
                errors.append({
                    'redemption_id': redemption.id,
                    'error': str(e)
                })

        return Response({
            'message': f'Bulk approval completed: {success_count} approved, {failed_count} failed',
            'success_count': success_count,
            'failed_count': failed_count,
            'errors': errors
        })

    @action(detail=False, methods=['post'], throttle_classes=[BulkOperationThrottle])
    def bulk_reject(self, request):
        """
        Bulk reject multiple redemptions
        Admin/Staff only
        """
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied'},
                status=status.HTTP_403_FORBIDDEN
            )

        redemption_ids = request.data.get('redemption_ids', [])
        notes = request.data.get('notes', '')

        if not redemption_ids:
            return Response(
                {'error': 'Please provide redemption_ids'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Get pending redemptions from the provided IDs
        redemptions = Redemption.objects.filter(
            id__in=redemption_ids,
            status='PENDING'
        )

        if not redemptions.exists():
            return Response(
                {'error': 'No pending redemptions found with the provided IDs'},
                status=status.HTTP_404_NOT_FOUND
            )

        success_count = 0
        failed_count = 0
        errors = []

        for redemption in redemptions:
            try:
                redemption.reject(processed_by=request.user, notes=notes)
                success_count += 1
            except Exception as e:
                failed_count += 1
                errors.append({
                    'redemption_id': redemption.id,
                    'error': str(e)
                })

        return Response({
            'message': f'Bulk rejection completed: {success_count} rejected, {failed_count} failed',
            'success_count': success_count,
            'failed_count': failed_count,
            'errors': errors
        })

from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db import IntegrityError
from .models import Event, EventAttendance
from .serializers import EventSerializer, EventListSerializer, EventTotalPointsSerializer, EventAttendanceSerializer, ScanSubmissionSerializer, MyAttendanceSerializer
from accounts.permissions import IsAdminOrStaff, IsVerifiedCitizen, IsAdmin
from core.qr_utils import generate_qr_code, validate_qr_scan
from core.throttling import ScanThrottle, UserThrottle

class EventListCreateView(generics.ListCreateAPIView):
    queryset = Event.objects.all()
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return EventSerializer
        return EventListSerializer
    
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdminOrStaff()]
        return [permissions.IsAuthenticated()]
    
    def get_queryset(self):
        queryset = Event.objects.all()
        
        # Filter by created_by user if requested (for staff to see their own events)
        created_by_filter = self.request.query_params.get('created_by', None)
        if created_by_filter == 'current':
            queryset = queryset.filter(created_by=self.request.user)
        
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            now = timezone.now()
            if status_filter == 'UPCOMING':
                queryset = queryset.filter(event_date__gte=now.date())
            elif status_filter == 'PAST':
                queryset = queryset.filter(event_date__lt=now.date())
            elif status_filter == 'ACTIVE':
                queryset = queryset.filter(is_active=True)
        is_active = self.request.query_params.get('is_active', None)
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
        return queryset
    
    def perform_create(self, serializer):
        event = serializer.save(created_by=self.request.user)
        
        # AUTO-GENERATE QR CODE
        try:
            qr_file = generate_qr_code(event)
            event.qr_code.save(qr_file.name, qr_file, save=True)
        except Exception as e:
            # Log error but don't fail event creation
            print(f"Warning: Failed to auto-generate QR code: {str(e)}")
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        
        # Return updated event data with QR code URL
        event = serializer.instance
        response_serializer = EventSerializer(event, context={'request': request})
        
        return Response({
            'message': 'Event created successfully with QR code',
            'event': response_serializer.data
        }, status=status.HTTP_201_CREATED, headers=headers)

class EventTotalPointsView(generics.ListAPIView):
    """
    Returns a list of all events with total distributed points,
    total verified participants, and average points awarded.
    """
    serializer_class = EventTotalPointsSerializer

    def get_queryset(self):
        # You can filter here if needed (e.g., only past or active events)
        return Event.objects.all().prefetch_related('attendances')

class EventDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Event.objects.all()
    serializer_class = EventSerializer
    
    def get_permissions(self):
        if self.request.method == 'GET':
            return [permissions.IsAuthenticated()]
        # Allow ADMIN users and STAFF users who created the event to update/delete
        return [IsAdminOrStaff()]
    
    def get_object(self):
        obj = super().get_object()
        # Check if user is admin or created the event
        if self.request.method != 'GET':
            if not (self.request.user.is_superuser or self.request.user.role == 'ADMIN'):
                # Staff users can only edit their own events
                if obj.created_by != self.request.user:
                    from rest_framework.exceptions import PermissionDenied
                    raise PermissionDenied("You can only edit events you created.")
        return obj

class GenerateQRCodeView(APIView):
    permission_classes = [IsAdmin]
    
    def post(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        
        # Check if regenerate flag is set
        regenerate = request.data.get('regenerate', False)
        
        if event.qr_code and not regenerate:
            return Response({
                'message': 'QR code already exists. Use "regenerate": true to create a new one.',
                'qr_code_url': request.build_absolute_uri(event.qr_code.url),
                'event': EventSerializer(event, context={'request': request}).data
            }, status=status.HTTP_200_OK)
        
        try:
            # Delete old QR code if regenerating
            if event.qr_code and regenerate:
                old_qr = event.qr_code
                event.qr_code = None
                event.save()
                old_qr.delete(save=False)
            
            # Generate new QR code
            qr_file = generate_qr_code(event)
            event.qr_code.save(qr_file.name, qr_file, save=True)
            
            action = 'regenerated' if regenerate else 'generated'
            return Response({
                'message': f'QR code {action} successfully',
                'qr_code_url': request.build_absolute_uri(event.qr_code.url),
                'event': EventSerializer(event, context={'request': request}).data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({
                'error': f'Failed to generate QR code: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class ScanQRCodeView(APIView):
    permission_classes = [IsVerifiedCitizen]
    throttle_classes = [ScanThrottle]
    
    def post(self, request):
        serializer = ScanSubmissionSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({'error': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        
        qr_data = serializer.validated_data['qr_data']
        latitude = serializer.validated_data.get('latitude')
        longitude = serializer.validated_data.get('longitude')
        device_info = serializer.validated_data.get('device_info', {})
        event_id = qr_data.get('event_id')
        
        try:
            event = Event.objects.get(id=event_id)
        except Event.DoesNotExist:
            return Response({'error': 'Event not found'}, status=status.HTTP_404_NOT_FOUND)
        
        is_valid, error_message = validate_qr_scan(qr_data, event)
        if not is_valid:
            return Response({'error': error_message}, status=status.HTTP_400_BAD_REQUEST)
        
        existing_attendance = EventAttendance.objects.filter(citizen=request.user, event=event).first()
        if existing_attendance:
            return Response({
                'error': 'You have already scanned this event',
                'attendance': MyAttendanceSerializer(existing_attendance).data
            }, status=status.HTTP_400_BAD_REQUEST)
        
        scan_data = {
            'latitude': float(latitude) if latitude else None,
            'longitude': float(longitude) if longitude else None,
            'device_info': device_info,
            'scanned_at': timezone.now().isoformat()
        }
        
        try:
            attendance = EventAttendance.objects.create(
                citizen=request.user,
                event=event,
                scan_data=scan_data,
                verification_status='PENDING'
            )
            attendance.approve_and_award_points()
            return Response({
                'message': 'Scan successful! Points awarded.',
                'points_awarded': attendance.points_awarded,
                'new_balance': request.user.points_balance,
                'attendance': MyAttendanceSerializer(attendance).data
            }, status=status.HTTP_201_CREATED)
        except IntegrityError:
            return Response({'error': 'Duplicate scan detected'}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'error': f'Failed to process scan: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class MyAttendanceView(generics.ListAPIView):
    serializer_class = MyAttendanceSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return EventAttendance.objects.filter(citizen=self.request.user).select_related('event')

class EventAttendanceListView(generics.ListAPIView):
    serializer_class = EventAttendanceSerializer
    permission_classes = [IsAdminOrStaff]
    
    def get_queryset(self):
        event_id = self.kwargs.get('pk')
        return EventAttendance.objects.filter(event_id=event_id).select_related('citizen', 'event', 'verified_by')



class EventStatsView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        total_scans = event.attendances.count()
        verified_scans = event.attendances.filter(is_verified=True).count()
        pending_scans = event.attendances.filter(verification_status='PENDING').count()
        rejected_scans = event.attendances.filter(verification_status='REJECTED').count()
        total_points_awarded = sum(a.points_awarded for a in event.attendances.filter(is_verified=True))

        return Response({
            'event': EventSerializer(event, context={'request': request}).data,
            'statistics': {
                'total_scans': total_scans,
                'verified_scans': verified_scans,
                'pending_scans': pending_scans,
                'rejected_scans': rejected_scans,
                'total_points_awarded': total_points_awarded
            }
        })


class AnalyticsView(APIView):
    """
    Comprehensive analytics endpoint for admin dashboard.
    Uses CachedAnalyticsService for improved performance (1-hour TTL caching).
    Delegates to centralized AnalyticsService to avoid duplication with core.analytics_view.
    Supports optional filtering by date range via query parameters:
    - start_date: YYYY-MM-DD format (default: 180 days ago)
    - end_date: YYYY-MM-DD format (default: today)
    """
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        from core.cached_analytics import cached_analytics_service
        
        start_date_str = request.query_params.get('start_date')
        end_date_str = request.query_params.get('end_date')
        
        analytics_data = cached_analytics_service.get_complete_analytics(start_date_str, end_date_str)
        return Response(analytics_data)
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from core.throttling import NotificationThrottle

from .models import FCMToken, Notification, NotificationPreference
from .serializers import (
    FCMTokenSerializer,
    NotificationSerializer,
    NotificationPreferenceSerializer,
    SendNotificationSerializer
)
from .utils import send_notification_to_users, send_general_announcement


class FCMTokenViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing FCM tokens
    """
    serializer_class = FCMTokenSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [NotificationThrottle]

    def get_queryset(self):
        """
        Users can only see their own tokens
        """
        return FCMToken.objects.filter(user=self.request.user)

    @action(detail=False, methods=['post'])
    def register(self, request):
        """
        Register or update FCM token for the current user
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token_obj = serializer.save()

        return Response({
            'message': 'Token registered successfully',
            'token': FCMTokenSerializer(token_obj).data
        }, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'])
    def unregister(self, request):
        """
        Unregister (deactivate) FCM token
        """
        token = request.data.get('token')

        if not token:
            return Response(
                {'error': 'Token is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        updated = FCMToken.objects.filter(
            user=request.user,
            token=token
        ).update(is_active=False)

        if updated:
            return Response({'message': 'Token unregistered successfully'})
        else:
            return Response(
                {'error': 'Token not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing notifications
    """
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [NotificationThrottle]

    def get_queryset(self):
        """
        Users see only their notifications
        """
        return Notification.objects.filter(user=self.request.user)

    @action(detail=False, methods=['get'])
    def unread(self, request):
        """
        Get unread notifications
        """
        notifications = self.get_queryset().filter(is_read=False)
        serializer = self.get_serializer(notifications, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        """
        Get count of unread notifications
        """
        count = self.get_queryset().filter(is_read=False).count()
        return Response({'count': count})

    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """
        Mark a notification as read
        """
        notification = self.get_object()
        notification.mark_as_read()

        return Response({
            'message': 'Notification marked as read',
            'notification': self.get_serializer(notification).data
        })

    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        """
        Mark all notifications as read
        """
        from django.utils import timezone

        updated = self.get_queryset().filter(is_read=False).update(
            is_read=True,
            read_at=timezone.now()
        )

        return Response({
            'message': f'{updated} notifications marked as read',
            'count': updated
        })

    @action(detail=False, methods=['delete'])
    def clear_all(self, request):
        """
        Delete all notifications for the user
        """
        deleted, _ = self.get_queryset().delete()

        return Response({
            'message': f'{deleted} notifications deleted',
            'count': deleted
        })

    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
    def send_custom(self, request):
        """
        Send custom notification (Admin only)
        """
        if request.user.role not in ['ADMIN', 'STAFF']:
            return Response(
                {'error': 'Permission denied'},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = SendNotificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        title = data['title']
        body = data['body']
        screen = data.get('screen', '')
        screen_params = data.get('screen_params', {})
        notification_data = data.get('data', {})

        # Determine recipients
        from accounts.models import User

        if data.get('user_ids'):
            users = User.objects.filter(id__in=data['user_ids'])
        elif data.get('role'):
            users = User.objects.filter(role=data['role'])
        else:
            users = User.objects.filter(is_active=True)

        # Send notifications
        notifications = send_notification_to_users(
            users=users,
            notification_type='GENERAL',
            title=title,
            body=body,
            screen=screen,
            screen_params=screen_params,
            data=notification_data
        )

        return Response({
            'message': f'Notification sent to {len(notifications)} users',
            'count': len(notifications)
        })


class NotificationPreferenceViewSet(viewsets.ViewSet):
    """
    ViewSet for managing notification preferences
    """
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'])
    def my_preferences(self, request):
        """
        Get current user's notification preferences
        """
        prefs, created = NotificationPreference.objects.get_or_create(
            user=request.user
        )
        serializer = NotificationPreferenceSerializer(prefs)
        return Response(serializer.data)

    @action(detail=False, methods=['put', 'patch'])
    def update_preferences(self, request):
        """
        Update notification preferences
        """
        prefs, created = NotificationPreference.objects.get_or_create(
            user=request.user
        )

        serializer = NotificationPreferenceSerializer(
            prefs,
            data=request.data,
            partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({
            'message': 'Preferences updated successfully',
            'preferences': serializer.data
        })

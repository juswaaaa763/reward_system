from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import render
from django.views import View
from django.db.models import Count, Q
from django.utils import timezone
from datetime import timedelta
from .models import Achievement, UserAchievement, UserStreak, LeaderboardEntry
from .serializers import (
    AchievementSerializer,
    UserAchievementSerializer,
    AchievementProgressSerializer,
    UserStreakSerializer,
    LeaderboardUserSerializer
)
from accounts.models import User
from events.models import EventAttendance


class AchievementViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing achievements
    """
    queryset = Achievement.objects.filter(is_active=True)
    serializer_class = AchievementSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Filter out secret achievements that haven't been unlocked yet"""
        user = self.request.user
        queryset = super().get_queryset()

        # If user is not admin/staff, hide secret achievements they haven't unlocked
        if user.role == 'CITIZEN':
            unlocked_achievement_ids = UserAchievement.objects.filter(
                user=user
            ).values_list('achievement_id', flat=True)

            queryset = queryset.filter(
                Q(is_secret=False) | Q(id__in=unlocked_achievement_ids)
            )

        return queryset.order_by('display_order', 'tier', 'criteria_value')

    @action(detail=False, methods=['get'])
    def my_achievements(self, request):
        """Get current user's unlocked achievements"""
        user_achievements = UserAchievement.objects.filter(
            user=request.user
        ).select_related('achievement')

        serializer = UserAchievementSerializer(user_achievements, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def my_progress(self, request):
        """Get current user's progress on all achievements"""
        user = request.user
        achievements = Achievement.objects.filter(is_active=True)

        # Get unlocked achievements
        unlocked_achievements = UserAchievement.objects.filter(
            user=user
        ).values_list('achievement_id', 'unlocked_at')
        unlocked_dict = dict(unlocked_achievements)

        progress_list = []
        for achievement in achievements:
            # Skip secret achievements that aren't unlocked
            if achievement.is_secret and achievement.id not in unlocked_dict:
                continue

            current, target, percentage = achievement.get_progress_for_user(user)

            progress_list.append({
                'achievement': AchievementSerializer(achievement).data,
                'current_value': current,
                'target_value': target,
                'percentage': percentage,
                'is_unlocked': achievement.id in unlocked_dict,
                'unlocked_at': unlocked_dict.get(achievement.id)
            })

        serializer = AchievementProgressSerializer(progress_list, many=True)
        return Response(serializer.data)


class LeaderboardAPIView(APIView):
    """
    API view for leaderboards
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        """Get leaderboard data"""
        leaderboard_type = request.query_params.get('type', 'points_all_time')
        period = request.query_params.get('period', 'all_time')  # all_time, monthly, weekly
        limit = int(request.query_params.get('limit', 10))

        # Determine time range based on period
        if period == 'weekly':
            start_date = timezone.now().date() - timedelta(days=7)
        elif period == 'monthly':
            start_date = timezone.now().date() - timedelta(days=30)
        else:
            start_date = None

        # Get leaderboard based on type
        if leaderboard_type == 'points':
            leaderboard_data = self._get_points_leaderboard(start_date, limit, request.user)
        elif leaderboard_type == 'events':
            leaderboard_data = self._get_events_leaderboard(start_date, limit, request.user)
        else:
            return Response(
                {'error': 'Invalid leaderboard type. Use "points" or "events"'},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response({
            'type': leaderboard_type,
            'period': period,
            'leaderboard': leaderboard_data['leaderboard'],
            'user_rank': leaderboard_data['user_rank']
        })

    def _get_points_leaderboard(self, start_date, limit, current_user):
        """Get leaderboard by points"""
        # For now, we'll use all-time points (points_balance)
        # In a production system, you'd track points earned in time periods separately

        users = User.objects.filter(
            role='CITIZEN',
            is_active=True,
            verification_status='VERIFIED'
        ).order_by('-points_balance')[:limit]

        leaderboard = []
        user_rank = None

        for idx, user in enumerate(users, start=1):
            entry = {
                'rank': idx,
                'user_id': user.id,
                'email': user.email,
                'full_name': user.get_full_name(),
                'value': user.points_balance,
                'is_current_user': user.id == current_user.id
            }
            leaderboard.append(entry)

            if user.id == current_user.id:
                user_rank = idx

        # If current user not in top N, find their rank
        if user_rank is None and current_user.role == 'CITIZEN':
            higher_users = User.objects.filter(
                role='CITIZEN',
                is_active=True,
                verification_status='VERIFIED',
                points_balance__gt=current_user.points_balance
            ).count()
            user_rank = higher_users + 1

        return {
            'leaderboard': leaderboard,
            'user_rank': user_rank
        }

    def _get_events_leaderboard(self, start_date, limit, current_user):
        """Get leaderboard by event attendance"""
        # Build query filter
        attendance_filter = Q(status='CONFIRMED')
        if start_date:
            attendance_filter &= Q(event__start_datetime__date__gte=start_date)

        # Get users with event count
        users_with_events = User.objects.filter(
            role='CITIZEN',
            is_active=True,
            verification_status='VERIFIED'
        ).annotate(
            event_count=Count('event_attendances', filter=attendance_filter)
        ).filter(event_count__gt=0).order_by('-event_count')[:limit]

        leaderboard = []
        user_rank = None

        for idx, user in enumerate(users_with_events, start=1):
            entry = {
                'rank': idx,
                'user_id': user.id,
                'email': user.email,
                'full_name': user.get_full_name(),
                'value': user.event_count,
                'is_current_user': user.id == current_user.id
            }
            leaderboard.append(entry)

            if user.id == current_user.id:
                user_rank = idx

        # If current user not in top N, find their rank
        if user_rank is None and current_user.role == 'CITIZEN':
            current_user_events = EventAttendance.objects.filter(
                user=current_user,
                status='CONFIRMED'
            )
            if start_date:
                current_user_events = current_user_events.filter(
                    event__start_datetime__date__gte=start_date
                )
            current_user_count = current_user_events.count()

            # Count how many users have more events
            higher_users = User.objects.filter(
                role='CITIZEN',
                is_active=True,
                verification_status='VERIFIED'
            ).annotate(
                event_count=Count('event_attendances', filter=attendance_filter)
            ).filter(event_count__gt=current_user_count).count()

            user_rank = higher_users + 1 if current_user_count > 0 else None

        return {
            'leaderboard': leaderboard,
            'user_rank': user_rank
        }


class UserStreakAPIView(APIView):
    """
    API view for user streaks
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        """Get current user's streak"""
        try:
            streak = UserStreak.objects.get(user=request.user)
            serializer = UserStreakSerializer(streak)
            return Response(serializer.data)
        except UserStreak.DoesNotExist:
            return Response({
                'current_streak': 0,
                'longest_streak': 0,
                'last_event_date': None
            })


# Web Views
class CitizenLeaderboardView(View):
    """Web page view for citizen leaderboard"""
    def get(self, request):
        return render(request, 'citizen/leaderboard.html')

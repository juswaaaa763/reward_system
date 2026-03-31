from rest_framework import serializers
from .models import Achievement, UserAchievement, UserStreak, LeaderboardEntry
from accounts.serializers import UserListSerializer


class AchievementSerializer(serializers.ModelSerializer):
    """Serializer for Achievement model"""

    class Meta:
        model = Achievement
        fields = [
            'id', 'name', 'description', 'icon', 'tier',
            'criteria_type', 'criteria_value', 'points_reward',
            'is_active', 'is_secret', 'display_order',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class UserAchievementSerializer(serializers.ModelSerializer):
    """Serializer for UserAchievement model"""
    achievement = AchievementSerializer(read_only=True)
    user = UserListSerializer(read_only=True)

    class Meta:
        model = UserAchievement
        fields = ['id', 'user', 'achievement', 'unlocked_at', 'notified']
        read_only_fields = ['unlocked_at']


class AchievementProgressSerializer(serializers.Serializer):
    """Serializer for achievement progress"""
    achievement = AchievementSerializer()
    current_value = serializers.IntegerField()
    target_value = serializers.IntegerField()
    percentage = serializers.IntegerField()
    is_unlocked = serializers.BooleanField()
    unlocked_at = serializers.DateTimeField(allow_null=True)


class UserStreakSerializer(serializers.ModelSerializer):
    """Serializer for UserStreak model"""
    user = UserListSerializer(read_only=True)

    class Meta:
        model = UserStreak
        fields = ['id', 'user', 'current_streak', 'longest_streak', 'last_event_date', 'updated_at']
        read_only_fields = ['updated_at']


class LeaderboardEntrySerializer(serializers.ModelSerializer):
    """Serializer for LeaderboardEntry model"""
    user = UserListSerializer(read_only=True)

    class Meta:
        model = LeaderboardEntry
        fields = [
            'id', 'user', 'leaderboard_type', 'rank', 'value',
            'period_start', 'period_end', 'updated_at'
        ]
        read_only_fields = ['updated_at']


class LeaderboardUserSerializer(serializers.Serializer):
    """Serializer for leaderboard user data (calculated in real-time)"""
    rank = serializers.IntegerField()
    user_id = serializers.IntegerField()
    email = serializers.EmailField()
    full_name = serializers.CharField()
    value = serializers.IntegerField()
    is_current_user = serializers.BooleanField(default=False)

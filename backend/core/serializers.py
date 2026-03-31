from rest_framework import serializers


class PublicStatisticsSerializer(serializers.Serializer):
    """
    Serializer for public landing page statistics.
    Does not require authentication.
    """
    active_events = serializers.IntegerField()
    registered_citizens = serializers.IntegerField()
    total_points_distributed = serializers.IntegerField()

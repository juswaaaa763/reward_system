from rest_framework import serializers
from .models import Item, Redemption


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializer for Item model
    """
    created_by_email = serializers.EmailField(source='created_by.email', read_only=True)
    is_available = serializers.BooleanField(read_only=True)
    total_redeemed = serializers.IntegerField(read_only=True)
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Item
        fields = [
            'id',
            'item_uuid',
            'name',
            'description',
            'category',
            'points_cost',
            'quantity_available',
            'image',
            'image_url',
            'is_active',
            'terms_conditions',
            'is_available',
            'total_redeemed',
            'created_by',
            'created_by_email',
            'created_at',
            'updated_at'
        ]
        read_only_fields = ['id', 'item_uuid', 'created_by', 'created_at', 'updated_at']

    def get_image_url(self, obj):
        if obj.image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.image.url)
        return None

    def validate_points_cost(self, value):
        if value < 1:
            raise serializers.ValidationError("Points cost must be at least 1")
        return value

    def validate_quantity_available(self, value):
        if value < 0:
            raise serializers.ValidationError("Quantity cannot be negative")
        return value


class ItemListSerializer(serializers.ModelSerializer):
    """
    Lightweight serializer for listing items
    """
    is_available = serializers.BooleanField(read_only=True)
    image_url = serializers.SerializerMethodField()
    partner_name = serializers.CharField(source='created_by.first_name', read_only=True)
    redemption_count = serializers.SerializerMethodField()

    class Meta:
        model = Item
        fields = [
            'id',
            'item_uuid',
            'name',
            'description',
            'category',
            'points_cost',
            'quantity_available',
            'image',
            'image_url',
            'partner_name',
            'redemption_count',
            'is_active',
            'is_available',
            'created_at'
        ]

    def get_image_url(self, obj):
        if obj.image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.image.url)
        return None

    def get_redemption_count(self, obj):
        from .models import Redemption
        return Redemption.objects.filter(item=obj, status__in=['APPROVED', 'CLAIMED']).count()


class RedemptionSerializer(serializers.ModelSerializer):
    """
    Serializer for Redemption model
    """
    citizen_email = serializers.EmailField(source='citizen.email', read_only=True)
    citizen_name = serializers.SerializerMethodField()
    item_name = serializers.CharField(source='item.name', read_only=True)
    item_category = serializers.CharField(source='item.category', read_only=True)
    item_image = serializers.ImageField(source='item.image', read_only=True)
    processed_by_email = serializers.EmailField(source='processed_by.email', read_only=True)
    receipt_url = serializers.SerializerMethodField()
    has_receipt = serializers.SerializerMethodField()

    class Meta:
        model = Redemption
        fields = [
            'id',
            'redemption_uuid',
            'citizen',
            'citizen_email',
            'citizen_name',
            'item',
            'item_name',
            'item_category',
            'item_image',
            'quantity',
            'total_points',
            'status',
            'processed_by',
            'processed_by_email',
            'processed_at',
            'processing_notes',
            'claimed_at',
            'claimed_notes',
            'requested_at',
            'updated_at',
            'receipt_url',
            'has_receipt'
        ]
        read_only_fields = [
            'id',
            'redemption_uuid',
            'citizen',
            'total_points',
            'status',
            'processed_by',
            'processed_at',
            'processing_notes',
            'claimed_at',
            'claimed_notes',
            'requested_at',
            'updated_at'
        ]

    def get_citizen_name(self, obj):
        return f"{obj.citizen.first_name} {obj.citizen.last_name}"

    def get_has_receipt(self, obj):
        """Check if receipt is available for this redemption"""
        return obj.status in ['APPROVED', 'CLAIMED']

    def get_receipt_url(self, obj):
        """Generate receipt download URL if available"""
        if obj.status in ['APPROVED', 'CLAIMED']:
            request = self.context.get('request')
            if request:
                from django.urls import reverse
                try:
                    path = reverse('redemption-download-receipt', kwargs={'pk': obj.id})
                    return request.build_absolute_uri(path)
                except Exception:
                    # Fallback if URL name doesn't exist
                    return f"/api/redemptions/{obj.id}/download_receipt/"
        return None

    def validate_quantity(self, value):
        if value < 1:
            raise serializers.ValidationError("Quantity must be at least 1")
        return value

    def validate(self, data):
        """
        Validate redemption request
        """
        item = data.get('item')
        quantity = data.get('quantity', 1)

        # Check if item is active
        if not item.is_active:
            raise serializers.ValidationError({
                'item': 'This item is not available for redemption'
            })

        # Check stock availability
        if item.quantity_available < quantity:
            raise serializers.ValidationError({
                'quantity': f'Only {item.quantity_available} units available'
            })

        # Check if citizen has enough points (will be checked in view as well)
        request = self.context.get('request')
        if request and request.user:
            total_cost = item.points_cost * quantity
            if request.user.points_balance < total_cost:
                raise serializers.ValidationError({
                    'points': f'Insufficient points. You need {total_cost} points but have {request.user.points_balance}'
                })

        return data


class RedemptionCreateSerializer(serializers.ModelSerializer):
    """
    Serializer for creating redemption requests
    """
    class Meta:
        model = Redemption
        fields = ['item', 'quantity']

    def validate_quantity(self, value):
        if value < 1:
            raise serializers.ValidationError("Quantity must be at least 1")
        return value

    def create(self, validated_data):
        """
        Create redemption and deduct points from citizen
        """
        from django.db import transaction

        request = self.context.get('request')
        citizen = request.user
        item = validated_data['item']
        quantity = validated_data.get('quantity', 1)
        total_points = item.points_cost * quantity

        # Double-check availability and points
        if not item.is_available:
            raise serializers.ValidationError("Item is not available")

        if item.quantity_available < quantity:
            raise serializers.ValidationError(f"Only {item.quantity_available} units available")

        if citizen.points_balance < total_points:
            raise serializers.ValidationError(
                f"Insufficient points. Need {total_points}, have {citizen.points_balance}"
            )

        # Create redemption and deduct points in a transaction
        with transaction.atomic():
            # Deduct points immediately (pending approval)
            citizen.points_balance -= total_points
            citizen.save()

            # Create redemption
            redemption = Redemption.objects.create(
                citizen=citizen,
                item=item,
                quantity=quantity,
                total_points=total_points,
                status='PENDING'
            )

        return redemption


class RedemptionProcessSerializer(serializers.Serializer):
    """
    Serializer for processing (approve/reject) redemptions
    """
    action = serializers.ChoiceField(choices=['approve', 'reject', 'claim'])
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate_action(self, value):
        if value not in ['approve', 'reject', 'claim']:
            raise serializers.ValidationError("Invalid action")
        return value


class RedemptionStatsSerializer(serializers.Serializer):
    """
    Serializer for redemption statistics
    """
    total_redemptions = serializers.IntegerField()
    pending_redemptions = serializers.IntegerField()
    approved_redemptions = serializers.IntegerField()
    rejected_redemptions = serializers.IntegerField()
    claimed_redemptions = serializers.IntegerField()
    total_points_redeemed = serializers.IntegerField()

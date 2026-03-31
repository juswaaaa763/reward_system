from django.db import models
from django.core.validators import MinValueValidator
from accounts.models import User
import uuid


class ItemCategory(models.TextChoices):
    FOOD = 'FOOD', 'Food & Beverages'
    MERCHANDISE = 'MERCHANDISE', 'Merchandise'
    VOUCHER = 'VOUCHER', 'Voucher'
    SERVICES = 'SERVICES', 'Services'
    OTHER = 'OTHER', 'Other'


class Item(models.Model):
    """
    Rewards items that citizens can redeem with their points
    """
    item_uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(
        max_length=20,
        choices=ItemCategory.choices,
        default=ItemCategory.OTHER
    )
    points_cost = models.IntegerField(
        validators=[MinValueValidator(1)],
        help_text="Points required to redeem this item"
    )
    quantity_available = models.IntegerField(
        validators=[MinValueValidator(0)],
        help_text="Available stock quantity"
    )
    image = models.ImageField(
        upload_to='rewards_items/',
        null=True,
        blank=True,
        help_text="Item image"
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Whether this item is available for redemption"
    )
    terms_conditions = models.TextField(
        blank=True,
        help_text="Terms and conditions for redemption"
    )

    # Metadata
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_items'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_active', 'category']),
            models.Index(fields=['points_cost']),
        ]

    def __str__(self):
        return f"{self.name} ({self.points_cost} points)"

    @property
    def is_available(self):
        """Check if item is available for redemption"""
        return self.is_active and self.quantity_available > 0

    @property
    def total_redeemed(self):
        """Total number of times this item has been redeemed"""
        return self.redemptions.filter(status='APPROVED').count()


class RedemptionStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    APPROVED = 'APPROVED', 'Approved'
    REJECTED = 'REJECTED', 'Rejected'
    CLAIMED = 'CLAIMED', 'Claimed'
    CANCELLED = 'CANCELLED', 'Cancelled'


class Redemption(models.Model):
    """
    Tracks citizen redemptions of reward items
    """
    redemption_uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    citizen = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='redemptions',
        limit_choices_to={'role': 'CITIZEN'}
    )
    item = models.ForeignKey(
        Item,
        on_delete=models.CASCADE,
        related_name='redemptions'
    )
    quantity = models.IntegerField(
        validators=[MinValueValidator(1)],
        default=1
    )
    total_points = models.IntegerField(
        help_text="Total points deducted for this redemption"
    )
    status = models.CharField(
        max_length=20,
        choices=RedemptionStatus.choices,
        default=RedemptionStatus.PENDING
    )

    # Approval/Rejection
    processed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='processed_redemptions'
    )
    processed_at = models.DateTimeField(null=True, blank=True)
    processing_notes = models.TextField(blank=True)

    # Claiming
    claimed_at = models.DateTimeField(null=True, blank=True)
    claimed_notes = models.TextField(blank=True)

    # Timestamps
    requested_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-requested_at']
        indexes = [
            models.Index(fields=['citizen', 'status']),
            models.Index(fields=['status', 'requested_at']),
        ]

    def __str__(self):
        return f"{self.citizen.email} - {self.item.name} ({self.status})"

    def approve(self, processed_by, notes=''):
        """
        Approve the redemption request
        """
        from django.utils import timezone
        from django.db import transaction

        if self.status != RedemptionStatus.PENDING:
            raise ValueError("Only pending redemptions can be approved")

        with transaction.atomic():
            # Update redemption status
            self.status = RedemptionStatus.APPROVED
            self.processed_by = processed_by
            self.processed_at = timezone.now()
            self.processing_notes = notes
            self.save()

            # Deduct item quantity
            self.item.quantity_available -= self.quantity
            self.item.save()

    def reject(self, processed_by, notes=''):
        """
        Reject the redemption request and refund points
        """
        from django.utils import timezone
        from django.db import transaction

        if self.status != RedemptionStatus.PENDING:
            raise ValueError("Only pending redemptions can be rejected")

        with transaction.atomic():
            # Update redemption status
            self.status = RedemptionStatus.REJECTED
            self.processed_by = processed_by
            self.processed_at = timezone.now()
            self.processing_notes = notes
            self.save()

            # Refund points to citizen
            self.citizen.points_balance += self.total_points
            self.citizen.save()

    def mark_claimed(self, claimed_by, notes=''):
        """
        Mark redemption as claimed by citizen
        """
        from django.utils import timezone

        if self.status != RedemptionStatus.APPROVED:
            raise ValueError("Only approved redemptions can be marked as claimed")

        self.status = RedemptionStatus.CLAIMED
        self.claimed_at = timezone.now()
        self.claimed_notes = notes
        self.processed_by = claimed_by
        self.save()

    def cancel(self):
        """
        Cancel the redemption and refund points (only if pending)
        """
        from django.db import transaction

        if self.status != RedemptionStatus.PENDING:
            raise ValueError("Only pending redemptions can be cancelled")

        with transaction.atomic():
            self.status = RedemptionStatus.CANCELLED
            self.save()

            # Refund points to citizen
            self.citizen.points_balance += self.total_points
            self.citizen.save()

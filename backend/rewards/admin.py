from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Count, Sum, Q
from .models import Item, Redemption


# Custom Filters
class StockStatusFilter(admin.SimpleListFilter):
    title = 'Stock Status'
    parameter_name = 'stock_status'
    
    def lookups(self, request, model_admin):
        return [
            ('in_stock', 'In Stock'),
            ('low', 'Low Stock'),
            ('out', 'Out of Stock'),
        ]
    
    def queryset(self, request, queryset):
        if self.value() == 'in_stock':
            return queryset.filter(quantity_available__gt=5)
        elif self.value() == 'low':
            return queryset.filter(quantity_available__range=(1, 5))
        elif self.value() == 'out':
            return queryset.filter(quantity_available=0)
        return queryset


# Bulk Actions for Redemptions
def bulk_approve_redemptions(modeladmin, request, queryset):
    """Approve multiple redemptions"""
    count = 0
    for redemption in queryset.filter(status='PENDING'):
        try:
            redemption.approve(processed_by=request.user)
            count += 1
        except Exception as e:
            modeladmin.message_user(
                request, f'Error approving {redemption.id}: {str(e)}',
                level='error'
            )
    modeladmin.message_user(request, f'✓ {count} redemptions approved.')
bulk_approve_redemptions.short_description = '✓ Approve selected redemptions'


def bulk_reject_redemptions(modeladmin, request, queryset):
    """Reject multiple redemptions"""
    count = 0
    for redemption in queryset.filter(status='PENDING'):
        try:
            redemption.reject(processed_by=request.user)
            count += 1
        except Exception as e:
            modeladmin.message_user(
                request, f'Error rejecting {redemption.id}: {str(e)}',
                level='error'
            )
    modeladmin.message_user(request, f'✗ {count} redemptions rejected.')
bulk_reject_redemptions.short_description = '✗ Reject selected redemptions'


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = [
        'name',
        'category',
        'points_cost',
        'stock_status_indicator',
        'is_active',
        'total_redeemed',
        'redemption_rate',
        'created_at'
    ]
    list_filter = [
        'category',
        StockStatusFilter,
        'is_active',
        ('created_at', admin.DateFieldListFilter)
    ]
    search_fields = ['name', 'description']
    readonly_fields = [
        'item_uuid', 'created_by', 'created_at', 'updated_at',
        'total_redeemed', 'get_revenue_impact'
    ]
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'description', 'category', 'image')
        }),
        ('Pricing & Stock', {
            'fields': ('points_cost', 'quantity_available', 'is_active')
        }),
        ('Statistics', {
            'fields': ('total_redeemed', 'get_revenue_impact'),
            'classes': ('collapse',)
        }),
        ('Terms & Conditions', {
            'fields': ('terms_conditions',),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('item_uuid', 'created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def get_queryset(self, request):
        """Optimize queries"""
        queryset = super().get_queryset(request)
        return queryset.select_related('created_by').prefetch_related('redemptions')

    def save_model(self, request, obj, form, change):
        if not change:  # If creating new object
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def stock_status_indicator(self, obj):
        """Visual stock status"""
        if obj.quantity_available == 0:
            color = 'red'
            status = 'OUT OF STOCK'
        elif obj.quantity_available <= 5:
            color = 'orange'
            status = 'LOW STOCK'
        else:
            color = 'green'
            status = 'IN STOCK'
        
        return format_html(
            '<span style="background-color: {}; color: white; padding: 5px 10px; '
            'border-radius: 3px; font-weight: bold;">{} ({})</span>',
            color, status, obj.quantity_available
        )
    stock_status_indicator.short_description = 'Stock'

    def total_redeemed(self, obj):
        """Total redemptions"""
        return Redemption.objects.filter(
            item=obj,
            status__in=['APPROVED', 'CLAIMED']
        ).count()
    total_redeemed.short_description = 'Redeemed'

    def redemption_rate(self, obj):
        """Show redemption activity"""
        count = Redemption.objects.filter(item=obj).count()
        return f"{count} requests"
    redemption_rate.short_description = 'Requests'

    def get_revenue_impact(self, obj):
        """Show points value of redeemed items"""
        redeemed_qty = Redemption.objects.filter(
            item=obj,
            status__in=['APPROVED', 'CLAIMED']
        ).aggregate(
            total=Sum('quantity')
        )['total'] or 0
        total_points = redeemed_qty * obj.points_cost
        return format_html(
            '<span style="color: green; font-weight: bold;">{} items = {} points</span>',
            redeemed_qty, total_points
        )
    get_revenue_impact.short_description = 'Points Redeemed'


@admin.register(Redemption)
class RedemptionAdmin(admin.ModelAdmin):
    list_display = [
        'citizen',
        'item',
        'quantity',
        'total_points',
        'redemption_status_colored',
        'days_pending',
        'requested_at'
    ]
    list_filter = [
        'status',
        ('requested_at', admin.DateFieldListFilter),
        'item__category'
    ]
    search_fields = [
        'citizen__email',
        'citizen__first_name',
        'citizen__last_name',
        'item__name'
    ]
    readonly_fields = [
        'redemption_uuid',
        'citizen',
        'item',
        'quantity',
        'total_points',
        'requested_at',
        'updated_at',
        'days_pending'
    ]
    fieldsets = (
        ('Redemption Details', {
            'fields': (
                'redemption_uuid',
                'citizen',
                'item',
                'quantity',
                'total_points',
                'status'
            )
        }),
        ('Processing Information', {
            'fields': (
                'processed_by',
                'processed_at',
                'processing_notes'
            )
        }),
        ('Claim Information', {
            'fields': (
                'claimed_at',
                'claimed_notes'
            ),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('requested_at', 'updated_at', 'days_pending'),
            'classes': ('collapse',)
        }),
    )

    actions = [
        bulk_approve_redemptions,
        bulk_reject_redemptions,
    ]

    def get_queryset(self, request):
        """Optimize queries"""
        queryset = super().get_queryset(request)
        return queryset.select_related(
            'citizen', 'item', 'processed_by'
        )

    def has_add_permission(self, request):
        # Redemptions should be created through the API, not admin
        return False

    def redemption_status_colored(self, obj):
        """Color-coded status"""
        colors = {
            'PENDING': '#FFA500',
            'APPROVED': '#90EE90',
            'REJECTED': '#FF6B6B',
            'CLAIMED': '#87CEEB',
            'CANCELLED': '#D3D3D3'
        }
        color = colors.get(obj.status, '#808080')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 8px; '
            'border-radius: 3px; font-weight: bold;">{}</span>',
            color, obj.get_status_display()
        )
    redemption_status_colored.short_description = 'Status'

    def days_pending(self, obj):
        """Show how many days pending"""
        from django.utils import timezone
        
        if obj.status == 'PENDING':
            delta = timezone.now() - obj.requested_at
            days = delta.days
            if days == 0:
                return 'Today'
            elif days == 1:
                return 'Yesterday'
            else:
                return f'{days} days'
        return '-'
    days_pending.short_description = 'Time Pending'

from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Count, Sum, Q
from django.utils import timezone
from .models import Event, EventAttendance


# Inline for Event
class EventAttendanceInline(admin.TabularInline):
    model = EventAttendance
    extra = 0
    can_delete = False
    fields = (
        'citizen', 'scanned_at', 'verification_status_colored',
        'points_awarded', 'verified_by'
    )
    readonly_fields = (
        'citizen', 'scanned_at', 'points_awarded',
        'verification_status_colored', 'verified_by'
    )
    
    def verification_status_colored(self, obj):
        colors = {
            'PENDING': 'orange',
            'APPROVED': 'green',
            'REJECTED': 'red'
        }
        color = colors.get(obj.verification_status, 'gray')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 3px;">{}</span>',
            color, obj.verification_status
        )
    verification_status_colored.short_description = 'Status'
    
    def has_add_permission(self, request, obj=None):
        return False


# Custom Filters
class EventStatusFilter(admin.SimpleListFilter):
    title = 'Event Status'
    parameter_name = 'event_status'
    
    def lookups(self, request, model_admin):
        return [
            ('upcoming', 'Upcoming'),
            ('ongoing', 'Ongoing'),
            ('past', 'Past'),
        ]
    
    def queryset(self, request, queryset):
        now = timezone.now()
        today = now.date()
        
        if self.value() == 'upcoming':
            return queryset.filter(event_date__gt=today)
        elif self.value() == 'ongoing':
            return queryset.filter(event_date=today)
        elif self.value() == 'past':
            return queryset.filter(event_date__lt=today)
        return queryset


# Bulk Actions
def bulk_approve_attendance(modeladmin, request, queryset):
    """Approve multiple attendances"""
    count = 0
    for attendance in queryset.filter(verification_status='PENDING'):
        if attendance.approve_and_award_points():
            attendance.verified_by = request.user
            attendance.save()
            count += 1
    modeladmin.message_user(request, f'✓ {count} attendances approved and points awarded.')
bulk_approve_attendance.short_description = '✓ Approve selected attendances'


def bulk_reject_attendance(modeladmin, request, queryset):
    """Reject multiple attendances"""
    count = queryset.filter(verification_status='PENDING').update(
        verification_status='REJECTED',
        verified_by=request.user
    )
    modeladmin.message_user(request, f'✗ {count} attendances rejected.')
bulk_reject_attendance.short_description = '✗ Reject selected attendances'


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'event_date', 'start_time', 'end_time',
        'location', 'reward_points', 'event_status_indicator',
        'get_attendance_metrics', 'get_points_distributed',
        'qr_status', 'is_active'
    )
    list_filter = (
        EventStatusFilter,
        'is_active',
        ('event_date', admin.DateFieldListFilter),
        'created_by'
    )
    search_fields = ('title', 'description', 'location')
    readonly_fields = (
        'event_uuid', 'created_at', 'updated_at',
        'qr_code_preview', 'get_attendance_stats'
    )
    ordering = ('-event_date', '-start_time')
    inlines = [EventAttendanceInline]
    
    fieldsets = (
        ('Event Information', {
            'fields': ('title', 'description', 'event_date', 'start_time', 'end_time', 'location')
        }),
        ('Geolocation (Optional)', {
            'fields': ('latitude', 'longitude'),
            'classes': ('collapse',)
        }),
        ('Points & Status', {
            'fields': ('reward_points', 'is_active')
        }),
        ('QR Code', {
            'fields': ('qr_code', 'qr_code_preview', 'qr_signature', 'qr_public_key'),
            'classes': ('collapse',)
        }),
        ('Attendance Overview', {
            'fields': ('get_attendance_stats',),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('event_uuid', 'created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        """Optimize queries"""
        queryset = super().get_queryset(request)
        return queryset.select_related('created_by').prefetch_related('attendances')
    
    def event_status_indicator(self, obj):
        """Visual event status indicator"""
        if obj.is_past():
            color = 'gray'
            status = 'PAST'
        elif obj.is_ongoing():
            color = 'green'
            status = 'ONGOING'
        elif obj.is_future():
            color = 'blue'
            status = 'UPCOMING'
        else:
            color = 'orange'
            status = 'UNKNOWN'
        
        return format_html(
            '<span style="background-color: {}; color: white; padding: 5px 10px; '
            'border-radius: 3px; font-weight: bold;">{}</span>',
            color, status
        )
    event_status_indicator.short_description = 'Status'
    
    def get_attendance_metrics(self, obj):
        """Display key attendance metrics"""
        stats = obj.attendances.aggregate(
            total=Count('id'),
            verified=Count('id', filter=Q(is_verified=True)),
            pending=Count('id', filter=Q(verification_status='PENDING')),
            rejected=Count('id', filter=Q(verification_status='REJECTED'))
        )
        return format_html(
            'T:{} | V:{} | P:{} | R:{}',
            stats['total'], stats['verified'],
            stats['pending'], stats['rejected']
        )
    get_attendance_metrics.short_description = 'Attendance'
    
    def get_points_distributed(self, obj):
        """Show total points distributed for this event"""
        total = obj.attendances.filter(is_verified=True).aggregate(
            total=Sum('points_awarded')
        )['total'] or 0
        return format_html(
            '<span style="color: green; font-weight: bold;">{} pts</span>',
            total
        )
    get_points_distributed.short_description = 'Points Dist.'
    
    def qr_status(self, obj):
        if obj.qr_code:
            return format_html('<span style="color: green; font-weight: bold;">✓ Generated</span>')
        return format_html('<span style="color: red; font-weight: bold;">✗ Not Generated</span>')
    qr_status.short_description = 'QR Code'
    
    def qr_code_preview(self, obj):
        if obj.qr_code:
            return format_html('<img src="{}" width="200" height="200" />', obj.qr_code.url)
        return "No QR code generated"
    qr_code_preview.short_description = 'QR Code Preview'
    
    def get_attendance_stats(self, obj):
        """Detailed attendance statistics"""
        stats = obj.attendances.aggregate(
            total=Count('id'),
            verified=Count('id', filter=Q(is_verified=True)),
            pending=Count('id', filter=Q(verification_status='PENDING')),
            rejected=Count('id', filter=Q(verification_status='REJECTED')),
            total_points=Sum('points_awarded', filter=Q(is_verified=True))
        )
        return format_html(
            '<strong>Total:</strong> {} | <strong>Verified:</strong> {} | '
            '<strong>Pending:</strong> {} | <strong>Rejected:</strong> {} | '
            '<strong>Points:</strong> {}',
            stats['total'], stats['verified'], stats['pending'],
            stats['rejected'], stats['total_points'] or 0
        )
    get_attendance_stats.short_description = 'Attendance Statistics'


@admin.register(EventAttendance)
class EventAttendanceAdmin(admin.ModelAdmin):
    list_display = (
        'citizen', 'event', 'scanned_at',
        'verification_status_colored', 'points_awarded',
        'verified_by', 'verified_at'
    )
    list_filter = (
        'verification_status',
        'is_verified',
        ('scanned_at', admin.DateFieldListFilter),
        'event'
    )
    search_fields = (
        'citizen__email', 'citizen__first_name',
        'citizen__last_name', 'event__title'
    )
    readonly_fields = (
        'scanned_at', 'created_at', 'updated_at',
        'scan_data_display', 'verification_status_colored'
    )
    ordering = ('-scanned_at',)
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('citizen', 'event', 'scanned_at', 'verification_status_colored')
        }),
        ('Scan Data', {
            'fields': ('scan_data', 'scan_data_display'),
            'classes': ('collapse',)
        }),
        ('Verification', {
            'fields': (
                'verification_status', 'points_awarded',
                'verification_notes', 'verified_by', 'verified_at'
            )
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    actions = [
        bulk_approve_attendance,
        bulk_reject_attendance,
    ]
    
    def get_queryset(self, request):
        """Optimize queries"""
        queryset = super().get_queryset(request)
        return queryset.select_related(
            'citizen', 'event', 'verified_by'
        )
    
    def verification_status_colored(self, obj):
        """Color-coded status"""
        colors = {
            'PENDING': 'orange',
            'APPROVED': 'green',
            'REJECTED': 'red'
        }
        color = colors.get(obj.verification_status, 'gray')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 8px; '
            'border-radius: 3px; font-weight: bold;">{}</span>',
            color, obj.verification_status
        )
    verification_status_colored.short_description = 'Status'
    
    def scan_data_display(self, obj):
        import json
        return format_html('<pre>{}</pre>', json.dumps(obj.scan_data, indent=2))
    scan_data_display.short_description = 'Scan Data (Formatted)'
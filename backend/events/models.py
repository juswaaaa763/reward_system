from django.db import models
from django.conf import settings
from django.utils import timezone
from django.core.validators import MinValueValidator
import uuid

class Event(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    event_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    location = models.CharField(max_length=300)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    reward_points = models.IntegerField(validators=[MinValueValidator(1)])
    qr_code = models.ImageField(upload_to='qr_codes/', null=True, blank=True)
    qr_signature = models.TextField(blank=True)
    qr_public_key = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='created_events')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    event_uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    
    class Meta:
        ordering = ['-event_date', '-start_time']
        verbose_name = 'Event'
        verbose_name_plural = 'Events'
    
    def __str__(self):
        return f"{self.title} - {self.event_date}"
    
    def is_ongoing(self):
        now = timezone.now()
        event_start = timezone.make_aware(timezone.datetime.combine(self.event_date, self.start_time))
        event_end = timezone.make_aware(timezone.datetime.combine(self.event_date, self.end_time))
        return event_start <= now <= event_end
    
    def is_past(self):
        now = timezone.now()
        event_end = timezone.make_aware(timezone.datetime.combine(self.event_date, self.end_time))
        return now > event_end
    
    def is_future(self):
        now = timezone.now()
        event_start = timezone.make_aware(timezone.datetime.combine(self.event_date, self.start_time))
        return now < event_start
    
    def can_scan(self):
        validity_window = getattr(settings, 'SCAN_VALIDITY_WINDOW_MINUTES', 30)
        now = timezone.now()
        event_start = timezone.make_aware(timezone.datetime.combine(self.event_date, self.start_time))
        event_end = timezone.make_aware(timezone.datetime.combine(self.event_date, self.end_time))
        scan_deadline = event_end + timezone.timedelta(minutes=validity_window)
        # Allow scanning during event and for SCAN_VALIDITY_WINDOW_MINUTES after event ends
        return self.is_active and now >= event_start and now <= scan_deadline
    
    def total_attendees(self):
        return self.attendances.filter(is_verified=True).count()

class EventAttendance(models.Model):
    citizen = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='event_attendances')
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='attendances')
    scanned_at = models.DateTimeField(auto_now_add=True)
    scan_data = models.JSONField(default=dict)
    points_awarded = models.IntegerField(default=0)
    is_verified = models.BooleanField(default=False)
    verification_status = models.CharField(max_length=20, choices=[('PENDING', 'Pending'), ('APPROVED', 'Approved'), ('REJECTED', 'Rejected')], default='PENDING')
    verification_notes = models.TextField(blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_attendances')
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-scanned_at']
        verbose_name = 'Event Attendance'
        verbose_name_plural = 'Event Attendances'
        unique_together = ['citizen', 'event']
    
    def __str__(self):
        return f"{self.citizen.get_full_name()} - {self.event.title}"
    
    def approve_and_award_points(self):
        if not self.is_verified:
            self.is_verified = True
            self.verification_status = 'APPROVED'
            self.points_awarded = self.event.reward_points
            self.verified_at = timezone.now()
            self.save()
            self.citizen.add_points(self.points_awarded)
            return True
        return False
    
    def reject(self, notes=""):
        self.verification_status = 'REJECTED'
        self.verification_notes = notes
        self.verified_at = timezone.now()
        self.save()
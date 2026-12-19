from django.db import models
from django.conf import settings
from academics.models import Course, Department

class ReportSchedule(models.Model):
    FREQUENCY_CHOICES = [
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
    ]
    
    REPORT_TYPE_CHOICES = [
        ('attendance_summary', 'Attendance Summary'),
        ('low_attendance', 'Low Attendance Alert'),
        ('department_overview', 'Department Overview'),
        ('course_statistics', 'Course Statistics'),
    ]
    
    name = models.CharField(max_length=200)
    report_type = models.CharField(max_length=50, choices=REPORT_TYPE_CHOICES)
    frequency = models.CharField(max_length=20, choices=FREQUENCY_CHOICES)
    recipients = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='report_recipients')
    departments = models.ManyToManyField(Department, blank=True, help_text="Leave empty for all departments")
    courses = models.ManyToManyField(Course, blank=True, help_text="Leave empty for all courses")
    
    # Schedule settings
    is_active = models.BooleanField(default=True)
    send_time = models.TimeField(default='09:00')  # Time to send daily/weekly reports
    send_day = models.IntegerField(default=1, help_text="Day of week for weekly (1=Monday), day of month for monthly")
    
    # Thresholds for alerts
    attendance_threshold = models.FloatField(default=75.0, help_text="Minimum attendance percentage for alerts")
    
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_reports')
    created_at = models.DateTimeField(auto_now_add=True)
    last_sent = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name} ({self.get_frequency_display()})"

class ReportLog(models.Model):
    schedule = models.ForeignKey(ReportSchedule, on_delete=models.CASCADE, related_name='logs')
    sent_at = models.DateTimeField(auto_now_add=True)
    recipients_count = models.IntegerField()
    success = models.BooleanField(default=True)
    error_message = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-sent_at']
    
    def __str__(self):
        return f"{self.schedule.name} - {self.sent_at.strftime('%Y-%m-%d %H:%M')}"

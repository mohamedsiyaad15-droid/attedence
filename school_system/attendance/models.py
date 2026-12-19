from django.db import models
from django.conf import settings
from django.utils import timezone

class Attendance(models.Model):
    STATUS_CHOICES = (
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('late', 'Late'),
    )
    
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, 
                               limit_choices_to={'role': 'student'}, related_name='attendance_records')
    course = models.ForeignKey('academics.Course', on_delete=models.CASCADE, related_name='attendance_records')
    date = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, 
                                 limit_choices_to={'role': 'teacher'}, related_name='marked_attendance')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.student.username} - {self.course.code} - {self.status} ({self.date.date()})"
    
    class Meta:
        ordering = ['-date']
        unique_together = ['student', 'course', 'date']

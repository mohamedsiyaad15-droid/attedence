from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from academics.models import Department
import datetime

class Classroom(models.Model):
    room_number = models.CharField(max_length=20, unique=True)
    capacity = models.IntegerField()
    location = models.CharField(max_length=100, blank=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='classrooms')
    equipment = models.TextField(blank=True, help_text="Available equipment (projector, computers, etc.)")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.room_number} ({self.capacity} seats)"
    
    class Meta:
        ordering = ['room_number']

class Schedule(models.Model):
    DAYS_OF_WEEK = [
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday'),
        ('sunday', 'Sunday'),
    ]
    
    course = models.ForeignKey('academics.Course', on_delete=models.CASCADE, related_name='schedules')
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, 
                               related_name='teaching_schedules', limit_choices_to={'role': 'teacher'})
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name='schedules')
    day_of_week = models.CharField(max_length=10, choices=DAYS_OF_WEEK)
    start_time = models.TimeField()
    end_time = models.TimeField()
    semester = models.CharField(max_length=20, default='Fall 2024')
    academic_year = models.CharField(max_length=10, default='2024-2025')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, 
                                  null=True, related_name='created_schedules')
    
    def __str__(self):
        return f"{self.course.name} - {self.get_day_of_week_display()} {self.start_time}-{self.end_time}"
    
    def clean(self):
        """Validate schedule for conflicts"""
        if self.start_time >= self.end_time:
            raise ValidationError("Start time must be before end time.")
        
        # Check for teacher conflicts
        teacher_conflicts = Schedule.objects.filter(
            teacher=self.teacher,
            day_of_week=self.day_of_week,
            is_active=True
        ).exclude(pk=self.pk)
        
        for conflict in teacher_conflicts:
            if self._times_overlap(conflict):
                raise ValidationError(
                    f"Teacher {self.teacher.get_full_name()} is already scheduled "
                    f"for {conflict.course.name} during this time."
                )
        
        # Check for classroom conflicts
        room_conflicts = Schedule.objects.filter(
            classroom=self.classroom,
            day_of_week=self.day_of_week,
            is_active=True
        ).exclude(pk=self.pk)
        
        for conflict in room_conflicts:
            if self._times_overlap(conflict):
                raise ValidationError(
                    f"Classroom {self.classroom.room_number} is already booked "
                    f"for {conflict.course.name} during this time."
                )
        
        # Check for student group conflicts (same class/year level)
        if hasattr(self.course, 'class_assigned') and self.course.class_assigned:
            student_conflicts = Schedule.objects.filter(
                course__class_assigned=self.course.class_assigned,
                day_of_week=self.day_of_week,
                is_active=True
            ).exclude(pk=self.pk)
            
            for conflict in student_conflicts:
                if self._times_overlap(conflict):
                    raise ValidationError(
                        f"Students from {self.course.class_assigned.name} are already "
                        f"scheduled for {conflict.course.name} during this time."
                    )
    
    def _times_overlap(self, other_schedule):
        """Check if two time periods overlap"""
        return (self.start_time < other_schedule.end_time and 
                self.end_time > other_schedule.start_time)
    
    def get_duration_hours(self):
        """Calculate duration in hours"""
        start = datetime.datetime.combine(datetime.date.today(), self.start_time)
        end = datetime.datetime.combine(datetime.date.today(), self.end_time)
        duration = end - start
        return duration.total_seconds() / 3600
    
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
    
    class Meta:
        ordering = ['day_of_week', 'start_time']
        unique_together = [
            ['teacher', 'day_of_week', 'start_time'],
            ['classroom', 'day_of_week', 'start_time']
        ]

class StudentCourse(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, 
                               related_name='schedule_enrolled_courses', limit_choices_to={'role': 'student'})
    course = models.ForeignKey('academics.Course', on_delete=models.CASCADE, related_name='schedule_enrolled_students')
    enrollment_date = models.DateTimeField(auto_now_add=True)
    semester = models.CharField(max_length=20, default='Fall 2024')
    academic_year = models.CharField(max_length=10, default='2024-2025')
    is_active = models.BooleanField(default=True)
    grade = models.CharField(max_length=5, blank=True, null=True)
    
    def __str__(self):
        return f"{self.student.get_full_name()} - {self.course.name}"
    
    def get_schedule(self):
        """Get all schedules for this student's course"""
        return self.course.schedules.filter(is_active=True)
    
    class Meta:
        unique_together = ['student', 'course', 'semester', 'academic_year']
        ordering = ['course__name']

class ScheduleTemplate(models.Model):
    """Template for recurring schedules"""
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='schedule_templates')
    semester = models.CharField(max_length=20)
    academic_year = models.CharField(max_length=10)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.name} - {self.semester} {self.academic_year}"
    
    class Meta:
        ordering = ['-created_at']

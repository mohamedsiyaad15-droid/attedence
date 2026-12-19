from django.contrib.auth.models import AbstractUser
from django.db import models

class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('dean', 'Dean'),
        ('teacher', 'Teacher'),
        ('student', 'Student'),
        ('student_affair', 'Student Affairs'),
    ]
    
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='student')
    employee_id = models.CharField(max_length=20, blank=True, null=True, unique=True)
    student_id = models.CharField(max_length=20, blank=True, null=True, unique=True)
    phone = models.CharField(max_length=15, blank=True)
    date_of_birth = models.DateField(blank=True, null=True)
    must_change_password = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    
    def toggle_active_status(self):
        """Toggle user active status"""
        self.is_active = not self.is_active
        self.save()
        return self.is_active
    
    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
    
    @property
    def is_admin(self):
        return self.role == 'admin' or self.is_superuser
    
    @property
    def is_dean(self):
        return self.role == 'dean'
    
    @property
    def is_teacher(self):
        return self.role == 'teacher'
    
    @property
    def is_student(self):
        return self.role == 'student'
    
    @property
    def is_student_affair(self):
        return self.role == 'student_affair'

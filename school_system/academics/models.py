from django.db import models
from django.conf import settings

class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=10, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        ordering = ['name']

class DeanProfile(models.Model):
    dean = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, 
                               limit_choices_to={'role': 'dean'}, related_name='dean_profile')
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='dean')
    appointed_date = models.DateField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    
    def __str__(self):
        return f"Dean {self.dean.get_full_name()} - {self.department.name}"
    
    class Meta:
        ordering = ['department__name']

class Class(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='classes')
    year_level = models.IntegerField(choices=[(1, 'First Year'), (2, 'Second Year'), 
                                             (3, 'Third Year'), (4, 'Fourth Year')], default=1)
    section = models.CharField(max_length=10, blank=True)  # A, B, C sections
    capacity = models.IntegerField(default=30)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        section_str = f"-{self.section}" if self.section else ""
        return f"{self.department.code} Year {self.year_level}{section_str} ({self.name})"
    
    class Meta:
        ordering = ['department', 'year_level', 'section']
        unique_together = ['department', 'year_level', 'section']

class Course(models.Model):
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='courses')
    class_assigned = models.ForeignKey(Class, on_delete=models.CASCADE, related_name='courses', null=True, blank=True)
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, 
                               limit_choices_to={'role': 'teacher'}, related_name='taught_courses')
    credits = models.IntegerField(default=3)
    semester = models.CharField(max_length=20, blank=True)
    year = models.IntegerField(blank=True, null=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        class_info = f" ({self.class_assigned.name})" if self.class_assigned else ""
        return f"{self.code} - {self.name}{class_info}"
    
    class Meta:
        ordering = ['code']

class StudentProfile(models.Model):
    student = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, 
                                  limit_choices_to={'role': 'student'})
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='students')
    assigned_class = models.ForeignKey(Class, on_delete=models.SET_NULL, null=True, blank=True, related_name='students')
    courses = models.ManyToManyField(Course, related_name='enrolled_students', blank=True)
    year_of_study = models.IntegerField(choices=[(1, 'First Year'), (2, 'Second Year'), 
                                                (3, 'Third Year'), (4, 'Fourth Year')], default=1)
    enrollment_date = models.DateField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    
    def __str__(self):
        return f"{self.student.student_id or self.student.username} - {self.student.get_full_name()}"
    
    def get_attendance_percentage(self, course=None):
        from attendance.models import Attendance
        if course:
            total = Attendance.objects.filter(student=self.student, course=course).count()
            present = Attendance.objects.filter(student=self.student, course=course, status='present').count()
        else:
            total = Attendance.objects.filter(student=self.student).count()
            present = Attendance.objects.filter(student=self.student, status='present').count()
        
        return round((present / total * 100) if total > 0 else 0, 2)
    
    class Meta:
        ordering = ['student_id']

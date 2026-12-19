from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from .models import Classroom, Schedule, StudentCourse, ScheduleTemplate
from academics.models import Course, Department, DeanProfile
from users.models import CustomUser

class ClassroomForm(forms.ModelForm):
    class Meta:
        model = Classroom
        fields = ['room_number', 'capacity', 'location', 'department', 'equipment', 'is_active']
        widgets = {
            'room_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., A101'}),
            'capacity': forms.NumberInput(attrs={'class': 'form-control', 'min': '1', 'max': '500'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Building/Floor'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'equipment': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Projector, Computers, etc.'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Filter departments based on user role
        if user and user.is_dean:
            try:
                dean_profile = DeanProfile.objects.get(dean=user)
                self.fields['department'].queryset = Department.objects.filter(id=dean_profile.department.id)
            except DeanProfile.DoesNotExist:
                self.fields['department'].queryset = Department.objects.none()
        else:
            self.fields['department'].queryset = Department.objects.all()

class ScheduleForm(forms.ModelForm):
    class Meta:
        model = Schedule
        fields = ['course', 'teacher', 'classroom', 'day_of_week', 'start_time', 'end_time', 'semester', 'academic_year']
        widgets = {
            'course': forms.Select(attrs={'class': 'form-select'}),
            'teacher': forms.Select(attrs={'class': 'form-select'}),
            'classroom': forms.Select(attrs={'class': 'form-select'}),
            'day_of_week': forms.Select(attrs={'class': 'form-select'}),
            'start_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'semester': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Fall 2024'}),
            'academic_year': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '2024-2025'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Filter based on user role - only show courses that have assigned classes
        if user and user.is_dean:
            try:
                dean_profile = DeanProfile.objects.get(dean=user)
                # Deans can only schedule courses in their department that have assigned classes
                self.fields['course'].queryset = Course.objects.filter(
                    class_assigned__department=dean_profile.department,
                    class_assigned__isnull=False,  # Only courses with assigned classes
                    is_active=True
                ).select_related('class_assigned', 'teacher')
                self.fields['classroom'].queryset = Classroom.objects.filter(
                    department=dean_profile.department,
                    is_active=True
                )
            except DeanProfile.DoesNotExist:
                self.fields['course'].queryset = Course.objects.none()
                self.fields['classroom'].queryset = Classroom.objects.none()
        else:
            # Admins can schedule any course that has assigned classes
            self.fields['course'].queryset = Course.objects.filter(
                class_assigned__isnull=False,  # Only courses with assigned classes
                is_active=True
            ).select_related('class_assigned', 'teacher')
            self.fields['classroom'].queryset = Classroom.objects.filter(is_active=True)
        
        # Only show teachers
        self.fields['teacher'].queryset = CustomUser.objects.filter(role='teacher', is_active=True)
    
    def clean(self):
        cleaned_data = super().clean()
        course = cleaned_data.get('course')
        teacher = cleaned_data.get('teacher')
        
        # Validate that teacher is assigned to the course
        if course and teacher and course.teacher != teacher:
            raise ValidationError(
                f"Teacher {teacher.get_full_name()} is not assigned to course {course.name}. "
                f"Current teacher: {course.teacher.get_full_name() if course.teacher else 'None'}"
            )
        
        return cleaned_data

class StudentCourseForm(forms.ModelForm):
    students = forms.ModelMultipleChoiceField(
        queryset=CustomUser.objects.filter(role='student'),
        widget=forms.CheckboxSelectMultiple,
        required=True,
        help_text="Select students to enroll in this course"
    )
    
    class Meta:
        model = StudentCourse
        fields = ['course', 'semester', 'academic_year']
        widgets = {
            'course': forms.Select(attrs={'class': 'form-select'}),
            'semester': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Fall 2024'}),
            'academic_year': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '2024-2025'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Filter courses and students based on user role
        if user and user.is_dean:
            try:
                dean_profile = DeanProfile.objects.get(dean=user)
                self.fields['course'].queryset = Course.objects.filter(
                    class_assigned__department=dean_profile.department,
                    is_active=True
                )
                # Show students from dean's department
                self.fields['students'].queryset = CustomUser.objects.filter(
                    role='student',
                    studentprofile__department=dean_profile.department,
                    is_active=True
                )
            except DeanProfile.DoesNotExist:
                self.fields['course'].queryset = Course.objects.none()
                self.fields['students'].queryset = CustomUser.objects.none()
        else:
            self.fields['course'].queryset = Course.objects.filter(is_active=True)
            self.fields['students'].queryset = CustomUser.objects.filter(role='student', is_active=True)

class ScheduleFilterForm(forms.Form):
    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        required=False,
        empty_label="All Departments",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    course = forms.ModelChoiceField(
        queryset=Course.objects.all(),
        required=False,
        empty_label="All Courses",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    teacher = forms.ModelChoiceField(
        queryset=CustomUser.objects.filter(role='teacher'),
        required=False,
        empty_label="All Teachers",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    classroom = forms.ModelChoiceField(
        queryset=Classroom.objects.all(),
        required=False,
        empty_label="All Classrooms",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    day_of_week = forms.ChoiceField(
        choices=[('', 'All Days')] + Schedule.DAYS_OF_WEEK,
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    semester = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Fall 2024'})
    )

class BulkScheduleForm(forms.Form):
    excel_file = forms.FileField(
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.xlsx,.xls'}),
        help_text="Upload Excel file with schedule data"
    )
    semester = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Fall 2024'}),
        help_text="Semester for all schedules in the file"
    )
    academic_year = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '2024-2025'}),
        help_text="Academic year for all schedules in the file"
    )

class ScheduleTemplateForm(forms.ModelForm):
    class Meta:
        model = ScheduleTemplate
        fields = ['name', 'description', 'department', 'semester', 'academic_year']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'semester': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Fall 2024'}),
            'academic_year': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '2024-2025'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if user and user.is_dean:
            try:
                dean_profile = DeanProfile.objects.get(dean=user)
                self.fields['department'].queryset = Department.objects.filter(id=dean_profile.department.id)
            except DeanProfile.DoesNotExist:
                self.fields['department'].queryset = Department.objects.none()
        else:
            self.fields['department'].queryset = Department.objects.all()

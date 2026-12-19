from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q
from .models import ReportSchedule
from academics.models import Course, Department

User = get_user_model()

class ReportScheduleForm(forms.ModelForm):
    class Meta:
        model = ReportSchedule
        fields = [
            'name', 'report_type', 'frequency', 'recipients', 'departments', 
            'courses', 'is_active', 'send_time', 'send_day', 'attendance_threshold'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter report name'}),
            'report_type': forms.Select(attrs={'class': 'form-select'}),
            'frequency': forms.Select(attrs={'class': 'form-select'}),
            'recipients': forms.SelectMultiple(attrs={'class': 'form-select', 'size': '5'}),
            'departments': forms.SelectMultiple(attrs={'class': 'form-select', 'size': '4'}),
            'courses': forms.SelectMultiple(attrs={'class': 'form-select', 'size': '4'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'send_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'send_day': forms.NumberInput(attrs={'class': 'form-control', 'min': '1', 'max': '31'}),
            'attendance_threshold': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '100', 'step': '0.1'}),
        }
        help_texts = {
            'recipients': 'Select users who will receive this report',
            'departments': 'Leave empty to include all departments',
            'courses': 'Leave empty to include all courses',
            'send_day': 'Day of week for weekly reports (1=Monday), day of month for monthly reports',
            'attendance_threshold': 'Minimum attendance percentage for low attendance alerts',
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Filter recipients based on user role (exclude students)
        if self.user:
            if self.user.is_admin:
                # Admins can send to anyone except students
                self.fields['recipients'].queryset = User.objects.filter(
                    is_active=True
                ).exclude(role='student').order_by('first_name', 'last_name', 'username')
                self.fields['departments'].queryset = Department.objects.all()
                self.fields['courses'].queryset = Course.objects.all()
            elif self.user.is_dean:
                # Deans can only send to users in their department (except students)
                try:
                    dean_profile = self.user.deanprofile
                    dept_users = User.objects.filter(
                        Q(role='admin') |  # Admins
                        Q(deanprofile__department=dean_profile.department) |  # Same department dean
                        Q(course_teacher__department=dean_profile.department)  # Teachers in department
                    ).distinct().filter(is_active=True).exclude(role='student')
                    
                    self.fields['recipients'].queryset = dept_users.order_by('first_name', 'last_name', 'username')
                    self.fields['departments'].queryset = Department.objects.filter(id=dean_profile.department.id)
                    self.fields['courses'].queryset = Course.objects.filter(department=dean_profile.department)
                except:
                    # If no dean profile, limit to self
                    self.fields['recipients'].queryset = User.objects.filter(id=self.user.id)
                    self.fields['departments'].queryset = Department.objects.none()
                    self.fields['courses'].queryset = Course.objects.none()
            else:
                # Other users can only send to themselves (if not student)
                if self.user.role != 'student':
                    self.fields['recipients'].queryset = User.objects.filter(id=self.user.id)
                else:
                    self.fields['recipients'].queryset = User.objects.none()
                self.fields['departments'].queryset = Department.objects.none()
                self.fields['courses'].queryset = Course.objects.none()

    def clean_send_day(self):
        send_day = self.cleaned_data.get('send_day')
        frequency = self.cleaned_data.get('frequency')
        
        if frequency == 'weekly' and (send_day < 1 or send_day > 7):
            raise forms.ValidationError('For weekly reports, send day must be between 1 (Monday) and 7 (Sunday)')
        elif frequency == 'monthly' and (send_day < 1 or send_day > 31):
            raise forms.ValidationError('For monthly reports, send day must be between 1 and 31')
        
        return send_day

    def clean_recipients(self):
        recipients = self.cleaned_data.get('recipients')
        if not recipients:
            raise forms.ValidationError('At least one recipient must be selected')
        return recipients

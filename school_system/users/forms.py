from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import CustomUser
from academics.models import Department, DeanProfile, Class, StudentProfile

class CustomUserCreationForm(UserCreationForm):
    first_name = forms.CharField(max_length=30, required=True)
    last_name = forms.CharField(max_length=30, required=True)
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=CustomUser.ROLE_CHOICES, required=True)
    student_id = forms.CharField(max_length=20, required=False, 
                                help_text="Optional for students")
    employee_id = forms.CharField(max_length=20, required=False, 
                                 help_text="Optional for staff members")
    
    class Meta:
        model = CustomUser
        fields = ('username', 'first_name', 'last_name', 'email', 'role', 'student_id', 'employee_id', 'password1', 'password2')
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})
        
        self.fields['role'].widget.attrs.update({'class': 'form-select'})
        
        # Make password fields optional for students (will be auto-generated)
        self.fields['password1'].required = False
        self.fields['password2'].required = False
        self.fields['password1'].help_text = "Leave blank for students - password will be auto-generated as username + 123"
        self.fields['password2'].help_text = "Leave blank for students"
    
    def clean(self):
        cleaned_data = super().clean()
        role = cleaned_data.get('role')
        password1 = cleaned_data.get('password1')
        
        # Require password for non-students if not provided
        if role != 'student' and not password1:
            raise forms.ValidationError("Password is required for non-student accounts.")
        
        return cleaned_data

class CustomUserEditForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = ('username', 'first_name', 'last_name', 'email', 'role', 'is_active')
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})
        
        self.fields['role'].widget.attrs.update({'class': 'form-select'})
        self.fields['is_active'].widget.attrs.update({'class': 'form-check-input'})

class DeanProfileForm(forms.ModelForm):
    dean = forms.ModelChoiceField(
        queryset=CustomUser.objects.filter(role='dean'),
        widget=forms.Select(attrs={'class': 'form-select'}),
        empty_label="Select a Dean",
        help_text="Choose a user with Dean role to create their profile"
    )
    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
        empty_label="Select Department"
    )
    
    class Meta:
        model = DeanProfile
        fields = ('dean', 'department')
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show dean users who don't already have a profile
        existing_dean_ids = DeanProfile.objects.values_list('dean_id', flat=True)
        self.fields['dean'].queryset = CustomUser.objects.filter(
            role='dean'
        ).exclude(id__in=existing_dean_ids)

class StudentForm(forms.ModelForm):
    student_id = forms.CharField(max_length=20, required=False, 
                                help_text="Optional - will be used for username if provided")
    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
        empty_label="Select Department"
    )
    assigned_class = forms.ModelChoiceField(
        queryset=Class.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
        empty_label="Select Class",
        required=False
    )
    
    class Meta:
        model = CustomUser
        fields = ('username', 'first_name', 'last_name', 'email', 'student_id', 'is_active')
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})
        
        self.fields['is_active'].widget.attrs.update({'class': 'form-check-input'})
        self.fields['department'].widget.attrs.update({'class': 'form-select'})
        self.fields['assigned_class'].widget.attrs.update({'class': 'form-select'})
        
        # Add help text for username
        self.fields['username'].help_text = "Leave blank to auto-generate from student ID or name"
        self.fields['username'].required = False
    
    def clean(self):
        cleaned_data = super().clean()
        username = cleaned_data.get('username')
        student_id = cleaned_data.get('student_id')
        first_name = cleaned_data.get('first_name')
        last_name = cleaned_data.get('last_name')
        
        # Auto-generate username if not provided
        if not username:
            if student_id:
                username = student_id.lower().replace(' ', '_')
            elif first_name and last_name:
                username = f"{first_name.lower()}_{last_name.lower()}"
            else:
                raise forms.ValidationError("Please provide either a username, student ID, or both first and last name.")
            
            # Check if username already exists
            if CustomUser.objects.filter(username=username).exists():
                counter = 1
                original_username = username
                while CustomUser.objects.filter(username=username).exists():
                    username = f"{original_username}_{counter}"
                    counter += 1
            
            cleaned_data['username'] = username
        
        return cleaned_data
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'student'  # Force role to student
        
        # Set default password as username + 123
        default_password = user.username + '123'
        user.set_password(default_password)
        user.must_change_password = True
        
        if commit:
            user.save()
            
            # Create StudentProfile
            department = self.cleaned_data.get('department')
            assigned_class = self.cleaned_data.get('assigned_class')
            
            StudentProfile.objects.create(
                student=user,
                department=department,
                assigned_class=assigned_class
            )
        
        return user

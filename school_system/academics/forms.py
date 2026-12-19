from django import forms
from .models import Department, Class, Course, StudentProfile
from users.models import CustomUser

class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ('name', 'code', 'description')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class ClassForm(forms.ModelForm):
    class Meta:
        model = Class
        fields = ('name', 'department', 'year_level', 'section', 'capacity')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'year_level': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 6}),
            'section': forms.TextInput(attrs={'class': 'form-control'}),
            'capacity': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
        }
    
    def save(self, commit=True):
        instance = super().save(commit=False)
        # Auto-generate unique code based on department, year, and section
        dept_code = instance.department.code if instance.department else "UNK"
        section_code = f"-{instance.section}" if instance.section else ""
        base_code = f"{dept_code}-Y{instance.year_level}{section_code}"
        
        # Ensure uniqueness by adding a counter if needed
        code = base_code
        counter = 1
        while Class.objects.filter(code=code).exclude(pk=instance.pk).exists():
            code = f"{base_code}-{counter}"
            counter += 1
        
        instance.code = code
        
        if commit:
            instance.save()
        return instance
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # If user is a dean, only show their department
        if user and user.is_dean:
            from .models import DeanProfile
            try:
                dean_profile = DeanProfile.objects.get(dean=user)
                self.fields['department'].queryset = Department.objects.filter(id=dean_profile.department.id)
            except DeanProfile.DoesNotExist:
                self.fields['department'].queryset = Department.objects.none()

class CourseForm(forms.ModelForm):
    teacher = forms.ModelChoiceField(
        queryset=CustomUser.objects.filter(role='teacher'),
        widget=forms.Select(attrs={'class': 'form-select'}),
        empty_label="Select a Teacher"
    )
    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
        empty_label="Select Department"
    )
    
    class Meta:
        model = Course
        fields = ('name', 'code', 'description', 'department', 'teacher', 'class_assigned', 'credits', 'is_active')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'class_assigned': forms.Select(attrs={'class': 'form-select'}),
            'credits': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 10}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # If user is a dean, only show their department and classes from their department
        if user and user.is_dean:
            from .models import DeanProfile
            try:
                dean_profile = DeanProfile.objects.get(dean=user)
                self.fields['department'].queryset = Department.objects.filter(id=dean_profile.department.id)
                self.fields['class_assigned'].queryset = Class.objects.filter(department=dean_profile.department)
            except DeanProfile.DoesNotExist:
                self.fields['department'].queryset = Department.objects.none()
                self.fields['class_assigned'].queryset = Class.objects.none()
        else:
            self.fields['department'].queryset = Department.objects.all()
            self.fields['class_assigned'].queryset = Class.objects.all()

class StudentAssignmentForm(forms.ModelForm):
    students = forms.ModelMultipleChoiceField(
        queryset=CustomUser.objects.filter(role='student'),
        widget=forms.CheckboxSelectMultiple,
        required=True,
        help_text="Select students to assign to this class"
    )
    
    class Meta:
        model = Class
        fields = []
    
    def __init__(self, *args, **kwargs):
        class_obj = kwargs.pop('class_obj', None)
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Filter students based on user role
        if user and user.is_dean:
            from .models import DeanProfile
            try:
                dean_profile = DeanProfile.objects.get(dean=user)
                # Show only students from dean's department
                self.fields['students'].queryset = CustomUser.objects.filter(
                    role='student',
                    studentprofile__department=dean_profile.department,
                    studentprofile__assigned_class__isnull=True
                ).distinct()
            except DeanProfile.DoesNotExist:
                self.fields['students'].queryset = CustomUser.objects.none()
        else:
            # Admin can see all unassigned students
            self.fields['students'].queryset = CustomUser.objects.filter(
                role='student',
                studentprofile__assigned_class__isnull=True
            ).distinct()
        
        # If editing, show currently assigned students as well
        if class_obj:
            currently_assigned = CustomUser.objects.filter(
                studentprofile__assigned_class=class_obj
            )
            # Use union instead of | to combine querysets
            all_students = self.fields['students'].queryset.union(currently_assigned)
            self.fields['students'].queryset = all_students
            self.fields['students'].initial = currently_assigned

class BulkStudentAssignmentForm(forms.Form):
    class_to_assign = forms.ModelChoiceField(
        queryset=Class.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
        required=True,
        help_text="Select the class to assign students to"
    )
    excel_file = forms.FileField(
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.xlsx,.xls'}),
        required=True,
        help_text="Upload Excel file with student IDs or usernames"
    )
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Filter classes based on user role
        if user and user.is_dean:
            from .models import DeanProfile
            try:
                dean_profile = DeanProfile.objects.get(dean=user)
                self.fields['class_to_assign'].queryset = Class.objects.filter(
                    department=dean_profile.department
                )
            except DeanProfile.DoesNotExist:
                self.fields['class_to_assign'].queryset = Class.objects.none()
        else:
            self.fields['class_to_assign'].queryset = Class.objects.all()

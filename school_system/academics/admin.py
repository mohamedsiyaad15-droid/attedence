from django.contrib import admin
from django.shortcuts import render, redirect
from django.urls import path
from django.http import HttpResponse
from django.contrib import messages
from django.db import transaction
import csv
import io
from .models import Department, Course, StudentProfile, DeanProfile, Class
from users.models import CustomUser

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'created_at']
    search_fields = ['name', 'code']
    list_filter = ['created_at']

@admin.register(DeanProfile)
class DeanProfileAdmin(admin.ModelAdmin):
    list_display = ['dean', 'department', 'appointed_date', 'is_active']
    list_filter = ['department', 'is_active', 'appointed_date']
    search_fields = ['dean__username', 'dean__first_name', 'dean__last_name', 'department__name']

@admin.register(Class)
class ClassAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'department', 'year_level', 'section', 'capacity', 'is_active']
    list_filter = ['department', 'year_level', 'is_active']
    search_fields = ['code', 'name', 'department__name']
    list_editable = ['is_active', 'capacity']

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'department', 'class_assigned', 'teacher', 'credits', 'is_active']
    list_filter = ['department', 'class_assigned', 'is_active', 'semester']
    search_fields = ['code', 'name', 'teacher__username']
    list_editable = ['is_active']

    def enrolled_count(self, obj):
        return obj.enrolled_students.count()
    enrolled_count.short_description = 'Enrolled Students'

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "teacher":
            kwargs["queryset"] = CustomUser.objects.filter(role='teacher')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ['student', 'student_name', 'student_id', 'department', 'year_of_study', 'enrollment_date', 'is_active', 'course_count']
    list_filter = ['department', 'year_of_study', 'is_active', 'enrollment_date']
    search_fields = ['student__username', 'student__first_name', 'student__last_name', 'student__student_id']
    filter_horizontal = ['courses']
    ordering = ['-enrollment_date']
    actions = ['make_active', 'make_inactive', 'export_as_csv']
    
    def student_name(self, obj):
        return obj.student.get_full_name() or obj.student.username
    student_name.short_description = 'Full Name'
    
    def student_id(self, obj):
        return obj.student.student_id
    student_id.short_description = 'Student ID'
    
    def course_count(self, obj):
        return obj.courses.count()
    course_count.short_description = 'Enrolled Courses'
    
    def make_active(self, request, queryset):
        queryset.update(is_active=True)
        self.message_user(request, f"{queryset.count()} student profiles marked as active.")
    make_active.short_description = "Mark selected profiles as active"
    
    def make_inactive(self, request, queryset):
        queryset.update(is_active=False)
        self.message_user(request, f"{queryset.count()} student profiles marked as inactive.")
    make_inactive.short_description = "Mark selected profiles as inactive"
    
    def export_as_csv(self, request, queryset):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="student_profiles.csv"'
        writer = csv.writer(response)
        writer.writerow(['Username', 'Full Name', 'Student ID', 'Email', 'Department', 'Year of Study', 'Enrollment Date', 'Active'])
        for profile in queryset:
            writer.writerow([
                profile.student.username,
                profile.student.get_full_name(),
                profile.student.student_id,
                profile.student.email,
                profile.department.name,
                profile.get_year_of_study_display(),
                profile.enrollment_date,
                profile.is_active
            ])
        return response
    export_as_csv.short_description = "Export selected profiles as CSV"
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('bulk-enroll/', self.admin_site.admin_view(self.bulk_enroll_view), name='academics_studentprofile_bulk_enroll'),
        ]
        return custom_urls + urls
    
    def bulk_enroll_view(self, request):
        if request.method == 'POST':
            csv_file = request.FILES.get('csv_file')
            if not csv_file:
                messages.error(request, 'Please select a CSV file.')
                return redirect('..')
            
            if not csv_file.name.endswith('.csv'):
                messages.error(request, 'Please upload a CSV file.')
                return redirect('..')
            
            try:
                data_set = csv_file.read().decode('UTF-8')
                io_string = io.StringIO(data_set)
                next(io_string)  # Skip header row
                
                enrolled_count = 0
                error_count = 0
                
                with transaction.atomic():
                    for column in csv.reader(io_string, delimiter=',', quotechar='"'):
                        if len(column) >= 2:  # student_username, course_code
                            try:
                                student = CustomUser.objects.get(username=column[0], role='student')
                                course = Course.objects.get(code=column[1])
                                
                                student_profile, created = StudentProfile.objects.get_or_create(
                                    student=student,
                                    defaults={'department': course.department}
                                )
                                
                                student_profile.courses.add(course)
                                enrolled_count += 1
                                
                            except (CustomUser.DoesNotExist, Course.DoesNotExist) as e:
                                error_count += 1
                                continue
                            except Exception as e:
                                error_count += 1
                                continue
                
                if enrolled_count > 0:
                    messages.success(request, f'Successfully enrolled {enrolled_count} students in courses.')
                if error_count > 0:
                    messages.warning(request, f'{error_count} rows had errors and were skipped.')
                    
            except Exception as e:
                messages.error(request, f'Error processing file: {str(e)}')
            
            return redirect('..')
        
        return render(request, 'admin/academics/bulk_enroll.html', {
            'courses': Course.objects.all(),
            'students': CustomUser.objects.filter(role='student')
        })

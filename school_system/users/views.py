from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from django.http import HttpResponseForbidden, HttpResponse
from django.core.paginator import Paginator
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from datetime import datetime
import csv
import io
from django.db import transaction
from django.http import JsonResponse
from django.db.models import Q
from .models import CustomUser
from .forms import CustomUserCreationForm, CustomUserEditForm, DeanProfileForm, StudentForm
from academics.models import Department, Course, StudentProfile, DeanProfile, Class
from attendance.models import Attendance

@login_required
def toggle_user_status(request, user_id):
    """Toggle user active/inactive status"""
    if not (request.user.is_admin or request.user.is_student_affair):
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    if request.method != 'POST':
        return JsonResponse({'error': 'POST method required'}, status=405)
    
    try:
        user = get_object_or_404(CustomUser, id=user_id)
        new_status = user.toggle_active_status()
        
        status_text = "activated" if new_status else "deactivated"
        
        return JsonResponse({
            'success': True,
            'new_status': new_status,
            'message': f'User {status_text} successfully'
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
def toggle_student_status(request, student_id):
    """Toggle student active/inactive status - dedicated endpoint for students"""
    if not (request.user.is_admin or request.user.is_student_affair or request.user.is_dean):
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    if request.method != 'POST':
        return JsonResponse({'error': 'POST method required'}, status=405)
    
    try:
        student = get_object_or_404(CustomUser, id=student_id, role='student')
        new_status = student.toggle_active_status()
        
        status_text = "activated" if new_status else "deactivated"
        
        return JsonResponse({
            'success': True,
            'new_status': new_status,
            'message': f'Student {status_text} successfully'
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def login_view(request):
    """Handle user login"""
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            
            # Check if user must change password
            if user.must_change_password:
                messages.warning(request, 'You must change your password before continuing.')
                return redirect('change_password')
            
            messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
            # Direct redirect based on user role
            if user.is_admin:
                return redirect('attendance:course_list')
            elif user.is_teacher:
                return redirect('attendance:course_list')
            elif user.is_student:
                return redirect('student_dashboard')
            elif user.is_student_affair:
                return redirect('manage_students')
            elif user.is_dean:
                return redirect('dean_dashboard')
            else:
                return redirect('attendance:course_list')
        else:
            messages.error(request, 'Invalid username or password.')
    
    return render(request, 'users/login.html')

def user_logout(request):
    """Handle user logout"""
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('login')

@login_required
def change_password(request):
    """Force password change for new students"""
    if request.method == 'POST':
        current_password = request.POST.get('current_password')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        
        # Verify current password
        if not request.user.check_password(current_password):
            messages.error(request, 'Current password is incorrect.')
        elif new_password != confirm_password:
            messages.error(request, 'New passwords do not match.')
        elif len(new_password) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
        else:
            # Update password and remove force change flag
            request.user.set_password(new_password)
            request.user.must_change_password = False
            request.user.save()
            
            # Re-authenticate user with new password
            user = authenticate(request, username=request.user.username, password=new_password)
            if user:
                login(request, user)
                messages.success(request, 'Password changed successfully!')
                return redirect('student_dashboard')
    
    return render(request, 'users/change_password.html')

def logout_view(request):
    """Handle user logout"""
    logout(request)
    messages.info(request, 'You have been logged out successfully.')
    return redirect('login')

@login_required
def dashboard(request):
    """Main dashboard - redirects based on user role"""
    user = request.user
    # Get statistics
    if user.is_admin:
        return redirect('attendance:course_list')
    elif user.is_teacher:
        return redirect('teacher_dashboard')
    elif user.is_student:
        return redirect('student_dashboard')
    elif user.is_student_affair:
        return redirect('student_affair_dashboard')
    elif user.is_dean:
        return redirect('dean_dashboard')
    else:
        messages.error(request, 'Invalid user role.')
        return redirect('login')

@login_required
def admin_dashboard(request):
    """Enhanced Admin dashboard with comprehensive system overview"""
    if not request.user.is_admin:
        messages.error(request, 'Admin access required.')
        return redirect('dashboard')
    
    from schedule.models import Schedule, Classroom
    from django.db.models import Count
    
    # System-wide statistics
    total_users = CustomUser.objects.count()
    total_students = CustomUser.objects.filter(role='student').count()
    total_teachers = CustomUser.objects.filter(role='teacher').count()
    total_deans = CustomUser.objects.filter(role='dean').count()
    total_departments = Department.objects.count()
    total_courses = Course.objects.count()
    total_classes = Class.objects.count()
    total_schedules = Schedule.objects.count()
    total_classrooms = Classroom.objects.count()
    
    # Active vs Inactive users
    active_users = CustomUser.objects.filter(is_active=True).count()
    inactive_users = CustomUser.objects.filter(is_active=False).count()
    
    # Recent activities
    recent_attendance = Attendance.objects.select_related('student', 'course', 'marked_by').order_by('-date')[:10]
    recent_users = CustomUser.objects.order_by('-date_joined')[:5]
    
    # Department statistics (use correct related_name values from academics.models)
    # Department.related_names: classes, courses, students (StudentProfile)
    department_stats = Department.objects.annotate(
        student_count=Count('students', distinct=True),
        teacher_count=Count('courses__teacher', distinct=True),
        course_count=Count('courses', distinct=True),
        class_count=Count('classes', distinct=True)
    ).order_by('-student_count')[:5]
    
    # System health indicators
    # Students without profile
    students_without_profile_qs = CustomUser.objects.filter(role='student', studentprofile__isnull=True)
    courses_without_teacher_qs = Course.objects.filter(teacher__isnull=True)
    inactive_courses_qs = Course.objects.filter(is_active=False)

    students_without_profile = students_without_profile_qs.count()
    courses_without_teacher = courses_without_teacher_qs.count()
    inactive_courses = inactive_courses_qs.count()
    
    context = {
        'total_users': total_users,
        'total_students': total_students,
        'total_teachers': total_teachers,
        'total_deans': total_deans,
        'total_departments': total_departments,
        'total_courses': total_courses,
        'total_classes': total_classes,
        'total_schedules': total_schedules,
        'total_classrooms': total_classrooms,
        'active_users': active_users,
        'inactive_users': inactive_users,
        'recent_attendance': recent_attendance,
        'recent_users': recent_users,
        'department_stats': department_stats,
        'students_without_profile': students_without_profile,
        'courses_without_teacher': courses_without_teacher,
        'inactive_courses': inactive_courses,
        # lists (limited) for details
        'students_without_profile_list': students_without_profile_qs.order_by('username')[:50],
        'courses_without_teacher_list': courses_without_teacher_qs.order_by('code')[:50],
        'inactive_courses_list': inactive_courses_qs.order_by('code')[:50],
    }
    return render(request, 'users/admin_dashboard.html', context)

@login_required
def dean_dashboard(request):
    """Enhanced Dean dashboard with department-specific management"""
    if not request.user.is_dean:
        messages.error(request, 'Dean access required.')
        return redirect('dashboard')
    
    try:
        dean_profile = request.user.dean_profile
        department = dean_profile.department
    except DeanProfile.DoesNotExist:
        messages.error(request, 'Dean profile not found. Please contact administration.')
        return redirect('dashboard')
    
    from schedule.models import Schedule, Classroom
    from django.db.models import Count, Q
    from datetime import datetime, timedelta
    
    # Department-specific statistics
    total_classes = Class.objects.filter(department=department).count()
    total_courses = Course.objects.filter(department=department).count()
    total_teachers = CustomUser.objects.filter(
        role='teacher', taught_courses__department=department
    ).distinct().count()
    total_students = CustomUser.objects.filter(
        role='student', studentprofile__department=department
    ).count()
    
    # Active vs Inactive in department
    active_students = CustomUser.objects.filter(
        role='student', 
        is_active=True,
        studentprofile__assigned_class__department=department
    ).count()
    inactive_students = total_students - active_students
    
    # Department classrooms
    department_classrooms = Classroom.objects.filter(department=department).count()
    
    # Recent activities in department
    recent_attendance = Attendance.objects.select_related('student', 'course', 'marked_by').filter(
        course__department=department
    ).order_by('-date')[:10]
    
    # Department classes with student counts (use related_name 'students' and 'courses')
    classes_with_stats = Class.objects.filter(department=department).annotate(
        student_count=Count('students', distinct=True),
        course_count=Count('courses', distinct=True)
    ).order_by('year_level', 'section')
    
    # Department courses with enrollment
    courses_with_stats = Course.objects.filter(department=department).annotate(
        enrolled_students_count=Count('class_assigned__students', distinct=True)
    ).select_related('teacher', 'class_assigned').order_by('name')[:10]
    
    # Department teachers with course loads (use related_name 'taught_courses')
    teachers_with_stats = CustomUser.objects.filter(
        role='teacher',
        taught_courses__department=department
    ).annotate(
        course_count=Count('taught_courses', filter=Q(taught_courses__department=department))
    ).distinct().order_by('-course_count')[:10]
    
    # Schedule count in department (active schedules)
    schedule_conflicts = Schedule.objects.filter(
        course__department=department,
        is_active=True
    ).count()
    
    # System health for department
    # Students in department without assigned class
    students_without_class_qs = StudentProfile.objects.select_related('student', 'assigned_class').filter(
        department=department,
        assigned_class__isnull=True
    )
    courses_without_schedule_qs = Course.objects.filter(
        department=department,
        schedules__isnull=True
    )

    students_without_class = students_without_class_qs.count()
    courses_without_schedule = courses_without_schedule_qs.count()
    
    context = {
        'dean_profile': dean_profile,
        'department': department,
        'total_classes': total_classes,
        'total_courses': total_courses,
        'total_teachers': total_teachers,
        'total_students': total_students,
        'active_students': active_students,
        'inactive_students': inactive_students,
        'department_classrooms': department_classrooms,
        'recent_attendance': recent_attendance,
        'classes_with_stats': classes_with_stats,
        'courses_with_stats': courses_with_stats,
        'teachers_with_stats': teachers_with_stats,
        'schedule_conflicts': schedule_conflicts,
        'students_without_class': students_without_class,
        'courses_without_schedule': courses_without_schedule,
        # lists (limited) for details
        'students_without_class_list': students_without_class_qs.order_by('student__username')[:50],
        'courses_without_schedule_list': courses_without_schedule_qs.order_by('code')[:50],
    }
    return render(request, 'users/dean_dashboard.html', context)

@login_required
def teacher_dashboard(request):
    """Teacher dashboard with courses and attendance overview"""
    if not request.user.is_teacher and not request.user.is_admin:
        messages.error(request, 'Teacher access required.')
        return redirect('dashboard')
    
    courses = Course.objects.filter(teacher=request.user, is_active=True)
    context = {
        'courses': courses,
        'total_courses': courses.count(),
    }
    return render(request, 'users/teacher_dashboard.html', context)

@login_required
def student_dashboard(request):
    """Student dashboard with attendance summary"""
    if not request.user.is_student and not request.user.is_admin:
        messages.error(request, 'Student access required.')
        return redirect('dashboard')
    
    try:
        student_profile = StudentProfile.objects.get(student=request.user)
        # Get only courses assigned to the student's class
        if student_profile.assigned_class:
            courses = Course.objects.filter(class_assigned=student_profile.assigned_class, is_active=True)
        else:
            courses = Course.objects.none()
        attendance_data = []
        
        for course in courses:
            total_sessions = Attendance.objects.filter(student=request.user, course=course).count()
            present_sessions = Attendance.objects.filter(
                student=request.user, course=course, status='present'
            ).count()
            percentage = round((present_sessions / total_sessions * 100) if total_sessions > 0 else 0, 2)
            
            attendance_data.append({
                'course': course,
                'total_sessions': total_sessions,
                'present_sessions': present_sessions,
                'percentage': percentage
            })
        
        context = {
            'student_profile': student_profile,
            'attendance_data': attendance_data,
            'total_courses': courses.count(),
        }
    except StudentProfile.DoesNotExist:
        context = {
            'student_profile': None,
            'attendance_data': [],
            'total_courses': 0,
        }
        messages.warning(request, 'Student profile not found. Please contact administration.')
    
    return render(request, 'users/student_dashboard.html', context)

@login_required
def student_affair_dashboard(request):
    """Student affairs dashboard for managing registrations"""
    if not request.user.is_student_affair and not request.user.is_admin:
        messages.error(request, 'Student Affairs access required.')
        return redirect('dashboard')
    
    context = {
        'total_students': CustomUser.objects.filter(role='student').count(),
        'pending_registrations': CustomUser.objects.filter(role='student', is_active=False).count(),
        'departments': Department.objects.all(),
        'recent_students': CustomUser.objects.filter(role='student').order_by('-date_joined')[:10],
    }
    return render(request, 'users/student_affair_dashboard.html', context)

# User Management Views
@login_required
def create_user(request):
    """Create a new user with user-friendly form"""
    if not request.user.is_admin:
        return HttpResponseForbidden("Admin access required.")
    
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            
            # Set default password for students as username + 123
            if user.role == 'student':
                default_password = user.username + '123'
                user.set_password(default_password)
                user.must_change_password = True
            
            user.save()
            
            # Show password info for students
            if user.role == 'student':
                messages.success(request, f'Student {user.username} created successfully! Default password: {user.username}123 (must change on first login)')
            else:
                messages.success(request, f'User {user.username} created successfully!')
            
            return redirect('manage_users')
    else:
        form = CustomUserCreationForm()
    
    return render(request, 'users/create_user.html', {'form': form})

@login_required
def manage_users(request):
    """List and manage all users"""
    if not request.user.is_admin:
        return HttpResponseForbidden("Admin access required.")
    
    users = CustomUser.objects.all().order_by('-date_joined')
    
    # Search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        users = users.filter(
            username__icontains=search_query
        ) | users.filter(
            first_name__icontains=search_query
        ) | users.filter(
            last_name__icontains=search_query
        ) | users.filter(
            email__icontains=search_query
        )
    
    # Role filter
    role_filter = request.GET.get('role', '')
    if role_filter:
        users = users.filter(role=role_filter)
    
    # Pagination
    paginator = Paginator(users, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'search_query': search_query,
        'role_filter': role_filter,
        'role_choices': CustomUser.ROLE_CHOICES,
    }
    return render(request, 'users/manage_users.html', context)

@login_required
def edit_user(request, user_id):
    """Edit user details"""
    if not request.user.is_admin:
        return HttpResponseForbidden("Admin access required.")
    
    user = get_object_or_404(CustomUser, id=user_id)
    
    if request.method == 'POST':
        form = CustomUserEditForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, f'User {user.username} updated successfully!')
            return redirect('manage_users')
    else:
        form = CustomUserEditForm(instance=user)
    
    return render(request, 'users/edit_user.html', {'form': form, 'user_obj': user})

@login_required
def delete_user(request, user_id):
    """Delete a user"""
    if not request.user.is_admin:
        return HttpResponseForbidden("Admin access required.")
    
    user = get_object_or_404(CustomUser, id=user_id)
    
    if request.method == 'POST':
        username = user.username
        user.delete()
        messages.success(request, f'User {username} deleted successfully!')
        return redirect('manage_users')
    
    return render(request, 'users/delete_user.html', {'user_obj': user})

@login_required
def create_dean_profile(request):
    """Create dean profile for a user"""
    if not request.user.is_admin:
        return HttpResponseForbidden("Admin access required.")
    
    # Pre-select department if passed as parameter
    department_id = request.GET.get('department')
    
    if request.method == 'POST':
        form = DeanProfileForm(request.POST)
        if form.is_valid():
            dean_profile = form.save()
            messages.success(request, f'Dean profile created for {dean_profile.dean.get_full_name()}!')
            return redirect('manage_dean_profiles')
    else:
        form = DeanProfileForm()
        if department_id:
            form.fields['department'].initial = department_id
    
    return render(request, 'users/create_dean_profile.html', {'form': form})

@login_required
def manage_dean_profiles(request):
    """List and manage dean profiles"""
    if not request.user.is_admin:
        return HttpResponseForbidden("Admin access required.")
    
    dean_profiles = DeanProfile.objects.select_related('dean', 'department').all()
    
    context = {
        'dean_profiles': dean_profiles,
    }
    return render(request, 'users/manage_dean_profiles.html', context)

# Student Management Views
@login_required
def manage_students(request):
    """List and manage students"""
    if not (request.user.is_admin or request.user.is_student_affair or request.user.is_dean):
        return HttpResponseForbidden("Admin, Student Affairs, or Dean access required.")
    
    students = CustomUser.objects.filter(role='student').order_by('-date_joined')
    
    # Search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        students = students.filter(
            Q(username__icontains=search_query) |
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(id__icontains=search_query)
        )
    
    # Department filter
    department_filter = request.GET.get('department', '')
    if department_filter:
        students = students.filter(studentprofile__assigned_class__department_id=department_filter)
    
    # Class filter  
    class_filter = request.GET.get('class', '')
    if class_filter:
        students = students.filter(studentprofile__assigned_class_id=class_filter)
    
    # Status filter
    status_filter = request.GET.get('status', '')
    if status_filter == 'active':
        students = students.filter(is_active=True)
    elif status_filter == 'inactive':
        students = students.filter(is_active=False)
    
    # Role-based filtering for deans - only show students from their department
    if request.user.is_dean:
        try:
            dean_profile = request.user.dean_profile
            students = students.filter(studentprofile__assigned_class__department=dean_profile.department)
        except DeanProfile.DoesNotExist:
            students = students.none()
    
    # Get counts for statistics - filter by dean's department if applicable
    if request.user.is_dean:
        try:
            dean_profile = request.user.dean_profile
            total_students = CustomUser.objects.filter(
                role='student',
                studentprofile__assigned_class__department=dean_profile.department
            ).count()
            active_students = CustomUser.objects.filter(
                role='student', 
                is_active=True,
                studentprofile__assigned_class__department=dean_profile.department
            ).count()
            inactive_students = CustomUser.objects.filter(
                role='student', 
                is_active=False,
                studentprofile__assigned_class__department=dean_profile.department
            ).count()
        except DeanProfile.DoesNotExist:
            total_students = active_students = inactive_students = 0
    else:
        total_students = CustomUser.objects.filter(role='student').count()
        active_students = CustomUser.objects.filter(role='student', is_active=True).count()
        inactive_students = CustomUser.objects.filter(role='student', is_active=False).count()
    
    # Get filter options
    departments = Department.objects.all()
    classes = Class.objects.all()
    
    # If dean, limit to their department
    if request.user.is_dean:
        try:
            dean_profile = request.user.dean_profile
            departments = departments.filter(id=dean_profile.department.id)
            classes = classes.filter(department=dean_profile.department)
        except DeanProfile.DoesNotExist:
            departments = departments.none()
            classes = classes.none()
    
    # Pagination
    paginator = Paginator(students, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'search_query': search_query,
        'status_filter': status_filter,
        'department_filter': department_filter,
        'class_filter': class_filter,
        'total_students': total_students,
        'active_students': active_students,
        'inactive_students': inactive_students,
        'departments': departments,
        'classes': classes,
    }
    return render(request, 'users/manage_students.html', context)

@login_required
def add_student(request):
    """Add a new student with automatic password generation"""
    if not (request.user.is_admin or request.user.is_student_affair or request.user.is_dean):
        return HttpResponseForbidden("Admin, Student Affairs, or Dean access required.")
    
    if request.method == 'POST':
        form = StudentForm(request.POST)
        if form.is_valid():
            student = form.save()
            # Password is automatically set in the form's save method
            default_password = student.username + '123'
            messages.success(request, 
                f'Student {student.get_full_name() or student.username} registered successfully! '
                f'Username: {student.username}, Default Password: {default_password} '
                f'(student must change on first login)')
            return redirect('manage_students')
    else:
        form = StudentForm()
    
    return render(request, 'users/add_student.html', {'form': form})

@login_required
def edit_student(request, student_id):
    """Edit student details"""
    if not (request.user.is_admin or request.user.is_student_affair or request.user.is_dean):
        return HttpResponseForbidden("Admin, Student Affairs, or Dean access required.")
    
    student = get_object_or_404(CustomUser, id=student_id, role='student')
    
    if request.method == 'POST':
        form = StudentForm(request.POST, instance=student)
        if form.is_valid():
            form.save()
            messages.success(request, f'Student {student.get_full_name() or student.username} updated successfully!')
            return redirect('manage_students')
    else:
        form = StudentForm(instance=student)
    
    return render(request, 'users/edit_student.html', {'form': form, 'student': student})

@login_required
def delete_student(request, student_id):
    """Delete a student"""
    if not (request.user.is_admin or request.user.is_student_affair or request.user.is_dean):
        return HttpResponseForbidden("Admin, Student Affairs, or Dean access required.")
    
    student = get_object_or_404(CustomUser, id=student_id, role='student')
    
    if request.method == 'POST':
        student_name = student.get_full_name() or student.username
        student.delete()
        messages.success(request, f'Student {student_name} deleted successfully!')
        return redirect('manage_students')
    
    return render(request, 'users/delete_student.html', {'student': student})

@login_required
def student_reports(request):
    """Student reports and analytics"""
    if not (request.user.is_admin or request.user.is_student_affair or request.user.is_dean):
        return HttpResponseForbidden("Admin, Student Affairs, or Dean access required.")
    
    # Get filter parameters
    department_filter = request.GET.get('department', '')
    search_query = request.GET.get('search', '')
    
    # Base queryset for students
    students = CustomUser.objects.filter(role='student')
    
    # Apply dean department restrictions
    if request.user.is_dean:
        try:
            dean_profile = request.user.dean_profile
            students = students.filter(studentprofile__assigned_class__department=dean_profile.department)
        except DeanProfile.DoesNotExist:
            students = students.none()
    
    # Apply filters
    if search_query:
        students = students.filter(
            Q(username__icontains=search_query) |
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(email__icontains=search_query)
        )
    
    if department_filter:
        students = students.filter(studentprofile__assigned_class__department_id=department_filter)
    
    # Apply class filter
    class_filter = request.GET.get('class', '')
    if class_filter:
        students = students.filter(studentprofile__assigned_class_id=class_filter)
    
    # Apply course filter
    course_filter = request.GET.get('course', '')
    if course_filter:
        students = students.filter(studentprofile__courses__id=course_filter)
    
    # Get departments for filter dropdown
    departments = Department.objects.all()
    if request.user.is_dean:
        try:
            dean_profile = request.user.dean_profile
            departments = departments.filter(id=dean_profile.department.id)
        except DeanProfile.DoesNotExist:
            departments = departments.none()
    
    total_students = students.count()
    
    context = {
        'total_students': total_students,
        'recent_students': students.order_by('-date_joined')[:50],
        'departments': departments,
        'selected_department': department_filter,
        'selected_class': class_filter,
        'selected_course': course_filter,
        'search_query': search_query,
    }
    return render(request, 'users/student_reports.html', context)

@login_required
def student_detail_report(request, student_id):
    """Individual student detailed attendance report"""
    if not (request.user.is_admin or request.user.is_student_affair or request.user.is_dean):
        return HttpResponseForbidden("Admin, Student Affairs, or Dean access required.")
    
    student = get_object_or_404(CustomUser, id=student_id, role='student')
    
    # Check dean department restrictions
    if request.user.is_dean:
        try:
            dean_profile = request.user.dean_profile
            if not student.studentprofile or student.studentprofile.assigned_class.department != dean_profile.department:
                return HttpResponseForbidden("Access denied to this student.")
        except (DeanProfile.DoesNotExist, AttributeError):
            return HttpResponseForbidden("Dean profile not found.")
    
    context = {
        'student': student,
    }
    return render(request, 'attendance/student_detail_report.html', context)

# Excel Export Views
@login_required
def export_students_excel(request):
    """Export students data to Excel"""
    if not (request.user.is_admin or request.user.is_student_affair):
        return HttpResponseForbidden("Admin or Student Affairs access required.")
    
    # Create workbook and worksheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Students"
    
    # Define styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Headers
    headers = [
        'ID', 'Username', 'First Name', 'Last Name', 'Email', 
        'Status', 'Date Joined', 'Has Profile', 'Enrolled Courses'
    ]
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Get students data
    students = CustomUser.objects.filter(role='student').order_by('username')
    
    # Add data rows
    for row, student in enumerate(students, 2):
        try:
            profile = student.studentprofile
            has_profile = "Yes"
            course_count = profile.courses.count()
        except StudentProfile.DoesNotExist:
            has_profile = "No"
            course_count = 0
        
        ws.cell(row=row, column=1, value=student.id)
        ws.cell(row=row, column=2, value=student.username)
        ws.cell(row=row, column=3, value=student.first_name or "")
        ws.cell(row=row, column=4, value=student.last_name or "")
        ws.cell(row=row, column=5, value=student.email or "")
        ws.cell(row=row, column=6, value="Active" if student.is_active else "Inactive")
        ws.cell(row=row, column=7, value=student.date_joined.strftime('%Y-%m-%d'))
        ws.cell(row=row, column=8, value=has_profile)
        ws.cell(row=row, column=9, value=course_count)
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Create response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="students_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx"'
    
    wb.save(response)
    return response

# Bulk Student Import Views
@login_required
def bulk_import_students(request):
    """Bulk import students from CSV/Excel file"""
    if not (request.user.is_admin or request.user.is_student_affair):
        return HttpResponseForbidden("Admin or Student Affairs access required.")
    
    if request.method == 'POST':
        if 'file' not in request.FILES:
            messages.error(request, 'Please select a file to upload.')
            return render(request, 'users/bulk_import_students.html')
        
        file = request.FILES['file']
        if not file.name.endswith(('.csv', '.xlsx', '.xls')):
            messages.error(request, 'Please upload a CSV or Excel file.')
            return render(request, 'users/bulk_import_students.html')
        
        try:
            success_count = 0
            error_count = 0
            errors = []
            
            with transaction.atomic():
                if file.name.endswith('.csv'):
                    # Handle CSV file
                    decoded_file = file.read().decode('utf-8')
                    csv_data = csv.DictReader(io.StringIO(decoded_file))
                    
                    for row_num, row in enumerate(csv_data, start=2):
                        try:
                            result = process_student_row(row, row_num)
                            if result['success']:
                                success_count += 1
                            else:
                                error_count += 1
                                errors.append(result['error'])
                        except Exception as e:
                            error_count += 1
                            errors.append(f"Row {row_num}: {str(e)}")
                
                else:
                    # Handle Excel file
                    wb = openpyxl.load_workbook(file)
                    ws = wb.active
                    
                    # Get headers from first row
                    headers = [cell.value for cell in ws[1]]
                    
                    for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                        try:
                            # Convert row to dictionary
                            row_dict = dict(zip(headers, row))
                            result = process_student_row(row_dict, row_num)
                            if result['success']:
                                success_count += 1
                            else:
                                error_count += 1
                                errors.append(result['error'])
                        except Exception as e:
                            error_count += 1
                            errors.append(f"Row {row_num}: {str(e)}")
            
            # Show results
            if success_count > 0:
                messages.success(request, f'Successfully imported {success_count} students.')
            if error_count > 0:
                error_msg = f'{error_count} errors occurred:\n' + '\n'.join(errors[:10])
                if len(errors) > 10:
                    error_msg += f'\n... and {len(errors) - 10} more errors.'
                messages.error(request, error_msg)
            
            if success_count > 0:
                return redirect('manage_students')
                
        except Exception as e:
            messages.error(request, f'Error processing file: {str(e)}')
    
    return render(request, 'users/bulk_import_students.html')

def process_student_row(row, row_num):
    """Process a single student row from CSV/Excel"""
    try:
        # Required fields
        username = str(row.get('username', '')).strip()
        first_name = str(row.get('first_name', '')).strip()
        last_name = str(row.get('last_name', '')).strip()
        email = str(row.get('email', '')).strip()
        
        # Validate required fields
        if not username:
            return {'success': False, 'error': f'Row {row_num}: Username is required'}
        if not first_name:
            return {'success': False, 'error': f'Row {row_num}: First name is required'}
        if not last_name:
            return {'success': False, 'error': f'Row {row_num}: Last name is required'}
        
        # Check if user already exists
        if CustomUser.objects.filter(username=username).exists():
            return {'success': False, 'error': f'Row {row_num}: Username "{username}" already exists'}
        
        if email and CustomUser.objects.filter(email=email).exists():
            return {'success': False, 'error': f'Row {row_num}: Email "{email}" already exists'}
        
        # Create user
        user = CustomUser.objects.create_user(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email or '',
            role='student',
            is_active=True
        )
        
        # Set default password (should be changed on first login)
        default_password = 'student123'  # You can make this configurable
        user.set_password(default_password)
        user.save()
        
        # Create student profile
        StudentProfile.objects.create(user=user)
        
        return {'success': True, 'error': None}
        
    except Exception as e:
        return {'success': False, 'error': f'Row {row_num}: {str(e)}'}

@login_required
def download_student_template(request):
    """Download CSV template for bulk student import"""
    if not (request.user.is_admin or request.user.is_student_affair):
        return HttpResponseForbidden("Admin or Student Affairs access required.")
    
    # Create CSV response
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="student_import_template.csv"'
    
    writer = csv.writer(response)
    
    # Write header
    writer.writerow(['username', 'first_name', 'last_name', 'email'])
    
    # Write sample data
    writer.writerow(['john_doe', 'John', 'Doe', 'john.doe@university.edu'])
    writer.writerow(['jane_smith', 'Jane', 'Smith', 'jane.smith@university.edu'])
    writer.writerow(['mike_johnson', 'Michael', 'Johnson', 'mike.johnson@university.edu'])
    writer.writerow(['sarah_wilson', 'Sarah', 'Wilson', 'sarah.wilson@university.edu'])
    writer.writerow(['david_brown', 'David', 'Brown', 'david.brown@university.edu'])
    
    return response

@login_required
def download_sample_students_excel(request):
    """Download Excel template with sample student data"""
    if not (request.user.is_admin or request.user.is_student_affair):
        return HttpResponseForbidden("Admin or Student Affairs access required.")
    
    # Create workbook and worksheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Student Import Template"
    
    # Define styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Headers
    headers = ['username', 'first_name', 'last_name', 'email']
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Sample data
    sample_students = [
        ['alex_garcia', 'Alexander', 'Garcia', 'alex.garcia@university.edu'],
        ['emma_davis', 'Emma', 'Davis', 'emma.davis@university.edu'],
        ['ryan_miller', 'Ryan', 'Miller', 'ryan.miller@university.edu'],
        ['sophia_anderson', 'Sophia', 'Anderson', 'sophia.anderson@university.edu'],
        ['james_taylor', 'James', 'Taylor', 'james.taylor@university.edu'],
        ['olivia_thomas', 'Olivia', 'Thomas', 'olivia.thomas@university.edu'],
        ['william_jackson', 'William', 'Jackson', 'william.jackson@university.edu'],
        ['ava_white', 'Ava', 'White', 'ava.white@university.edu'],
        ['benjamin_harris', 'Benjamin', 'Harris', 'benjamin.harris@university.edu'],
        ['mia_martin', 'Mia', 'Martin', 'mia.martin@university.edu'],
        ['lucas_thompson', 'Lucas', 'Thompson', 'lucas.thompson@university.edu'],
        ['charlotte_garcia', 'Charlotte', 'Garcia', 'charlotte.garcia@university.edu'],
        ['henry_martinez', 'Henry', 'Martinez', 'henry.martinez@university.edu'],
        ['amelia_robinson', 'Amelia', 'Robinson', 'amelia.robinson@university.edu'],
        ['alexander_clark', 'Alexander', 'Clark', 'alexander.clark@university.edu'],
        ['harper_rodriguez', 'Harper', 'Rodriguez', 'harper.rodriguez@university.edu'],
        ['sebastian_lewis', 'Sebastian', 'Lewis', 'sebastian.lewis@university.edu'],
        ['evelyn_lee', 'Evelyn', 'Lee', 'evelyn.lee@university.edu'],
        ['jack_walker', 'Jack', 'Walker', 'jack.walker@university.edu'],
        ['abigail_hall', 'Abigail', 'Hall', 'abigail.hall@university.edu']
    ]
    
    # Add sample data
    for row, student_data in enumerate(sample_students, 2):
        for col, value in enumerate(student_data, 1):
            ws.cell(row=row, column=col, value=value)
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Add instructions sheet
    instructions_ws = wb.create_sheet("Instructions")
    instructions = [
        "BULK STUDENT IMPORT INSTRUCTIONS",
        "",
        "1. Fill in the student data in the 'Student Import Template' sheet",
        "2. Required fields: username, first_name, last_name",
        "3. Optional fields: email",
        "4. Username must be unique across the system",
        "5. Email must be unique if provided",
        "6. Default password will be set to 'student123' for all imported students",
        "7. Students should change their password on first login",
        "8. Save the file and upload it through the bulk import interface",
        "",
        "FIELD DESCRIPTIONS:",
        "- username: Unique identifier for login (no spaces, special characters allowed: _ -)",
        "- first_name: Student's first name",
        "- last_name: Student's last name", 
        "- email: Student's email address (optional but recommended)",
        "",
        "SAMPLE DATA:",
        "The template sheet contains 20 sample student records for testing.",
        "You can replace this data with your actual student information.",
        "",
        "NOTE: All imported students will be assigned the 'student' role automatically."
    ]
    
    for row, instruction in enumerate(instructions, 1):
        instructions_ws.cell(row=row, column=1, value=instruction)
        if row == 1:  # Title
            instructions_ws.cell(row=row, column=1).font = Font(bold=True, size=14)
    
    # Auto-adjust instructions column width
    instructions_ws.column_dimensions['A'].width = 80
    
    # Create response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="student_import_template_with_samples.xlsx"'
    
    wb.save(response)
    return response

@login_required
def export_users_excel(request):
    """Export all users data to Excel"""
    if not request.user.is_admin:
        return HttpResponseForbidden("Admin access required.")
    
    # Create workbook and worksheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Users"
    
    # Define styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Headers
    headers = [
        'ID', 'Username', 'First Name', 'Last Name', 'Email', 
        'Role', 'Status', 'Date Joined', 'Last Login'
    ]
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Get users data
    users = CustomUser.objects.all().order_by('role', 'username')
    
    # Add data rows
    for row, user in enumerate(users, 2):
        ws.cell(row=row, column=1, value=user.id)
        ws.cell(row=row, column=2, value=user.username)
        ws.cell(row=row, column=3, value=user.first_name or "")
        ws.cell(row=row, column=4, value=user.last_name or "")
        ws.cell(row=row, column=5, value=user.email or "")
        ws.cell(row=row, column=6, value=user.get_role_display())
        ws.cell(row=row, column=7, value="Active" if user.is_active else "Inactive")
        ws.cell(row=row, column=8, value=user.date_joined.strftime('%Y-%m-%d'))
        ws.cell(row=row, column=9, value=user.last_login.strftime('%Y-%m-%d %H:%M') if user.last_login else "Never")
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Create response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="users_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx"'
    
    wb.save(response)
    return response

# Bulk Student Import Views
@login_required
def bulk_import_students(request):
    """Bulk import students from CSV/Excel file"""
    if not (request.user.is_admin or request.user.is_student_affair):
        return HttpResponseForbidden("Admin or Student Affairs access required.")
    
    if request.method == 'POST':
        if 'file' not in request.FILES:
            messages.error(request, 'Please select a file to upload.')
            return render(request, 'users/bulk_import_students.html')
        
        file = request.FILES['file']
        if not file.name.endswith(('.csv', '.xlsx', '.xls')):
            messages.error(request, 'Please upload a CSV or Excel file.')
            return render(request, 'users/bulk_import_students.html')
        
        try:
            success_count = 0
            error_count = 0
            errors = []
            
            with transaction.atomic():
                if file.name.endswith('.csv'):
                    # Handle CSV file
                    decoded_file = file.read().decode('utf-8')
                    csv_data = csv.DictReader(io.StringIO(decoded_file))
                    
                    for row_num, row in enumerate(csv_data, start=2):
                        try:
                            result = process_student_row(row, row_num)
                            if result['success']:
                                success_count += 1
                            else:
                                error_count += 1
                                errors.append(result['error'])
                        except Exception as e:
                            error_count += 1
                            errors.append(f"Row {row_num}: {str(e)}")
                
                else:
                    # Handle Excel file
                    wb = openpyxl.load_workbook(file)
                    ws = wb.active
                    
                    # Get headers from first row
                    headers = [cell.value for cell in ws[1]]
                    
                    for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                        try:
                            # Convert row to dictionary
                            row_dict = dict(zip(headers, row))
                            result = process_student_row(row_dict, row_num)
                            if result['success']:
                                success_count += 1
                            else:
                                error_count += 1
                                errors.append(result['error'])
                        except Exception as e:
                            error_count += 1
                            errors.append(f"Row {row_num}: {str(e)}")
            
            # Show results
            if success_count > 0:
                messages.success(request, f'Successfully imported {success_count} students.')
            if error_count > 0:
                error_msg = f'{error_count} errors occurred:\n' + '\n'.join(errors[:10])
                if len(errors) > 10:
                    error_msg += f'\n... and {len(errors) - 10} more errors.'
                messages.error(request, error_msg)
            
            if success_count > 0:
                return redirect('manage_students')
                
        except Exception as e:
            messages.error(request, f'Error processing file: {str(e)}')
    
    return render(request, 'users/bulk_import_students.html')

def process_student_row(row, row_num):
    """Process a single student row from CSV/Excel"""
    try:
        # Required fields
        username = str(row.get('username', '')).strip()
        first_name = str(row.get('first_name', '')).strip()
        last_name = str(row.get('last_name', '')).strip()
        email = str(row.get('email', '')).strip()
        
        # Validate required fields
        if not username:
            return {'success': False, 'error': f'Row {row_num}: Username is required'}
        if not first_name:
            return {'success': False, 'error': f'Row {row_num}: First name is required'}
        if not last_name:
            return {'success': False, 'error': f'Row {row_num}: Last name is required'}
        
        # Check if user already exists
        if CustomUser.objects.filter(username=username).exists():
            return {'success': False, 'error': f'Row {row_num}: Username "{username}" already exists'}
        
        if email and CustomUser.objects.filter(email=email).exists():
            return {'success': False, 'error': f'Row {row_num}: Email "{email}" already exists'}
        
        # Create user
        user = CustomUser.objects.create_user(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email or '',
            role='student',
            is_active=True
        )
        
        # Set default password (should be changed on first login)
        default_password = 'student123'  # You can make this configurable
        user.set_password(default_password)
        user.save()
        
        # Create student profile
        StudentProfile.objects.create(user=user)
        
        return {'success': True, 'error': None}
        
    except Exception as e:
        return {'success': False, 'error': f'Row {row_num}: {str(e)}'}

@login_required
def download_student_template(request):
    """Download CSV template for bulk student import"""
    if not (request.user.is_admin or request.user.is_student_affair):
        return HttpResponseForbidden("Admin or Student Affairs access required.")
    
    # Create CSV response
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="student_import_template.csv"'
    
    writer = csv.writer(response)
    
    # Write header
    writer.writerow(['username', 'first_name', 'last_name', 'email'])
    
    # Write sample data
    writer.writerow(['john_doe', 'John', 'Doe', 'john.doe@university.edu'])
    writer.writerow(['jane_smith', 'Jane', 'Smith', 'jane.smith@university.edu'])
    writer.writerow(['mike_johnson', 'Michael', 'Johnson', 'mike.johnson@university.edu'])
    writer.writerow(['sarah_wilson', 'Sarah', 'Wilson', 'sarah.wilson@university.edu'])
    writer.writerow(['david_brown', 'David', 'Brown', 'david.brown@university.edu'])
    
    return response

@login_required
def download_sample_students_excel(request):
    """Download Excel template with sample student data"""
    if not (request.user.is_admin or request.user.is_student_affair):
        return HttpResponseForbidden("Admin or Student Affairs access required.")
    
    # Create workbook and worksheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Student Import Template"
    
    # Define styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Headers
    headers = ['username', 'first_name', 'last_name', 'email']
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Sample data
    sample_students = [
        ['alex_garcia', 'Alexander', 'Garcia', 'alex.garcia@university.edu'],
        ['emma_davis', 'Emma', 'Davis', 'emma.davis@university.edu'],
        ['ryan_miller', 'Ryan', 'Miller', 'ryan.miller@university.edu'],
        ['sophia_anderson', 'Sophia', 'Anderson', 'sophia.anderson@university.edu'],
        ['james_taylor', 'James', 'Taylor', 'james.taylor@university.edu'],
        ['olivia_thomas', 'Olivia', 'Thomas', 'olivia.thomas@university.edu'],
        ['william_jackson', 'William', 'Jackson', 'william.jackson@university.edu'],
        ['ava_white', 'Ava', 'White', 'ava.white@university.edu'],
        ['benjamin_harris', 'Benjamin', 'Harris', 'benjamin.harris@university.edu'],
        ['mia_martin', 'Mia', 'Martin', 'mia.martin@university.edu'],
        ['lucas_thompson', 'Lucas', 'Thompson', 'lucas.thompson@university.edu'],
        ['charlotte_garcia', 'Charlotte', 'Garcia', 'charlotte.garcia@university.edu'],
        ['henry_martinez', 'Henry', 'Martinez', 'henry.martinez@university.edu'],
        ['amelia_robinson', 'Amelia', 'Robinson', 'amelia.robinson@university.edu'],
        ['alexander_clark', 'Alexander', 'Clark', 'alexander.clark@university.edu'],
        ['harper_rodriguez', 'Harper', 'Rodriguez', 'harper.rodriguez@university.edu'],
        ['sebastian_lewis', 'Sebastian', 'Lewis', 'sebastian.lewis@university.edu'],
        ['evelyn_lee', 'Evelyn', 'Lee', 'evelyn.lee@university.edu'],
        ['jack_walker', 'Jack', 'Walker', 'jack.walker@university.edu'],
        ['abigail_hall', 'Abigail', 'Hall', 'abigail.hall@university.edu']
    ]
    
    # Add sample data
    for row, student_data in enumerate(sample_students, 2):
        for col, value in enumerate(student_data, 1):
            ws.cell(row=row, column=col, value=value)
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Add instructions sheet
    instructions_ws = wb.create_sheet("Instructions")
    instructions = [
        "BULK STUDENT IMPORT INSTRUCTIONS",
        "",
        "1. Fill in the student data in the 'Student Import Template' sheet",
        "2. Required fields: username, first_name, last_name",
        "3. Optional fields: email",
        "4. Username must be unique across the system",
        "5. Email must be unique if provided",
        "6. Default password will be set to 'student123' for all imported students",
        "7. Students should change their password on first login",
        "8. Save the file and upload it through the bulk import interface",
        "",
        "FIELD DESCRIPTIONS:",
        "- username: Unique identifier for login (no spaces, special characters allowed: _ -)",
        "- first_name: Student's first name",
        "- last_name: Student's last name", 
        "- email: Student's email address (optional but recommended)",
        "",
        "SAMPLE DATA:",
        "The template sheet contains 20 sample student records for testing.",
        "You can replace this data with your actual student information.",
        "",
        "NOTE: All imported students will be assigned the 'student' role automatically."
    ]
    
    for row, instruction in enumerate(instructions, 1):
        instructions_ws.cell(row=row, column=1, value=instruction)
        if row == 1:  # Title
            instructions_ws.cell(row=row, column=1).font = Font(bold=True, size=14)
    
    # Auto-adjust instructions column width
    instructions_ws.column_dimensions['A'].width = 80
    
    # Create response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="student_import_template_with_samples.xlsx"'
    
    wb.save(response)
    return response

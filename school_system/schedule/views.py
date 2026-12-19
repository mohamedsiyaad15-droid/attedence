from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.core.paginator import Paginator
from django.db.models import Q, Count
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.core.exceptions import ValidationError
from .models import Classroom, Schedule, StudentCourse, ScheduleTemplate
from .forms import (ClassroomForm, ScheduleForm, StudentCourseForm, 
                   ScheduleFilterForm, BulkScheduleForm, ScheduleTemplateForm)
from academics.models import Course, Department, DeanProfile, StudentProfile
from users.models import CustomUser
import json
from datetime import datetime, timedelta
# import pandas as pd  # Optional for bulk operations

@login_required
def student_timetable(request):
    """Student personal timetable view"""
    if not request.user.is_student:
        messages.error(request, "Access denied. Students only.")
        return redirect('dashboard')
    
    try:
        student_profile = StudentProfile.objects.get(student=request.user)
        
        # Get student's enrolled courses
        if student_profile.assigned_class:
            courses = Course.objects.filter(
                class_assigned=student_profile.assigned_class,
                is_active=True
            )
        else:
            courses = Course.objects.none()
        
        # Get schedules for student's courses
        schedules = Schedule.objects.filter(
            course__in=courses,
            is_active=True
        ).select_related('course', 'classroom').order_by('day_of_week', 'start_time')
        
        # Organize schedules by day
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        day_mapping = {
            'monday': 'Monday',
            'tuesday': 'Tuesday', 
            'wednesday': 'Wednesday',
            'thursday': 'Thursday',
            'friday': 'Friday',
            'saturday': 'Saturday',
            'sunday': 'Sunday'
        }
        schedule_by_day = {day: [] for day in days}
        
        for schedule in schedules:
            day_name = day_mapping.get(schedule.day_of_week, schedule.day_of_week.capitalize())
            if day_name in schedule_by_day:
                schedule_by_day[day_name].append(schedule)
        
        context = {
            'student_profile': student_profile,
            'schedule_by_day': schedule_by_day,
            'courses': courses,
        }
        return render(request, 'schedule/student_timetable.html', context)
        
    except StudentProfile.DoesNotExist:
        messages.warning(request, 'Student profile not found. Please contact administration.')
        return redirect('student_dashboard')

# Dashboard Views
@login_required
def schedule_dashboard(request):
    """Main schedule dashboard for Deans/Admins"""
    if not (request.user.is_admin or request.user.is_dean):
        messages.error(request, "You don't have permission to access this page.")
        return redirect('attendance:course_list')
    
    # Get statistics
    total_schedules = Schedule.objects.filter(is_active=True).count()
    total_classrooms = Classroom.objects.filter(is_active=True).count()
    total_enrollments = StudentCourse.objects.filter(is_active=True).count()
    
    # Filter by department for deans
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            schedules = Schedule.objects.filter(
                course__class_assigned__department=dean_profile.department,
                is_active=True
            )[:10]
            conflicts = check_schedule_conflicts(dean_profile.department)
        except DeanProfile.DoesNotExist:
            schedules = Schedule.objects.none()
            conflicts = []
    else:
        schedules = Schedule.objects.filter(is_active=True)[:10]
        conflicts = check_schedule_conflicts()
    
    context = {
        'total_schedules': total_schedules,
        'total_classrooms': total_classrooms,
        'total_enrollments': total_enrollments,
        'recent_schedules': schedules,
        'conflicts': conflicts[:5],  # Show top 5 conflicts
        'conflict_count': len(conflicts),
    }
    return render(request, 'schedule/dashboard.html', context)

# Classroom Management
@login_required
def classroom_list(request):
    """List all classrooms"""
    if not (request.user.is_admin or request.user.is_dean):
        messages.error(request, "You don't have permission to access this page.")
        return redirect('attendance:course_list')
    
    classrooms = Classroom.objects.filter(is_active=True)
    
    # Filter by department for deans
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            classrooms = classrooms.filter(department=dean_profile.department)
        except DeanProfile.DoesNotExist:
            classrooms = Classroom.objects.none()
    
    # Search functionality
    search = request.GET.get('search')
    if search:
        classrooms = classrooms.filter(
            Q(room_number__icontains=search) |
            Q(location__icontains=search) |
            Q(department__name__icontains=search)
        )
    
    paginator = Paginator(classrooms, 10)
    page_number = request.GET.get('page')
    classrooms = paginator.get_page(page_number)
    
    return render(request, 'schedule/classroom_list.html', {'classrooms': classrooms})

@login_required
def classroom_create(request):
    """Create new classroom"""
    if not (request.user.is_admin or request.user.is_dean):
        messages.error(request, "You don't have permission to access this page.")
        return redirect('attendance:course_list')
    
    if request.method == 'POST':
        form = ClassroomForm(request.POST, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Classroom created successfully!')
            return redirect('schedule:classroom_list')
    else:
        form = ClassroomForm(user=request.user)
    
    return render(request, 'schedule/classroom_form.html', {'form': form, 'title': 'Create Classroom'})

@login_required
def classroom_edit(request, pk):
    """Edit classroom"""
    classroom = get_object_or_404(Classroom, pk=pk)
    
    # Check permissions
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            if classroom.department != dean_profile.department:
                messages.error(request, "You can only edit classrooms in your department.")
                return redirect('schedule:classroom_list')
        except DeanProfile.DoesNotExist:
            messages.error(request, "You don't have permission to access this page.")
            return redirect('attendance:course_list')
    elif not request.user.is_admin:
        messages.error(request, "You don't have permission to access this page.")
        return redirect('attendance:course_list')
    
    if request.method == 'POST':
        form = ClassroomForm(request.POST, instance=classroom, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Classroom updated successfully!')
            return redirect('schedule:classroom_list')
    else:
        form = ClassroomForm(instance=classroom, user=request.user)
    
    return render(request, 'schedule/classroom_form.html', {'form': form, 'title': 'Edit Classroom'})

# Schedule Management
@login_required
def schedule_list(request):
    """List all schedules with filtering"""
    if not (request.user.is_admin or request.user.is_dean):
        messages.error(request, "You don't have permission to access this page.")
        return redirect('attendance:course_list')
    
    schedules = Schedule.objects.filter(is_active=True).select_related(
        'course', 'teacher', 'classroom', 'course__class_assigned__department'
    )
    
    # Filter by department for deans
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            schedules = schedules.filter(course__class_assigned__department=dean_profile.department)
        except DeanProfile.DoesNotExist:
            schedules = Schedule.objects.none()
    
    # Apply filters
    filter_form = ScheduleFilterForm(request.GET)
    if filter_form.is_valid():
        if filter_form.cleaned_data['department']:
            schedules = schedules.filter(course__class_assigned__department=filter_form.cleaned_data['department'])
        if filter_form.cleaned_data['course']:
            schedules = schedules.filter(course=filter_form.cleaned_data['course'])
        if filter_form.cleaned_data['teacher']:
            schedules = schedules.filter(teacher=filter_form.cleaned_data['teacher'])
        if filter_form.cleaned_data['classroom']:
            schedules = schedules.filter(classroom=filter_form.cleaned_data['classroom'])
        if filter_form.cleaned_data['day_of_week']:
            schedules = schedules.filter(day_of_week=filter_form.cleaned_data['day_of_week'])
        if filter_form.cleaned_data['semester']:
            schedules = schedules.filter(semester__icontains=filter_form.cleaned_data['semester'])
    
    paginator = Paginator(schedules, 15)
    page_number = request.GET.get('page')
    schedules = paginator.get_page(page_number)
    
    return render(request, 'schedule/schedule_list.html', {
        'schedules': schedules,
        'filter_form': filter_form
    })

@login_required
def schedule_create(request):
    """Create new schedule"""
    if not (request.user.is_admin or request.user.is_dean):
        messages.error(request, "You don't have permission to access this page.")
        return redirect('attendance:course_list')
    
    if request.method == 'POST':
        form = ScheduleForm(request.POST, user=request.user)
        if form.is_valid():
            try:
                schedule = form.save(commit=False)
                schedule.created_by = request.user
                schedule.save()
                messages.success(request, 'Schedule created successfully!')
                return redirect('schedule:schedule_list')
            except ValidationError as e:
                messages.error(request, f'Schedule conflict: {e.message}')
    else:
        form = ScheduleForm(user=request.user)
    
    return render(request, 'schedule/schedule_form.html', {'form': form, 'title': 'Create Schedule'})

@login_required
def schedule_edit(request, pk):
    """Edit schedule"""
    schedule = get_object_or_404(Schedule, pk=pk)
    
    # Check permissions
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            if schedule.course.class_assigned.department != dean_profile.department:
                messages.error(request, "You can only edit schedules in your department.")
                return redirect('schedule:schedule_list')
        except DeanProfile.DoesNotExist:
            messages.error(request, "You don't have permission to access this page.")
            return redirect('attendance:course_list')
    elif not request.user.is_admin:
        messages.error(request, "You don't have permission to access this page.")
        return redirect('attendance:course_list')
    
    if request.method == 'POST':
        form = ScheduleForm(request.POST, instance=schedule, user=request.user)
        if form.is_valid():
            try:
                form.save()
                messages.success(request, 'Schedule updated successfully!')
                return redirect('schedule:schedule_list')
            except ValidationError as e:
                messages.error(request, f'Schedule conflict: {e.message}')
    else:
        form = ScheduleForm(instance=schedule, user=request.user)
    
    return render(request, 'schedule/schedule_form.html', {'form': form, 'title': 'Edit Schedule'})

# Calendar Views
@login_required
def schedule_calendar(request):
    """Weekly calendar view of schedules"""
    # Get schedules based on user role
    if request.user.role == 'teacher':
        schedules = Schedule.objects.filter(
            teacher=request.user,
            is_active=True
        ).select_related('course', 'classroom')
        title = "My Teaching Schedule"
    elif request.user.role == 'student':
        enrolled_courses = StudentCourse.objects.filter(
            student=request.user,
            is_active=True
        ).values_list('course', flat=True)
        schedules = Schedule.objects.filter(
            course__in=enrolled_courses,
            is_active=True
        ).select_related('course', 'teacher', 'classroom')
        title = "My Course Schedule"
    elif request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            schedules = Schedule.objects.filter(
                course__class_assigned__department=dean_profile.department,
                is_active=True
            ).select_related('course', 'teacher', 'classroom')
            title = f"{dean_profile.department.name} Department Schedule"
        except DeanProfile.DoesNotExist:
            schedules = Schedule.objects.none()
            title = "Schedule"
    else:
        schedules = Schedule.objects.filter(is_active=True).select_related('course', 'teacher', 'classroom')
        title = "All Schedules"
    
    # Convert schedules to calendar format
    calendar_data = format_schedules_for_calendar(schedules)
    
    return render(request, 'schedule/calendar.html', {
        'calendar_data': json.dumps(calendar_data),
        'title': title
    })

# Student Enrollment
@login_required
def student_enrollment(request):
    """Manage student course enrollments"""
    if not (request.user.is_admin or request.user.is_dean):
        messages.error(request, "You don't have permission to access this page.")
        return redirect('attendance:course_list')
    
    if request.method == 'POST':
        form = StudentCourseForm(request.POST, user=request.user)
        if form.is_valid():
            course = form.cleaned_data['course']
            students = form.cleaned_data['students']
            semester = form.cleaned_data['semester']
            academic_year = form.cleaned_data['academic_year']
            
            enrolled_count = 0
            for student in students:
                enrollment, created = StudentCourse.objects.get_or_create(
                    student=student,
                    course=course,
                    semester=semester,
                    academic_year=academic_year,
                    defaults={'is_active': True}
                )
                if created:
                    enrolled_count += 1
            
            messages.success(request, f'Successfully enrolled {enrolled_count} students in {course.name}!')
            return redirect('schedule:student_enrollment')
    else:
        form = StudentCourseForm(user=request.user)
    
    # Get recent enrollments
    enrollments = StudentCourse.objects.filter(is_active=True).select_related(
        'student', 'course'
    )[:20]
    
    return render(request, 'schedule/student_enrollment.html', {
        'form': form,
        'enrollments': enrollments
    })

# Utility Functions
def check_schedule_conflicts(department=None):
    """Check for scheduling conflicts"""
    conflicts = []
    
    schedules = Schedule.objects.filter(is_active=True)
    if department:
        schedules = schedules.filter(course__class_assigned__department=department)
    
    for schedule in schedules:
        # Check teacher conflicts
        teacher_conflicts = Schedule.objects.filter(
            teacher=schedule.teacher,
            day_of_week=schedule.day_of_week,
            is_active=True
        ).exclude(pk=schedule.pk)
        
        for conflict in teacher_conflicts:
            if times_overlap(schedule, conflict):
                conflicts.append({
                    'type': 'teacher',
                    'message': f"Teacher {schedule.teacher.get_full_name()} has overlapping classes",
                    'schedule1': schedule,
                    'schedule2': conflict
                })
        
        # Check classroom conflicts
        room_conflicts = Schedule.objects.filter(
            classroom=schedule.classroom,
            day_of_week=schedule.day_of_week,
            is_active=True
        ).exclude(pk=schedule.pk)
        
        for conflict in room_conflicts:
            if times_overlap(schedule, conflict):
                conflicts.append({
                    'type': 'classroom',
                    'message': f"Classroom {schedule.classroom.room_number} is double-booked",
                    'schedule1': schedule,
                    'schedule2': conflict
                })
    
    return conflicts

def times_overlap(schedule1, schedule2):
    """Check if two schedules have overlapping times"""
    return (schedule1.start_time < schedule2.end_time and 
            schedule1.end_time > schedule2.start_time)

def format_schedules_for_calendar(schedules):
    """Format schedules for FullCalendar display"""
    events = []
    day_mapping = {
        'monday': 1, 'tuesday': 2, 'wednesday': 3, 'thursday': 4,
        'friday': 5, 'saturday': 6, 'sunday': 0
    }
    
    for schedule in schedules:
        events.append({
            'title': f"{schedule.course.name}\n{schedule.classroom.room_number}",
            'daysOfWeek': [day_mapping[schedule.day_of_week]],
            'startTime': schedule.start_time.strftime('%H:%M'),
            'endTime': schedule.end_time.strftime('%H:%M'),
            'backgroundColor': get_color_for_course(schedule.course),
            'extendedProps': {
                'course': schedule.course.name,
                'teacher': schedule.teacher.get_full_name(),
                'classroom': schedule.classroom.room_number,
                'credits': schedule.course.credits
            }
        })
    
    return events

def get_color_for_course(course):
    """Generate consistent color for course"""
    colors = ['#3498db', '#e74c3c', '#2ecc71', '#f39c12', '#9b59b6', '#1abc9c', '#34495e']
    return colors[hash(course.name) % len(colors)]

# API Views for AJAX
@login_required
@require_http_methods(["GET"])
def api_schedule_conflicts(request):
    """API endpoint to check for schedule conflicts"""
    course_id = request.GET.get('course_id')
    teacher_id = request.GET.get('teacher_id')
    classroom_id = request.GET.get('classroom_id')
    day_of_week = request.GET.get('day_of_week')
    start_time = request.GET.get('start_time')
    end_time = request.GET.get('end_time')
    schedule_id = request.GET.get('schedule_id')  # For editing
    
    conflicts = []
    
    if all([teacher_id, day_of_week, start_time, end_time]):
        # Check teacher conflicts
        teacher_schedules = Schedule.objects.filter(
            teacher_id=teacher_id,
            day_of_week=day_of_week,
            is_active=True
        )
        if schedule_id:
            teacher_schedules = teacher_schedules.exclude(pk=schedule_id)
        
        for schedule in teacher_schedules:
            if time_ranges_overlap(start_time, end_time, 
                                 schedule.start_time.strftime('%H:%M'), 
                                 schedule.end_time.strftime('%H:%M')):
                conflicts.append({
                    'type': 'teacher',
                    'message': f"Teacher is already scheduled for {schedule.course.name}"
                })
    
    if all([classroom_id, day_of_week, start_time, end_time]):
        # Check classroom conflicts
        room_schedules = Schedule.objects.filter(
            classroom_id=classroom_id,
            day_of_week=day_of_week,
            is_active=True
        )
        if schedule_id:
            room_schedules = room_schedules.exclude(pk=schedule_id)
        
        for schedule in room_schedules:
            if time_ranges_overlap(start_time, end_time,
                                 schedule.start_time.strftime('%H:%M'),
                                 schedule.end_time.strftime('%H:%M')):
                conflicts.append({
                    'type': 'classroom',
                    'message': f"Classroom is already booked for {schedule.course.name}"
                })
    
    return JsonResponse({'conflicts': conflicts})

def time_ranges_overlap(start1, end1, start2, end2):
    """Check if two time ranges overlap"""
    start1 = datetime.strptime(start1, '%H:%M').time()
    end1 = datetime.strptime(end1, '%H:%M').time()
    start2 = datetime.strptime(start2, '%H:%M').time()
    end2 = datetime.strptime(end2, '%H:%M').time()
    
    return start1 < end2 and end1 > start2

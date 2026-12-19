from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseForbidden
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.core.mail import send_mail
from django.conf import settings
from datetime import datetime, timedelta
from django.utils import timezone
from academics.models import Course, StudentProfile, Department, DeanProfile, Class
from users.models import CustomUser
from .models import Attendance


@login_required
def course_list(request):
    # Handle different user roles
    if request.user.is_teacher:
        courses = Course.objects.filter(teacher=request.user)
    else:
        courses = Course.objects.all()
    
    # Calculate statistics
    total_students = StudentProfile.objects.count()
    today_attendance = 85  # Placeholder
    week_attendance = 78   # Placeholder
    
    context = {
        'courses': courses,
        'total_students': total_students,
        'today_attendance': today_attendance,
        'week_attendance': week_attendance,
    }
    
    return render(request, "attendance/course_list.html", context)


@login_required
def dean_dashboard(request):
    """Dashboard for Dean users - can only manage their department"""
    if not request.user.is_dean:
        return redirect('course_list')
    
    try:
        dean_profile = DeanProfile.objects.get(dean=request.user, is_active=True)
    except DeanProfile.DoesNotExist:
        messages.error(request, 'Dean profile not found. Please contact administrator.')
        return redirect('course_list')
    
    department = dean_profile.department
    
    # Get department statistics
    classes = Class.objects.filter(department=department, is_active=True)
    courses = Course.objects.filter(department=department, is_active=True)
    teachers = CustomUser.objects.filter(
        role='teacher', 
        taught_courses__department=department
    ).distinct()
    students = CustomUser.objects.filter(
        role='student',
        studentprofile__department=department
    ).distinct()
    
    context = {
        'dean_profile': dean_profile,
        'total_classes': classes.count(),
        'total_courses': courses.count(),
        'total_teachers': teachers.count(),
        'total_students': students.count(),
        'classes': classes,
        'courses': courses,
        'teachers': teachers,
    }
    
    return render(request, 'dean_dashboard.html', context)


@login_required
def teacher_dashboard(request):
    # Filter courses based on user role
    if request.user.is_teacher:
        courses = Course.objects.filter(teacher=request.user)
    else:
        courses = Course.objects.all()
    
    total_students = StudentProfile.objects.count()
    return render(request, "attendance/teacher_dashboard.html", {
        "courses": courses,
        "total_students": total_students
    })


@login_required
def take_attendance(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    
    # Check if teacher can access this course
    if request.user.is_teacher and course.teacher != request.user:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("You can only take attendance for courses you teach.")
    
    # Get students from the class assigned to this course
    if course.class_assigned:
        students = StudentProfile.objects.filter(assigned_class=course.class_assigned, is_active=True)
    else:
        students = StudentProfile.objects.none()

    if request.method == "POST":
        for student in students:
            status = request.POST.get(str(student.student.id))
            if status:
                Attendance.objects.create(
                    student=student.student,
                    course=course,
                    status=status,
                    marked_by=request.user
                )
        return redirect("teacher_dashboard")

    return render(request, "attendance/take_attendance.html", {"course": course, "students": students})


@login_required
def admin_reports(request):
    # Filter data based on user role
    if request.user.is_teacher:
        # Teachers only see their own courses and related data
        teacher_courses = Course.objects.filter(teacher=request.user)
        total_courses = teacher_courses.count()
        
        # Get students enrolled in teacher's courses
        teacher_students = CustomUser.objects.filter(
            role='student',
            studentprofile__courses__in=teacher_courses
        ).distinct()
        total_students = teacher_students.count()
        
        # Department stats only for departments that have the teacher's courses
        teacher_departments = Department.objects.filter(
            courses__in=teacher_courses
        ).distinct()
    else:
        # Admins see all data
        total_courses = Course.objects.count()
        total_students = CustomUser.objects.filter(role='student').count()
        teacher_departments = Department.objects.all()
        teacher_courses = Course.objects.all()
    
    # Department-wise statistics
    dept_stats = []
    for dept in teacher_departments:
        if request.user.is_teacher:
            # Only courses in this department that the teacher teaches
            dept_courses = teacher_courses.filter(department=dept)
            dept_students = CustomUser.objects.filter(
                role='student', 
                studentprofile__courses__in=dept_courses
            ).distinct()
        else:
            dept_students = CustomUser.objects.filter(role='student', studentprofile__department=dept)
            dept_courses = Course.objects.filter(department=dept)
        
        # Calculate attendance rate for this department
        present_count = Attendance.objects.filter(
            course__in=dept_courses, 
            status='present'
        ).count()
        total_count = Attendance.objects.filter(course__in=dept_courses).count()
        attendance_rate = round((present_count / total_count * 100) if total_count > 0 else 0)
        
        dept_stats.append({
            'name': dept.name,
            'students': dept_students.count(),
            'courses': dept_courses.count(),
            'attendance_rate': attendance_rate
        })
    
    # Course-wise attendance - filter by user role
    if request.user.is_teacher:
        courses = Course.objects.filter(teacher=request.user)
    else:
        courses = Course.objects.all()
    
    course_stats = []
    course_stats_json = []
    
    for course in courses:
        present_count = Attendance.objects.filter(course=course, status='present').count()
        total_count = Attendance.objects.filter(course=course).count()
        attendance_rate = round((present_count / total_count * 100) if total_count > 0 else 0)
        
        # For template display (with objects)
        course_stats.append({
            'course': course,
            'attendance_rate': attendance_rate,
            'total_sessions': total_count
        })
        
        # For JSON serialization (without objects)
        course_stats_json.append({
            'course_name': course.name,
            'course_code': course.code,
            'attendance_rate': attendance_rate,
            'total_sessions': total_count
        })
    
    context = {
        'total_courses': total_courses,
        'total_students': total_students,
        'dept_stats': dept_stats,
        'course_stats': course_stats,
        'course_stats_json': course_stats_json,
    }
    return render(request, "attendance/admin_reports.html", context)


@login_required
def course_report(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    
    # Check if teacher can access this course report
    if request.user.is_teacher and course.teacher != request.user:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("You can only view reports for courses you teach.")
    
    students = StudentProfile.objects.filter(courses=course)
    
    # Get attendance data for charts
    attendance_data = []
    attendance_data_json = []
    
    for student in students:
        present_count = Attendance.objects.filter(
            student=student.student, 
            course=course, 
            status='present'
        ).count()
        total_count = Attendance.objects.filter(
            student=student.student, 
            course=course
        ).count()
        attendance_rate = round((present_count / total_count * 100) if total_count > 0 else 0)
        
        # For template display (with objects)
        attendance_data.append({
            'student': student,
            'present_count': present_count,
            'total_count': total_count,
            'attendance_rate': attendance_rate
        })
        
        # For JSON serialization (without objects)
        attendance_data_json.append({
            'student_name': f"{student.student.first_name} {student.student.last_name}",
            'student_id': student.student_id,
            'present_count': present_count,
            'total_count': total_count,
            'attendance_rate': attendance_rate
        })
    
    context = {
        'course': course,
        'attendance_data': attendance_data,
        'attendance_data_json': attendance_data_json,
    }
    return render(request, "attendance/course_report.html", context)


@login_required
def student_reports(request):
    """Student attendance reports - students see only their own data"""
    if not (request.user.is_student or request.user.is_admin or request.user.is_student_affair):
        messages.error(request, 'Access denied.')
        return redirect('student_dashboard')
    
    # If student, show only their own reports
    if request.user.is_student:
        try:
            from academics.models import StudentProfile
            student_profile = StudentProfile.objects.get(student=request.user)
            
            # Get courses from student's class
            if student_profile.assigned_class:
                from academics.models import Course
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
                'is_student_view': True,
            }
            return render(request, 'attendance/student_personal_reports.html', context)
        
        except StudentProfile.DoesNotExist:
            messages.warning(request, 'Student profile not found. Please contact administration.')
            return redirect('student_dashboard')

@login_required  
def admin_student_reports(request):
    """View for filtering and displaying individual student reports"""
    from academics.models import Department
    
    # Get filter parameters
    department_id = request.GET.get('department')
    course_id = request.GET.get('course')
    student_name = request.GET.get('student_name', '').strip()
    
    # Get all departments and courses for filter dropdowns
    departments = Department.objects.all()
    
    # Filter courses based on user role
    if request.user.is_teacher:
        courses = Course.objects.filter(teacher=request.user)
    else:
        courses = Course.objects.all()
    
    # Filter courses by department if selected
    if department_id:
        courses = courses.filter(department_id=department_id)
    
    # Get students based on filters
    students = StudentProfile.objects.all()
    
    if department_id:
        students = students.filter(department_id=department_id)
    
    if course_id:
        students = students.filter(courses__id=course_id)
        # Additional check for teachers - only show students from their courses
        if request.user.is_teacher:
            teacher_courses = Course.objects.filter(teacher=request.user)
            students = students.filter(courses__in=teacher_courses)
    
    if student_name:
        from django.db import models as django_models
        students = students.filter(
            django_models.Q(student__first_name__icontains=student_name) |
            django_models.Q(student__last_name__icontains=student_name) |
            django_models.Q(student__username__icontains=student_name)
        )
    
    # Filter students for teachers - only show students from their courses
    if request.user.is_teacher and not course_id:
        teacher_courses = Course.objects.filter(teacher=request.user)
        students = students.filter(courses__in=teacher_courses).distinct()
    
    # Prepare student data with attendance summary
    student_data = []
    for student in students:
        # For teachers, only count attendance from their courses
        if request.user.is_teacher:
            teacher_courses = Course.objects.filter(teacher=request.user)
            total_attendance = Attendance.objects.filter(
                student=student.student, 
                course__in=teacher_courses
            ).count()
            present_count = Attendance.objects.filter(
                student=student.student, 
                status='present',
                course__in=teacher_courses
            ).count()
        else:
            total_attendance = Attendance.objects.filter(student=student.student).count()
            present_count = Attendance.objects.filter(student=student.student, status='present').count()
        
        attendance_rate = round((present_count / total_attendance * 100) if total_attendance > 0 else 0)
        
        student_data.append({
            'student': student,
            'total_attendance': total_attendance,
            'present_count': present_count,
            'attendance_rate': attendance_rate
        })
    
    context = {
        'departments': departments,
        'courses': courses,
        'student_data': student_data,
        'selected_department': department_id,
        'selected_course': course_id,
        'student_name': student_name,
    }
    return render(request, "attendance/student_reports.html", context)


@login_required
def individual_student_report(request, student_id):
    """Detailed report for a specific student"""
    from django.db import models
    from django.http import HttpResponseForbidden
    
    student_profile = get_object_or_404(StudentProfile, id=student_id)
    student = student_profile.student
    
    # Check if teacher can access this student's report
    if request.user.is_teacher:
        # Teachers can only view reports for students in their courses
        teacher_courses = Course.objects.filter(teacher=request.user)
        student_courses = student_profile.courses.all()
        
        # Check if there's any overlap between teacher's courses and student's courses
        common_courses = teacher_courses.filter(id__in=student_courses.values_list('id', flat=True))
        if not common_courses.exists():
            return HttpResponseForbidden("You can only view reports for students enrolled in your courses.")
        
        # Filter courses to only show teacher's courses
        courses = common_courses
    else:
        # Admins can see all courses the student is enrolled in
        courses = student_profile.courses.all()
    
    # Course-wise attendance data
    course_attendance = []
    for course in courses:
        total_sessions = Attendance.objects.filter(student=student, course=course).count()
        present_sessions = Attendance.objects.filter(student=student, course=course, status='present').count()
        late_sessions = Attendance.objects.filter(student=student, course=course, status='late').count()
        absent_sessions = Attendance.objects.filter(student=student, course=course, status='absent').count()
        
        attendance_rate = round((present_sessions / total_sessions * 100) if total_sessions > 0 else 0)
        
        course_attendance.append({
            'course': course,
            'total_sessions': total_sessions,
            'present_sessions': present_sessions,
            'late_sessions': late_sessions,
            'absent_sessions': absent_sessions,
            'attendance_rate': attendance_rate
        })
    
    # Recent attendance records (last 10) - filter by accessible courses
    if request.user.is_teacher:
        recent_attendance = Attendance.objects.filter(student=student, course__in=courses).order_by('-date')[:10]
    else:
        recent_attendance = Attendance.objects.filter(student=student).order_by('-date')[:10]
    
    # Monthly attendance trend (last 6 months)
    from datetime import datetime, timedelta
    from django.utils import timezone
    
    monthly_data = []
    for i in range(6):
        month_start = timezone.now().replace(day=1) - timedelta(days=30*i)
        month_end = month_start + timedelta(days=30)
        
        if request.user.is_teacher:
            month_total = Attendance.objects.filter(
                student=student,
                course__in=courses,
                date__gte=month_start,
                date__lt=month_end
            ).count()
            
            month_present = Attendance.objects.filter(
                student=student,
                course__in=courses,
                date__gte=month_start,
                date__lt=month_end,
                status='present'
            ).count()
        else:
            month_total = Attendance.objects.filter(
                student=student,
                date__gte=month_start,
                date__lt=month_end
            ).count()
            
            month_present = Attendance.objects.filter(
                student=student,
                date__gte=month_start,
                date__lt=month_end,
                status='present'
            ).count()
        
        month_rate = round((month_present / month_total * 100) if month_total > 0 else 0)
        
        monthly_data.append({
            'month': month_start.strftime('%B %Y'),
            'total': month_total,
            'present': month_present,
            'rate': month_rate
        })
    
    monthly_data.reverse()  # Show oldest to newest
    
    # Overall statistics - filter by accessible courses
    if request.user.is_teacher:
        total_attendance = Attendance.objects.filter(student=student, course__in=courses).count()
        total_present = Attendance.objects.filter(student=student, course__in=courses, status='present').count()
        total_late = Attendance.objects.filter(student=student, course__in=courses, status='late').count()
        total_absent = Attendance.objects.filter(student=student, course__in=courses, status='absent').count()
    else:
        total_attendance = Attendance.objects.filter(student=student).count()
        total_present = Attendance.objects.filter(student=student, status='present').count()
        total_late = Attendance.objects.filter(student=student, status='late').count()
        total_absent = Attendance.objects.filter(student=student, status='absent').count()
    
    overall_rate = round((total_present / total_attendance * 100) if total_attendance > 0 else 0)
    
    # Convert data to JSON-serializable format
    import json
    monthly_data_json = json.dumps(monthly_data)
    course_attendance_json = json.dumps([{
        'course': {'code': ca['course'].code, 'name': ca['course'].name},
        'attendance_rate': ca['attendance_rate']
    } for ca in course_attendance])
    
    context = {
        'student_profile': student_profile,
        'student': student,
        'course_attendance': course_attendance,
        'recent_attendance': recent_attendance,
        'monthly_data': monthly_data_json,
        'course_attendance_json': course_attendance_json,
        'total_attendance': total_attendance,
        'total_present': total_present,
        'total_late': total_late,
        'total_absent': total_absent,
        'overall_rate': overall_rate,
    }
    return render(request, "attendance/individual_student_report.html", context)

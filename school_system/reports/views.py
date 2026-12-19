from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone
from django.db.models import Q, Count, Avg
from django.http import HttpResponseForbidden
from .models import ReportSchedule, ReportLog
from .forms import ReportScheduleForm
from attendance.models import Attendance
from academics.models import Course, Department
from django.contrib.auth import get_user_model
from datetime import timedelta
from django.conf import settings
from academics.models import StudentProfile
from django.http import HttpResponse
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

User = get_user_model()
import json

@login_required
def manage_reports(request):
    """Manage automated reports"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    # Filter reports based on user role
    if request.user.is_dean:
        try:
            dean_profile = request.user.deanprofile
            reports = ReportSchedule.objects.filter(
                Q(created_by=request.user) | 
                Q(departments=dean_profile.department)
            ).distinct()
        except:
            reports = ReportSchedule.objects.filter(created_by=request.user)
    else:
        reports = ReportSchedule.objects.all()
    
    # Pagination
    paginator = Paginator(reports, 10)
    page_number = request.GET.get('page')
    reports = paginator.get_page(page_number)
    
    context = {
        'reports': reports,
        'total_reports': ReportSchedule.objects.count(),
        'active_reports': ReportSchedule.objects.filter(is_active=True).count(),
    }
    return render(request, 'reports/manage_reports.html', context)

@login_required
def create_report(request):
    """Create new automated report"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    if request.method == 'POST':
        form = ReportScheduleForm(request.POST, user=request.user)
        if form.is_valid():
            report = form.save(commit=False)
            report.created_by = request.user
            report.save()
            form.save_m2m()  # Save many-to-many relationships
            
            messages.success(request, f'Report "{report.name}" created successfully!')
            return redirect('manage_reports')
    else:
        form = ReportScheduleForm(user=request.user)
    
    return render(request, 'reports/create_report.html', {'form': form})

@login_required
def edit_report(request, report_id):
    """Edit existing report"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    report = get_object_or_404(ReportSchedule, id=report_id)
    
    # Check permissions
    if request.user.is_dean and report.created_by != request.user:
        return HttpResponseForbidden("You can only edit reports you created.")
    
    if request.method == 'POST':
        form = ReportScheduleForm(request.POST, instance=report, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Report "{report.name}" updated successfully!')
            return redirect('manage_reports')
    else:
        form = ReportScheduleForm(instance=report, user=request.user)
    
    return render(request, 'reports/edit_report.html', {'form': form, 'report': report})

@login_required
def delete_report(request, report_id):
    """Delete report"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    report = get_object_or_404(ReportSchedule, id=report_id)
    
    # Check permissions
    if request.user.is_dean and report.created_by != request.user:
        return HttpResponseForbidden("You can only delete reports you created.")
    
    if request.method == 'POST':
        report_name = report.name
        report.delete()
        messages.success(request, f'Report "{report_name}" deleted successfully!')
        return redirect('manage_reports')
    
    return render(request, 'reports/delete_report.html', {'report': report})

@login_required
def send_report_now(request, report_id):
    """Send report immediately"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    report = get_object_or_404(ReportSchedule, id=report_id)
    
    # Check permissions
    if request.user.is_dean and report.created_by != request.user:
        return HttpResponseForbidden("You can only send reports you created.")
    
    try:
        success = send_scheduled_report(report)
        if success:
            messages.success(request, f'Report "{report.name}" sent successfully!')
        else:
            messages.error(request, f'Failed to send report "{report.name}". Check the logs for details.')
    except Exception as e:
        messages.error(request, f'Error sending report: {str(e)}')
    
    return redirect('manage_reports')

@login_required
def report_logs(request, report_id):
    """View report sending logs"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    report = get_object_or_404(ReportSchedule, id=report_id)
    
    # Check permissions
    if request.user.is_dean and report.created_by != request.user:
        return HttpResponseForbidden("You can only view logs for reports you created.")
    
    logs = report.logs.all()
    
    # Pagination
    paginator = Paginator(logs, 20)
    page_number = request.GET.get('page')
    logs = paginator.get_page(page_number)
    
    context = {
        'report': report,
        'logs': logs,
    }
    return render(request, 'reports/report_logs.html', context)

@login_required
def my_reports(request):
    """View reports where current user is a recipient"""
    # Get reports where user is a recipient
    reports = ReportSchedule.objects.filter(
        recipients=request.user,
        is_active=True
    ).distinct().order_by('-created_at')
    
    # Get recent logs for these reports
    recent_logs = ReportLog.objects.filter(
        schedule__in=reports
    ).order_by('-sent_at')[:10]
    
    # Pagination
    paginator = Paginator(reports, 10)
    page_number = request.GET.get('page')
    reports = paginator.get_page(page_number)
    
    context = {
        'reports': reports,
        'recent_logs': recent_logs,
        'total_subscribed': ReportSchedule.objects.filter(recipients=request.user, is_active=True).count(),
    }
    return render(request, 'reports/my_reports.html', context)

@login_required
def export_report_excel(request, report_id):
    """Export report data to Excel"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    report = get_object_or_404(ReportSchedule, id=report_id)
    
    # Check permissions
    if request.user.is_dean and report.created_by != request.user:
        return HttpResponseForbidden("You can only export reports you created.")
    
    # Generate report data
    if report.report_type == 'attendance_summary':
        data = generate_attendance_summary(report)
    elif report.report_type == 'low_attendance':
        data = generate_low_attendance_alert(report)
    elif report.report_type == 'department_overview':
        data = generate_department_overview(report)
    elif report.report_type == 'course_statistics':
        data = generate_course_statistics(report)
    else:
        return HttpResponseForbidden("Unknown report type.")
    
    # Create Excel workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = report.name[:31]  # Excel sheet name limit
    
    # Header styling
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Report title
    ws.merge_cells('A1:F1')
    ws['A1'] = f"{report.name} - {timezone.now().strftime('%Y-%m-%d %H:%M')}"
    ws['A1'].font = Font(bold=True, size=14)
    ws['A1'].alignment = header_alignment
    
    row = 3
    
    if data['type'] == 'low_attendance_alert':
        # Low Attendance Alert Excel format
        ws['A2'] = f"Attendance Threshold: {data['threshold']}%"
        ws['A2'].font = Font(bold=True)
        
        # Headers
        headers = ['Student Name', 'Course', 'Attendance Rate (%)', 'Present Sessions', 'Total Sessions']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
        
        row += 1
        
        # Data rows
        if data['students']:
            for student_data in data['students']:
                ws.cell(row=row, column=1, value=student_data['student'].get_full_name() or student_data['student'].username)
                ws.cell(row=row, column=2, value=student_data['course'].name)
                ws.cell(row=row, column=3, value=student_data['attendance_rate'])
                ws.cell(row=row, column=4, value=student_data['present_sessions'])
                ws.cell(row=row, column=5, value=student_data['total_sessions'])
                row += 1
        else:
            # No students found below threshold
            ws.merge_cells(f'A{row}:E{row}')
            ws.cell(row=row, column=1, value=f"No students found with attendance below {data['threshold']}%")
            ws[f'A{row}'].alignment = Alignment(horizontal="center")
            row += 1
            
    elif data['type'] == 'attendance_summary':
        # Attendance Summary Excel format
        ws['A2'] = f"Period: {data['period']}"
        ws['A2'].font = Font(bold=True)
        
        headers = ['Course', 'Department', 'Total Sessions', 'Present Count', 'Total Possible', 'Attendance Rate (%)']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
        
        row += 1
        
        for course_data in data['courses']:
            ws.cell(row=row, column=1, value=course_data['course'].name)
            ws.cell(row=row, column=2, value=course_data['course'].department.name)
            ws.cell(row=row, column=3, value=course_data['total_sessions'])
            ws.cell(row=row, column=4, value=course_data['present_count'])
            ws.cell(row=row, column=5, value=course_data['total_possible'])
            ws.cell(row=row, column=6, value=course_data['attendance_rate'])
            row += 1
            
    elif data['type'] == 'department_overview':
        # Department Overview Excel format
        headers = ['Department', 'Total Courses', 'Total Students', 'Average Attendance (%)']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
        
        row += 1
        
        for dept_data in data['departments']:
            ws.cell(row=row, column=1, value=dept_data['department'].name)
            ws.cell(row=row, column=2, value=dept_data['total_courses'])
            ws.cell(row=row, column=3, value=dept_data['total_students'])
            ws.cell(row=row, column=4, value=dept_data['avg_attendance'])
            row += 1
            
    elif data['type'] == 'course_statistics':
        # Course Statistics Excel format
        headers = ['Course', 'Department', 'Enrolled Students', 'Total Sessions', 'Present Count', 'Absent Count', 'Attendance Rate (%)']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
        
        row += 1
        
        for course_data in data['courses']:
            ws.cell(row=row, column=1, value=course_data['course'].name)
            ws.cell(row=row, column=2, value=course_data['course'].department.name)
            ws.cell(row=row, column=3, value=course_data['enrolled_students'])
            ws.cell(row=row, column=4, value=course_data['total_sessions'])
            ws.cell(row=row, column=5, value=course_data['present_count'])
            ws.cell(row=row, column=6, value=course_data['absent_count'])
            ws.cell(row=row, column=7, value=course_data['attendance_rate'])
            row += 1
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = get_column_letter(column[0].column)
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Create HTTP response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{report.name}_{timezone.now().strftime("%Y%m%d_%H%M")}.xlsx"'
    
    wb.save(response)
    return response

def send_scheduled_report(report_schedule):
    """Send a scheduled report"""
    try:
        # Generate report data based on type
        if report_schedule.report_type == 'attendance_summary':
            data = generate_attendance_summary(report_schedule)
        elif report_schedule.report_type == 'low_attendance':
            data = generate_low_attendance_alert(report_schedule)
        elif report_schedule.report_type == 'department_overview':
            data = generate_department_overview(report_schedule)
        elif report_schedule.report_type == 'course_statistics':
            data = generate_course_statistics(report_schedule)
        else:
            raise ValueError(f"Unknown report type: {report_schedule.report_type}")
        
        # Generate email content
        subject = f"{report_schedule.name} - {timezone.now().strftime('%Y-%m-%d')}"
        
        # Render HTML email
        html_content = render_to_string('reports/email_template.html', {
            'report': report_schedule,
            'data': data,
            'generated_at': timezone.now(),
        })
        
        # Send to recipients
        recipients = [user.email for user in report_schedule.recipients.all() if user.email]
        
        if recipients:
            send_mail(
                subject=subject,
                message="Please view this email in HTML format.",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=recipients,
                html_message=html_content,
                fail_silently=False,
            )
        
        # Log success
        ReportLog.objects.create(
            schedule=report_schedule,
            recipients_count=len(recipients),
            success=True
        )
        
        # Update last sent time
        report_schedule.last_sent = timezone.now()
        report_schedule.save()
        
        return True
        
    except Exception as e:
        # Log error
        ReportLog.objects.create(
            schedule=report_schedule,
            recipients_count=0,
            success=False,
            error_message=str(e)
        )
        return False

def generate_attendance_summary(report_schedule):
    """Generate attendance summary data"""
    # Get date range based on frequency
    end_date = timezone.now().date()
    if report_schedule.frequency == 'daily':
        start_date = end_date - timedelta(days=1)
    elif report_schedule.frequency == 'weekly':
        start_date = end_date - timedelta(days=7)
    else:  # monthly
        start_date = end_date - timedelta(days=30)
    
    # Filter courses
    courses = Course.objects.all()
    if report_schedule.departments.exists():
        courses = courses.filter(department__in=report_schedule.departments.all())
    if report_schedule.courses.exists():
        courses = courses.filter(id__in=report_schedule.courses.all())
    
    # Get attendance data
    attendance_data = []
    for course in courses:
        total_sessions = Attendance.objects.filter(
            course=course,
            date__range=[start_date, end_date]
        ).values('date').distinct().count()
        
        if total_sessions > 0:
            present_count = Attendance.objects.filter(
                course=course,
                date__range=[start_date, end_date],
                status='present'
            ).count()
            
            total_possible = total_sessions * course.enrolled_students.count()
            attendance_rate = (present_count / total_possible * 100) if total_possible > 0 else 0
            
            attendance_data.append({
                'course': course,
                'total_sessions': total_sessions,
                'present_count': present_count,
                'total_possible': total_possible,
                'attendance_rate': round(attendance_rate, 2)
            })
    
    return {
        'type': 'attendance_summary',
        'period': f"{start_date} to {end_date}",
        'courses': attendance_data,
        'total_courses': len(attendance_data)
    }

def generate_low_attendance_alert(report_schedule):
    """Generate low attendance alert data"""
    # Get students with low attendance
    threshold = report_schedule.attendance_threshold
    
    # Filter courses
    courses = Course.objects.all()
    if report_schedule.departments.exists():
        courses = courses.filter(department__in=report_schedule.departments.all())
    if report_schedule.courses.exists():
        courses = courses.filter(id__in=report_schedule.courses.all())
    
    low_attendance_students = []
    
    # Get all students from StudentProfile who are enrolled in the filtered courses
    from academics.models import StudentProfile
    student_profiles = StudentProfile.objects.filter(courses__in=courses).distinct()
    
    for student_profile in student_profiles:
        for course in student_profile.courses.filter(id__in=courses.values_list('id', flat=True)):
            # Calculate attendance rate for this student in this course
            total_sessions = Attendance.objects.filter(
                course=course,
                student=student_profile.student
            ).count()
            
            # Check if student has any attendance records
            if total_sessions > 0:
                present_sessions = Attendance.objects.filter(
                    course=course,
                    student=student_profile.student,
                    status='present'
                ).count()
                
                attendance_rate = (present_sessions / total_sessions) * 100
                
                if attendance_rate < threshold:
                    low_attendance_students.append({
                        'student': student_profile.student,
                        'course': course,
                        'attendance_rate': round(attendance_rate, 2),
                        'present_sessions': present_sessions,
                        'total_sessions': total_sessions
                    })
            else:
                # Student has zero attendance records - include them as 0% attendance
                # Check if there are any sessions for this course at all
                course_has_sessions = Attendance.objects.filter(course=course).exists()
                
                if course_has_sessions:  # Only include if course has had sessions
                    low_attendance_students.append({
                        'student': student_profile.student,
                        'course': course,
                        'attendance_rate': 0.0,
                        'present_sessions': 0,
                        'total_sessions': 0
                    })
    
    return {
        'type': 'low_attendance_alert',
        'threshold': threshold,
        'students': low_attendance_students,
        'total_alerts': len(low_attendance_students)
    }

def generate_department_overview(report_schedule):
    """Generate department overview data"""
    departments = Department.objects.all()
    if report_schedule.departments.exists():
        departments = report_schedule.departments.all()
    
    department_data = []
    
    for dept in departments:
        courses = dept.courses.all()
        total_students = StudentProfile.objects.filter(courses__department=dept).distinct().count()
        
        # Calculate average attendance for department
        total_attendance = 0
        total_sessions = 0
        
        for course in courses:
            course_sessions = Attendance.objects.filter(course=course).values('date').distinct().count()
            if course_sessions > 0:
                present_count = Attendance.objects.filter(course=course, status='present').count()
                total_attendance += present_count
                total_sessions += course_sessions * course.enrolled_students.count()
        
        avg_attendance = (total_attendance / total_sessions * 100) if total_sessions > 0 else 0
        
        department_data.append({
            'department': dept,
            'total_courses': courses.count(),
            'total_students': total_students,
            'avg_attendance': round(avg_attendance, 2)
        })
    
    return {
        'type': 'department_overview',
        'departments': department_data,
        'total_departments': len(department_data)
    }

def generate_course_statistics(report_schedule):
    """Generate course statistics data"""
    courses = Course.objects.all()
    if report_schedule.departments.exists():
        courses = courses.filter(department__in=report_schedule.departments.all())
    if report_schedule.courses.exists():
        courses = courses.filter(id__in=report_schedule.courses.all())
    
    course_data = []
    
    for course in courses:
        total_sessions = Attendance.objects.filter(course=course).values('date').distinct().count()
        enrolled_students = course.enrolled_students.count()
        
        if total_sessions > 0:
            present_count = Attendance.objects.filter(course=course, status='present').count()
            absent_count = Attendance.objects.filter(course=course, status='absent').count()
            total_possible = total_sessions * enrolled_students
            
            attendance_rate = (present_count / total_possible * 100) if total_possible > 0 else 0
            
            course_data.append({
                'course': course,
                'enrolled_students': enrolled_students,
                'total_sessions': total_sessions,
                'present_count': present_count,
                'absent_count': absent_count,
                'attendance_rate': round(attendance_rate, 2)
            })
    
    return {
        'type': 'course_statistics',
        'courses': course_data,
        'total_courses': len(course_data)
    }

@login_required
def individual_performance_report(request):
    """Generate individual student performance report for all students"""
    if not (request.user.is_admin or request.user.is_dean or request.user.is_student_affair):
        return HttpResponseForbidden("Admin, Dean, or Student Affairs access required.")
    
    # Get filter parameters
    department_filter = request.GET.get('department', '')
    course_filter = request.GET.get('course', '')
    
    # Filter students based on role
    from academics.models import StudentProfile, Department
    students = StudentProfile.objects.select_related('student', 'department', 'assigned_class').all()
    
    if request.user.is_dean:
        try:
            dean_profile = request.user.dean_profile
            students = students.filter(assigned_class__department=dean_profile.department)
        except:
            students = students.none()
    
    # Apply filters
    if department_filter:
        students = students.filter(assigned_class__department_id=department_filter)
    
    # Get all courses for filtering
    courses = Course.objects.all()
    if course_filter:
        courses = courses.filter(id=course_filter)
    
    # Generate performance data
    performance_data = []
    
    for student_profile in students:
        student_courses = student_profile.courses.all()
        if course_filter:
            student_courses = student_courses.filter(id=course_filter)
        
        student_data = {
            'student': student_profile.student,
            'department': student_profile.department,
            'assigned_class': student_profile.assigned_class,
            'courses': []
        }
        
        total_attendance_rate = 0
        course_count = 0
        
        for course in student_courses:
            # Calculate attendance for this course
            total_sessions = Attendance.objects.filter(
                course=course,
                student=student_profile.student
            ).count()
            
            if total_sessions > 0:
                present_sessions = Attendance.objects.filter(
                    course=course,
                    student=student_profile.student,
                    status='present'
                ).count()
                
                absent_sessions = Attendance.objects.filter(
                    course=course,
                    student=student_profile.student,
                    status='absent'
                ).count()
                
                attendance_rate = (present_sessions / total_sessions) * 100
                total_attendance_rate += attendance_rate
                course_count += 1
                
                # Determine performance status
                if attendance_rate >= 90:
                    status = 'Excellent'
                elif attendance_rate >= 80:
                    status = 'Good'
                elif attendance_rate >= 70:
                    status = 'Average'
                elif attendance_rate >= 60:
                    status = 'Below Average'
                else:
                    status = 'Poor'
                
                student_data['courses'].append({
                    'course': course,
                    'total_sessions': total_sessions,
                    'present_sessions': present_sessions,
                    'absent_sessions': absent_sessions,
                    'attendance_rate': round(attendance_rate, 2),
                    'status': status
                })
        
        # Calculate overall performance
        if course_count > 0:
            overall_rate = total_attendance_rate / course_count
            student_data['overall_attendance'] = round(overall_rate, 2)
            
            if overall_rate >= 90:
                student_data['overall_status'] = 'Excellent'
            elif overall_rate >= 80:
                student_data['overall_status'] = 'Good'
            elif overall_rate >= 70:
                student_data['overall_status'] = 'Average'
            elif overall_rate >= 60:
                student_data['overall_status'] = 'Below Average'
            else:
                student_data['overall_status'] = 'Poor'
        else:
            student_data['overall_attendance'] = 0
            student_data['overall_status'] = 'No Data'
        
        if student_data['courses']:  # Only include students with course data
            performance_data.append(student_data)
    
    # Get filter options
    departments = Department.objects.all()
    all_courses = Course.objects.all()
    
    if request.user.is_dean:
        try:
            dean_profile = request.user.dean_profile
            departments = departments.filter(id=dean_profile.department.id)
            all_courses = all_courses.filter(department=dean_profile.department)
        except:
            departments = departments.none()
            all_courses = all_courses.none()
    
    context = {
        'performance_data': performance_data,
        'departments': departments,
        'courses': all_courses,
        'selected_department': department_filter,
        'selected_course': course_filter,
        'total_students': len(performance_data),
    }
    
    return render(request, 'reports/individual_performance_report.html', context)

@login_required
def export_individual_performance_excel(request):
    """Export individual performance report to Excel"""
    if not (request.user.is_admin or request.user.is_dean or request.user.is_student_affair):
        return HttpResponseForbidden("Admin, Dean, or Student Affairs access required.")
    
    # Get filter parameters
    department_filter = request.GET.get('department', '')
    course_filter = request.GET.get('course', '')
    
    # Generate the same data as the view
    from academics.models import StudentProfile, Department
    students = StudentProfile.objects.select_related('student', 'department', 'assigned_class').all()
    
    if request.user.is_dean:
        try:
            dean_profile = request.user.dean_profile
            students = students.filter(assigned_class__department=dean_profile.department)
        except:
            students = students.none()
    
    if department_filter:
        students = students.filter(assigned_class__department_id=department_filter)
    
    courses = Course.objects.all()
    if course_filter:
        courses = courses.filter(id=course_filter)
    
    # Create Excel workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Individual Performance Report"
    
    # Header styling
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Report title
    ws.merge_cells('A1:H1')
    ws['A1'] = f"Individual Student Performance Report - {timezone.now().strftime('%Y-%m-%d %H:%M')}"
    ws['A1'].font = Font(bold=True, size=14)
    ws['A1'].alignment = header_alignment
    
    # Filters info
    filter_info = []
    if department_filter:
        dept_name = Department.objects.get(id=department_filter).name
        filter_info.append(f"Department: {dept_name}")
    if course_filter:
        course_name = Course.objects.get(id=course_filter).name
        filter_info.append(f"Course: {course_name}")
    
    if filter_info:
        ws['A2'] = f"Filters: {', '.join(filter_info)}"
        ws['A2'].font = Font(bold=True)
    
    row = 4
    
    # Headers
    headers = ['Student Name', 'Student ID', 'Department', 'Class', 'Course', 'Total Sessions', 'Present', 'Absent', 'Attendance %', 'Status']
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    row += 1
    
    # Data rows
    for student_profile in students:
        student_courses = student_profile.courses.all()
        if course_filter:
            student_courses = student_courses.filter(id=course_filter)
        
        if not student_courses:
            continue
            
        first_row = True
        for course in student_courses:
            total_sessions = Attendance.objects.filter(
                course=course,
                student=student_profile.student
            ).count()
            
            if total_sessions > 0:
                present_sessions = Attendance.objects.filter(
                    course=course,
                    student=student_profile.student,
                    status='present'
                ).count()
                
                absent_sessions = total_sessions - present_sessions
                attendance_rate = (present_sessions / total_sessions) * 100
                
                if attendance_rate >= 90:
                    status = 'Excellent'
                elif attendance_rate >= 80:
                    status = 'Good'
                elif attendance_rate >= 70:
                    status = 'Average'
                elif attendance_rate >= 60:
                    status = 'Below Average'
                else:
                    status = 'Poor'
                
                # Only add student info on first row
                if first_row:
                    ws.cell(row=row, column=1, value=student_profile.student.get_full_name() or student_profile.student.username)
                    ws.cell(row=row, column=2, value=getattr(student_profile.student, 'student_id', student_profile.student.username))
                    ws.cell(row=row, column=3, value=student_profile.department.name if student_profile.department else '')
                    ws.cell(row=row, column=4, value=student_profile.assigned_class.name if student_profile.assigned_class else '')
                    first_row = False
                
                ws.cell(row=row, column=5, value=course.name)
                ws.cell(row=row, column=6, value=total_sessions)
                ws.cell(row=row, column=7, value=present_sessions)
                ws.cell(row=row, column=8, value=absent_sessions)
                ws.cell(row=row, column=9, value=round(attendance_rate, 2))
                ws.cell(row=row, column=10, value=status)
                row += 1
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = get_column_letter(column[0].column)
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Create HTTP response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="Individual_Performance_Report_{timezone.now().strftime("%Y%m%d_%H%M")}.xlsx"'
    
    wb.save(response)
    return response

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden, HttpResponse, JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q, Count
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from datetime import datetime
import csv
import io
from .models import Department, Class, Course, StudentProfile, DeanProfile
from .forms import DepartmentForm, ClassForm, CourseForm, StudentAssignmentForm, BulkStudentAssignmentForm
from users.models import CustomUser
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from datetime import datetime

@login_required
def class_detail(request, pk):
    """View detailed information about a class including all students"""
    class_obj = get_object_or_404(Class, pk=pk)
    
    # Check permissions
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            if class_obj.department != dean_profile.department:
                return HttpResponseForbidden("You can only view classes in your department.")
        except DeanProfile.DoesNotExist:
            return HttpResponseForbidden("Dean profile not found.")
    elif not request.user.is_admin:
        return HttpResponseForbidden("Access denied.")
    
    # Get all students in this class
    students = StudentProfile.objects.filter(assigned_class=class_obj).select_related('student')
    
    # Get courses assigned to this class
    courses = Course.objects.filter(class_assigned=class_obj, is_active=True)
    
    # Search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        students = students.filter(
            student__first_name__icontains=search_query
        ) | students.filter(
            student__last_name__icontains=search_query
        ) | students.filter(
            student__username__icontains=search_query
        ) | students.filter(
            student__student_id__icontains=search_query
        )
    
    # Pagination
    paginator = Paginator(students, 20)
    page_number = request.GET.get('page')
    students_page = paginator.get_page(page_number)
    
    context = {
        'class_obj': class_obj,
        'students': students_page,
        'courses': courses,
        'total_students': students.count(),
        'search_query': search_query,
    }
    return render(request, 'academics/class_detail.html', context)

# Department Management Views
@login_required
def manage_departments(request):
    """List and manage departments"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    departments = Department.objects.all().order_by('name')
    
    # Search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        departments = departments.filter(name__icontains=search_query)
    
    context = {
        'departments': departments,
        'search_query': search_query,
    }
    return render(request, 'academics/manage_departments.html', context)

@login_required
def create_department(request):
    """Create a new department"""
    if not request.user.is_admin:
        return HttpResponseForbidden("Admin access required.")
    
    if request.method == 'POST':
        form = DepartmentForm(request.POST)
        if form.is_valid():
            department = form.save()
            messages.success(request, f'Department "{department.name}" created successfully!')
            return redirect('academics:manage_departments')
    else:
        form = DepartmentForm()
    
    return render(request, 'academics/create_department.html', {'form': form})

@login_required
def delete_department(request, department_id):
    """Delete a department"""
    if not request.user.is_admin:
        return HttpResponseForbidden("Admin access required.")
    
    department = get_object_or_404(Department, id=department_id)
    
    if request.method == 'POST':
        department_name = department.name
        department.delete()
        messages.success(request, f'Department "{department_name}" deleted successfully!')
        return redirect('academics:manage_departments')
    
    return render(request, 'academics/delete_department.html', {'department': department})

@login_required
def edit_department(request, department_id):
    """Edit department details"""
    if not request.user.is_admin:
        return HttpResponseForbidden("Admin access required.")
    
    department = get_object_or_404(Department, id=department_id)
    
    if request.method == 'POST':
        form = DepartmentForm(request.POST, instance=department)
        if form.is_valid():
            form.save()
            messages.success(request, f'Department "{department.name}" updated successfully!')
            return redirect('academics:manage_departments')
    else:
        form = DepartmentForm(instance=department)
    
    return render(request, 'academics/edit_department.html', {'form': form, 'department': department})

# Class Management Views
@login_required
def manage_classes(request):
    """List and manage classes"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    classes = Class.objects.select_related('department').all().order_by('department__name', 'year_level', 'section')
    
    # Filter by department for deans
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            classes = classes.filter(department=dean_profile.department)
        except DeanProfile.DoesNotExist:
            classes = Class.objects.none()
    
    # Search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        classes = classes.filter(name__icontains=search_query)
    
    context = {
        'classes': classes,
        'search_query': search_query,
    }
    return render(request, 'academics/manage_classes.html', context)

@login_required
def create_class(request):
    """Create a new class"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    if request.method == 'POST':
        form = ClassForm(request.POST, user=request.user)
        if form.is_valid():
            class_obj = form.save()
            messages.success(request, f'Class "{class_obj.name}" created successfully!')
            return redirect('academics:manage_classes')
    else:
        form = ClassForm(user=request.user)
    
    return render(request, 'academics/create_class.html', {'form': form})

@login_required
def delete_class(request, class_id):
    """Delete a class"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    class_obj = get_object_or_404(Class, id=class_id)
    
    # Check if dean can delete this class
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            if class_obj.department != dean_profile.department:
                return HttpResponseForbidden("You can only delete classes in your department.")
        except DeanProfile.DoesNotExist:
            return HttpResponseForbidden("Dean profile not found.")
    
    if request.method == 'POST':
        class_name = class_obj.name
        class_obj.delete()
        messages.success(request, f'Class "{class_name}" deleted successfully!')
        return redirect('academics:manage_classes')
    
    return render(request, 'academics/delete_class.html', {'class': class_obj})

@login_required
def edit_class(request, class_id):
    """Edit class details"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    class_obj = get_object_or_404(Class, id=class_id)
    
    # Check if dean can edit this class
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            if class_obj.department != dean_profile.department:
                return HttpResponseForbidden("You can only edit classes in your department.")
        except DeanProfile.DoesNotExist:
            return HttpResponseForbidden("Dean profile not found.")
    
    if request.method == 'POST':
        form = ClassForm(request.POST, instance=class_obj, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Class "{class_obj.name}" updated successfully!')
            return redirect('academics:manage_classes')
    else:
        form = ClassForm(instance=class_obj, user=request.user)
    
    return render(request, 'academics/edit_class.html', {'form': form, 'class_obj': class_obj})

# Course Management Views
@login_required
def manage_courses(request):
    """List and manage courses"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    courses = Course.objects.select_related('teacher', 'class_assigned__department').all().order_by('name')
    
    # Filter by department for deans
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            courses = courses.filter(class_assigned__department=dean_profile.department)
        except DeanProfile.DoesNotExist:
            courses = Course.objects.none()
    
    # Search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        courses = courses.filter(name__icontains=search_query)
    
    # Pagination
    paginator = Paginator(courses, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'search_query': search_query,
    }
    return render(request, 'academics/manage_courses.html', context)

@login_required
def create_course(request):
    """Create a new course"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    if request.method == 'POST':
        form = CourseForm(request.POST, user=request.user)
        if form.is_valid():
            course = form.save()
            messages.success(request, f'Course "{course.name}" created successfully!')
            return redirect('academics:manage_courses')
    else:
        form = CourseForm(user=request.user)
    
    return render(request, 'academics/create_course.html', {'form': form})

@login_required
def delete_course(request, course_id):
    """Delete a course"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    course = get_object_or_404(Course, id=course_id)
    
    # Check if dean can delete this course
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            if course.class_assigned.department != dean_profile.department:
                return HttpResponseForbidden("You can only delete courses in your department.")
        except DeanProfile.DoesNotExist:
            return HttpResponseForbidden("Dean profile not found.")
    
    if request.method == 'POST':
        course_name = course.name
        course.delete()
        messages.success(request, f'Course "{course_name}" deleted successfully!')
        return redirect('academics:manage_courses')
    
    return render(request, 'academics/delete_course.html', {'course': course})

# Student Assignment Views
@login_required
def assign_students_to_class(request, class_id):
    """Assign students to a class"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    class_obj = get_object_or_404(Class, id=class_id)
    
    # Check if dean can manage this class
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            if class_obj.department != dean_profile.department:
                return HttpResponseForbidden("You can only manage classes in your department.")
        except DeanProfile.DoesNotExist:
            return HttpResponseForbidden("Dean profile not found.")
    
    if request.method == 'POST':
        form = StudentAssignmentForm(request.POST, class_obj=class_obj, user=request.user)
        if form.is_valid():
            selected_students = form.cleaned_data['students']
            
            # Remove current assignments for this class
            StudentProfile.objects.filter(assigned_class=class_obj).update(assigned_class=None)
            
            # Assign selected students to this class
            for student in selected_students:
                try:
                    student_profile = student.studentprofile
                    student_profile.assigned_class = class_obj
                    student_profile.save()
                except StudentProfile.DoesNotExist:
                    # Create student profile if it doesn't exist
                    StudentProfile.objects.create(
                        student=student,
                        department=class_obj.department,
                        assigned_class=class_obj
                    )
            
            messages.success(request, f'{selected_students.count()} students assigned to {class_obj.name}!')
            return redirect('academics:manage_classes')
    else:
        form = StudentAssignmentForm(class_obj=class_obj, user=request.user)
    
    context = {
        'form': form,
        'class_obj': class_obj,
        'current_students': class_obj.students.all()
    }
    return render(request, 'academics/assign_students.html', context)

@login_required
def bulk_assign_students(request):
    """Bulk assign students to classes via Excel upload"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    if request.method == 'POST':
        form = BulkStudentAssignmentForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            class_obj = form.cleaned_data['class_to_assign']
            excel_file = form.cleaned_data['excel_file']
            
            try:
                # Read Excel file
                wb = openpyxl.load_workbook(excel_file)
                ws = wb.active
                
                assigned_count = 0
                errors = []
                
                # Process each row (skip header)
                for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                    if not row[0]:  # Skip empty rows
                        continue
                    
                    student_identifier = str(row[0]).strip()
                    
                    # Try to find student by student_id or username
                    try:
                        from django.db import models
                        student = CustomUser.objects.get(
                            models.Q(student_id=student_identifier) | 
                            models.Q(username=student_identifier),
                            role='student'
                        )
                        
                        # Get or create student profile
                        student_profile, created = StudentProfile.objects.get_or_create(
                            student=student,
                            defaults={
                                'department': class_obj.department,
                                'assigned_class': class_obj
                            }
                        )
                        
                        if not created:
                            student_profile.assigned_class = class_obj
                            student_profile.save()
                        
                        assigned_count += 1
                        
                    except CustomUser.DoesNotExist:
                        errors.append(f"Row {row_num}: Student '{student_identifier}' not found")
                    except Exception as e:
                        errors.append(f"Row {row_num}: Error - {str(e)}")
                
                if assigned_count > 0:
                    messages.success(request, f'{assigned_count} students assigned to {class_obj.name}!')
                
                if errors:
                    for error in errors[:5]:  # Show first 5 errors
                        messages.warning(request, error)
                    if len(errors) > 5:
                        messages.warning(request, f"... and {len(errors) - 5} more errors")
                
                return redirect('academics:manage_classes')
                
            except Exception as e:
                messages.error(request, f'Error processing Excel file: {str(e)}')
    else:
        form = BulkStudentAssignmentForm(user=request.user)
    
    return render(request, 'academics/bulk_assign_students.html', {'form': form})

@login_required
def download_student_assignment_template(request):
    """Download Excel template for bulk student assignment"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    # Create workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Student Assignment Template"
    
    # Header styling
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Headers
    ws['A1'] = "Student ID or Username"
    ws['A1'].font = header_font
    ws['A1'].fill = header_fill
    ws['A1'].alignment = header_alignment
    
    # Sample data
    sample_data = [
        "STU001",
        "john_doe",
        "STU002",
        "jane_smith"
    ]
    
    for i, data in enumerate(sample_data, start=2):
        ws[f'A{i}'] = data
    
    # Auto-adjust column width
    ws.column_dimensions['A'].width = 25
    
    # Create response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="student_assignment_template_{datetime.now().strftime("%Y%m%d")}.xlsx"'
    
    wb.save(response)
    return response

# Excel Export Views
@login_required
def export_departments_excel(request):
    """Export departments data to Excel"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    # Create workbook and worksheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Departments"
    
    # Define styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Headers
    headers = ['ID', 'Name', 'Code', 'Description', 'Dean', 'Total Classes', 'Total Courses']
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Get departments data
    if request.user.is_dean:
        try:
            dean_profile = request.user.deanprofile
            departments = Department.objects.filter(id=dean_profile.department.id)
        except DeanProfile.DoesNotExist:
            departments = Department.objects.none()
    else:
        departments = Department.objects.all()
    
    # Add data rows
    for row, dept in enumerate(departments.order_by('name'), 2):
        try:
            dean_name = dept.deanprofile.user.get_full_name() or dept.deanprofile.user.username
        except:
            dean_name = "No Dean Assigned"
        
        ws.cell(row=row, column=1, value=dept.id)
        ws.cell(row=row, column=2, value=dept.name)
        ws.cell(row=row, column=3, value=dept.code)
        ws.cell(row=row, column=4, value=dept.description or "")
        ws.cell(row=row, column=5, value=dean_name)
        ws.cell(row=row, column=6, value=dept.classes.count())
        ws.cell(row=row, column=7, value=dept.courses.count())
    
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
    response['Content-Disposition'] = f'attachment; filename="departments_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx"'
    
    wb.save(response)
    return response

@login_required
def export_classes_excel(request):
    """Export classes data to Excel"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    # Create workbook and worksheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Classes"
    
    # Define styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Headers
    headers = ['ID', 'Name', 'Department', 'Year Level', 'Section', 'Capacity', 'Total Courses']
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Get classes data
    if request.user.is_dean:
        try:
            dean_profile = request.user.deanprofile
            classes = Class.objects.filter(department=dean_profile.department)
        except DeanProfile.DoesNotExist:
            classes = Class.objects.none()
    else:
        classes = Class.objects.all()
    
    # Add data rows
    for row, cls in enumerate(classes.order_by('department__name', 'name'), 2):
        ws.cell(row=row, column=1, value=cls.id)
        ws.cell(row=row, column=2, value=cls.name)
        ws.cell(row=row, column=3, value=cls.department.name)
        ws.cell(row=row, column=4, value=cls.year_level)
        ws.cell(row=row, column=5, value=cls.section or "")
        ws.cell(row=row, column=6, value=cls.capacity)
        ws.cell(row=row, column=7, value=cls.courses.count())
    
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
    response['Content-Disposition'] = f'attachment; filename="classes_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx"'
    
    wb.save(response)
    return response

@login_required
def export_courses_excel(request):
    """Export courses data to Excel"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    # Create workbook and worksheet
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Courses"
    
    # Define styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Headers
    headers = ['ID', 'Name', 'Code', 'Department', 'Class', 'Teacher', 'Credits', 'Status', 'Students Enrolled']
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Get courses data
    if request.user.is_dean:
        try:
            dean_profile = request.user.deanprofile
            courses = Course.objects.filter(department=dean_profile.department)
        except DeanProfile.DoesNotExist:
            courses = Course.objects.none()
    else:
        courses = Course.objects.all()
    
    # Add data rows
    for row, course in enumerate(courses.order_by('department__name', 'name'), 2):
        teacher_name = course.teacher.get_full_name() or course.teacher.username if course.teacher else "No Teacher"
        class_name = course.class_assigned.name if course.class_assigned else "No Class"
        
        ws.cell(row=row, column=1, value=course.id)
        ws.cell(row=row, column=2, value=course.name)
        ws.cell(row=row, column=3, value=course.code)
        ws.cell(row=row, column=4, value=course.department.name)
        ws.cell(row=row, column=5, value=class_name)
        ws.cell(row=row, column=6, value=teacher_name)
        ws.cell(row=row, column=7, value=course.credits)
        ws.cell(row=row, column=8, value="Active" if course.is_active else "Inactive")
        ws.cell(row=row, column=9, value=course.enrolled_students.count())
    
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
    response['Content-Disposition'] = f'attachment; filename="courses_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx"'
    
    wb.save(response)
    return response

@login_required
def edit_course(request, course_id):
    """Edit course details"""
    if not (request.user.is_admin or request.user.is_dean):
        return HttpResponseForbidden("Admin or Dean access required.")
    
    course = get_object_or_404(Course, id=course_id)
    
    # Check if dean can edit this course
    if request.user.is_dean:
        try:
            dean_profile = DeanProfile.objects.get(dean=request.user)
            if course.class_assigned.department != dean_profile.department:
                return HttpResponseForbidden("You can only edit courses in your department.")
        except DeanProfile.DoesNotExist:
            return HttpResponseForbidden("Dean profile not found.")
    
    if request.method == 'POST':
        form = CourseForm(request.POST, instance=course, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Course "{course.name}" updated successfully!')
            return redirect('academics:manage_courses')
    else:
        form = CourseForm(instance=course, user=request.user)
    
    return render(request, 'academics/edit_course.html', {'form': form, 'course': course})

# API Views for Cascading Filters
@login_required
def api_classes(request):
    """API endpoint to get classes by department"""
    department_id = request.GET.get('department')
    if not department_id:
        return JsonResponse([])
    
    try:
        classes = Class.objects.filter(department_id=department_id).values('id', 'name')
        return JsonResponse(list(classes), safe=False)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
def api_courses(request):
    """API endpoint to get courses by class"""
    class_id = request.GET.get('class')
    if not class_id:
        return JsonResponse([])
    
    try:
        courses = Course.objects.filter(class_assigned_id=class_id).values('id', 'name')
        return JsonResponse(list(courses), safe=False)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

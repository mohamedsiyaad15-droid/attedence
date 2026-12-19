from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.db import transaction
from django.core.paginator import Paginator
from django.db.models import Q
import csv
import io
from .models import CustomUser
from .decorators import admin_required, student_affair_required
from academics.models import Department, Course, StudentProfile

@login_required
@admin_required
def manage_students(request):
    search_query = request.GET.get('search', '')
    students = CustomUser.objects.filter(role='student')
    
    if search_query:
        students = students.filter(
            Q(username__icontains=search_query) |
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(student_id__icontains=search_query)
        )
    
    paginator = Paginator(students, 20)
    page_number = request.GET.get('page')
    students = paginator.get_page(page_number)
    
    return render(request, 'management/students/list.html', {
        'students': students,
        'search_query': search_query
    })

@login_required
@admin_required
def add_student(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        student_id = request.POST.get('student_id')
        phone_number = request.POST.get('phone_number')
        department_id = request.POST.get('department')
        
        try:
            user = CustomUser.objects.create_user(
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
                role='student',
                student_id=student_id,
                phone=phone_number,
                password='defaultpass123'
            )
            
            if department_id:
                department = Department.objects.get(id=department_id)
                StudentProfile.objects.create(
                    student=user,
                    department=department
                )
            
            messages.success(request, f'Student {username} created successfully!')
            return redirect('manage_students')
            
        except Exception as e:
            messages.error(request, f'Error creating student: {str(e)}')
    
    departments = Department.objects.all()
    return render(request, 'management/students/add.html', {
        'departments': departments
    })

@login_required
@admin_required
def download_student_sample(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="student_import_sample.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Username', 'Email', 'First Name', 'Last Name', 'Student ID', 'Phone Number', 'Department Code'])
    writer.writerow(['john_doe', 'john@example.com', 'John', 'Doe', 'STU001', '123-456-7890', 'CS'])
    writer.writerow(['jane_smith', 'jane@example.com', 'Jane', 'Smith', 'STU002', '987-654-3210', 'MATH'])
    writer.writerow(['bob_wilson', 'bob@example.com', 'Bob', 'Wilson', 'STU003', '555-123-4567', 'ENG'])
    
    return response

@login_required
@admin_required
def bulk_import_students(request):
    if request.method == 'POST':
        csv_file = request.FILES.get('csv_file')
        if not csv_file:
            messages.error(request, 'Please select a CSV file.')
            return redirect('bulk_import_students')
        
        if not csv_file.name.endswith('.csv'):
            messages.error(request, 'Please upload a CSV file.')
            return redirect('bulk_import_students')
        
        try:
            data_set = csv_file.read().decode('UTF-8')
            io_string = io.StringIO(data_set)
            next(io_string)  # Skip header row
            
            created_count = 0
            error_count = 0
            
            with transaction.atomic():
                for column in csv.reader(io_string, delimiter=',', quotechar='"'):
                    if len(column) >= 6:
                        try:
                            user, created = CustomUser.objects.get_or_create(
                                username=column[0],
                                defaults={
                                    'email': column[1],
                                    'first_name': column[2],
                                    'last_name': column[3],
                                    'role': 'student',
                                    'student_id': column[4],
                                    'phone': column[5] if len(column) > 5 else None,
                                }
                            )
                            if created:
                                user.set_password('defaultpass123')
                                user.save()
                                created_count += 1
                                
                                # Create student profile if department provided
                                if len(column) > 6 and column[6]:
                                    try:
                                        department = Department.objects.get(code=column[6])
                                        StudentProfile.objects.create(
                                            student=user,
                                            department=department
                                        )
                                    except Department.DoesNotExist:
                                        pass
                                        
                        except Exception as e:
                            error_count += 1
                            continue
            
            if created_count > 0:
                messages.success(request, f'Successfully imported {created_count} students.')
            if error_count > 0:
                messages.warning(request, f'{error_count} rows had errors and were skipped.')
                
        except Exception as e:
            messages.error(request, f'Error processing file: {str(e)}')
        
        return redirect('manage_students')
    
    return render(request, 'management/students/bulk_import.html')

@login_required
@admin_required
def manage_teachers(request):
    search_query = request.GET.get('search', '')
    teachers = CustomUser.objects.filter(role='teacher')
    
    if search_query:
        teachers = teachers.filter(
            Q(username__icontains=search_query) |
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(email__icontains=search_query)
        )
    
    paginator = Paginator(teachers, 20)
    page_number = request.GET.get('page')
    teachers = paginator.get_page(page_number)
    
    return render(request, 'management/teachers/list.html', {
        'teachers': teachers,
        'search_query': search_query
    })

@login_required
@admin_required
def add_teacher(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        phone_number = request.POST.get('phone_number')
        
        try:
            user = CustomUser.objects.create_user(
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
                role='teacher',
                phone=phone_number,
                password='defaultpass123'
            )
            
            messages.success(request, f'Teacher {username} created successfully!')
            return redirect('manage_teachers')
            
        except Exception as e:
            messages.error(request, f'Error creating teacher: {str(e)}')
    
    return render(request, 'management/teachers/add.html')

@login_required
@admin_required
def manage_departments(request):
    departments = Department.objects.all().order_by('name')
    return render(request, 'management/departments/list.html', {
        'departments': departments
    })

@login_required
@admin_required
def add_department(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        code = request.POST.get('code')
        description = request.POST.get('description')
        
        try:
            department = Department.objects.create(
                name=name,
                code=code,
                description=description
            )
            
            messages.success(request, f'Department {name} created successfully!')
            return redirect('manage_departments')
            
        except Exception as e:
            messages.error(request, f'Error creating department: {str(e)}')
    
    return render(request, 'management/departments/add.html')

@login_required
@admin_required
def manage_courses(request):
    courses = Course.objects.all().select_related('department', 'teacher').order_by('department', 'name')
    return render(request, 'management/courses/list.html', {
        'courses': courses
    })

@login_required
@admin_required
def add_course(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        code = request.POST.get('code')
        department_id = request.POST.get('department')
        teacher_id = request.POST.get('teacher')
        credits = request.POST.get('credits')
        semester = request.POST.get('semester')
        description = request.POST.get('description')
        
        try:
            department = Department.objects.get(id=department_id)
            teacher = CustomUser.objects.get(id=teacher_id, role='teacher') if teacher_id else None
            
            course = Course.objects.create(
                name=name,
                code=code,
                department=department,
                teacher=teacher,
                credits=int(credits),
                semester=semester,
                description=description
            )
            
            messages.success(request, f'Course {name} created successfully!')
            return redirect('manage_courses')
            
        except Exception as e:
            messages.error(request, f'Error creating course: {str(e)}')
    
    departments = Department.objects.all()
    teachers = CustomUser.objects.filter(role='teacher')
    return render(request, 'management/courses/add.html', {
        'departments': departments,
        'teachers': teachers
    })

@login_required
@admin_required
def enroll_students(request):
    if request.method == 'POST':
        course_id = request.POST.get('course')
        student_ids = request.POST.getlist('students')
        
        try:
            course = Course.objects.get(id=course_id)
            enrolled_count = 0
            
            for student_id in student_ids:
                student = CustomUser.objects.get(id=student_id, role='student')
                student_profile, created = StudentProfile.objects.get_or_create(
                    student=student,
                    defaults={'department': course.department}
                )
                student_profile.courses.add(course)
                enrolled_count += 1
            
            messages.success(request, f'Successfully enrolled {enrolled_count} students in {course.name}!')
            return redirect('enroll_students')
            
        except Exception as e:
            messages.error(request, f'Error enrolling students: {str(e)}')
    
    courses = Course.objects.all().select_related('department')
    students = CustomUser.objects.filter(role='student')
    return render(request, 'management/courses/enroll.html', {
        'courses': courses,
        'students': students
    })

@login_required
@admin_required
def download_enrollment_sample(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="student_enrollment_sample.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Student Username', 'Course Code'])
    writer.writerow(['john_doe', 'CS101'])
    writer.writerow(['jane_smith', 'MATH201'])
    writer.writerow(['john_doe', 'ENG101'])
    writer.writerow(['bob_wilson', 'CS101'])
    
    return response

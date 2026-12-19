from django.urls import path
from . import management_views

urlpatterns = [
    # Student Management
    path('students/', management_views.manage_students, name='manage_students'),
    path('students/add/', management_views.add_student, name='add_student'),
    path('students/bulk-import/', management_views.bulk_import_students, name='bulk_import_students'),
    path('students/download-sample/', management_views.download_student_sample, name='download_student_sample'),
    
    # Teacher Management
    path('teachers/', management_views.manage_teachers, name='manage_teachers'),
    path('teachers/add/', management_views.add_teacher, name='add_teacher'),
    
    # Department Management
    path('departments/', management_views.manage_departments, name='manage_departments'),
    path('departments/add/', management_views.add_department, name='add_department'),
    
    # Course Management
    path('courses/', management_views.manage_courses, name='manage_courses'),
    path('courses/add/', management_views.add_course, name='add_course'),
    path('courses/enroll/', management_views.enroll_students, name='enroll_students'),
    path('courses/download-enrollment-sample/', management_views.download_enrollment_sample, name='download_enrollment_sample'),
]

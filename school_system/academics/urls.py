from django.urls import path
from . import views

app_name = 'academics'

urlpatterns = [
    # Department URLs
    path('departments/', views.manage_departments, name='manage_departments'),
    path('departments/add/', views.create_department, name='add_department'),
    path('departments/edit/<int:department_id>/', views.edit_department, name='edit_department'),
    path('departments/delete/<int:department_id>/', views.delete_department, name='delete_department'),
    
    # Class URLs
    path('classes/', views.manage_classes, name='manage_classes'),
    path('classes/add/', views.create_class, name='add_class'),
    path('classes/<int:pk>/detail/', views.class_detail, name='class_detail'),
    path('classes/edit/<int:class_id>/', views.edit_class, name='edit_class'),
    path('classes/delete/<int:class_id>/', views.delete_class, name='delete_class'),
    path('classes/<int:class_id>/assign-students/', views.assign_students_to_class, name='assign_students_to_class'),
    
    # Course URLs
    path('courses/', views.manage_courses, name='manage_courses'),
    path('courses/add/', views.create_course, name='add_course'),
    path('courses/edit/<int:course_id>/', views.edit_course, name='edit_course'),
    path('courses/delete/<int:course_id>/', views.delete_course, name='delete_course'),
    
    # API URLs for cascading filters
    path('api/classes/', views.api_classes, name='api_classes'),
    path('api/courses/', views.api_courses, name='api_courses'),
    
    # Student Assignment URLs
    path('bulk-assign-students/', views.bulk_assign_students, name='bulk_assign_students'),
    path('download-assignment-template/', views.download_student_assignment_template, name='download_student_assignment_template'),
    
    # Export URLs
    path('departments/export/', views.export_departments_excel, name='export_departments_excel'),
    path('export-classes/', views.export_classes_excel, name='export_classes_excel'),
    path('export-courses/', views.export_courses_excel, name='export_courses_excel'),
]

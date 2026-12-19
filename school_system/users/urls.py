from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('change-password/', views.change_password, name='change_password'),
    path('toggle-user-status/<int:user_id>/', views.toggle_user_status, name='toggle_user_status'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('dean-dashboard/', views.dean_dashboard, name='dean_dashboard'),
    path('teacher-dashboard/', views.teacher_dashboard, name='teacher_dashboard'),
    path('student-dashboard/', views.student_dashboard, name='student_dashboard'),
    path('student-affair-dashboard/', views.student_affair_dashboard, name='student_affair_dashboard'),
    
    # User Management URLs
    path('create-user/', views.create_user, name='create_user'),
    path('manage-users/', views.manage_users, name='manage_users'),
    path('edit-user/<int:user_id>/', views.edit_user, name='edit_user'),
    path('delete-user/<int:user_id>/', views.delete_user, name='delete_user'),
    path('create-dean-profile/', views.create_dean_profile, name='create_dean_profile'),
    path('manage-dean-profiles/', views.manage_dean_profiles, name='manage_dean_profiles'),
    
    # Student Management URLs
    path('manage-students/', views.manage_students, name='manage_students'),
    path('add-student/', views.add_student, name='add_student'),
    path('edit-student/<int:student_id>/', views.edit_student, name='edit_student'),
    path('delete-student/<int:student_id>/', views.delete_student, name='delete_student'),
    path('toggle-student-status/<int:student_id>/', views.toggle_student_status, name='toggle_student_status'),
    path('student-reports/', views.student_reports, name='student_reports'),
    path('student-detail-report/<int:student_id>/', views.student_detail_report, name='student_detail_report'),
    path('export-students-excel/', views.export_students_excel, name='export_students_excel'),
    path('export-users/', views.export_users_excel, name='export_users_excel'),
    path('bulk-import-students/', views.bulk_import_students, name='bulk_import_students'),
    path('download-student-template/', views.download_student_template, name='download_student_template'),
    path('download-sample-students/', views.download_sample_students_excel, name='download_sample_students_excel'),
]

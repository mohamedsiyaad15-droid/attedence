from django.urls import path
from . import views

app_name = 'attendance'

urlpatterns = [
    path('', views.course_list, name='course_list'),
    path('dean-dashboard/', views.dean_dashboard, name='dean_dashboard'),
    path('take/<int:course_id>/', views.take_attendance, name='take_attendance'),
    path('course-report/<int:course_id>/', views.course_report, name='course_report'),
    path('student-reports/', views.student_reports, name='student_reports'),
    path('admin-student-reports/', views.admin_student_reports, name='admin_student_reports'),
    path('student-report/<int:student_id>/', views.individual_student_report, name='individual_student_report'),
    path('reports/', views.admin_reports, name='admin_reports'),
]

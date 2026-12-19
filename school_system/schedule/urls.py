from django.urls import path
from . import views

app_name = 'schedule'

urlpatterns = [
    # Dashboard
    path('', views.schedule_dashboard, name='dashboard'),
    
    # Classroom Management
    path('classrooms/', views.classroom_list, name='classroom_list'),
    path('classrooms/create/', views.classroom_create, name='classroom_create'),
    path('classrooms/<int:pk>/edit/', views.classroom_edit, name='classroom_edit'),
    
    # Schedule Management
    path('schedules/', views.schedule_list, name='schedule_list'),
    path('schedules/create/', views.schedule_create, name='schedule_create'),
    path('schedules/<int:pk>/edit/', views.schedule_edit, name='schedule_edit'),
    
    # Calendar Views
    path('calendar/', views.schedule_calendar, name='calendar'),
    path('student-timetable/', views.student_timetable, name='student_timetable'),
    
    # Student Enrollment
    path('enrollment/', views.student_enrollment, name='student_enrollment'),
    
    # API Endpoints
    path('api/conflicts/', views.api_schedule_conflicts, name='api_conflicts'),
]

from django.urls import path
from . import views

urlpatterns = [
    path('', views.manage_reports, name='manage_reports'),
    path('create/', views.create_report, name='create_report'),
    path('edit/<int:report_id>/', views.edit_report, name='edit_report'),
    path('delete/<int:report_id>/', views.delete_report, name='delete_report'),
    path('send/<int:report_id>/', views.send_report_now, name='send_report_now'),
    path('logs/<int:report_id>/', views.report_logs, name='report_logs'),
    path('my-reports/', views.my_reports, name='my_reports'),
    path('export/<int:report_id>/', views.export_report_excel, name='export_report_excel'),
    path('individual-performance/', views.individual_performance_report, name='individual_performance_report'),
    path('individual-performance/export/', views.export_individual_performance_excel, name='export_individual_performance_excel'),
]

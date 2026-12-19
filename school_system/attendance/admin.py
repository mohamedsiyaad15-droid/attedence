from django.contrib import admin
from .models import Attendance

@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'course', 'date', 'status', 'marked_by')
    list_filter = ('status', 'date', 'course', 'course__department')
    search_fields = ('student__username', 'student__first_name', 'student__last_name', 'course__code', 'course__name')
    raw_id_fields = ('student', 'marked_by')
    date_hierarchy = 'date'

# Removed the duplicate admin.site.register(Attendance) line

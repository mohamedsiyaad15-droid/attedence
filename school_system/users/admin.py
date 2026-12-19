from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.shortcuts import render, redirect
from django.urls import path
from django.http import HttpResponse
from django.contrib import messages
from django.db import transaction
import csv
import io
from .models import CustomUser

class CustomUserAdmin(UserAdmin):
    model = CustomUser
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'student_id', 'is_active', 'date_joined']
    list_filter = ['role', 'is_staff', 'is_active', 'date_joined']
    search_fields = ['username', 'email', 'first_name', 'last_name', 'student_id']
    ordering = ['-date_joined']
    
    fieldsets = UserAdmin.fieldsets + (
        ('Additional Info', {'fields': ('role', 'student_id', 'phone_number')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Additional Info', {'fields': ('role', 'student_id', 'phone_number')}),
    )
    
    actions = ['make_active', 'make_inactive', 'export_as_csv']
    
    def make_active(self, request, queryset):
        queryset.update(is_active=True)
        self.message_user(request, f"{queryset.count()} users marked as active.")
    make_active.short_description = "Mark selected users as active"
    
    def make_inactive(self, request, queryset):
        queryset.update(is_active=False)
        self.message_user(request, f"{queryset.count()} users marked as inactive.")
    make_inactive.short_description = "Mark selected users as inactive"
    
    def export_as_csv(self, request, queryset):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="users.csv"'
        writer = csv.writer(response)
        writer.writerow(['Username', 'Email', 'First Name', 'Last Name', 'Role', 'Student ID', 'Phone', 'Active', 'Date Joined'])
        for user in queryset:
            writer.writerow([
                user.username, user.email, user.first_name, user.last_name,
                user.role, user.student_id, user.phone_number, user.is_active, user.date_joined
            ])
        return response
    export_as_csv.short_description = "Export selected users as CSV"
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('bulk-import/', self.admin_site.admin_view(self.bulk_import_view), name='users_customuser_bulk_import'),
        ]
        return custom_urls + urls
    
    def bulk_import_view(self, request):
        if request.method == 'POST':
            csv_file = request.FILES.get('csv_file')
            if not csv_file:
                messages.error(request, 'Please select a CSV file.')
                return redirect('..')
            
            if not csv_file.name.endswith('.csv'):
                messages.error(request, 'Please upload a CSV file.')
                return redirect('..')
            
            try:
                data_set = csv_file.read().decode('UTF-8')
                io_string = io.StringIO(data_set)
                next(io_string)  # Skip header row
                
                created_count = 0
                error_count = 0
                
                with transaction.atomic():
                    for column in csv.reader(io_string, delimiter=',', quotechar='"'):
                        if len(column) >= 6:  # Minimum required columns
                            try:
                                user, created = CustomUser.objects.get_or_create(
                                    username=column[0],
                                    defaults={
                                        'email': column[1],
                                        'first_name': column[2],
                                        'last_name': column[3],
                                        'role': column[4],
                                        'student_id': column[5] if column[5] else None,
                                        'phone_number': column[6] if len(column) > 6 and column[6] else None,
                                    }
                                )
                                if created:
                                    user.set_password('defaultpass123')  # Set default password
                                    user.save()
                                    created_count += 1
                            except Exception as e:
                                error_count += 1
                                continue
                
                if created_count > 0:
                    messages.success(request, f'Successfully imported {created_count} users.')
                if error_count > 0:
                    messages.warning(request, f'{error_count} rows had errors and were skipped.')
                    
            except Exception as e:
                messages.error(request, f'Error processing file: {str(e)}')
            
            return redirect('..')
        
        return render(request, 'admin/users/bulk_import.html')

admin.site.register(CustomUser, CustomUserAdmin)

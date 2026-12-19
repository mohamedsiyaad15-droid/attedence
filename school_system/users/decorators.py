from functools import wraps
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.contrib import messages

def role_required(allowed_roles):
    """
    Decorator to restrict access to views based on user roles.
    Usage: @role_required(['admin', 'teacher'])
    """
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped_view(request, *args, **kwargs):
            if request.user.role in allowed_roles or request.user.is_superuser:
                return view_func(request, *args, **kwargs)
            else:
                messages.error(request, 'You do not have permission to access this page.')
                return redirect('dashboard')
        return _wrapped_view
    return decorator

def admin_required(view_func):
    """Decorator to restrict access to admin users only."""
    @wraps(view_func)
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_admin:
            return view_func(request, *args, **kwargs)
        else:
            messages.error(request, 'Admin access required.')
            return redirect('dashboard')
    return _wrapped_view

def teacher_required(view_func):
    """Decorator to restrict access to teachers only."""
    @wraps(view_func)
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_teacher or request.user.is_admin:
            return view_func(request, *args, **kwargs)
        else:
            messages.error(request, 'Teacher access required.')
            return redirect('dashboard')
    return _wrapped_view

def student_required(view_func):
    """Decorator to restrict access to students only."""
    @wraps(view_func)
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_student or request.user.is_admin:
            return view_func(request, *args, **kwargs)
        else:
            messages.error(request, 'Student access required.')
            return redirect('dashboard')
    return _wrapped_view

def student_affair_required(view_func):
    """Decorator to restrict access to student affairs staff only."""
    @wraps(view_func)
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_student_affair or request.user.is_admin:
            return view_func(request, *args, **kwargs)
        else:
            messages.error(request, 'Student Affairs access required.')
            return redirect('dashboard')
    return _wrapped_view

#!/usr/bin/env python
"""
Sample script to create Dean users and assign departments
Run this with: python manage.py shell < create_dean_sample.py
"""

from users.models import CustomUser
from academics.models import Department, DeanProfile

# Create sample departments
cs_dept, created = Department.objects.get_or_create(
    code='CS',
    defaults={
        'name': 'Computer Science',
        'description': 'Department of Computer Science and Information Technology'
    }
)

eng_dept, created = Department.objects.get_or_create(
    code='ENG',
    defaults={
        'name': 'Engineering',
        'description': 'Department of Engineering'
    }
)

math_dept, created = Department.objects.get_or_create(
    code='MATH',
    defaults={
        'name': 'Mathematics',
        'description': 'Department of Mathematics and Statistics'
    }
)

print(f"Created departments: {cs_dept.name}, {eng_dept.name}, {math_dept.name}")

# Create Dean users
dean_cs, created = CustomUser.objects.get_or_create(
    username='dean_cs',
    defaults={
        'first_name': 'John',
        'last_name': 'Smith',
        'email': 'dean.cs@university.edu',
        'role': 'dean',
        'employee_id': 'EMP001'
    }
)
if created:
    dean_cs.set_password('dean123')
    dean_cs.save()

dean_eng, created = CustomUser.objects.get_or_create(
    username='dean_eng',
    defaults={
        'first_name': 'Sarah',
        'last_name': 'Johnson',
        'email': 'dean.eng@university.edu',
        'role': 'dean',
        'employee_id': 'EMP002'
    }
)
if created:
    dean_eng.set_password('dean123')
    dean_eng.save()

print(f"Created dean users: {dean_cs.username}, {dean_eng.username}")

# Create Dean Profiles (assign departments)
dean_cs_profile, created = DeanProfile.objects.get_or_create(
    dean=dean_cs,
    defaults={
        'department': cs_dept,
        'is_active': True
    }
)

dean_eng_profile, created = DeanProfile.objects.get_or_create(
    dean=dean_eng,
    defaults={
        'department': eng_dept,
        'is_active': True
    }
)

print(f"Created dean profiles:")
print(f"- {dean_cs.get_full_name()} → {cs_dept.name}")
print(f"- {dean_eng.get_full_name()} → {eng_dept.name}")

print("\n✅ Sample data created successfully!")
print("\nLogin credentials:")
print("Username: dean_cs | Password: dean123")
print("Username: dean_eng | Password: dean123")

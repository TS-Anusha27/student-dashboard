from django.contrib import admin
from .models import Department, Faculty, StudentProfile


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'hod_name', 'email', 'phone')
    search_fields = ('name', 'code', 'hod_name')


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'employee_id', 'department', 'designation', 'email', 'is_active')
    list_filter = ('department', 'is_active')
    search_fields = ('full_name', 'employee_id', 'email')


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'register_number', 'email', 'display_department', 'year_of_study', 'semester', 'academic_status')
    list_filter = ('year_of_study', 'semester', 'academic_status', 'department')
    search_fields = ('full_name', 'register_number', 'email', 'phone_number')

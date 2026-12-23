from django.contrib import admin
from .models import (
    AcademicGradingConfiguration,
    Assignment,
    AssignmentSubmission,
    Attendance,
    Course,
    Examination,
    Result,
    StudyMaterial,
    Subject,
    Timetable,
)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('course_code', 'course_name', 'semester', 'credits', 'display_department', 'owner')
    list_filter = ('semester', 'department')
    search_fields = ('course_code', 'course_name', 'faculty_name')


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ('subject_code', 'subject_name', 'course', 'semester', 'credits', 'owner')
    list_filter = ('semester', 'department')
    search_fields = ('subject_code', 'subject_name')


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'subject_name', 'date', 'session_number', 'status')
    list_filter = ('status', 'date')
    search_fields = ('student__username', 'subject_name', 'subject_code')


@admin.register(Timetable)
class TimetableAdmin(admin.ModelAdmin):
    list_display = ('day', 'start_time', 'end_time', 'subject_name', 'classroom', 'session_type', 'owner')
    list_filter = ('day', 'session_type')
    search_fields = ('subject_name', 'faculty_name', 'classroom')


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ('title', 'subject_name', 'due_date', 'max_marks', 'owner')
    list_filter = ('due_date', 'semester')
    search_fields = ('title', 'subject_name', 'faculty_name')


@admin.register(AssignmentSubmission)
class AssignmentSubmissionAdmin(admin.ModelAdmin):
    list_display = ('assignment', 'student', 'submitted_at', 'is_evaluated', 'marks_obtained')
    list_filter = ('is_evaluated',)
    search_fields = ('assignment__title', 'student__username')


@admin.register(StudyMaterial)
class StudyMaterialAdmin(admin.ModelAdmin):
    list_display = ('title', 'subject_name', 'file_type', 'uploaded_by', 'is_shared', 'upload_date')
    list_filter = ('file_type', 'is_shared')
    search_fields = ('title', 'subject_name')


@admin.register(Examination)
class ExaminationAdmin(admin.ModelAdmin):
    list_display = ('exam_name', 'exam_type', 'subject_name', 'exam_date', 'start_time', 'exam_hall', 'owner')
    list_filter = ('exam_type', 'exam_date')
    search_fields = ('exam_name', 'subject_name', 'exam_hall')


@admin.register(AcademicGradingConfiguration)
class GradingConfigAdmin(admin.ModelAdmin):
    list_display = ('grade_label', 'min_percentage', 'max_percentage', 'grade_point', 'is_pass', 'order')
    ordering = ('order', '-min_percentage')


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ('student', 'subject_name', 'semester', 'total_marks', 'max_total_marks', 'percentage', 'grade', 'grade_points', 'credits')
    list_filter = ('semester', 'grade', 'exam_type')
    search_fields = ('student__username', 'subject_name', 'subject_code')

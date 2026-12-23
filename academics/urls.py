from django.urls import path
from . import views

app_name = 'academics'

urlpatterns = [
    # Courses
    path('courses/', views.course_list, name='course_list'),
    path('courses/add/', views.course_create, name='course_create'),
    path('courses/<int:pk>/', views.course_detail, name='course_detail'),
    path('courses/<int:pk>/edit/', views.course_edit, name='course_edit'),
    path('courses/<int:pk>/delete/', views.course_delete, name='course_delete'),

    # Attendance
    path('attendance/', views.attendance_list, name='attendance_list'),
    path('attendance/calendar/', views.attendance_calendar, name='attendance_calendar'),
    path('attendance/add/', views.attendance_create, name='attendance_create'),
    path('attendance/<int:pk>/edit/', views.attendance_edit, name='attendance_edit'),
    path('attendance/<int:pk>/delete/', views.attendance_delete, name='attendance_delete'),

    # Timetable
    path('timetable/', views.timetable_list, name='timetable_list'),
    path('timetable/add/', views.timetable_create, name='timetable_create'),
    path('timetable/<int:pk>/edit/', views.timetable_edit, name='timetable_edit'),
    path('timetable/<int:pk>/delete/', views.timetable_delete, name='timetable_delete'),

    # Assignments
    path('assignments/', views.assignment_list, name='assignment_list'),
    path('assignments/add/', views.assignment_create, name='assignment_create'),
    path('assignments/<int:pk>/', views.assignment_detail, name='assignment_detail'),
    path('assignments/<int:pk>/edit/', views.assignment_edit, name='assignment_edit'),
    path('assignments/<int:pk>/delete/', views.assignment_delete, name='assignment_delete'),
    path('assignments/<int:pk>/submit/', views.assignment_submit, name='assignment_submit'),
    path('assignments/<int:pk>/attachment/', views.assignment_attachment_download, name='assignment_attachment'),
    path('submissions/<int:pk>/download/', views.submission_file_download, name='submission_download'),

    # Study Materials
    path('materials/', views.material_list, name='material_list'),
    path('materials/upload/', views.material_create, name='material_create'),
    path('materials/<int:pk>/download/', views.material_download, name='material_download'),
    path('materials/<int:pk>/delete/', views.material_delete, name='material_delete'),

    # Examinations
    path('examinations/', views.exam_list, name='exam_list'),
    path('examinations/add/', views.exam_create, name='exam_create'),
    path('examinations/<int:pk>/edit/', views.exam_edit, name='exam_edit'),
    path('examinations/<int:pk>/delete/', views.exam_delete, name='exam_delete'),
    path('examinations/download/', views.exam_timetable_download, name='exam_download'),

    # Results & Grades
    path('results/', views.result_list, name='result_list'),
    path('results/add/', views.result_create, name='result_create'),
    path('results/<int:pk>/edit/', views.result_edit, name='result_edit'),
    path('results/<int:pk>/delete/', views.result_delete, name='result_delete'),
    path('results/marksheet/', views.marksheet_view, name='marksheet'),
]

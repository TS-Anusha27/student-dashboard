from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.student_home, name='home'),
    path('api/charts/', views.dashboard_charts_api, name='charts_api'),
    path('search/', views.global_search, name='search'),

    # Administrator Dashboard
    path('admin-panel/', views.admin_home, name='admin_home'),
    path('admin-panel/students/<int:pk>/', views.admin_student_detail, name='admin_student_detail'),
    path('admin-panel/students/<int:pk>/toggle-active/', views.admin_toggle_student_active, name='admin_toggle_student_active'),
    path('admin-panel/grading/recalculate/', views.admin_recalculate_results, name='admin_recalculate_results'),
    path('admin-panel/<slug:module>/', views.admin_module_list, name='admin_module_list'),
    path('admin-panel/<slug:module>/add/', views.admin_module_create, name='admin_module_create'),
    path('admin-panel/<slug:module>/<int:pk>/edit/', views.admin_module_edit, name='admin_module_edit'),
    path('admin-panel/<slug:module>/<int:pk>/delete/', views.admin_module_delete, name='admin_module_delete'),
]

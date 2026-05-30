from django.urls import path
from . import views

app_name = 'journal'

urlpatterns = [
    # Pages principales
    path('', views.home, name='home'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('study-dashboard/', views.study_dashboard, name='study_dashboard'),
    path('clinical-timeline/', views.clinical_timeline, name='clinical_timeline'),
    
    # CRUD entrées principales
    path('entry/create/', views.entry_create, name='entry_create'),
    path('entry/<str:date>/', views.entry_detail, name='entry_detail'),
    path('entry/<str:date>/edit/', views.entry_edit, name='entry_edit'),
    path('entry/<str:date>/delete/', views.entry_delete, name='entry_delete'),
    
    # Sessions structurées
    path('entry/<str:date>/structured/create/', views.structured_session_create, name='structured_session_create'),
    path('structured/<int:pk>/edit/', views.structured_session_edit, name='structured_session_edit'),
    path('structured/<int:pk>/delete/', views.structured_session_delete, name='structured_session_delete'),
    
    # Sessions externes
    path('entry/<str:date>/external/create/', views.external_session_create, name='external_session_create'),
    path('external/<int:pk>/edit/', views.external_session_edit, name='external_session_edit'),
    path('external/<int:pk>/delete/', views.external_session_delete, name='external_session_delete'),
    
    # Cas cliniques
    path('entry/<str:date>/case/create/', views.clinical_case_create, name='clinical_case_create'),
    path('case/<int:pk>/edit/', views.clinical_case_edit, name='clinical_case_edit'),
    path('case/<int:pk>/delete/', views.clinical_case_delete, name='clinical_case_delete'),
    
    # Compétences cliniques
    path('skills/', views.clinical_skill_list, name='clinical_skill_list'),
    path('skills/create/', views.clinical_skill_create, name='clinical_skill_create'),
    path('skills/<int:pk>/edit/', views.clinical_skill_edit, name='clinical_skill_edit'),
    path('skills/<int:pk>/delete/', views.clinical_skill_delete, name='clinical_skill_delete'),
    path('skill/<int:pk>/increment/', views.clinical_skill_increment, name='clinical_skill_increment'),
    
    # AJAX
    path('ajax/get-skill-stats/', views.ajax_get_skill_stats, name='ajax_get_skill_stats'),
    path('ajax/get-chapters/', views.ajax_get_chapters, name='ajax_get_chapters'),
    path('ajax/update-session-status/', views.ajax_update_session_status, name='ajax_update_session_status'),
]
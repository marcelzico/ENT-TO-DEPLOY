from django.urls import path
from . import views, views_student

app_name = 'clinical_case_simple'
 # urls.py - Update your urlpatterns

urlpatterns = [
    path('', views.EnoncéListView.as_view(), name='enonce_list'),
    path('enonce/<int:pk>/', views.EnoncéDetailView.as_view(), name='enonce_detail'),
    path('enonce/nouveau/', views.enonce_create, name='enonce_create'),
    path('enonce/<int:pk>/modifier/', views.enonce_update, name='enonce_update'),
    path('enonce/<int:pk>/supprimer/', views.enonce_delete, name='enonce_delete'),
    
    # Updated exam URLs - cleaner without attempt_id in the take URL
    path('examens/', views.ExamListView.as_view(), name='exam_list'),
    path('examens/historique/', views.ExamHistoryView.as_view(), name='exam_history'),
    path('examen/<int:pk>/start/', views.examen_start, name='examen_start'),
    path('examen/<int:pk>/take/', views.examen_take, name='examen_take'),  # No attempt_id needed
    path('examen/<int:pk>/results/<int:attempt_id>/', views.examen_results, name='examen_results'),
    path('examen/<int:pk>/reset/', views.examen_reset, name='examen_reset'),
] 

urlpatterns += [
    path('student/examens/', views_student.ExamListView.as_view(), name='student_exam_list'),
    path('student/examens/historique/', views_student.ExamHistoryView.as_view(), name='student_exam_history'),
    path('student/examen/<int:pk>/start/', views_student.examen_start, name='student_examen_start'),
    path('student/examen/<int:pk>/take/', views_student.examen_take, name='student_examen_take'),  # No attempt_id needed
    path('student/examen/<int:pk>/results/<int:attempt_id>/', views_student.examen_results, name='student_examen_results'),
    path('student/examen/<int:pk>/reset/', views_student.examen_reset, name='student_examen_reset'),
]
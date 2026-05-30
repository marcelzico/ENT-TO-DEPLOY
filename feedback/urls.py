# feedback/urls.py
from django.urls import path
from . import views

app_name = 'feedback'

urlpatterns = [
    path('', views.submit_feedback, name='submit_feedback'),
    path('success/', views.feedback_success, name='feedback_success'),
    path('analytics/', views.feedback_analytics, name='feedback_analytics'),
    path('list/', views.feedback_list, name='feedback_list'),
    path('detail/<int:pk>/', views.feedback_detail, name='feedback_detail'),
    path('delete/<int:pk>/', views.delete_feedback, name='delete_feedback'),
    path('export/', views.export_feedbacks, name='export_feedbacks'),
    path('update-status/<int:pk>/', views.update_feedback_status, name='update_status'),
]


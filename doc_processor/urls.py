from django.urls import path
from . import views

app_name = 'doc_processor'

urlpatterns = [
    path('', views.upload_document, name='upload_document'),
    path('process/<int:pk>/', views.process_detail, name='process_detail'),
    path('process/<int:pk>/download-processed/', views.download_processed, name='download_processed'),
    path('process/<int:pk>/download-original/', views.download_original, name='download_original'),
]
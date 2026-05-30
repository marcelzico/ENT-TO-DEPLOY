from django.urls import path
from . import views

app_name = 'heading_manipulation'

urlpatterns = [
    path('', views.home, name='home'),
    path('upload/', views.upload_document, name='upload_document'),
    path('upload-multiple/', views.upload_multiple, name='upload_multiple'),          # new
    path('batch-results/', views.batch_results, name='batch_results'),                # new
    path('process/<int:pk>/', views.process_detail, name='process_detail'),
    path('process/<int:pk>/download-processed/', views.download_processed, name='download_processed'),
    path('process/<int:pk>/download-original/', views.download_original, name='download_original'),
]
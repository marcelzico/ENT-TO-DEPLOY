from django.urls import path
from . import views

app_name = 'splitter_app'

urlpatterns = [
    path('debug/urls/', views.debug_urls, name='debug_urls'),

    path('', views.upload_document, name='upload_document'),
    path('my-documents/', views.my_documents, name='my_documents'),
    path('upload/', views.upload_document, name='upload_document'),
    path('preview/<int:document_id>/', views.preview_split, name='preview_split'),
    
    # Large file handling
    path('upload-large/', views.upload_large_document, name='upload_large_document'),
    path('start-split/<int:document_id>/', views.start_split_processing, name='start_split_processing'),
    
    # Async task handling
    path('check-task/<str:task_id>/', views.check_task_status, name='check_task_status'),
    path('progress/<str:task_id>/', views.progress_page, name='progress_page'),
    path('cancel-task/<str:task_id>/', views.cancel_processing, name='cancel_processing'),
    path('resume/<int:document_id>/', views.resume_processing, name='resume_processing'),
    
    # Preview and document info
    path('get-preview/<int:document_id>/', views.get_document_preview, name='get_document_preview'),
    path('preview-page/<int:document_id>/<int:page_num>/', views.get_page_preview_safe, name='get_page_preview_safe'),
    
    # Document management
    path('document/<int:document_id>/', views.document_detail, name='document_detail'),
    path('delete/<int:document_id>/', views.delete_document, name='delete_document'),
    
    # Download routes
    path('download/<int:split_id>/', views.download_split, name='download_split'),
    path('download-stream/<int:split_id>/', views.download_split_stream, name='download_split_stream'),
    path('download-zip/<int:session_id>/', views.download_all_splits, name='download_all_splits'),
    path('batch-download/', views.batch_download, name='batch_download'),
    
    # Results
    path('results/<int:session_id>/', views.split_results, name='split_results'),

    path('split/preview/<int:document_id>/page/<int:page_num>/', views.get_page_preview, name='get_page_preview'),
]
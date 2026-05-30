from django.urls import path
from . import views

app_name = 'pdf_pptx_to_word'

urlpatterns = [
    path('', views.upload_document, name='upload_document'),
    path('download/<int:document_id>/', views.download_document, name='download_document'),
]

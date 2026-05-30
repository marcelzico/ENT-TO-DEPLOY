from django.urls import path
from . import views

app_name = 'img_to_pdf'

urlpatterns = [
    path('', views.home, name='home'),
    path('convert/', views.upload_and_convert, name='convert'),
    path('download/<int:pdf_id>/', views.download_pdf, name='download_pdf'),
    path('test/', views.test_conversion, name='test_conversion'),
]
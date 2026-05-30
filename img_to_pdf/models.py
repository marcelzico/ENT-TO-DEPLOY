from django.db import models

# Create your models here.
from django.db import models
import os
import uuid

def upload_to(instance, filename):
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    return os.path.join('uploads', filename)

class ImageConversion(models.Model):
    title = models.CharField(max_length=200, blank=True)
    images = models.JSONField(default=list)  # Store list of image paths
    pdf_file = models.FileField(upload_to='pdfs/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    page_size = models.CharField(max_length=20, default='A4')
    orientation = models.CharField(max_length=20, default='portrait')
    
    def __str__(self):
        return f"Conversion {self.id} - {self.created_at}"
from django.db import models
import os

def upload_to(instance, filename):
    return f'documents/{filename}'

class Document(models.Model):
    DOCUMENT_TYPES = [
        ('pdf', 'PDF'),
        ('pptx', 'PowerPoint'),
    ]
    
    OCR_LANGUAGES = [
        ('eng', 'English'),
        ('fra', 'French'),
        ('spa', 'Spanish'),
        ('deu', 'German'),
        ('ita', 'Italian'),
        ('por', 'Portuguese'),
    ]
    
    original_file = models.FileField(upload_to=upload_to)
    document_type = models.CharField(max_length=10, choices=DOCUMENT_TYPES)
    extracted_file = models.FileField(upload_to='extracted/', null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False)
    
    # OCR settings
    use_ocr = models.BooleanField(default=False)
    ocr_language = models.CharField(max_length=10, choices=OCR_LANGUAGES, default='eng')
    ocr_processed = models.BooleanField(default=False)
    
    def __str__(self):
        return os.path.basename(self.original_file.name)
    
    def delete(self, *args, **kwargs):
        # Delete files when model is deleted
        if self.original_file:
            if os.path.isfile(self.original_file.path):
                os.remove(self.original_file.path)
        if self.extracted_file:
            if os.path.isfile(self.extracted_file.path):
                os.remove(self.extracted_file.path)
        super().delete(*args, **kwargs)
        
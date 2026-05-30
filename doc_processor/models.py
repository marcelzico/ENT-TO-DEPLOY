from django.db import models
from django.core.validators import FileExtensionValidator

class DocumentProcess(models.Model):
    original_file = models.FileField(
        upload_to='original_docs/',
        validators=[FileExtensionValidator(allowed_extensions=['docx'])]
    )
    processed_file = models.FileField(upload_to='processed_docs/', blank=True, null=True)
    original_headings = models.JSONField(default=dict, blank=True)
    processed_headings = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(blank=True, null=True)
    
    def __str__(self):
        return f"Document processed at {self.created_at}"
    


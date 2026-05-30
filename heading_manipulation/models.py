from django.db import models
from django.core.validators import FileExtensionValidator

class DocumentProcess(models.Model):
    PROCESS_TYPE_CHOICES = [
        ('shift_up', 'Shift Headings Up (0→1, 1→2, etc.)'),
        ('shift_down', 'Shift Headings Down (1→0, 2→1, etc.)'),
    ]
    
    original_file = models.FileField(
        upload_to='original_docs/',
        validators=[FileExtensionValidator(allowed_extensions=['docx'])]
    )
    processed_file = models.FileField(upload_to='processed_docs/', blank=True, null=True)
    process_type = models.CharField(
        max_length=20,
        choices=PROCESS_TYPE_CHOICES,
        default='shift_up',
        help_text='Type of processing to apply'
    )
    original_headings = models.JSONField(default=dict, blank=True)
    processed_headings = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(blank=True, null=True)
    
    def __str__(self):
        return f"{self.get_process_type_display()} - {self.created_at}"
    

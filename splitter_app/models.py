from django.db import models
from django.conf import settings
import os
import uuid

def large_file_path(instance, filename):
    """Generate path for large files with date-based organization"""
    ext = os.path.splitext(filename)[1]
    filename = f"{uuid.uuid4()}{ext}"
    
    # Organize by date for easier management
    from datetime import date
    today = date.today()
    return f'documents/{today.year}/{today.month}/{today.day}/{filename}'


def user_directory_path(instance, filename):
    """Generate unique file path for uploaded documents"""
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    return f'documents/user_{instance.user.id}/{filename}'

class Document(models.Model):
    DOCUMENT_TYPES = (
        ('pdf', 'PDF'),
        ('docx', 'Word Document'),
        ('pptx', 'PowerPoint'),
    )
    
    STATUS_CHOICES = (
        ('uploading', 'Uploading'),
        ('processing', 'Processing'),
        ('ready', 'Ready'),
        ('error', 'Error'),
    )
    
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    original_file = models.FileField(upload_to=large_file_path, max_length=500)
    document_type = models.CharField(max_length=10, choices=DOCUMENT_TYPES)
    file_name = models.CharField(max_length=255)
    file_size = models.BigIntegerField(default=0)  # In bytes
    file_hash = models.CharField(max_length=64, blank=True)  # For deduplication
    upload_date = models.DateTimeField(auto_now_add=True)
    total_pages = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='uploading')
    processing_task_id = models.CharField(max_length=255, blank=True)  # Celery task ID
    
    class Meta:
        ordering = ['-upload_date']
        indexes = [
            models.Index(fields=['user', 'upload_date']),
            models.Index(fields=['file_hash']),
        ]
    
    def __str__(self):
        return self.file_name
    
    def save(self, *args, **kwargs):
        if self.original_file:
            self.file_size = self.original_file.size
        super().save(*args, **kwargs)
    
    def get_file_size_mb(self):
        return round(self.file_size / (1024 * 1024), 2)
    
    def is_large_file(self):
        return self.file_size > 50 * 1024 * 1024  # 50MB threshold
    
    def extract_page_count(self):
        """Extract page count with support for encrypted PDFs"""
        if not self.original_file or self.document_type != 'pdf':
            return 0
        
        file_path = self.original_file.path
        
        try:
            from .utils.large_file_handler import LargePDFProcessor
            
            # Check if PDF is encrypted and we can't decrypt it
            if not LargePDFProcessor.can_decrypt_pdf(file_path):
                print(f"PDF appears to be encrypted with strong encryption")
                print(f"File: {self.file_name}, Size: {self.get_file_size_mb()}MB")
                
                # Estimate pages based on file size
                estimated = LargePDFProcessor._estimate_pages(file_path)
                
                # Store a flag that this is an estimate
                if not hasattr(self, 'page_count_is_estimate'):
                    # Add a field to track this
                    pass
                
                return estimated
            
            # Use the fast processor
            page_count = LargePDFProcessor.get_pdf_page_count_fast(file_path)
            
            if page_count == 0:
                # Fallback to estimation
                page_count = LargePDFProcessor._estimate_pages(file_path)
            
            return page_count
            
        except Exception as e:
            print(f"Error extracting page count: {e}")
            
            # Last resort: estimate
            try:
                from .utils.large_file_handler import LargePDFProcessor
                return LargePDFProcessor._estimate_pages(file_path)
            except:
                return 0

class DocumentSplit(models.Model):
    original_document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='splits')
    split_file = models.FileField(upload_to='splits/')
    split_name = models.CharField(max_length=255)
    start_page = models.IntegerField()
    end_page = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.split_name} (pages {self.start_page}-{self.end_page})"

class SplitSession(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    document = models.ForeignKey(Document, on_delete=models.CASCADE)
    splits_config = models.JSONField()  # Stores split configuration
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Session for {self.document.file_name}"
    

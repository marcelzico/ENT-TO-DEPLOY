from django.db import models
import os
import uuid
 
def document_upload_path(instance, filename):
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    return f"documents/{filename}"


class Document(models.Model):
    PROCESSING_STATUS = [
        ('PENDING', 'Pending'),
        ('PROCESSING', 'Processing'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('PARTIAL', 'Partially Completed')
    ]
    
    LEVEL_CHOICES = [
        ('', 'Choisir niveau'), 
        ('paces', 'PACES'),
        ('2ème année', '2ème année'),
        ('3ème année', '3ème année'),
        ('4ème année', '4ème année'),
        ('5ème année', '5ème année'),
        ('6ème année', '6ème année'),
    ]

    original_file = models.FileField(upload_to=document_upload_path)
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES)
    unite = models.CharField(max_length=300)
    original_filename = models.CharField(max_length=500, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False)
    processing_status = models.CharField(max_length=20, choices=PROCESSING_STATUS, default='PENDING')
    processing_error = models.TextField(blank=True, null=True)
    total_chapters = models.IntegerField(default=0)
    processing_started_at = models.DateTimeField(null=True, blank=True)
    processing_completed_at = models.DateTimeField(null=True, blank=True)
    batch_id = models.CharField(max_length=100, blank=True, null=True)
    
    def __str__(self):
        return f"Document {self.id} - {self.original_filename or self.original_file.name}"
    
    def save(self, *args, **kwargs):
        if self.unite:
            self.unite = self.unite.strip()
        if not self.original_filename and self.original_file:
            self.original_filename = os.path.basename(self.original_file.name)
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['level', 'unite']

class Chapter(models.Model):
    CHAPTER_STATUS = [
        ('RAW', 'Raw - Not Processed'),
        ('HEADING_SHIFTED', 'Heading Levels Shifted'),
        ('READY', 'Ready for Students'),
        ('PUBLISHED', 'Published'),
        ('IMPORTED', 'Imported to Lesson'),
    ]
    
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='chapters')
    title = models.CharField(max_length=500)
    chapter_file = models.FileField(upload_to='chapters/', blank=True, null=True,  max_length=500)
    processed_file = models.FileField(upload_to='processed_chapters/', blank=True, null=True,  max_length=500)  # For heading-shifted version
    chapter_number = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    word_count = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=CHAPTER_STATUS, default='RAW')
    heading_shifted_at = models.DateTimeField(null=True, blank=True)
    heading_shift_log = models.JSONField(null=True, blank=True)  # Store heading change details
    
    class Meta:
        ordering = ['document', 'chapter_number']
    
    def __str__(self):
        return f"{self.document.original_filename} - {self.title}"


class ChapterProcess(models.Model):
    """Track heading shifting operations on chapters"""
    PROCESS_TYPES = [
        ('SHIFT_DOWN', 'Shift Headings Down'),
    ]
    
    chapter = models.ForeignKey(Chapter, on_delete=models.CASCADE, related_name='processes')
    process_type = models.CharField(max_length=20, choices=PROCESS_TYPES, default='SHIFT_DOWN')
    shift_amount = models.IntegerField(default=1)
    original_file = models.FileField(
        upload_to='process_backups/', 
        null=True, 
        blank=True,
        max_length=500  # Increased from default 100
    )
    processed_file = models.FileField(
        upload_to='processed_chapters/', 
        null=True, 
        blank=True,
        max_length=500  # Increased from default 100
    )
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, default='PENDING')  # PENDING, COMPLETED, FAILED
    error_message = models.TextField(blank=True, null=True)
    changes_summary = models.JSONField(null=True, blank=True)  # Store heading changes summary
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Process {self.chapter.title} - {self.process_type}"


class BatchUpload(models.Model):
    STATUS_CHOICES = [
        ('PROCESSING', 'Processing'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed')
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PROCESSING')
    total_documents = models.IntegerField(default=0)
    processed_documents = models.IntegerField(default=0)
    failed_documents = models.IntegerField(default=0)
    
    def __str__(self):
        return f"Batch {self.id} - {self.created_at}"
    

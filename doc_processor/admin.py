from django.contrib import admin
from .models import DocumentProcess

@admin.register(DocumentProcess)
class DocumentProcessAdmin(admin.ModelAdmin):
    list_display = ('id', 'created_at', 'processed_at', 'has_processed_file')
    list_filter = ('created_at', 'processed_at')
    readonly_fields = ('original_headings', 'processed_headings', 'created_at', 'processed_at')
    
    def has_processed_file(self, obj):
        return bool(obj.processed_file)
    has_processed_file.boolean = True
    has_processed_file.short_description = 'Has Processed File'
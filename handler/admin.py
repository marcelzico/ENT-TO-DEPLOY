from django.contrib import admin
from .models import Document, Chapter, ChapterProcess

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ['id', 'original_file', 'uploaded_at', 'processed']
    list_filter = ['processed', 'uploaded_at']

@admin.register(Chapter)
class ChapterAdmin(admin.ModelAdmin):
    list_display = ['title', 'document', 'created_at']
    list_filter = ['created_at', 'document']
    search_fields = ['title']


@admin.register(ChapterProcess)
class ChapterProcessAdmin(admin.ModelAdmin):
    list_display = ['chapter', 'original_file', 'processed_file']
    list_filter = ['created_at', 'chapter']
    search_fields = ['chapter']



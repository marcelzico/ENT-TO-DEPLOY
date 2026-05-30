from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from .forms import DocumentUploadForm
from .models import Document, Chapter, BatchUpload
from .document_processor import DocumentSplitter, BatchDocumentProcessor
import uuid
import logging
from django.urls import reverse
import os
from .external_storage import export_document_chapters
from lecon.models import Unite, Chapter as LessonChapter
logger = logging.getLogger(__name__)

class UploadDocumentView(View):
    def get(self, request):
        form = DocumentUploadForm()
        recent_batches = BatchUpload.objects.all().order_by('-created_at')[:5]
        return render(request, 'handler/upload.html', {
            'form': form,
            'recent_batches': recent_batches
        })
    
    def post(self, request):
        form = DocumentUploadForm(request.POST, request.FILES)

        if form.is_valid():
            files = form.cleaned_data['files']
            level = form.cleaned_data['level']
            unite = form.cleaned_data['unite']

            # Create a batch record
            batch = BatchUpload.objects.create(
                total_documents=len(files)
            )

            # Save all documents
            documents = []
            for file in files:
                document = Document.objects.create(
                    level=level,
                    unite=unite,
                    original_file=file,
                    processing_status='PENDING',
                    batch_id=str(batch.id)
                )
                documents.append(document)

            # Process documents in the background (synchronously for now)
            self._process_documents_batch(documents, batch)

            messages.success(
                request,
                f'Successfully uploaded {len(files)} document(s). Processing has started.'
            )

            return redirect('handler:batch_status', batch_id=batch.id)

        return render(request, 'handler/upload.html', {'form': form})

    def _process_documents_batch(self, documents, batch):
        """Process documents in batch"""
        document_ids = [doc.id for doc in documents]
        processor = BatchDocumentProcessor(document_ids, batch)
        processor.process_all()

    def _process_documents_batch(self, documents, batch):
        document_ids = [doc.id for doc in documents]
        processor = BatchDocumentProcessor(document_ids, batch)
        processor.process_all()   # this does the splitting and saves chapters

        # Optional export
        if os.environ.get('ENABLE_EXPORT') == '1':
            for doc in documents:
                try:
                    exported = export_document_chapters(doc, include_shifted=True)
                    logger.info(f"Exported {len(exported)} files for document {doc.id}")
                except Exception as e:
                    logger.error(f"Export failed for document {doc.id}: {e}")


class BatchStatusView(View):
    def get(self, request, batch_id):
        batch = get_object_or_404(BatchUpload, id=batch_id)
        documents = Document.objects.filter(batch_id=str(batch_id))
        
        return render(request, 'handler/batch_status.html', {
            'batch': batch,
            'documents': documents
        })
    
    def post(self, request, batch_id):
        """AJAX endpoint for batch status"""
        batch = get_object_or_404(BatchUpload, id=batch_id)
        documents = Document.objects.filter(batch_id=str(batch_id))
        
        data = {
            'batch_status': batch.status,
            'total': batch.total_documents,
            'processed': batch.processed_documents,
            'failed': batch.failed_documents,
            'documents': [
                {
                    'id': doc.id,
                    'filename': doc.original_filename,
                    'status': doc.processing_status,
                    'chapters': doc.total_chapters,
                    'error': doc.processing_error,
                    'view_url': reverse('handler:chapter_list', args=[doc.id]) if doc.processing_status == 'COMPLETED' else None
                }
                for doc in documents
            ]
        }
        return JsonResponse(data)


class ChapterListView(View):
    """List all chapters for a given document, with import options."""
    
    def get(self, request, document_id):
        document = get_object_or_404(Document, id=document_id)
        chapters = document.chapters.all().order_by('chapter_number')
        
        # Other documents in same batch for navigation
        other_docs = None
        if document.batch_id:
            other_docs = Document.objects.filter(
                batch_id=document.batch_id
            ).exclude(id=document.id).filter(processing_status='COMPLETED')
        
        # Get level choices for the import modal (from Unite model)
        level_choices = Unite.LEVEL_CHOICES

        context = {
            'document': document,
            
            'chapters': chapters,
            'other_docs': other_docs,
            'level_choices': level_choices,
        }
        return render(request, 'handler/chapter_list.html', context)


class DocumentListView(View):
    def get(self, request):
        documents = Document.objects.all().order_by('-uploaded_at')
        return render(request, 'handler/document_list.html', {
            'documents': documents
        })
    

def get_unites_by_level(request):
    level = request.GET.get('level')
    if not level:
        return JsonResponse([], safe=False)
    unites = Unite.objects.filter(level=level).values('id', 'title')
    return JsonResponse(list(unites), safe=False)


def get_chapters_by_unite(request):
    unite_id = request.GET.get('unite_id')
    if not unite_id:
        return JsonResponse([], safe=False)
    chapters = LessonChapter.objects.filter(ue_id=unite_id, is_active=True).values('id', 'title', 'order').order_by('order')
    return JsonResponse(list(chapters), safe=False)


class LevelListView(View):
    """List all levels that have at least one document."""
    def get(self, request):
        # Get distinct levels from Document model
        level_values = Document.objects.values_list('level', flat=True).distinct().order_by('level')
        # Convert to list of (value, display_label)
        level_display = dict(Document.LEVEL_CHOICES)
        level_items = [(lv, level_display.get(lv, lv)) for lv in level_values if lv]
        return render(request, 'handler/level_list.html', {'level_items': level_items})


class UniteListView(View):
    def get(self, request, level):
        level_clean = level.strip()
        unites = Document.objects.filter(level__iexact=level_clean) \
                                 .exclude(unite__isnull=True) \
                                 .exclude(unite='') \
                                 .values_list('unite', flat=True) \
                                 .distinct() \
                                 .order_by('unite')
        level_display = dict(Document.LEVEL_CHOICES).get(level_clean, level_clean)
        context = {
            'level': level_clean,
            'level_display': level_display,
            'unites': unites,
        }
        return render(request, 'handler/unite_list.html', context)


class DocumentListByUniteView(View):
    def get(self, request, level, unite):
        level_clean = level.strip()
        unite_clean = unite.strip()

        # First, try exact (case‑insensitive) match
        documents = Document.objects.filter(
            level__iexact=level_clean,
            unite__iexact=unite_clean
        ).order_by('original_filename')

        # If none found, fallback to case‑insensitive contains
        if not documents.exists():
            documents = Document.objects.filter(
                level__iexact=level_clean,
                unite__icontains=unite_clean
            ).order_by('original_filename')
            # Add a temporary warning in the template (see below)

        # Get all documents for this level (for debugging)
        all_for_level = Document.objects.filter(level__iexact=level_clean)[:20]

        context = {
            'level': level_clean,
            'level_display': dict(Document.LEVEL_CHOICES).get(level_clean, level_clean),
            'unite': unite_clean,
            'documents': documents,
            'all_for_level': all_for_level,
            'used_fallback': documents.exists() and not Document.objects.filter(
                level__iexact=level_clean, unite__iexact=unite_clean).exists()
        }
        return render(request, 'handler/document_list_by_unite.html', context)

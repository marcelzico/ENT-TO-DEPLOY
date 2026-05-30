# chapter_views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.contrib import messages
from django.http import JsonResponse
from django.urls import reverse
from .models import Chapter, Document, ChapterProcess
from .document_processor import ChapterHeadingProcessor, BatchChapterProcessor
import json
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from lecon.models import Chapter as LessonChapter, Unite
from lessoncopy.models import Importer
from lessoncopy.utils import extract_docx_to_model
import os
import shutil
from django.core.files import File


class ChapterProcessHistoryView(View):
    """View processing history for a chapter"""
    
    def get(self, request, chapter_id):
        chapter = get_object_or_404(Chapter, id=chapter_id)
        history = chapter.processes.all().order_by('-created_at')
        
        return render(request, 'handler/chapter_history.html', {
            'chapter': chapter,
            'history': history
        })


class DebugChapterView(View):
    """Debug view to check chapter processing"""
    
    def get(self, request):
        chapters = Chapter.objects.filter(status='RAW')[:10]
        debug_info = []
        
        for chapter in chapters:
            info = {
                'id': chapter.id,
                'title': chapter.title,
                'document': chapter.document.original_filename,
                'file_exists': bool(chapter.chapter_file),
                'file_path': str(chapter.chapter_file.path) if chapter.chapter_file else None,
                'can_process': chapter.status == 'RAW' and bool(chapter.chapter_file)
            }
            debug_info.append(info)
        
        return JsonResponse({'chapters': debug_info})


class ProcessChapterView(View):
    """Process a single chapter to shift headings down - One click version"""
    
    def post(self, request, chapter_id):
        chapter = get_object_or_404(Chapter, id=chapter_id)
        
        # Check if chapter is already processed
        if chapter.status != 'RAW':
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'error': f"Chapter already processed (Status: {chapter.status})"
                })
            messages.warning(request, f"This chapter has already been processed (Status: {chapter.status})")
            return redirect('handler:chapter_list', document_id=chapter.document.id)
        
        # Get shift amount (default to 1)
        try:
            shift_amount = int(request.POST.get('shift_amount', 1))
        except ValueError:
            shift_amount = 1
        
        # Process the chapter
        processor = ChapterHeadingProcessor(chapter)
        success, message, summary = processor.shift_headings_down(shift_amount)
        
        # Handle AJAX request
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            if success:
                return JsonResponse({
                    'success': True,
                    'message': message,
                    'summary': summary,
                    'chapter_id': chapter.id,
                    'new_status': 'HEADING_SHIFTED',
                    'new_status_display': 'Headings Shifted'
                })
            else:
                return JsonResponse({
                    'success': False,
                    'error': message
                })
        
        # Handle regular POST
        if success:
            messages.success(request, f"Successfully shifted headings in '{chapter.title}'")
        else:
            messages.error(request, f"Error processing chapter: {message}")
        
        return redirect('handler:chapter_list', document_id=chapter.document.id)


class MarkChapterReadyView(View):
    """Mark a chapter as ready for students - One click version"""
    
    def post(self, request, chapter_id):
        chapter = get_object_or_404(Chapter, id=chapter_id)
        
        # Can only mark as ready if heading shifted
        if chapter.status != 'HEADING_SHIFTED':
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'error': "Chapter must have headings shifted before marking as ready"
                })
            messages.error(request, "Chapter must have headings shifted before marking as ready")
        else:
            chapter.status = 'READY'
            chapter.save()
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'message': f"Chapter '{chapter.title}' marked as ready",
                    'chapter_id': chapter.id,
                    'new_status': 'READY',
                    'new_status_display': 'Ready'
                })
            
            messages.success(request, f"Chapter '{chapter.title}' marked as ready for students")
        
        return redirect('handler:chapter_list', document_id=chapter.document.id)


class RevertChapterView(View):
    """Revert a chapter to its original state - One click version"""
    
    def post(self, request, chapter_id):
        chapter = get_object_or_404(Chapter, id=chapter_id)
        
        if chapter.status == 'RAW':
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'error': "Chapter is already in original state"
                })
            messages.warning(request, "Chapter is already in original state")
        else:
            processor = ChapterHeadingProcessor(chapter)
            success, message = processor.revert_to_original()
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                if success:
                    return JsonResponse({
                        'success': True,
                        'message': message,
                        'chapter_id': chapter.id,
                        'new_status': 'RAW',
                        'new_status_display': 'Raw'
                    })
                else:
                    return JsonResponse({
                        'success': False,
                        'error': message
                    })
            
            if success:
                messages.success(request, message)
            else:
                messages.error(request, message)
        
        return redirect('handler:chapter_list', document_id=chapter.document.id)


class BatchProcessChaptersView(View):
    """Process multiple chapters at once with progress tracking"""
    
    def post(self, request):
        chapter_ids = request.POST.getlist('chapter_ids')
        
        if not chapter_ids:
            return JsonResponse({
                'success': False,
                'error': 'No chapters selected'
            })
        
        # Convert to integers
        chapter_ids = [int(id) for id in chapter_ids]
        
        # Process in batch
        processor = BatchChapterProcessor(chapter_ids)
        results = processor.process_all()
        
        return JsonResponse({
            'success': True,
            'results': results
        })


@login_required
@require_POST
def import_chapter_to_lesson(request, handler_chapter_id):
    """Import a handler chapter into a lesson chapter."""
    from .models import Chapter as HandlerChapter

    handler_chapter = get_object_or_404(HandlerChapter, id=handler_chapter_id)

    # Permission check (staff only)
    if not request.user.is_staff:
        messages.error(request, "Permission denied.")
        return redirect('handler:chapter_list', document_id=handler_chapter.document.id)

    target_chapter_id = request.POST.get('target_chapter')
    file_choice = request.POST.get('file_choice', 'processed')  # 'original' or 'processed'

    if not target_chapter_id:
        messages.error(request, "No target chapter selected.")
        return redirect('handler:chapter_list', document_id=handler_chapter.document.id)

    target_chapter = get_object_or_404(LessonChapter, id=target_chapter_id)

    # Determine source file
    if file_choice == 'processed' and handler_chapter.processed_file:
        source_field = handler_chapter.processed_file
    elif file_choice == 'original' and handler_chapter.chapter_file:
        source_field = handler_chapter.chapter_file
    else:
        messages.error(request, "No suitable file found for import.")
        return redirect('handler:chapter_list', document_id=handler_chapter.document.id)

    source_path = source_field.path
    if not os.path.exists(source_path):
        messages.error(request, "Source file not found on disk.")
        return redirect('handler:chapter_list', document_id=handler_chapter.document.id)

    # Create Importer record
    importer = Importer(
        chapter=target_chapter,
        file_type='docx',  # we assume docx; could detect from extension
        title=f"Imported: {handler_chapter.title}",
        processed=False
    )
    # Copy file to Importer's storage
    filename = os.path.basename(source_path)
    with open(source_path, 'rb') as f:
        importer.file.save(filename, File(f), save=False)
    importer.save()

    try:
        # Run extraction (this will create Copy objects)
        extract_docx_to_model(importer.file.path, target_chapter.id, importer)
        importer.processed = True
        importer.save()

        # Mark handler chapter as imported
        handler_chapter.status = 'IMPORTED'
        handler_chapter.save()

        messages.success(
            request,
            f"Successfully imported '{handler_chapter.title}' into '{target_chapter.title}'."
        )
    except Exception as e:
        # If extraction fails, remove the importer to avoid orphans
        importer.delete()
        messages.error(request, f"Import failed: {str(e)}")

    return redirect('handler:chapter_list', document_id=handler_chapter.document.id)
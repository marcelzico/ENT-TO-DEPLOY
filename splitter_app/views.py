from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.conf import settings
import os
import tempfile
import json
from django.core.files.storage import default_storage
from django.urls import reverse, get_resolver
from .models import Document, DocumentSplit, SplitSession
from .forms import DocumentUploadForm, SplitForm
from .utils.document_processor import DocumentProcessor
from .utils.large_file_handler import LargePDFProcessor
from django.views.decorators.http import require_POST
from .tasks import process_large_document, generate_document_preview
from celery.result import AsyncResult
from django.core.cache import cache
import zipfile
from django.utils.encoding import smart_str
from django.http import StreamingHttpResponse
import mimetypes
import logging
logger = logging.getLogger(__name__)


@login_required
def upload_document(request):
    if request.method == 'POST':
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save(commit=False)
            document.user = request.user
            document.file_name = request.FILES['original_file'].name
            document.document_type = DocumentProcessor.get_document_type(document.file_name)
            
            # Save to get file path
            document.save()
            
            # Get total pages
            try:
                document.total_pages = DocumentProcessor.get_total_pages(
                    document.original_file.path,
                    document.document_type
                )
                document.save()
                return redirect('splitter_app:preview_split', document_id=document.id)
            except Exception as e:
                messages.error(request, f'Error processing document: {str(e)}')
                document.delete()
    else:
        form = DocumentUploadForm()
    
    return render(request, 'splitter_app/upload.html', {'form': form})

@login_required
def preview_split(request, document_id):
    document = get_object_or_404(Document, id=document_id, user=request.user)
    
    # Generate preview data
    preview_data = []
    if document.document_type == 'pdf':
        # For PDFs, we can generate page thumbnails
        pass
    
    if request.method == 'POST':
        form = SplitForm(request.POST)
        if form.is_valid():
            splits_config = form.cleaned_data['splits']
            
            # Validate page ranges
            for split in splits_config:
                if split['start'] > document.total_pages or split['end'] > document.total_pages:
                    messages.error(request, f"Page {split['start']}-{split['end']} exceeds document pages ({document.total_pages})")
                    return render(request, 'splitter_app/preview_split.html', {
                        'document': document,
                        'form': form,
                        'preview_data': preview_data
                    })
            
            # Create split session
            session = SplitSession.objects.create(
                user=request.user,
                document=document,
                splits_config=splits_config
            )
            
            # Process splits
            split_files = DocumentProcessor.split_document(document, splits_config)
            
            # Save split documents
            for split_info, split_file in zip(splits_config, split_files):
                doc_split = DocumentSplit.objects.create(
                    original_document=document,
                    split_file=split_file['file'],
                    split_name=split_info['name'],
                    start_page=split_info['start'],
                    end_page=split_info['end']
                )
            
            return redirect('splitter_app:split_results', session_id=session.id)
    else:
        form = SplitForm()
    
    return render(request, 'splitter_app/preview_split.html', {
        'document': document,
        'form': form,
        'preview_data': preview_data
    })

@login_required
def split_results(request, session_id):
    session = get_object_or_404(SplitSession, id=session_id, user=request.user)
    splits = DocumentSplit.objects.filter(original_document=session.document)
    
    return render(request, 'splitter_app/results.html', {
        'session': session,
        'splits': splits,
        'original_document': session.document
    })

@login_required
def download_split(request, split_id):
    split = get_object_or_404(DocumentSplit, id=split_id, original_document__user=request.user)
    
    with open(split.split_file.path, 'rb') as file:
        response = HttpResponse(file.read(), content_type='application/octet-stream')
        response['Content-Disposition'] = f'attachment; filename="{split.split_name}.{split.split_file.name.split(".")[-1]}"'
        return response

@login_required
def my_documents(request):
    """Display all user's documents with status"""
    documents = Document.objects.filter(user=request.user).select_related().prefetch_related('splits')
    
    # Calculate stats
    total_docs = documents.count()
    total_size_mb = sum(doc.get_file_size_mb() for doc in documents)
    ready_docs = documents.filter(status='ready').count()
    processing_docs = documents.filter(status='processing').count()
    
    context = {
        'documents': documents,
        'total_docs': total_docs,
        'total_size_mb': round(total_size_mb, 2),
        'ready_docs': ready_docs,
        'processing_docs': processing_docs,
    }
    
    return render(request, 'splitter_app/my_documents.html', context)

@login_required
def get_page_preview(request, document_id, page_num):
    """Generate preview for a specific page"""
    logger.info(f"get_page_preview called - Document ID: {document_id}, Page: {page_num}")
    logger.info(f"Request method: {request.method}")
    logger.info(f"Request headers: {dict(request.headers)}")
    logger.info(f"User: {request.user}")
    
    # Check if it's an AJAX request
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    logger.info(f"Is AJAX request: {is_ajax}")
    
    try:
        document = Document.objects.get(id=document_id, user=request.user)
        logger.info(f"Document found: {document.file_name}, Type: {document.document_type}")
        
        if document.document_type == 'pdf':
            return get_pdf_preview(document, page_num)
        elif document.document_type == 'docx':
            return get_docx_preview(document, page_num)
        elif document.document_type == 'pptx':
            return get_pptx_preview(document, page_num)
        else:
            logger.error(f"Unsupported document type: {document.document_type}")
            return JsonResponse({
                'success': False,
                'error': f'Unsupported document type: {document.document_type}'
            })
    except Document.DoesNotExist:
        logger.error(f"Document {document_id} not found or user not authorized")
        return JsonResponse({
            'success': False,
            'error': 'Document not found or access denied'
        }, status=404)
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': f'Server error: {str(e)}'
        }, status=500)

def get_pdf_preview(document, page_num):
    """Generate preview for PDF documents"""
    from PyPDF2 import PdfReader
    
    try:
        # Use default_storage for compatibility
        if hasattr(document.original_file, 'path'):
            file_path = document.original_file.path
        else:
            # For remote storage, download to temp file
            file_content = document.original_file.read()
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp:
                tmp.write(file_content)
                file_path = tmp.name
        
        with open(file_path, 'rb') as file:
            pdf_reader = PdfReader(file)
            
            if page_num < 1 or page_num > len(pdf_reader.pages):
                return JsonResponse({
                    'success': False,
                    'error': f'Page {page_num} is out of range. Document has {len(pdf_reader.pages)} pages.'
                })
            
            # Extract text from the page
            page = pdf_reader.pages[page_num - 1]
            text = page.extract_text()
            
            # Clean up text
            if text:
                text = text[:1000]  # Limit to first 1000 characters
                # Remove excessive whitespace
                text = ' '.join(text.split())
            else:
                text = f"PDF Page {page_num} - Text extraction not available"
            
            return JsonResponse({
                'success': True,
                'page': page_num,
                'preview': text,
                'total_pages': len(pdf_reader.pages)
            })
            
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'PDF processing error: {str(e)}'
        })

def get_docx_preview(document, page_num):
    """Generate preview for Word documents"""
    from docx import Document as DocxDocument
    
    try:
        if hasattr(document.original_file, 'path'):
            file_path = document.original_file.path
        else:
            file_content = document.original_file.read()
            with tempfile.NamedTemporaryFile(delete=False, suffix='.docx') as tmp:
                tmp.write(file_content)
                file_path = tmp.name
        
        doc = DocxDocument(file_path)
        
        # Approximate pages - 50 paragraphs per page
        paragraphs_per_page = 50
        total_paragraphs = len(doc.paragraphs)
        total_pages = max(1, (total_paragraphs + paragraphs_per_page - 1) // paragraphs_per_page)
        
        if page_num < 1 or page_num > total_pages:
            return JsonResponse({
                'success': False,
                'error': f'Page {page_num} is out of range. Document has approximately {total_pages} pages.'
            })
        
        # Extract paragraphs for this page
        start_idx = (page_num - 1) * paragraphs_per_page
        end_idx = min(start_idx + paragraphs_per_page, total_paragraphs)
        
        preview_text = ""
        for i in range(start_idx, end_idx):
            para = doc.paragraphs[i]
            if para.text.strip():  # Only include non-empty paragraphs
                preview_text += para.text + "\n\n"
        
        if not preview_text:
            preview_text = f"Word Document Page {page_num}"
        
        return JsonResponse({
            'success': True,
            'page': page_num,
            'preview': preview_text[:1000],  # Limit preview
            'total_pages': total_pages
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Word document processing error: {str(e)}'
        })

def get_pptx_preview(document, page_num):
    """Generate preview for PowerPoint documents"""
    from pptx import Presentation
    
    try:
        if hasattr(document.original_file, 'path'):
            file_path = document.original_file.path
        else:
            file_content = document.original_file.read()
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pptx') as tmp:
                tmp.write(file_content)
                file_path = tmp.name
        
        ppt = Presentation(file_path)
        total_slides = len(ppt.slides)
        
        if page_num < 1 or page_num > total_slides:
            return JsonResponse({
                'success': False,
                'error': f'Slide {page_num} is out of range. Presentation has {total_slides} slides.'
            })
        
        slide = ppt.slides[page_num - 1]
        
        # Extract text from slide
        preview_text = f"Slide {page_num}:\n\n"
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                preview_text += shape.text + "\n\n"
        
        if preview_text == f"Slide {page_num}:\n\n":
            preview_text = f"PowerPoint Slide {page_num} - Content preview not available"
        
        return JsonResponse({
            'success': True,
            'page': page_num,
            'preview': preview_text[:1000],  # Limit preview
            'total_pages': total_slides
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'PowerPoint processing error: {str(e)}'
        })
    
@login_required
def debug_urls(request):
    """Show all available URLs"""
    resolver = get_resolver()
    urls = []
    
    for pattern in resolver.url_patterns:
        if hasattr(pattern, 'name') and pattern.name:
            try:
                # Try to reverse the URL
                if 'document_id' in pattern.pattern.describe():
                    url = reverse(f'splitter_app:{pattern.name}', args=[1, 1])
                elif 'document_id' in str(pattern.pattern):
                    url = reverse(f'splitter_app:{pattern.name}', args=[1])
                else:
                    url = reverse(f'splitter_app:{pattern.name}')
                
                urls.append({
                    'name': pattern.name,
                    'pattern': str(pattern.pattern),
                    'url': url
                })
            except:
                urls.append({
                    'name': pattern.name,
                    'pattern': str(pattern.pattern),
                    'url': 'Cannot reverse'
                })
    
    return JsonResponse({'urls': urls})

@login_required
def upload_large_document(request):
    """Upload handler with encrypted PDF support"""
    if request.method == 'POST':
        try:
            print("=== UPLOAD START ===")
            
            if 'original_file' not in request.FILES:
                return JsonResponse({
                    'success': False,
                    'error': 'No file selected.'
                })
            
            file = request.FILES['original_file']
            file_size_mb = file.size / (1024 * 1024)
            print(f"File: {file.name}, Size: {file_size_mb:.2f}MB")
            
            # Create document
            document = Document.objects.create(
                user=request.user,
                original_file=file,
                file_name=file.name,
                document_type=DocumentProcessor.get_document_type(file.name),
                status='processing',
                file_size=file.size,
                total_pages=0
            )
            
            print(f"Document created: ID={document.id}")
            
            # Try to get page count
            try:
                from .utils.large_file_handler import LargePDFProcessor
                
                # Check if PDF is encrypted
                if document.document_type == 'pdf':
                    is_encrypted = not LargePDFProcessor.can_decrypt_pdf(document.original_file.path)
                    
                    if is_encrypted:
                        print("PDF is encrypted, using estimation")
                        page_count = LargePDFProcessor._estimate_pages(document.original_file.path)
                        document.total_pages = page_count
                        document.status = 'ready'
                        document.save()
                        
                        return JsonResponse({
                            'success': True,
                            'document_id': document.id,
                            'total_pages': page_count,
                            'warning': 'PDF is encrypted. Page count is estimated from file size.',
                            'estimated': True
                        })
                
                # Regular processing
                page_count = document.extract_page_count()
                document.total_pages = page_count
                document.status = 'ready'
                document.save()
                
                response = {
                    'success': True,
                    'document_id': document.id,
                    'total_pages': page_count
                }
                
                # Check if it's an estimate
                if page_count > 0 and file_size_mb > 50:
                    # For large files, verify the count seems reasonable
                    expected_min = file_size_mb * 2  # At least 2 pages per MB
                    expected_max = file_size_mb * 10  # At most 10 pages per MB
                    
                    if page_count < expected_min or page_count > expected_max:
                        response['warning'] = f'Page count ({page_count}) seems unusual for a {file_size_mb:.1f}MB file.'
                
                return JsonResponse(response)
                
            except Exception as e:
                print(f"Page count error: {e}")
                # Document is still saved, just no page count
                document.status = 'ready'
                document.save()
                
                return JsonResponse({
                    'success': True,
                    'document_id': document.id,
                    'warning': f'File uploaded but page count failed: {str(e)}',
                    'total_pages': 0
                })
            
        except Exception as e:
            import traceback
            print(f"Upload error: {e}")
            traceback.print_exc()
            return JsonResponse({
                'success': False,
                'error': f'Upload failed: {str(e)}'
            })
    
    return render(request, 'splitter_app/upload_large.html')

@login_required
@require_POST
def start_split_processing(request, document_id):
    """Start async split processing for large documents"""
    document = get_object_or_404(Document, id=document_id, user=request.user)
    
    try:
        splits_config = json.loads(request.POST.get('splits', '[]'))
        
        # Validate splits
        if not splits_config:
            return JsonResponse({'success': False, 'error': 'No splits configured'})
        
        # Create split session
        session = SplitSession.objects.create(
            user=request.user,
            document=document,
            splits_config=json.dumps(splits_config)
        )
        
        # Start async processing
        task = process_large_document.delay(document.id, splits_config, session.id)
        
        return JsonResponse({
            'success': True,
            'task_id': task.id,
            'session_id': session.id,
            'message': 'Split processing started. This may take a while for large documents.'
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@login_required
def check_task_status(request, task_id):
    """Check status of async task"""
    task_result = AsyncResult(task_id)
    
    response_data = {
        'task_id': task_id,
        'status': task_result.status,
    }
    
    if task_result.status == 'SUCCESS':
        response_data['result'] = task_result.result
    elif task_result.status == 'FAILURE':
        response_data['error'] = str(task_result.result)
    elif task_result.status == 'PROGRESS':
        response_data.update(task_result.info)
    
    return JsonResponse(response_data)

@login_required
def get_document_preview(request, document_id):
    """Get preview for large documents (cached)"""
    document = get_object_or_404(Document, id=document_id, user=request.user)
    
    # Check cache first
    cache_key = f'document_preview_{document_id}'
    cached = cache.get(cache_key)
    
    if cached:
        return JsonResponse({
            'success': True,
            'cached': True,
            'previews': cached['previews'],
            'total_pages': cached['total_pages']
        })
    
    # If not cached and document is small, generate on the fly
    if not document.is_large_file():
        # Use existing preview logic for small files
        pass
    
    # For large files, trigger async generation
    task = generate_document_preview.delay(document.id)
    
    return JsonResponse({
        'success': True,
        'generating': True,
        'task_id': task.id,
        'message': 'Generating preview. Please check back in a moment.'
    })

@login_required
def get_page_preview_safe(request, document_id, page_num):
    """Safe page preview that doesn't load entire document"""
    document = get_object_or_404(Document, id=document_id, user=request.user)
    
    try:
        if document.document_type == 'pdf':
            from .utils.large_file_handler import LargeFileProcessor
            processor = LargeFileProcessor()
            
            # Get total pages
            total_pages = processor.get_pdf_page_count(document.original_file.path)
            
            if page_num < 1 or page_num > total_pages:
                return JsonResponse({
                    'success': False,
                    'error': f'Page {page_num} is out of range (1-{total_pages})'
                })
            
            # Extract just this page's preview
            preview = processor.extract_pdf_preview(
                document.original_file.path,
                page_num,
                max_chars=1000
            )
            
            return JsonResponse({
                'success': True,
                'page': page_num,
                'preview': preview,
                'total_pages': total_pages
            })
        
        else:
            return JsonResponse({
                'success': False,
                'error': 'Only PDF preview is supported for large documents'
            })
            
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })

@login_required
def progress_page(request, task_id):
    """Display progress page for async task"""
    # Verify task belongs to user
    try:
        from celery.result import AsyncResult
        task_result = AsyncResult(task_id)
        
        # Try to get document from task info or cache
        document = None
        if task_result.info and isinstance(task_result.info, dict):
            doc_id = task_result.info.get('document_id')
            if doc_id:
                document = Document.objects.filter(id=doc_id, user=request.user).first()
        
        context = {
            'task_id': task_id,
            'document': document,
        }
        
        return render(request, 'splitter_app/progress.html', context)
        
    except Exception as e:
        messages.error(request, f'Error loading progress: {str(e)}')
        return redirect('splitter_app:my_documents')

@login_required
def download_all_splits(request, session_id):
    """Download all splits from a session as a ZIP file"""
    session = get_object_or_404(SplitSession, id=session_id, user=request.user)
    
    # Get all splits for this session
    splits = DocumentSplit.objects.filter(original_document=session.document)
    
    if not splits.exists():
        messages.error(request, 'No splits found for this session.')
        return redirect('splitter_app:split_results', session_id=session_id)
    
    # Create a temporary ZIP file
    temp_zip = tempfile.NamedTemporaryFile(delete=False, suffix='.zip')
    
    try:
        with zipfile.ZipFile(temp_zip, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for split in splits:
                # Get file path
                if hasattr(split.split_file, 'path'):
                    file_path = split.split_file.path
                else:
                    # For remote storage, download to temp
                    file_content = split.split_file.read()
                    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.tmp')
                    temp_file.write(file_content)
                    temp_file.close()
                    file_path = temp_file.name
                
                # Determine file extension
                ext = os.path.splitext(split.split_file.name)[1]
                if not ext:
                    # Guess extension based on original document type
                    if session.document.document_type == 'pdf':
                        ext = '.pdf'
                    elif session.document.document_type == 'docx':
                        ext = '.docx'
                    elif session.document.document_type == 'pptx':
                        ext = '.pptx'
                
                # Clean filename for safe usage
                clean_name = ''.join(c for c in split.split_name if c.isalnum() or c in (' ', '-', '_')).rstrip()
                filename = f"{clean_name}{ext}"
                
                # Add file to zip
                zipf.write(file_path, filename)
                
                # Clean up temp file if we created one
                if not hasattr(split.split_file, 'path'):
                    os.unlink(file_path)
        
        # Read the zip file
        temp_zip.seek(0)
        zip_data = temp_zip.read()
        
        # Create response
        response = HttpResponse(zip_data, content_type='application/zip')
        response['Content-Disposition'] = f'attachment; filename="splits_{session.document.file_name}_{session_id}.zip"'
        response['Content-Length'] = len(zip_data)
        
        return response
        
    except Exception as e:
        messages.error(request, f'Error creating ZIP file: {str(e)}')
        return redirect('splitter_app:split_results', session_id=session_id)
    
    finally:
        # Clean up
        temp_zip.close()
        os.unlink(temp_zip.name)

@login_required
def download_split_stream(request, split_id):
    """Stream large split files for download (better for large files)"""
    split = get_object_or_404(DocumentSplit, id=split_id, original_document__user=request.user)
    
    def file_iterator(file_path, chunk_size=8192):
        """Generator to stream file in chunks"""
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                yield chunk
    
    try:
        if hasattr(split.split_file, 'path'):
            file_path = split.split_file.path
            file_size = os.path.getsize(file_path)
            
            # Determine content type
            content_type, encoding = mimetypes.guess_type(file_path)
            if not content_type:
                content_type = 'application/octet-stream'
            
            # Get filename
            filename = smart_str(f"{split.split_name}_{split.start_page}-{split.end_page}")
            ext = os.path.splitext(split.split_file.name)[1]
            if ext:
                filename += ext
            
            # Create streaming response
            response = StreamingHttpResponse(
                file_iterator(file_path, 8192 * 1024),  # 8MB chunks
                content_type=content_type
            )
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            response['Content-Length'] = file_size
            
            return response
            
        else:
            # For remote storage
            return redirect(split.split_file.url)
            
    except Exception as e:
        messages.error(request, f'Error downloading file: {str(e)}')
        return HttpResponse(status=500)

@login_required
def batch_download(request):
    """Download multiple splits at once"""
    if request.method == 'POST':
        split_ids = request.POST.getlist('split_ids')
        
        if not split_ids:
            messages.error(request, 'No splits selected.')
            return redirect('splitter_app:my_documents')
        
        splits = DocumentSplit.objects.filter(
            id__in=split_ids,
            original_document__user=request.user
        )
        
        if splits.count() == 1:
            # Single file - download directly
            return redirect('splitter_app:download_split', split_id=split_ids[0])
        else:
            # Multiple files - create session and redirect to zip download
            from datetime import datetime
            session = SplitSession.objects.create(
                user=request.user,
                document=splits.first().original_document,
                splits_config={'batch_download': split_ids},
                created_at=datetime.now()
            )
            
            return redirect('splitter_app:download_all_splits', session_id=session.id)
    
    return redirect('splitter_app:my_documents')

@login_required
def resume_processing(request, document_id):
    """Resume processing if it was interrupted"""
    document = get_object_or_404(Document, id=document_id, user=request.user)
    
    if document.status == 'error' and document.processing_task_id:
        # Check if task exists
        from celery.result import AsyncResult
        task_result = AsyncResult(document.processing_task_id)
        
        if task_result.status in ['PENDING', 'STARTED', 'RETRY']:
            # Task is still alive
            return redirect('splitter_app:progress_page', task_id=document.processing_task_id)
        else:
            # Task is dead, restart it
            from .tasks import generate_document_preview
            new_task = generate_document_preview.delay(document.id)
            document.processing_task_id = new_task.id
            document.status = 'processing'
            document.save()
            
            messages.info(request, 'Processing restarted.')
            return redirect('splitter_app:progress_page', task_id=new_task.id)
    
    messages.warning(request, 'Cannot resume processing for this document.')
    return redirect('splitter_app:document_detail', document_id=document_id)

@login_required
def document_detail(request, document_id):
    """View document details and processing status"""
    document = get_object_or_404(Document, id=document_id, user=request.user)
    
    # Get related splits
    splits = DocumentSplit.objects.filter(original_document=document)
    sessions = SplitSession.objects.filter(document=document)
    
    context = {
        'document': document,
        'splits': splits,
        'sessions': sessions,
        'file_size_mb': document.get_file_size_mb(),
        'is_large': document.is_large_file(),
    }
    
    return render(request, 'splitter_app/document_detail.html', context)

@login_required
def cancel_processing(request, task_id):
    """Cancel an ongoing processing task"""
    from celery.result import AsyncResult
    
    try:
        task_result = AsyncResult(task_id)
        
        # Revoke the task
        task_result.revoke(terminate=True)
        
        # Update document status if applicable
        documents = Document.objects.filter(processing_task_id=task_id, user=request.user)
        for doc in documents:
            doc.status = 'error'
            doc.save()
        
        messages.success(request, 'Processing cancelled successfully.')
        
    except Exception as e:
        messages.error(request, f'Error cancelling task: {str(e)}')
    
    return redirect('splitter_app:my_documents')

@login_required
def delete_document(request, document_id):
    """Delete a document and all associated files"""
    document = get_object_or_404(Document, id=document_id, user=request.user)
    
    if request.method == 'POST':
        try:
            # Cancel any ongoing processing
            if document.processing_task_id:
                from celery.result import AsyncResult
                task_result = AsyncResult(document.processing_task_id)
                task_result.revoke(terminate=True)
            
            # Delete associated splits first
            splits = DocumentSplit.objects.filter(original_document=document)
            for split in splits:
                if split.split_file:
                    split.split_file.delete(save=False)
                split.delete()
            
            # Delete sessions
            SplitSession.objects.filter(document=document).delete()
            
            # Delete the document file
            if document.original_file:
                document.original_file.delete(save=False)
            
            # Delete the document record
            document_name = document.file_name
            document.delete()
            
            messages.success(request, f'Document "{document_name}" has been deleted.')
            
        except Exception as e:
            messages.error(request, f'Error deleting document: {str(e)}')
        
        return redirect('splitter_app:my_documents')
    
    # If not POST, show confirmation
    return render(request, 'splitter_app/confirm_delete.html', {'document': document})

@csrf_exempt
@login_required
def direct_upload(request):
    """Direct file upload for very large files"""
    if request.method == 'POST':
        try:
            # Get filename from headers
            filename = request.META.get('HTTP_X_FILENAME', 'uploaded_file.pdf')
            
            # Create upload directory
            upload_dir = os.path.join(settings.MEDIA_ROOT, 'direct_uploads')
            os.makedirs(upload_dir, exist_ok=True)
            
            # Create file path
            import uuid
            unique_filename = f"{uuid.uuid4()}_{filename}"
            file_path = os.path.join(upload_dir, unique_filename)
            
            # Write file in chunks
            chunk_size = 10 * 1024 * 1024  # 10MB
            total_written = 0
            
            with open(file_path, 'wb') as f:
                for chunk in request.stream:
                    if chunk:
                        f.write(chunk)
                        total_written += len(chunk)
                        
                        # Log progress
                        if total_written % (100 * 1024 * 1024) == 0:  # Every 100MB
                            print(f"Direct upload: Written {total_written/(1024*1024):.2f}MB")
            
            print(f"Direct upload complete: {total_written/(1024*1024):.2f}MB to {file_path}")
            
            # Create document record
            document = Document.objects.create(
                user=request.user,
                file_name=filename,
                document_type=DocumentProcessor.get_document_type(filename),
                status='ready',
                file_size=total_written
            )
            
            # Move file to document location
            final_path = document.original_file.path
            os.makedirs(os.path.dirname(final_path), exist_ok=True)
            os.rename(file_path, final_path)
            
            return JsonResponse({
                'success': True,
                'document_id': document.id,
                'message': 'File uploaded successfully via direct method'
            })
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'success': False, 'error': 'Invalid method'})

@login_required
def update_page_count(request, document_id):
    """Update page count manually"""
    if request.method == 'POST':
        document = get_object_or_404(Document, id=document_id, user=request.user)
        
        try:
            data = json.loads(request.body)
            page_count = int(data.get('pages', 0))
            
            if page_count > 0:
                document.total_pages = page_count
                document.save(update_fields=['total_pages'])
                
                return JsonResponse({
                    'success': True,
                    'message': f'Page count updated to {page_count}'
                })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'success': False, 'error': 'Invalid request'})



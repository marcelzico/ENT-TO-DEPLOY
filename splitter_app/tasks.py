from celery import shared_task, current_task
from django.core.files.base import ContentFile
import os
import tempfile
import time
from .models import Document, DocumentSplit, SplitSession
from .utils.large_file_handler import LargePDFProcessor
from django.core.cache import cache
import json

@shared_task(bind=True)
def process_large_document(self, document_id, splits_config, session_id):
    """Process large document splitting asynchronously"""
    
    try:
        document = Document.objects.get(id=document_id)
        session = SplitSession.objects.get(id=session_id)
        
        # Update task metadata
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 0,
                'total': len(splits_config),
                'status': 'Starting...',
                'document_id': document_id
            }
        )
        
        # Create temporary directory for processing
        with tempfile.TemporaryDirectory() as temp_dir:
            results = []
            
            if document.document_type == 'pdf':
                # Process PDF
                for i, split in enumerate(splits_config):
                    # Update progress
                    self.update_state(
                        state='PROGRESS',
                        meta={
                            'current': i + 1,
                            'total': len(splits_config),
                            'status': f'Processing {split["name"]}...',
                            'document_id': document_id
                        }
                    )
                    
                    # Extract pages
                    processor = LargePDFProcessor()
                    split_results = processor.split_large_pdf(
                        document.original_file.path,
                        [split],
                        temp_dir
                    )
                    
                    if split_results:
                        # Create DocumentSplit
                        split_file_path = split_results[0]['path']
                        with open(split_file_path, 'rb') as f:
                            content = ContentFile(f.read())
                            content.name = f"{split['name']}.pdf"
                            
                            doc_split = DocumentSplit.objects.create(
                                original_document=document,
                                split_file=content,
                                split_name=split['name'],
                                start_page=split['start'],
                                end_page=split['end']
                            )
                            results.append(doc_split.id)
                    
                    # Store progress in cache
                    progress = {
                        'processed': i + 1,
                        'total': len(splits_config),
                        'current_split': split['name'],
                        'results': results
                    }
                    cache.set(f'split_progress_{self.request.id}', progress, 3600)
            
            # Update session with results
            session.splits_config = json.dumps({
                'original_splits': splits_config,
                'processed_splits': results
            })
            session.save()
            
            return {
                'status': 'SUCCESS',
                'document_id': document_id,
                'session_id': session_id,
                'split_ids': results,
                'message': f'Successfully created {len(results)} splits'
            }
            
    except Exception as e:
        return {
            'status': 'FAILURE',
            'error': str(e),
            'document_id': document_id
        }

@shared_task
def generate_document_preview(document_id, max_pages=50):
    """Generate preview for large documents (limited pages)"""
    try:
        document = Document.objects.get(id=document_id)
        
        if document.document_type == 'pdf':
            processor = LargePDFProcessor()
            previews = []
            
            # Only preview first N pages for large documents
            total_pages = processor.get_pdf_page_count(document.original_file.path)
            pages_to_preview = min(max_pages, total_pages)
            
            for page in range(1, pages_to_preview + 1):
                preview = processor.extract_pdf_preview(
                    document.original_file.path,
                    page,
                    max_chars=500
                )
                previews.append({
                    'page': page,
                    'preview': preview
                })
            
            # Store previews in cache for 1 hour
            cache_key = f'document_preview_{document_id}'
            cache.set(cache_key, {
                'previews': previews,
                'total_pages': total_pages,
                'previewed_pages': pages_to_preview
            }, 3600)
            
            return {
                'status': 'SUCCESS',
                'preview_count': len(previews),
                'total_pages': total_pages
            }
    
    except Exception as e:
        return {
            'status': 'FAILURE',
            'error': str(e)
        }

@shared_task
def cleanup_temp_files(days_old=1):
    """Clean up old temporary files"""
    import os
    import time
    from django.conf import settings
    
    temp_dir = getattr(settings, 'FILE_UPLOAD_TEMP_DIR', '/tmp')
    current_time = time.time()
    
    for filename in os.listdir(temp_dir):
        filepath = os.path.join(temp_dir, filename)
        if os.path.isfile(filepath):
            file_age = current_time - os.path.getmtime(filepath)
            if file_age > (days_old * 86400):  # Convert days to seconds
                try:
                    os.remove(filepath)
                except:
                    pass
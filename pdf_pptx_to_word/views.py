from django.shortcuts import render, redirect
from django.http import HttpResponse, FileResponse
from django.conf import settings
from .forms import DocumentUploadForm, OCRUploadForm
from .models import Document
from .utils.pdf_extractor import PositionAwarePDFExtractor, ExtractedItem
from .utils.word_writer import PositionAwareWordWriter, DocumentItem
from .utils.table_extractor import TableData, PDFTableExtractor
import os
from django.utils.text import slugify
import tempfile
import traceback
from .utils.ocr_extractor import ScannedPDFExtractor, OCRExtractedItem
from .utils.ocr_extractor_no_poppler import ScannedPDFExtractorNoPoppler, OCRExtractedItem
# In views.py or ocr_extractor_no_poppler.py
import pytesseract
from .utils.heading_detector import detect_heading_level
import json


# Set Tesseract path for Windows
try:
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
except:
    # Try alternative paths
    alternative_paths = [
        r'C:\Program Files\Tesseract-OCR\tesseract.exe',
        r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
    ]
    for path in alternative_paths:
        if os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            break
    # else:
        # print("Warning: Tesseract not found. OCR will not work.")


from django.shortcuts import render, redirect
from django.http import HttpResponse, FileResponse
from django.conf import settings
from .forms import DocumentUploadForm, OCRUploadForm
from .models import Document
from .utils.pdf_extractor import PositionAwarePDFExtractor, ExtractedItem
from .utils.word_writer import PositionAwareWordWriter, DocumentItem
from .utils.table_extractor import TableData, PDFTableExtractor
from .utils.heading_detector import detect_heading_level   # NEW
import os
from django.utils.text import slugify
import tempfile
import traceback
import json                                 # NEW
from .utils.ocr_extractor import ScannedPDFExtractor, OCRExtractedItem
from .utils.ocr_extractor_no_poppler import ScannedPDFExtractorNoPoppler, OCRExtractedItem
import pytesseract

# Set Tesseract path for Windows (unchanged)
try:
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
except:
    alternative_paths = [
        r'C:\Program Files\Tesseract-OCR\tesseract.exe',
        r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
    ]
    for path in alternative_paths:
        if os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            break


def process_pdf_with_positions(document, heading_options=None):
    """Process PDF file preserving positions and tables"""
    try:
        pdf_path = document.original_file.path
        extractor = PositionAwarePDFExtractor(pdf_path)
        
        try:
            extractor = PositionAwarePDFExtractor(pdf_path)
            extracted_items = extractor.extract_all_content_with_positions()
            
            # If little or no text found, suggest OCR
            text_items = [item for item in extracted_items if item.type == 'text']
            if len(text_items) < 5:  # Fewer than 5 text items
                print(f"Only {len(text_items)} text items found, document might be scanned")
                
        except Exception as e:
            print(f"Regular extraction failed: {e}")
            extracted_items = []
        
        # Extract all content with positions (maybe redundant, but keep as is)
        extracted_items = extractor.extract_all_content_with_positions()
        
        if not extracted_items:
            return {
                'success': False,
                'error': 'No content could be extracted from the PDF.'
            }
        
        # ---- NEW: Heading detection ----
        if heading_options and heading_options.get('detect_headings'):
            custom_patterns = None
            patterns_str = heading_options.get('heading_patterns')
            if patterns_str:
                try:
                    custom_patterns = json.loads(patterns_str)
                except json.JSONDecodeError:
                    print("Invalid JSON for heading patterns, using defaults")
            # Process only text items
            for item in extracted_items:
                if item.type == 'text':
                    level, conf = detect_heading_level(item.content, custom_patterns)
                    if level and conf > 70:  # confidence threshold
                        if item.metadata is None:
                            item.metadata = {}
                        item.metadata['heading_level'] = level
        # ---------------------------------
        
        # Convert to DocumentItem format for Word writer
        document_items = []
        temp_files_to_cleanup = []
        
        for item in extracted_items:
            # Create DocumentItem
            doc_item = DocumentItem(
                type=item.type,
                content=item.content,
                page=item.page,
                y_position=item.y_position,
                x_position=item.x_position,
                width=item.width,
                height=item.height,
                metadata=item.metadata.copy() if item.metadata else {}
            )
            
            document_items.append(doc_item)
            
            # Track temp files for cleanup
            if item.metadata and item.metadata.get('temp_file'):
                if isinstance(item.content, str) and os.path.exists(item.content):
                    temp_files_to_cleanup.append(item.content)
        
        # Create Word document with positions
        writer = PositionAwareWordWriter(page_width_inches=8.5)
        writer.add_content_with_positions(document_items)
        
        # Save extracted document
        original_name = os.path.splitext(os.path.basename(document.original_file.name))[0]
        output_filename = f"extracted_{slugify(original_name)}.docx"
        output_path = os.path.join(settings.MEDIA_ROOT, 'extracted', output_filename)
        
        writer.save(output_path)
        
        # Clean up temporary image files
        for temp_file in temp_files_to_cleanup:
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except:
                    pass
        
        # Also clean up through extractor
        extractor.cleanup_temp_files(extracted_items)
        
        # Update document model
        document.extracted_file.name = f'extracted/{output_filename}'
        document.processed = True
        document.save()
        
        # Create content preview
        content_preview = create_content_preview(extracted_items)
        
        # Count content types
        text_count = sum(1 for item in extracted_items if item.type == 'text')
        table_count = sum(1 for item in extracted_items if item.type == 'table')
        image_count = sum(1 for item in extracted_items if item.type == 'image')
        
        return {
            'success': True,
            'extracted_file': document.extracted_file.url,
            'content_preview': content_preview,
            'total_items': len(extracted_items),
            'stats': {
                'text': text_count,
                'tables': table_count,
                'images': image_count
            }
        }
        
    except Exception as e:
        traceback.print_exc()
        return {
            'success': False,
            'error': f"Processing error: {str(e)}"
        }


def process_pdf_with_ocr(document, heading_options=None):
    """Process scanned PDF using OCR to extract TEXT only"""
    try:
        pdf_path = document.original_file.path
        ocr_language = getattr(document, 'ocr_language', 'eng')
        
        # Initialize OCR extractor
        ocr_extractor = ScannedPDFExtractorNoPoppler(pdf_path, lang=ocr_language)
        
        # Extract TEXT content using OCR
        ocr_items = ocr_extractor.extract_with_ocr(zoom=3, preprocess=True)
        
        if not ocr_items:
            # Try regular extraction as fallback
            return process_pdf_with_positions(document, heading_options)
        
        # ---- NEW: Heading detection on OCR items ----
        if heading_options and heading_options.get('detect_headings'):
            custom_patterns = None
            patterns_str = heading_options.get('heading_patterns')
            if patterns_str:
                try:
                    custom_patterns = json.loads(patterns_str)
                except json.JSONDecodeError:
                    print("Invalid JSON for heading patterns, using defaults")
            for item in ocr_items:
                if item.type == 'text':
                    level, conf = detect_heading_level(item.content, custom_patterns)
                    if level and conf > 70:
                        if item.metadata is None:
                            item.metadata = {}
                        item.metadata['heading_level'] = level
        # --------------------------------------------
        
        # Convert OCR items to DocumentItem format
        document_items = []
        for item in ocr_items:
            doc_item = DocumentItem(
                type=item.type,
                content=item.content,
                page=item.page,
                y_position=item.y_position,
                x_position=item.x_position,
                width=item.width,
                height=item.height,
                metadata={
                    **item.metadata,
                    'source': 'ocr',
                    'confidence': getattr(item, 'confidence', 0)
                } if item.metadata else {
                    'source': 'ocr',
                    'confidence': getattr(item, 'confidence', 0)
                }
            )
            document_items.append(doc_item)
        
        # Create Word document
        writer = PositionAwareWordWriter(page_width_inches=8.5)
        writer.add_content_with_positions(document_items)
        
        # Save extracted document
        original_name = os.path.splitext(os.path.basename(document.original_file.name))[0]
        output_filename = f"ocr_text_extracted_{slugify(original_name)}.docx"
        output_path = os.path.join(settings.MEDIA_ROOT, 'extracted', output_filename)
        
        writer.save(output_path)
        
        # Clean up temporary files
        ocr_extractor.cleanup()
        
        # Update document model
        document.extracted_file.name = f'extracted/{output_filename}'
        document.processed = True
        document.save()
        
        # Create content preview
        content_preview = create_ocr_content_preview(ocr_items)
        
        # Count content types
        text_count = sum(1 for item in ocr_items if item.type == 'text')
        table_count = sum(1 for item in ocr_items if item.type == 'table')
        
        # Calculate average confidence
        confidences = [item.confidence for item in ocr_items if hasattr(item, 'confidence')]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0
        
        return {
            'success': True,
            'extracted_file': document.extracted_file.url,
            'content_preview': content_preview,
            'total_items': len(ocr_items),
            'stats': {
                'text': text_count,
                'tables': table_count,
                'images': 0,
                'avg_confidence': round(avg_confidence, 1)
            },
            'extractor_type': 'ocr_text',
            'language': ocr_language,
            'message': f"Extracted {text_count} text lines and {table_count} tables from scanned PDF"
        }
        
    except Exception as e:
        traceback.print_exc()
        # Fall back to regular extraction
        try:
            return process_pdf_with_positions(document, heading_options)
        except Exception as e2:
            return {
                'success': False,
                'error': f"OCR text extraction failed: {str(e)}"
            }


def upload_document(request):
    if request.method == 'POST':
        # Check if OCR option is selected
        use_ocr = request.POST.get('use_ocr') == 'on'
        
        if use_ocr:
            form = OCRUploadForm(request.POST, request.FILES)
        else:
            form = DocumentUploadForm(request.POST, request.FILES)
        
        if form.is_valid():
            document = form.save(commit=False)
            
            # Save OCR settings if using OCR form
            if use_ocr and isinstance(form, OCRUploadForm):
                document.use_ocr = form.cleaned_data.get('use_ocr', False)
                document.ocr_language = form.cleaned_data.get('ocr_language', 'eng')
            
            document.save()
            
            # Collect heading options
            heading_options = {
                'detect_headings': form.cleaned_data.get('detect_headings', False),
                'heading_patterns': form.cleaned_data.get('heading_patterns', ''),
            }
            
            # Process based on OCR setting
            if use_ocr:
                result = process_pdf_with_ocr(document, heading_options)
            else:
                result = process_pdf_with_positions(document, heading_options)
            
            return render(request, 'pdf_pptx_to_word/result.html', {
                'document': document,
                'result': result
            })
    else:
        form = DocumentUploadForm()
    
    return render(request, 'pdf_pptx_to_word/upload.html', {'form': form})


def create_content_preview(extracted_items):
    """Create a preview of extracted content"""
    content_preview = []
    
    for item in extracted_items[:15]:  # First 15 items for preview
        if item.type == 'text':
            preview_item = {
                'type': 'text',
                'content': item.content[:80] + '...' if len(item.content) > 80 else item.content,
                'page': item.page,
                'position': f"Y: {int(item.y_position)}"
            }
            content_preview.append(preview_item)
        
        elif item.type == 'table':
            if item.content and len(item.content) > 0:
                preview_item = {
                    'type': 'table',
                    'rows': len(item.content),
                    'cols': len(item.content[0]) if item.content[0] else 0,
                    'page': item.page,
                    'position': f"Y: {int(item.y_position)}",
                    'sample': item.content[0][:2] if len(item.content[0]) > 1 else []
                }
            else:
                preview_item = {
                    'type': 'table',
                    'rows': 0,
                    'cols': 0,
                    'page': item.page,
                    'position': f"Y: {int(item.y_position)}"
                }
            content_preview.append(preview_item)
        
        elif item.type == 'image':
            preview_item = {
                'type': 'image',
                'page': item.page,
                'position': f"X: {int(item.x_position)}, Y: {int(item.y_position)}",
                'size': f"{int(item.width)}x{int(item.height)}"
            }
            content_preview.append(preview_item)
    
    return content_preview

def download_document(request, document_id):
    """Download the extracted document"""
    try:
        document = Document.objects.get(id=document_id)
        if document.extracted_file and document.processed:
            response = FileResponse(
                document.extracted_file.open(),
                as_attachment=True,
                filename=f"extracted_{os.path.basename(document.original_file.name)}.docx"
            )
            return response
    except Document.DoesNotExist:
        pass
    
    return redirect('pdf_pptx_to_word:upload_document')

def debug_pdf(request):
    """Debug view to see what's being extracted from PDF"""
    if request.method == 'POST' and request.FILES.get('pdf_file'):
        pdf_file = request.FILES['pdf_file']
        
        # Save temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp:
            for chunk in pdf_file.chunks():
                tmp.write(chunk)
            pdf_path = tmp.name
        
        try:
            # Test extraction
            extractor = PositionAwarePDFExtractor(pdf_path)
            content = extractor.extract_all_content_with_positions()
            
            # Also test dedicated table extractor
            table_extractor = PDFTableExtractor(pdf_path)
            tables = table_extractor.extract_tables()
            
            # Clean up
            os.unlink(pdf_path)
            
            return render(request, 'pdf_pptx_to_word/debug.html', {
                'content': content[:50],  # First 50 items
                'tables': tables,
                'total_items': len(content),
                'table_count': len(tables)
            })
            
        except Exception as e:
            os.unlink(pdf_path)
            return render(request, 'pdf_pptx_to_word/debug.html', {
                'error': str(e)
            })
    
    return render(request, 'pdf_pptx_to_word/debug.html')


def create_ocr_content_preview(ocr_items):
    """Create a preview of OCR extracted content"""
    content_preview = []
    
    for item in ocr_items[:15]:  # First 15 items for preview
        if item.type == 'text':
            preview_item = {
                'type': 'text',
                'content': item.content[:80] + '...' if len(item.content) > 80 else item.content,
                'page': item.page,
                'confidence': round(item.confidence, 1) if hasattr(item, 'confidence') else 'N/A'
            }
            content_preview.append(preview_item)
        
        elif item.type == 'table':
            if item.content and len(item.content) > 0:
                preview_item = {
                    'type': 'table',
                    'rows': len(item.content),
                    'cols': len(item.content[0]) if item.content[0] else 0,
                    'page': item.page,
                    'confidence': round(item.confidence, 1) if hasattr(item, 'confidence') else 'N/A'
                }
            else:
                preview_item = {
                    'type': 'table',
                    'rows': 0,
                    'cols': 0,
                    'page': item.page,
                    'confidence': round(item.confidence, 1) if hasattr(item, 'confidence') else 'N/A'
                }
            content_preview.append(preview_item)
        
        elif item.type == 'image':
            preview_item = {
                'type': 'image',
                'page': item.page,
                'source': item.metadata.get('source', 'unknown')
            }
            content_preview.append(preview_item)
    
    return content_preview
     
def test_ocr(request):
    """Test OCR functionality"""
    if request.method == 'POST' and request.FILES.get('test_pdf'):
        pdf_file = request.FILES['test_pdf']
        
        # Save temporarily
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp:
            for chunk in pdf_file.chunks():
                tmp.write(chunk)
            pdf_path = tmp.name
        
        try:
            # Test OCR
            extractor = ScannedPDFExtractorNoPoppler(pdf_path, lang='eng')
            items = extractor.extract_with_ocr(zoom=3, preprocess=True)
            
            # Show results
            results = []
            for item in items[:20]:  # First 20 items
                results.append({
                    'type': item.type,
                    'content': item.content[:100] + '...' if len(str(item.content)) > 100 else item.content,
                    'page': item.page,
                    'confidence': item.confidence
                })
            
            os.unlink(pdf_path)
            extractor.cleanup()
            
            return render(request, 'document_extractor/test_ocr.html', {
                'results': results,
                'total': len(items)
            })
            
        except Exception as e:
            if os.path.exists(pdf_path):
                os.unlink(pdf_path)
            return render(request, 'document_extractor/test_ocr.html', {
                'error': str(e)
            })
    
    return render(request, 'document_extractor/test_ocr.html')



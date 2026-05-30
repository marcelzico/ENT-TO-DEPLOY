# document_processor.py
import os
import logging
import copy
from concurrent.futures import ThreadPoolExecutor, as_completed
from docx import Document as DocxDocument
from docx.enum.style import WD_STYLE_TYPE
from django.conf import settings
from django.utils import timezone
from .models import Chapter, Document, ChapterProcess
import uuid
from datetime import datetime
import shutil
from lessoncopy.utils import iter_block_items  # you already have this in utils.py

logger = logging.getLogger(__name__)

from docx.oxml import parse_xml
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import zipfile
from io import BytesIO
from docx.table import Table
from docx.text.paragraph import Paragraph


def get_image_blob(doc, rId):
    """Extract image blob from document part using relationship ID."""
    part = doc.part
    image_part = part.related_parts[rId]
    return image_part.blob


class HeadingShifter:
    """Handles heading shifting operations with Heading 1 exception"""
    
    @staticmethod
    def shift_headings_down_with_exception(document_path, shift_amount=1):
        """
        Shift headings down with special exception: Heading 1 stays as Heading 1
        Heading 2 → Heading 1
        Heading 3 → Heading 2
        Heading 4 → Heading 3
        etc.
        """
        doc = DocxDocument(document_path)
        
        heading_changes = {
            'original': [],
            'processed': [],
            'summary': {
                'shift_amount': shift_amount,
                'process_type': 'shift_down_with_exception',
                'heading1_preserved': True
            }
        }
        
        heading_stats = {
            'heading1_preserved': 0,
            'heading2_to_1': 0,
            'heading3_to_2': 0,
            'heading4_to_3': 0,
            'heading5_to_4': 0,
            'heading6_to_5': 0,
            'heading7_to_6': 0,
            'heading8_to_7': 0,
            'heading9_to_8': 0
        }
        
        # Ensure all heading styles exist
        HeadingShifter._ensure_heading_styles(doc)
        
        for paragraph in doc.paragraphs:
            original_style = paragraph.style.name if paragraph.style else None
            
            if original_style and 'Heading' in original_style:
                try:
                    # Extract heading level
                    if original_style == 'Heading 1':
                        # EXCEPTION: Keep Heading 1 as Heading 1
                        new_style_name = 'Heading 1'
                        heading_stats['heading1_preserved'] += 1
                    else:
                        # For all other headings, shift down
                        level = int(original_style.replace('Heading ', ''))
                        new_level = level - shift_amount
                        
                        # Ensure we don't go below Heading 1
                        if new_level < 1:
                            new_level = 1
                        
                        new_style_name = f'Heading {new_level}'
                        
                        # Update stats
                        if level == 2:
                            heading_stats['heading2_to_1'] += 1
                        elif level == 3:
                            heading_stats['heading3_to_2'] += 1
                        elif level == 4:
                            heading_stats['heading4_to_3'] += 1
                        elif level == 5:
                            heading_stats['heading5_to_4'] += 1
                        elif level == 6:
                            heading_stats['heading6_to_5'] += 1
                        elif level == 7:
                            heading_stats['heading7_to_6'] += 1
                        elif level == 8:
                            heading_stats['heading8_to_7'] += 1
                        elif level == 9:
                            heading_stats['heading9_to_8'] += 1
                    
                    # Apply the style
                    if new_style_name in [s.name for s in doc.styles]:
                        paragraph.style = doc.styles[new_style_name]
                    
                    # Record change
                    heading_text = paragraph.text[:50] + "..." if len(paragraph.text) > 50 else paragraph.text
                    heading_changes['original'].append({
                        'text': heading_text,
                        'style': original_style
                    })
                    heading_changes['processed'].append({
                        'text': heading_text,
                        'style': new_style_name
                    })
                    
                except (ValueError, AttributeError) as e:
                    logger.warning(f"Could not process heading: {e}")
                    continue
        
        heading_changes['summary']['stats'] = heading_stats
        heading_changes['summary']['total_headings_processed'] = sum(heading_stats.values())
        heading_changes['summary']['processed_at'] = datetime.now().isoformat()
        
        return doc, heading_changes
    
    @staticmethod
    def _ensure_heading_styles(doc):
        """Ensure all heading styles from 1-9 exist in the document"""
        existing_styles = [s.name for s in doc.styles]
        
        for level in range(1, 10):
            style_name = f'Heading {level}'
            if style_name not in existing_styles:
                try:
                    # Try to create based on existing heading
                    base_style = None
                    for i in range(level-1, 0, -1):
                        if f'Heading {i}' in existing_styles:
                            base_style = doc.styles[f'Heading {i}']
                            break
                    
                    if not base_style and 'Normal' in existing_styles:
                        base_style = doc.styles['Normal']
                    
                    if base_style:
                        new_style = doc.styles.add_style(style_name, WD_STYLE_TYPE.PARAGRAPH)
                        # Copy basic properties
                        if hasattr(new_style, 'font') and hasattr(base_style, 'font'):
                            new_style.font.name = base_style.font.name
                            new_style.font.size = base_style.font.size
                            new_style.font.bold = base_style.font.bold
                except Exception as e:
                    logger.warning(f"Could not create style {style_name}: {e}")


class DocumentSplitter:
    def __init__(self, document_instance):
        self.document_instance = document_instance
        self.docx_document = None
        self.chapters_created = 0
        self.error = None
        
    def load_document(self):
        """Load the document with error handling"""
        try:
            self.docx_document = DocxDocument(self.document_instance.original_file.path)
            return True
        except Exception as e:
            self.error = f"Failed to load document: {str(e)}"
            logger.error(f"Document loading failed for {self.document_instance.id}: {self.error}")
            return False
    
    def split_by_heading1_preserve_formatting(self):
        """Split document while preserving formatting with better performance"""
        if not self.docx_document and not self.load_document():
            return []
        
        chapters = []
        chapter_boundaries = []  # Store start and end indices
        current_start = 0
        current_chapter_title = "Introduction"
        
        # First pass: identify all chapter boundaries
        for i, paragraph in enumerate(self.docx_document.paragraphs):
            # Check if this is a Heading 1 (handle different style naming conventions)
            style_name = paragraph.style.name.lower() if paragraph.style and paragraph.style.name else ''
            if 'heading 1' in style_name or paragraph.style.name == 'Heading 1':
                if i > current_start:
                    chapter_boundaries.append({
                        'title': current_chapter_title,
                        'start': current_start,
                        'end': i - 1
                    })
                current_start = i
                current_chapter_title = paragraph.text.strip() or f"Chapter {len(chapter_boundaries) + 1}"
        
        # Add the last chapter
        if current_start < len(self.docx_document.paragraphs):
            chapter_boundaries.append({
                'title': current_chapter_title,
                'start': current_start,
                'end': len(self.docx_document.paragraphs) - 1
            })
        
        # Second pass: create chapters
        if chapter_boundaries:
            chapters = self._create_chapters_sequential(chapter_boundaries)
        
        return chapters
    
    def _create_chapters_sequential(self, chapter_boundaries):
        """Create chapters sequentially"""
        chapters = []
        for i, boundary in enumerate(chapter_boundaries, 1):
            try:
                # Create list of paragraph indices for this chapter
                paragraph_indices = list(range(boundary['start'], boundary['end'] + 1))
                chapter_title = self._save_chapter_preserved(
                    boundary['title'], 
                    paragraph_indices,
                    i
                )
                chapters.append(chapter_title)
                self.chapters_created += 1
            except Exception as e:
                logger.error(f"Failed to create chapter {boundary['title']}: {str(e)}")
                self.error = str(e)
        return chapters

    def _save_chapter_preserved(self, title, paragraph_indices, chapter_number):
        """Create a new document copying all content (paragraphs, tables, images) within the given paragraph index range."""
        if not paragraph_indices:
            return title

        new_doc = DocxDocument()
        # Get all block items in the original document
        all_blocks = list(iter_block_items(self.docx_document))

        # Get the range of paragraph indices
        start_para = min(paragraph_indices)
        end_para = max(paragraph_indices)

        # Iterate all blocks and copy those belonging to the chapter
        current_para_index = 0
        for block in all_blocks:
            if isinstance(block, Paragraph):
                if current_para_index < start_para:
                    current_para_index += 1
                    continue
                if current_para_index > end_para:
                    break
                # This paragraph belongs to the chapter
                self._add_paragraph_with_formatting_and_images(new_doc, block, self.docx_document)
                current_para_index += 1
            elif isinstance(block, Table):
                # Include tables that appear between start_para and end_para
                if start_para <= current_para_index <= end_para:
                    self._copy_table(new_doc, block, self.docx_document)
            # Other block types are ignored for now

        # Save the new document
        clean_title = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        clean_title = clean_title[:100]
        doc_folder = f"document_{self.document_instance.id}"
        filename = f"{chapter_number:03d}_{clean_title}.docx"
        relative_path = os.path.join('chapters', doc_folder, filename)
        filepath = os.path.join(settings.MEDIA_ROOT, relative_path)

        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        new_doc.save(filepath)

        # Calculate word count (approximate)
        word_count = 0
        for idx in paragraph_indices:
            if idx < len(self.docx_document.paragraphs):
                word_count += len(self.docx_document.paragraphs[idx].text.split())

        # Create Chapter model instance
        chapter = Chapter.objects.create(
            document=self.document_instance,
            title=title,
            chapter_file=relative_path,
            chapter_number=chapter_number,
            word_count=word_count,
            status='RAW'
        )

        # --- DESKTOP EXPORT (split) ---
        try:
            from .desktop_export import copy_chapter_to_desktop
            doc_name = self.document_instance.original_filename
            base_doc_name = os.path.splitext(doc_name)[0]   # remove extension for folder name
            dest_filename = os.path.basename(relative_path) # e.g. "001_Chapter.docx"
            copy_chapter_to_desktop(filepath, 'splitted', base_doc_name, dest_filename)
        except ImportError:
            # desktop_export not available – skip silently
            pass
        except Exception as e:
            logger.error(f"Desktop copy error: {e}")

        # --- MEDZONE EXPORT (new) ---
        try:
            from .desktop_export import export_chapter_to_medzone
            export_chapter_to_medzone(chapter)
        except ImportError:
            # desktop_export not available – skip silently
            pass
        except Exception as e:
            logger.error(f"Medzone export error: {e}")

        return title

    def _add_paragraph_with_formatting(self, doc, original_para):
        """Add a paragraph to document with all original formatting (legacy method)"""
        new_para = doc.add_paragraph()
        
        # Copy paragraph style
        try:
            if original_para.style and original_para.style.name:
                new_para.style = original_para.style.name
        except:
            try:
                new_para.style = doc.styles['Normal']
            except:
                pass  # Use default style
        
        # Handle empty paragraphs (like page breaks or empty lines)
        if not original_para.runs and original_para.text:
            new_para.add_run(original_para.text)
            return new_para
        
        # Copy all runs with formatting
        for run in original_para.runs:
            new_run = new_para.add_run(run.text)
            
            # Copy basic formatting
            new_run.bold = getattr(run, 'bold', None)
            new_run.italic = getattr(run, 'italic', None)
            new_run.underline = getattr(run, 'underline', None)
            
            # Copy font properties (with error handling)
            if hasattr(run, 'font'):
                try:
                    if run.font.name:
                        new_run.font.name = run.font.name
                    if run.font.size:
                        new_run.font.size = run.font.size
                    if run.font.color and run.font.color.rgb:
                        new_run.font.color.rgb = run.font.color.rgb
                except:
                    pass  # Skip font properties if they cause issues
        
        return new_para
    
    def get_chapters_count(self):
        """Count potential chapters without processing"""
        if not self.docx_document and not self.load_document():
            return 0
        
        count = 0
        for paragraph in self.docx_document.paragraphs:
            style_name = paragraph.style.name.lower() if paragraph.style and paragraph.style.name else ''
            if 'heading 1' in style_name or paragraph.style.name == 'Heading 1':
                count += 1
        return count

    # ---------- NEW HELPER METHODS FOR FORMATTING PRESERVATION ----------
    def _copy_paragraph_format(self, original_para, new_para):
        """
        Copy paragraph formatting (indentation, alignment, spacing, pagination, and numbering)
        from original_para to new_para.
        """
        pf_orig = original_para.paragraph_format
        pf_new = new_para.paragraph_format

        # Indentation
        if pf_orig.left_indent:
            pf_new.left_indent = pf_orig.left_indent
        if pf_orig.right_indent:
            pf_new.right_indent = pf_orig.right_indent
        if pf_orig.first_line_indent:
            pf_new.first_line_indent = pf_orig.first_line_indent

        # Alignment
        if pf_orig.alignment:
            pf_new.alignment = pf_orig.alignment

        # Spacing
        if pf_orig.space_before:
            pf_new.space_before = pf_orig.space_before
        if pf_orig.space_after:
            pf_new.space_after = pf_orig.space_after
        if pf_orig.line_spacing:
            pf_new.line_spacing = pf_orig.line_spacing

        # Pagination
        pf_new.keep_together = pf_orig.keep_together
        pf_new.keep_with_next = pf_orig.keep_with_next
        pf_new.page_break_before = pf_orig.page_break_before
        pf_new.widow_control = pf_orig.widow_control

        # Bullets / Numbering – attempt to clone the <w:numPr> element
        pPr_orig = original_para._element.pPr
        if pPr_orig is not None:
            numPr_orig = pPr_orig.numPr
            if numPr_orig is not None:
                # Remove any existing numPr in new paragraph
                pPr_new = new_para._element.get_or_add_pPr()
                for child in pPr_new.xpath('./w:numPr'):
                    pPr_new.remove(child)
                # Clone the original numPr element and append
                new_numPr = copy.deepcopy(numPr_orig)
                pPr_new.append(new_numPr)

    def _copy_paragraph_into_container(self, container, original_para, original_doc):
        """
        Add a copy of original_para to container (document or table cell).
        container must have an add_paragraph() method.
        """
        new_para = container.add_paragraph()

        # Copy style (with fallback – if style name not found, default style is used)
        try:
            if original_para.style and original_para.style.name:
                new_para.style = original_para.style.name
        except:
            pass  # style name may not exist in new document; ignore

        # Copy paragraph formatting (indentation, bullets, etc.)
        self._copy_paragraph_format(original_para, new_para)

        # Copy runs (including images)
        for run in original_para.runs:
            # Check if run contains an image
            blips = run._element.xpath('.//a:blip')
            if blips:
                # This run has an image
                for blip in blips:
                    rId = blip.get(qn('r:embed') or qn('r:link'))
                    if rId:
                        # Extract image blob from original document
                        image_blob = get_image_blob(original_doc, rId)
                        # Add image to new paragraph
                        image_stream = BytesIO(image_blob)
                        new_run = new_para.add_run()
                        new_run.add_picture(image_stream)
            else:
                # Regular text run
                new_run = new_para.add_run(run.text)
                # Copy basic formatting
                new_run.bold = run.bold
                new_run.italic = run.italic
                new_run.underline = run.underline
                # Copy font properties (with error handling)
                if hasattr(run, 'font'):
                    try:
                        if run.font.name:
                            new_run.font.name = run.font.name
                        if run.font.size:
                            new_run.font.size = run.font.size
                        if run.font.color and run.font.color.rgb:
                            new_run.font.color.rgb = run.font.color.rgb
                    except:
                        pass
        return new_para

    # ---------- UPDATED EXISTING METHODS ----------
    def _add_paragraph_with_formatting_and_images(self, new_doc, original_para, original_doc):
        """
        Legacy wrapper for _copy_paragraph_into_container that adds to a document.
        """
        return self._copy_paragraph_into_container(new_doc, original_para, original_doc)

    def _copy_table(self, new_doc, original_table, original_doc):
        """
        Copy a table from original document to new document, preserving all cell content
        (including images, formatting, multiple paragraphs) and cell formatting.
        """
        rows = len(original_table.rows)
        cols = len(original_table.columns)
        new_table = new_doc.add_table(rows=rows, cols=cols)

        # Copy table style if present
        if original_table.style:
            try:
                new_table.style = original_table.style.name
            except:
                pass

        # Copy cell contents
        for i, row in enumerate(original_table.rows):
            for j, cell in enumerate(row.cells):
                new_cell = new_table.cell(i, j)

                # Copy cell background / shading
                tc_pr = cell._tc.tcPr
                if tc_pr is not None:
                    shd = tc_pr.find(qn('w:shd'))
                    if shd is not None:
                        shading = copy.deepcopy(shd)
                        # Ensure new cell has tcPr
                        new_tc_pr = new_cell._tc.get_or_add_tcPr()
                        new_tc_pr.append(shading)

                # Copy vertical alignment
                if cell.vertical_alignment:
                    new_cell.vertical_alignment = cell.vertical_alignment

                # Copy cell width
                if cell.width:
                    new_cell.width = cell.width

                # Remove the default empty paragraph added by python-docx
                new_cell.paragraphs[0].clear()

                # Copy all paragraphs from the original cell
                for para in cell.paragraphs:
                    self._copy_paragraph_into_container(new_cell, para, original_doc)

        return new_table


class ChapterHeadingProcessor:
    """Process individual chapters for heading shifting"""
    
    def __init__(self, chapter_instance):
        self.chapter = chapter_instance
        self.process_record = None
        
    def shift_headings_down(self, shift_amount=1):
        """
        Shift headings down in a chapter with Heading 1 exception
        Returns: (success, message, changes_summary)
        """
        try:
            # Create process record
            self.process_record = ChapterProcess.objects.create(
                chapter=self.chapter,
                process_type='SHIFT_DOWN',
                shift_amount=shift_amount,
                status='PENDING'
            )
            
            # Get the chapter file path
            if not self.chapter.chapter_file:
                return False, "No chapter file found", None
            
            chapter_path = self.chapter.chapter_file.path
            
            # Create backup
            backup_relative_path = self._create_backup(chapter_path)
            self.process_record.original_file = backup_relative_path
            self.process_record.save()
            
            # Process headings
            processed_doc, heading_changes = HeadingShifter.shift_headings_down_with_exception(
                chapter_path, 
                shift_amount
            )
            
            # Save processed document
            processed_relative_path = self._save_processed_document(processed_doc, heading_changes)
            
            # --- DESKTOP EXPORT (shifted) ---
            try:
                from .desktop_export import copy_chapter_to_desktop
                doc_name = self.chapter.document.original_filename
                base_doc_name = os.path.splitext(doc_name)[0]
                dest_filename = os.path.basename(processed_relative_path)
                processed_path = os.path.join(settings.MEDIA_ROOT, processed_relative_path)
                copy_chapter_to_desktop(processed_path, 'shifted_down', base_doc_name, dest_filename)
            except ImportError:
                pass
            except Exception as e:
                logger.error(f"Desktop copy error: {e}")

            # Update chapter
            self.chapter.processed_file = processed_relative_path
            self.chapter.status = 'HEADING_SHIFTED'
            self.chapter.heading_shifted_at = timezone.now()
            self.chapter.heading_shift_log = heading_changes

            # --- MEDZONE EXPORT (shifted) ---
            try:
                from .desktop_export import export_shifted_chapter_to_medzone
                export_shifted_chapter_to_medzone(self.chapter)
            except ImportError:
                pass
            except Exception as e:
                logger.error(f"Medzone shifted export error: {e}")

            self.chapter.save()
            
            # Update process record
            self.process_record.processed_file = processed_relative_path
            self.process_record.status = 'COMPLETED'
            self.process_record.completed_at = timezone.now()
            self.process_record.changes_summary = heading_changes.get('summary', {})
            self.process_record.save()
            
            return True, "Headings shifted successfully", heading_changes.get('summary', {})
            
        except Exception as e:
            logger.error(f"Error shifting headings for chapter {self.chapter.id}: {str(e)}")
            
            if self.process_record:
                self.process_record.status = 'FAILED'
                self.process_record.error_message = str(e)
                self.process_record.save()
            
            return False, str(e), None

    def _create_backup(self, chapter_path):
        """Create a backup of the original chapter"""
        backup_folder = f"chapter_{self.chapter.id}_backups"
        filename = os.path.basename(chapter_path)
        backup_filename = f"backup_{timezone.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
        backup_relative_path = os.path.join('process_backups', backup_folder, backup_filename)
        backup_path = os.path.join(settings.MEDIA_ROOT, backup_relative_path)
        
        os.makedirs(os.path.dirname(backup_path), exist_ok=True)
        
        # Copy the file
        shutil.copy2(chapter_path, backup_path)
        
        return backup_relative_path
    
    def _save_processed_document(self, doc, heading_changes):
        """Save the processed document"""
        processed_folder = f"chapter_{self.chapter.id}_processed"
        filename = os.path.basename(self.chapter.chapter_file.path)
        processed_filename = f"shifted_{filename}"
        processed_relative_path = os.path.join('processed_chapters', processed_folder, processed_filename)
        processed_path = os.path.join(settings.MEDIA_ROOT, processed_relative_path)
        
        os.makedirs(os.path.dirname(processed_path), exist_ok=True)
        doc.save(processed_path)
        
        return processed_relative_path
    
    def revert_to_original(self):
        """Revert chapter to original state"""
        try:
            if self.chapter.processed_file and self.chapter.chapter_file:
                # Just update status, don't delete files to keep history
                self.chapter.status = 'RAW'
                self.chapter.processed_file = None
                self.chapter.heading_shifted_at = None
                self.chapter.heading_shift_log = None
                self.chapter.save()
                return True, "Chapter reverted to original"
            else:
                return False, "No processed version found"
        except Exception as e:
            return False, str(e)


class BatchDocumentProcessor:
    """Handle multiple documents in batch"""
    
    def __init__(self, document_ids=None, batch_instance=None):
        self.document_ids = document_ids or []
        self.batch_instance = batch_instance
        self.results = {
            'total': len(document_ids) if document_ids else 0,
            'success': 0,
            'failed': 0,
            'details': []
        }
    
    def process_all(self):
        """Process all documents in the batch"""
        if not self.document_ids:
            return self.results
        
        documents = Document.objects.filter(id__in=self.document_ids)
        
        # Process documents sequentially to avoid SQLite threading issues
        for document in documents:
            try:
                result = self._process_single_document(document)
                self.results['details'].append(result)
                if result['success']:
                    self.results['success'] += 1
                else:
                    self.results['failed'] += 1
            except Exception as e:
                self.results['failed'] += 1
                self.results['details'].append({
                    'document_id': document.id,
                    'filename': document.original_filename,
                    'success': False,
                    'error': str(e)
                })
            
            # Update batch progress if batch instance exists
            if self.batch_instance:
                self.batch_instance.processed_documents = self.results['success'] + self.results['failed']
                self.batch_instance.failed_documents = self.results['failed']
                self.batch_instance.save()
        
        # Update batch completion
        if self.batch_instance:
            self.batch_instance.status = 'COMPLETED' if self.results['failed'] == 0 else 'FAILED'
            self.batch_instance.completed_at = timezone.now()
            self.batch_instance.save()
        
        return self.results
    
    def _process_single_document(self, document):
        """Process a single document"""
        result = {
            'document_id': document.id,
            'filename': document.original_filename,
            'success': False,
            'chapters_created': 0,
            'error': None
        }
        
        try:
            # Update document status
            document.processing_status = 'PROCESSING'
            document.processing_started_at = timezone.now()
            document.save()
            
            # Process the document
            splitter = DocumentSplitter(document)
            chapters = splitter.split_by_heading1_preserve_formatting()
            
            if chapters:
                document.processed = True
                document.processing_status = 'COMPLETED'
                document.total_chapters = len(chapters)
                result['success'] = True
                result['chapters_created'] = len(chapters)
            else:
                if splitter.chapters_created > 0:
                    document.processing_status = 'PARTIAL'
                    document.total_chapters = splitter.chapters_created
                    result['success'] = True
                    result['chapters_created'] = splitter.chapters_created
                else:
                    document.processing_status = 'FAILED'
                    document.processing_error = 'No chapters found with Heading 1 style'
                    result['error'] = 'No chapters found'
            
        except Exception as e:
            document.processing_status = 'FAILED'
            document.processing_error = str(e)
            result['error'] = str(e)
            logger.error(f"Error processing document {document.id}: {str(e)}")
        
        finally:
            document.processing_completed_at = timezone.now()
            document.save()
        
        return result


class BatchChapterProcessor:
    """Process multiple chapters in batch"""
    
    def __init__(self, chapter_ids):
        self.chapter_ids = chapter_ids
        self.results = {
            'total': len(chapter_ids),
            'success': 0,
            'failed': 0,
            'details': []
        }
    
    def process_all(self, shift_amount=1):
        """Process all chapters in the batch"""
        chapters = Chapter.objects.filter(id__in=self.chapter_ids, status='RAW')
        
        for chapter in chapters:
            try:
                processor = ChapterHeadingProcessor(chapter)
                success, message, summary = processor.shift_headings_down(shift_amount)
                
                self.results['details'].append({
                    'chapter_id': chapter.id,
                    'title': chapter.title,
                    'success': success,
                    'message': message,
                    'summary': summary
                })
                
                if success:
                    self.results['success'] += 1
                else:
                    self.results['failed'] += 1
                    
            except Exception as e:
                self.results['failed'] += 1
                self.results['details'].append({
                    'chapter_id': chapter.id,
                    'title': chapter.title,
                    'success': False,
                    'message': str(e)
                })
        
        return self.results
    

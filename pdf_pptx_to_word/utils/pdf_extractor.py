import pdfplumber
import pytesseract
from pdf2image import convert_from_path
import cv2
import numpy as np
from PIL import Image
import io
import fitz  # PyMuPDF for better image extraction
import tempfile
import os
from pdfplumber.page import Page
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import math
from .table_extractor import PDFTableExtractor, TableData

@dataclass
class ExtractedItem:
    type: str  # 'text', 'table', 'image'
    content: Any
    page: int
    y_position: float  # Vertical position on page (from top)
    x_position: float = 0  # Horizontal position
    width: float = 0
    height: float = 0
    metadata: Dict = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
            
class PositionAwarePDFExtractor:
    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.page_dimensions = {}
        self.table_extractor = PDFTableExtractor(pdf_path)
        
    def extract_all_content_with_positions(self):
        """Extract all content from PDF with position information"""
        all_content = []
        
        # Get document with PyMuPDF first to understand page dimensions
        self._get_page_dimensions()
        
        # Extract with pdfplumber for text, tables, and positions
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    page_content = self._extract_page_content_with_positions(page, page_num)
                    if page_content:
                        all_content.extend(page_content)
        except Exception as e:
            print(f"Error with pdfplumber: {e}")
        
        # If no content found, try OCR with position awareness
        if not all_content or self._is_scanned_pdf():
            print("Using OCR extraction...")
            ocr_content = self._extract_with_ocr_and_positions()
            all_content.extend(ocr_content)
        else:
            # Extract images with positions using PyMuPDF
            print("Extracting images...")
            images_content = self._extract_images_with_positions()
            all_content.extend(images_content)
        
        # Sort content by page and vertical position (top to bottom)
        all_content.sort(key=lambda x: (x.page, x.y_position))
        
        print(f"Extracted {len(all_content)} items total")
        return all_content
    
    def _get_page_dimensions(self):
        """Get dimensions of each page for position normalization"""
        try:
            doc = fitz.open(self.pdf_path)
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                rect = page.rect
                self.page_dimensions[page_num + 1] = {
                    'width': rect.width,
                    'height': rect.height
                }
            doc.close()
        except Exception as e:
            print(f"Error getting page dimensions: {e}")

    # def _extract_page_content_with_positions(self, page: Page, page_num: int):
    #     """Extract content from a single page with position info"""
    #     content = []
        
    #     # Extract characters with positions for text
    #     try:
    #         chars = page.chars
    #         if chars:
    #             # Group characters by lines using y-position clustering
    #             lines = self._group_chars_into_lines(chars)
    #             for line in lines:
    #                 if line['text'].strip():
    #                     content.append(ExtractedItem(
    #                         type='text',
    #                         content=line['text'].strip(),
    #                         page=page_num + 1,
    #                         y_position=line['y'],
    #                         x_position=line['x'],
    #                         width=line['width'],
    #                         height=line['height'],
    #                         metadata={'line_number': len(content) + 1}
    #                     ))
    #     except Exception as e:
    #         print(f"Error extracting text from page {page_num}: {e}")
        
    #     # Extract tables with position info - FIXED VERSION
    #     try:
    #         # Method 1: Use page.extract_tables() which is more reliable
    #         tables = page.extract_tables()
            
    #         if tables:
    #             # Get table bounding boxes
    #             table_settings = {
    #                 "vertical_strategy": "lines",
    #                 "horizontal_strategy": "lines",
    #                 "explicit_vertical_lines": [],
    #                 "explicit_horizontal_lines": [],
    #                 "snap_tolerance": 3,
    #                 "join_tolerance": 3,
    #                 "edge_min_length": 3,
    #             }
                
    #             # Find table bounding boxes
    #             table_bboxes = page.find_tables(table_settings=table_settings)
                
    #             for table_num, (table_data, table_bbox) in enumerate(zip(tables, table_bboxes)):
    #                 if table_data:
    #                     # Clean table data
    #                     cleaned_table = []
    #                     for row in table_data:
    #                         cleaned_row = []
    #                         for cell in row:
    #                             if cell is None:
    #                                 cleaned_row.append("")
    #                             else:
    #                                 # Clean the cell text
    #                                 cell_text = str(cell).strip()
    #                                 # Remove excessive whitespace
    #                                 cell_text = ' '.join(cell_text.split())
    #                                 cleaned_row.append(cell_text)
    #                         cleaned_table.append(cleaned_row)
                        
    #                     # Remove empty rows
    #                     cleaned_table = [row for row in cleaned_table if any(cell for cell in row)]
                        
    #                     if cleaned_table:  # Only add if table has data
    #                         content.append(ExtractedItem(
    #                             type='table',
    #                             content=cleaned_table,
    #                             page=page_num + 1,
    #                             y_position=table_bbox.bbox[1],  # Top y-coordinate
    #                             x_position=table_bbox.bbox[0],  # Left x-coordinate
    #                             width=table_bbox.bbox[2] - table_bbox.bbox[0],  # Width
    #                             height=table_bbox.bbox[3] - table_bbox.bbox[1],  # Height
    #                             metadata={
    #                                 'table_num': table_num + 1,
    #                                 'rows': len(cleaned_table),
    #                                 'columns': len(cleaned_table[0]) if cleaned_table else 0
    #                             }
    #                         ))
            
    #         # Method 2: Alternative table detection for PDFs without clear table lines
    #         if not tables or not any(tables):
    #             # Try to detect tables using text clustering
    #             self._extract_tables_from_text_clustering(page, page_num, content)
                
    #     except Exception as e:
    #         print(f"Error extracting tables from page {page_num}: {e}")
    #         # Fallback: Try basic table extraction
    #         try:
    #             self._extract_tables_fallback(page, page_num, content)
    #         except Exception as e2:
    #             print(f"Fallback table extraction also failed: {e2}")
        
    #     return content

    # def _extract_tables_from_text_clustering(self, page, page_num, content):
    #     """Extract tables by analyzing text layout (for PDFs without table borders)"""
    #     try:
    #         # Extract all words with their positions
    #         words = page.extract_words(keep_blank_chars=False, use_text_flow=True)
            
    #         if not words:
    #             return
            
    #         # Group words by y-position to find rows
    #         rows = {}
    #         for word in words:
    #             y_pos = round(word['top'], 1)
    #             if y_pos not in rows:
    #                 rows[y_pos] = []
    #             rows[y_pos].append(word)
            
    #         # Sort rows by y-position
    #         sorted_y_positions = sorted(rows.keys())
            
    #         # Check if this looks like a table (multiple rows with similar x-positions)
    #         if len(sorted_y_positions) >= 3:
    #             # Analyze x-positions to detect columns
    #             all_x_positions = []
    #             for y in sorted_y_positions:
    #                 for word in rows[y]:
    #                     all_x_positions.append(round(word['x0'], 1))
                
    #             # Find common x-positions (potential column boundaries)
    #             from collections import Counter
    #             x_counter = Counter(all_x_positions)
    #             common_x_positions = [x for x, count in x_counter.items() if count > len(sorted_y_positions) * 0.5]
    #             common_x_positions.sort()
                
    #             if len(common_x_positions) >= 2:  # At least 2 columns
    #                 # Build table data
    #                 table_data = []
    #                 for y in sorted_y_positions:
    #                     row_words = sorted(rows[y], key=lambda w: w['x0'])
    #                     row_data = [word['text'] for word in row_words]
    #                     table_data.append(row_data)
                    
    #                 # Create ExtractedItem for the table
    #                 min_x = min(word['x0'] for y in sorted_y_positions for word in rows[y])
    #                 max_x = max(word['x1'] for y in sorted_y_positions for word in rows[y])
    #                 min_y = min(sorted_y_positions)
    #                 max_y = max(sorted_y_positions)
                    
    #                 content.append(ExtractedItem(
    #                     type='table',
    #                     content=table_data,
    #                     page=page_num + 1,
    #                     y_position=min_y,
    #                     x_position=min_x,
    #                     width=max_x - min_x,
    #                     height=max_y - min_y,
    #                     metadata={
    #                         'table_num': len([item for item in content if item.type == 'table']) + 1,
    #                         'rows': len(table_data),
    #                         'columns': len(table_data[0]) if table_data else 0,
    #                         'detected_by': 'text_clustering'
    #                     }
    #                 ))
                    
    #     except Exception as e:
    #         print(f"Error in text clustering table detection: {e}")

    # def _extract_tables_fallback(self, page, page_num, content):
    #     """Fallback table extraction using basic text extraction"""
    #     try:
    #         # Extract text and look for table-like patterns
    #         text = page.extract_text()
    #         if not text:
    #             return
            
    #         lines = text.split('\n')
            
    #         # Look for lines with consistent separators (like | or multiple spaces)
    #         table_lines = []
    #         for line in lines:
    #             # Check if line looks like it could be part of a table
    #             if (len(line.strip()) > 10 and 
    #                 (line.count('  ') >= 2 or  # Multiple double spaces
    #                 line.count('|') >= 2 or    # Pipe characters
    #                 line.count('\t') >= 1)):   # Tabs
    #                 table_lines.append(line.strip())
            
    #         if len(table_lines) >= 2:  # At least 2 rows
    #             # Try to split into columns
    #             table_data = []
    #             for line in table_lines:
    #                 # Try different separators
    #                 if '|' in line:
    #                     cells = [cell.strip() for cell in line.split('|') if cell.strip()]
    #                 elif '\t' in line:
    #                     cells = [cell.strip() for cell in line.split('\t') if cell.strip()]
    #                 else:
    #                     # Split by multiple spaces
    #                     cells = [cell for cell in line.split('  ') if cell.strip()]
                    
    #                 if cells:
    #                     table_data.append(cells)
                
    #             if table_data and len(table_data) >= 2:
    #                 # Find a consistent column count
    #                 col_counts = [len(row) for row in table_data]
    #                 if max(col_counts) == min(col_counts):  # All rows have same columns
    #                     content.append(ExtractedItem(
    #                         type='table',
    #                         content=table_data,
    #                         page=page_num + 1,
    #                         y_position=0,
    #                         x_position=0,
    #                         width=100,
    #                         height=len(table_data) * 20,
    #                         metadata={
    #                             'table_num': len([item for item in content if item.type == 'table']) + 1,
    #                             'rows': len(table_data),
    #                             'columns': len(table_data[0]) if table_data else 0,
    #                             'detected_by': 'fallback'
    #                         }
    #                     ))
                        
    #     except Exception as e:
    #         print(f"Error in fallback table extraction: {e}")


    def _group_chars_into_lines(self, chars):
        """Group characters into lines based on y-position"""
        if not chars:
            return []
        
        # Sort characters by y-position, then x-position
        sorted_chars = sorted(chars, key=lambda c: (round(c['top'], 1), c['x0']))
        
        lines = []
        current_line = []
        current_y = None
        line_tolerance = 5  # Pixels tolerance for same line
        
        for char in sorted_chars:
            char_y = round(char['top'], 1)
            
            if current_y is None:
                current_y = char_y
            
            if abs(char_y - current_y) <= line_tolerance:
                current_line.append(char)
            else:
                # Process completed line
                if current_line:
                    lines.append(self._create_line_from_chars(current_line))
                current_line = [char]
                current_y = char_y
        
        # Add last line
        if current_line:
            lines.append(self._create_line_from_chars(current_line))
        
        return lines
    
    def _create_line_from_chars(self, chars):
        """Create a line object from a list of characters"""
        chars = sorted(chars, key=lambda c: c['x0'])
        text = ''.join(c['text'] for c in chars)
        x0 = min(c['x0'] for c in chars)
        top = min(c['top'] for c in chars)
        x1 = max(c['x1'] for c in chars)
        bottom = max(c['bottom'] for c in chars)
        
        return {
            'text': text,
            'x': x0,
            'y': top,
            'width': x1 - x0,
            'height': bottom - top
        }
    
    def _extract_table_with_position(self, table_obj, page):
        """Extract table data with proper structure"""
        table_data = []
        
        try:
            # Extract table using pdfplumber's extract_table method
            extracted_table = page.extract_table(table_obj)
            
            if extracted_table:
                for row in extracted_table:
                    cleaned_row = []
                    for cell in row:
                        if cell is None:
                            cleaned_row.append("")
                        else:
                            # Clean the cell text
                            cell_text = str(cell).strip()
                            # Remove excessive whitespace
                            cell_text = ' '.join(cell_text.split())
                            cleaned_row.append(cell_text)
                    table_data.append(cleaned_row)
        
        except Exception as e:
            print(f"Error extracting table data: {e}")
            # Fallback: try to get cells from table object
            try:
                if hasattr(table_obj, 'cells'):
                    for row in table_obj.cells:
                        row_data = []
                        for cell in row:
                            if cell:
                                # Extract text from cell bbox
                                cell_bbox = (cell[0], cell[1], cell[2], cell[3])
                                cell_text = page.within_bbox(cell_bbox).extract_text()
                                row_data.append(cell_text.strip() if cell_text else "")
                            else:
                                row_data.append("")
                        table_data.append(row_data)
            except Exception as e2:
                print(f"Fallback table extraction also failed: {e2}")
        
        return {'data': table_data, 'bbox': table_obj.bbox}

    def _extract_images_with_positions(self):
        """Extract images with their positions using PyMuPDF"""
        images_content = []
        
        try:
            doc = fitz.open(self.pdf_path)
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                image_list = page.get_images(full=True)
                
                for img_index, img in enumerate(image_list):
                    xref = img[0]
                    base_image = doc.extract_image(xref)
                    
                    if base_image:
                        image_bytes = base_image["image"]
                        image_ext = base_image["ext"]
                        
                        # Skip images with invalid dimensions
                        if base_image["width"] == 0 or base_image["height"] == 0:
                            print(f"Skipping image with zero dimensions on page {page_num + 1}")
                            continue
                        
                        # Create a temporary file for the image
                        with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{image_ext}') as tmp_file:
                            tmp_file.write(image_bytes)
                            tmp_path = tmp_file.name
                        
                        # Verify the image file is valid
                        try:
                            with Image.open(tmp_path) as img_test:
                                img_test.verify()
                        except Exception as e:
                            print(f"Invalid image file created: {e}")
                            os.remove(tmp_path)
                            continue
                        
                        # Get image position - simplified approach
                        page_rect = page.rect
                        image_width = base_image["width"]
                        image_height = base_image["height"]
                        
                        # Estimate position (center of page for now)
                        x_position = max(0, (page_rect.width - image_width) / 2)
                        y_position = max(0, (page_rect.height - image_height) / 2)
                        
                        images_content.append(ExtractedItem(
                            type='image',
                            content=tmp_path,
                            page=page_num + 1,
                            y_position=y_position,
                            x_position=x_position,
                            width=image_width,
                            height=image_height,
                            metadata={
                                'image_num': img_index + 1,
                                'format': image_ext,
                                'temp_file': True,
                                'original_size': (base_image["width"], base_image["height"])
                            }
                        ))
            
            doc.close()
        except Exception as e:
            print(f"Error extracting images with PyMuPDF: {e}")
        
        return images_content

    def _extract_with_ocr_and_positions(self):
        """Extract content from scanned PDF using OCR with positions"""
        all_content = []
        
        try:
            # Convert PDF to images
            images = convert_from_path(self.pdf_path, dpi=200)
            
            for page_num, pil_image in enumerate(images):
                # Get image dimensions
                img_width, img_height = pil_image.size
                
                # Skip if image has invalid dimensions
                if img_width == 0 or img_height == 0:
                    print(f"Skipping page {page_num} with zero dimensions")
                    continue
                    
                # Save the page image itself
                with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as tmp_file:
                    pil_image.save(tmp_file, format='JPEG', quality=85)
                    tmp_path = tmp_file.name
                
                # Verify the saved image
                try:
                    with Image.open(tmp_path) as img_test:
                        img_test.verify()
                        # Reopen for dimensions
                        img_test = Image.open(tmp_path)
                        saved_width, saved_height = img_test.size
                        img_test.close()
                        
                        if saved_width == 0 or saved_height == 0:
                            raise ValueError("Saved image has zero dimensions")
                            
                except Exception as img_error:
                    print(f"Invalid image saved for page {page_num}: {img_error}")
                    if os.path.exists(tmp_path):
                        os.remove(tmp_path)
                    continue
                
                # For scanned PDFs, treat the entire page as an image at position 0,0
                all_content.append(ExtractedItem(
                    type='image',
                    content=tmp_path,
                    page=page_num + 1,
                    y_position=0,
                    x_position=0,
                    width=img_width,
                    height=img_height,
                    metadata={
                        'temp_file': True,
                        'format': 'jpg',
                        'source': 'ocr_page',
                        'is_full_page': True
                    }
                ))
                
                # Now try OCR on the image
                try:
                    ocr_data = pytesseract.image_to_data(
                        pil_image, 
                        output_type=pytesseract.Output.DICT,
                        config='--psm 3'  # Fully automatic page segmentation
                    )
                    
                    # Group text by lines
                    current_line = []
                    current_y = None
                    line_tolerance = 15
                    
                    for i in range(len(ocr_data['text'])):
                        text = ocr_data['text'][i].strip()
                        conf = int(ocr_data['conf'][i]) if ocr_data['conf'][i].isdigit() else 0
                        
                        if text and conf > 60:  # Confidence threshold
                            left = ocr_data['left'][i]
                            top = ocr_data['top'][i]
                            width = ocr_data['width'][i]
                            height = ocr_data['height'][i]
                            
                            if current_y is None:
                                current_y = top
                            
                            if abs(top - current_y) <= line_tolerance:
                                current_line.append({
                                    'text': text,
                                    'left': left,
                                    'top': top,
                                    'width': width,
                                    'height': height
                                })
                            else:
                                # Process completed line
                                if current_line:
                                    line_item = self._create_line_from_ocr_data(current_line, img_height)
                                    all_content.append(ExtractedItem(
                                        type='text',
                                        content=line_item['text'],
                                        page=page_num + 1,
                                        y_position=line_item['y'],
                                        x_position=line_item['x'],
                                        width=line_item['width'],
                                        height=line_item['height'],
                                        metadata={'source': 'ocr', 'confidence': conf}
                                    ))
                                
                                current_line = [{
                                    'text': text,
                                    'left': left,
                                    'top': top,
                                    'width': width,
                                    'height': height
                                }]
                                current_y = top
                    
                    # Add last line
                    if current_line:
                        line_item = self._create_line_from_ocr_data(current_line, img_height)
                        all_content.append(ExtractedItem(
                            type='text',
                            content=line_item['text'],
                            page=page_num + 1,
                            y_position=line_item['y'],
                            x_position=line_item['x'],
                            width=line_item['width'],
                            height=line_item['height'],
                            metadata={'source': 'ocr'}
                        ))
                        
                except Exception as ocr_error:
                    print(f"OCR failed for page {page_num}: {ocr_error}")
                    # Continue without OCR text
            
        except Exception as e:
            print(f"Error during OCR extraction: {e}")
        
        return all_content

    def _create_line_from_ocr_data(self, ocr_items, page_height):
        """Create a line from OCR data items"""
        # Sort by x position
        ocr_items.sort(key=lambda x: x['left'])
        
        text = ' '.join(item['text'] for item in ocr_items)
        left = min(item['left'] for item in ocr_items)
        top = min(item['top'] for item in ocr_items)
        right = max(item['left'] + item['width'] for item in ocr_items)
        bottom = max(item['top'] + item['height'] for item in ocr_items)
        
        # Normalize y position (PDF coordinate system has origin at bottom-left)
        # But for Word, we'll use top-left origin
        y_position = top  # Use top coordinate directly
        
        return {
            'text': text,
            'x': left,
            'y': y_position,
            'width': right - left,
            'height': bottom - top
        }
    
    def _is_scanned_pdf(self):
        """Check if PDF is scanned (image-based)"""
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                first_page = pdf.pages[0]
                text = first_page.extract_text()
                return not text or len(text.strip()) < 50
        except:
            return True
    
    def cleanup_temp_files(self, content):
        """Clean up temporary files created during extraction"""
        for item in content:
            if hasattr(item, 'metadata') and item.metadata.get('temp_file'):
                if isinstance(item.content, str) and os.path.exists(item.content):
                    try:
                        os.remove(item.content)
                    except:
                        pass
                        
    def _extract_page_content_with_positions(self, page: Page, page_num: int):
        """Extract content from a single page with position info"""
        content = []
        
        # Extract characters with positions for text
        try:
            chars = page.chars
            if chars:
                lines = self._group_chars_into_lines(chars)
                for line in lines:
                    if line['text'].strip():
                        content.append(ExtractedItem(
                            type='text',
                            content=line['text'].strip(),
                            page=page_num + 1,
                            y_position=line['y'],
                            x_position=line['x'],
                            width=line['width'],
                            height=line['height'],
                            metadata={'line_number': len(content) + 1}
                        ))
        except Exception as e:
            print(f"Error extracting text from page {page_num}: {e}")
        
        # Extract tables - USING THE DEDICATED EXTRACTOR
        try:
            # Extract tables for this specific page
            with pdfplumber.open(self.pdf_path) as pdf:
                current_page = pdf.pages[page_num]
                
                # Use the dedicated table extractor
                page_tables = self.table_extractor._extract_tables_pdfplumber(current_page, page_num)
                
                # Also try custom extraction if no tables found
                if not page_tables:
                    page_tables = self.table_extractor._extract_tables_custom(current_page, page_num)
                
                # Convert to ExtractedItem format
                for table_num, table_data in enumerate(page_tables):
                    if table_data.data:
                        content.append(ExtractedItem(
                            type='table',
                            content=table_data.data,
                            page=page_num + 1,
                            y_position=table_data.bbox[1],  # Top y-coordinate
                            x_position=table_data.bbox[0],  # Left x-coordinate
                            width=table_data.bbox[2] - table_data.bbox[0],  # Width
                            height=table_data.bbox[3] - table_data.bbox[1],  # Height
                            metadata={
                                'table_num': table_num + 1,
                                'rows': len(table_data.data),
                                'columns': len(table_data.data[0]) if table_data.data else 0,
                                'source': 'dedicated_extractor'
                            }
                        ))
                        
        except Exception as e:
            print(f"Error extracting tables from page {page_num}: {e}")
            # Fallback to basic extraction
            try:
                self._extract_tables_fallback(page, page_num, content)
            except Exception as e2:
                print(f"Fallback table extraction also failed: {e2}")
        
        return content


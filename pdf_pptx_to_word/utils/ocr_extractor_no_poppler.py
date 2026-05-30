import pytesseract
import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
import tempfile
import os
from dataclasses import dataclass
from typing import List, Dict, Any
import fitz  # PyMuPDF
import io

@dataclass
class OCRExtractedItem:
    type: str  # 'text', 'table'
    content: Any
    page: int
    y_position: float
    x_position: float = 0
    width: float = 0
    height: float = 0
    confidence: float = 0
    metadata: Dict = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

class ScannedPDFExtractorNoPoppler:
    """
    OCR extractor using PyMuPDF to extract TEXT from scanned PDFs
    """
    
    def __init__(self, pdf_path, lang='eng'):
        self.pdf_path = pdf_path
        self.lang = lang
        self.temp_files = []
        
    def extract_with_ocr(self, zoom=3, preprocess=True):
        """
        Extract TEXT from scanned PDF using OCR
        Returns only text and tables, NOT images
        """
        all_content = []
        
        try:
            print(f"Opening PDF with PyMuPDF for OCR text extraction...")
            
            # Open PDF with PyMuPDF
            doc = fitz.open(self.pdf_path)
            
            for page_num in range(len(doc)):
                print(f"Extracting text from page {page_num + 1}/{len(doc)}...")
                
                page = doc.load_page(page_num)
                
                # Get page dimensions
                rect = page.rect
                zoom_matrix = fitz.Matrix(zoom, zoom)  # Zoom for better resolution
                
                # Render page to image (pixmap) for OCR
                pix = page.get_pixmap(matrix=zoom_matrix, alpha=False)
                
                # Convert pixmap to PIL Image
                img_data = pix.tobytes("ppm")
                pil_image = Image.open(io.BytesIO(img_data))
                
                # Preprocess image for better OCR
                if preprocess:
                    processed_image = self._preprocess_image(pil_image)
                else:
                    processed_image = pil_image
                
                # Extract TEXT content from page (not images)
                page_content = self._extract_text_from_image(
                    processed_image, 
                    page_num,
                    rect.width * zoom,  # Scaled width
                    rect.height * zoom  # Scaled height
                )
                
                if page_content:
                    all_content.extend(page_content)
                else:
                    print(f"No text found on page {page_num + 1}")
            
            doc.close()
                
        except Exception as e:
            print(f"Error in OCR text extraction: {e}")
            import traceback
            traceback.print_exc()
        
        # Sort content by page and y-position
        all_content.sort(key=lambda x: (x.page, x.y_position))
        
        print(f"OCR text extraction complete: {len(all_content)} text items found")
        return all_content
    
    def _preprocess_image(self, image):
        """Preprocess image for better OCR results"""
        try:
            # Convert to grayscale if needed
            if image.mode != 'L':
                image = image.convert('L')
            
            # Enhance contrast
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(2.0)  # Increase contrast
            
            # Enhance sharpness
            enhancer = ImageEnhance.Sharpness(image)
            image = enhancer.enhance(2.0)
            
            # Convert to numpy array for OpenCV processing
            img_array = np.array(image)
            
            # Apply thresholding to get black and white
            _, img_array = cv2.threshold(img_array, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            # Remove noise with median blur
            img_array = cv2.medianBlur(img_array, 3)
            
            # Dilate to connect broken text
            kernel = np.ones((2, 2), np.uint8)
            img_array = cv2.dilate(img_array, kernel, iterations=1)
            
            # Convert back to PIL Image
            image = Image.fromarray(img_array)
            
            return image
            
        except Exception as e:
            print(f"Image preprocessing failed, using original: {e}")
            return image
    
    def _extract_text_from_image(self, image, page_num, img_width, img_height):
        """
        Extract TEXT from image using OCR
        Returns text lines and detected tables only
        """
        content = []
        
        try:
            print(f"  Running OCR on page {page_num + 1}...")
            
            # Use pytesseract with optimized settings for text extraction
            custom_config = f'--oem 3 --psm 3 -l {self.lang}'
            
            # Get detailed OCR data with positions
            ocr_data = pytesseract.image_to_data(
                image,
                config=custom_config,
                output_type=pytesseract.Output.DICT
            )
            
            print(f"  Found {len([t for t in ocr_data['text'] if t.strip()])} text elements")
            
            # Extract text lines
            lines = self._extract_text_lines(ocr_data, img_height)
            
            # Try to detect tables
            tables = self._detect_tables_from_ocr(ocr_data, img_width, img_height)
            
            # Add tables to content
            for table_num, table in enumerate(tables):
                if table['data'] and len(table['data']) >= 2:
                    print(f"  Found table with {len(table['data'])} rows, {len(table['data'][0])} columns")
                    
                    # Clean table data
                    cleaned_table = []
                    for row in table['data']:
                        cleaned_row = [cell.strip() for cell in row if cell.strip()]
                        if cleaned_row:  # Only add rows with content
                            cleaned_table.append(cleaned_row)
                    
                    if cleaned_table and len(cleaned_table) >= 2:
                        content.append(OCRExtractedItem(
                            type='table',
                            content=cleaned_table,
                            page=page_num + 1,
                            y_position=table['y'],
                            x_position=table['x'],
                            width=table['width'],
                            height=table['height'],
                            confidence=table.get('confidence', 0),
                            metadata={
                                'table_num': table_num + 1,
                                'rows': len(cleaned_table),
                                'columns': len(cleaned_table[0]) if cleaned_table else 0,
                                'source': 'ocr_table'
                            }
                        ))
            
            # Add text lines (excluding those that are part of tables)
            text_lines = self._get_text_lines_not_in_tables(lines, tables)
            
            for line_num, line in enumerate(text_lines):
                if line['text'].strip():
                    content.append(OCRExtractedItem(
                        type='text',
                        content=line['text'].strip(),
                        page=page_num + 1,
                        y_position=line['y'],
                        x_position=line['x'],
                        width=line['width'],
                        height=line['height'],
                        confidence=line.get('confidence', 0),
                        metadata={
                            'line_number': line_num + 1,
                            'source': 'ocr_text'
                        }
                    ))
            
            print(f"  Extracted {len(text_lines)} text lines, {len(tables)} tables")
                    
        except Exception as e:
            print(f"  Error in OCR text extraction: {e}")
            # Fallback to simple text extraction
            try:
                print(f"  Trying fallback text extraction...")
                text = pytesseract.image_to_string(image, config=f'--oem 3 --psm 3 -l {self.lang}')
                if text:
                    lines = text.split('\n')
                    valid_lines = [line.strip() for line in lines if line.strip()]
                    print(f"  Fallback found {len(valid_lines)} lines")
                    
                    for line_num, line_text in enumerate(valid_lines):
                        if line_text:
                            content.append(OCRExtractedItem(
                                type='text',
                                content=line_text,
                                page=page_num + 1,
                                y_position=line_num * 30,
                                x_position=50,
                                width=img_width - 100,
                                height=25,
                                confidence=70,
                                metadata={
                                    'line_number': line_num + 1,
                                    'source': 'ocr_fallback'
                                }
                            ))
            except Exception as e2:
                print(f"  Fallback also failed: {e2}")
        
        return content
    
    def _extract_text_lines(self, ocr_data, img_height):
        """Extract text lines from OCR data"""
        lines = []
        current_line = []
        current_y = None
        line_tolerance = 10  # Reduced tolerance for better line detection
        
        # Process all text elements
        for i in range(len(ocr_data['text'])):
            text = ocr_data['text'][i].strip()
            conf = int(ocr_data['conf'][i]) if ocr_data['conf'][i].isdigit() else 0
            
            # Filter out low confidence and empty text
            if text and conf > 60:  # Increased confidence threshold
                left = ocr_data['left'][i]
                top = ocr_data['top'][i]
                width = ocr_data['width'][i]
                height = ocr_data['height'][i]
                
                if current_y is None:
                    current_y = top
                
                # Check if this word is on the same line
                if abs(top - current_y) <= line_tolerance:
                    current_line.append({
                        'text': text,
                        'left': left,
                        'top': top,
                        'width': width,
                        'height': height,
                        'confidence': conf
                    })
                else:
                    # Process completed line
                    if current_line:
                        line_item = self._create_line_from_words(current_line)
                        lines.append(line_item)
                    
                    # Start new line
                    current_line = [{
                        'text': text,
                        'left': left,
                        'top': top,
                        'width': width,
                        'height': height,
                        'confidence': conf
                    }]
                    current_y = top
        
        # Add last line
        if current_line:
            line_item = self._create_line_from_words(current_line)
            lines.append(line_item)
        
        # Sort lines by y-position
        lines.sort(key=lambda x: x['y'])
        
        return lines
    
    def _create_line_from_words(self, words):
        """Create a line object from a list of words"""
        if not words:
            return {'text': '', 'x': 0, 'y': 0, 'width': 0, 'height': 0, 'confidence': 0}
        
        # Sort words by x position
        words.sort(key=lambda w: w['left'])
        
        # Combine words with spaces
        text = ' '.join(w['text'] for w in words)
        
        # Calculate line bounds
        left = min(w['left'] for w in words)
        top = min(w['top'] for w in words)
        right = max(w['left'] + w['width'] for w in words)
        bottom = max(w['top'] + w['height'] for w in words)
        
        # Calculate average confidence
        avg_confidence = sum(w['confidence'] for w in words) / len(words) if words else 0
        
        return {
            'text': text,
            'x': left,
            'y': top,
            'width': right - left,
            'height': bottom - top,
            'confidence': avg_confidence
        }
    
    def _detect_tables_from_ocr(self, ocr_data, img_width, img_height):
        """Detect tables from OCR data based on column alignment"""
        tables = []
        
        try:
            # Group words by approximate line positions
            lines_dict = {}
            for i in range(len(ocr_data['text'])):
                text = ocr_data['text'][i].strip()
                conf = int(ocr_data['conf'][i]) if ocr_data['conf'][i].isdigit() else 0
                
                if text and conf > 60:
                    top = ocr_data['top'][i]
                    # Group by 10-pixel bands for line detection
                    line_key = round(top / 10) * 10
                    
                    if line_key not in lines_dict:
                        lines_dict[line_key] = []
                    
                    lines_dict[line_key].append({
                        'text': text,
                        'left': ocr_data['left'][i],
                        'top': top,
                        'width': ocr_data['width'][i],
                        'height': ocr_data['height'][i],
                        'confidence': conf
                    })
            
            # Convert to sorted list of lines
            sorted_lines = []
            for y_pos in sorted(lines_dict.keys()):
                words = sorted(lines_dict[y_pos], key=lambda w: w['left'])
                sorted_lines.append({
                    'y': y_pos,
                    'words': words,
                    'height': max(w['height'] for w in words) if words else 0
                })
            
            # Need at least 3 lines to consider it might be a table
            if len(sorted_lines) >= 3:
                # Analyze column alignment
                column_positions = self._find_column_positions(sorted_lines)
                
                if len(column_positions) >= 2:
                    # Find contiguous blocks of lines that align with columns
                    table_blocks = self._find_table_blocks(sorted_lines, column_positions)
                    
                    for block in table_blocks:
                        if len(block) >= 2:  # At least 2 rows
                            table_data = self._build_table_data(block, column_positions)
                            
                            if table_data and len(table_data) >= 2:
                                # Calculate table bounds
                                all_words = [word for line in block for word in line['words']]
                                min_x = min(w['left'] for w in all_words)
                                max_x = max(w['left'] + w['width'] for w in all_words)
                                min_y = min(line['y'] for line in block)
                                max_y = max(line['y'] + line['height'] for line in block)
                                
                                # Calculate average confidence
                                all_confs = [w['confidence'] for w in all_words]
                                avg_conf = sum(all_confs) / len(all_confs) if all_confs else 0
                                
                                tables.append({
                                    'data': table_data,
                                    'x': min_x,
                                    'y': min_y,
                                    'width': max_x - min_x,
                                    'height': max_y - min_y,
                                    'confidence': avg_conf
                                })
                                
        except Exception as e:
            print(f"Table detection error: {e}")
        
        return tables
    
    def _find_column_positions(self, sorted_lines, tolerance=20):
        """Find common column starting positions"""
        if not sorted_lines:
            return []
        
        # Collect all word starting positions
        all_left_positions = []
        for line in sorted_lines:
            for word in line['words']:
                all_left_positions.append(round(word['left'], -1))  # Round to nearest 10
        
        if not all_left_positions:
            return []
        
        # Count frequencies
        from collections import Counter
        pos_counter = Counter(all_left_positions)
        
        # Find positions that appear in multiple lines
        threshold = len(sorted_lines) * 0.4  # Appears in 40% of lines
        common_positions = [pos for pos, count in pos_counter.items() if count >= threshold]
        
        return sorted(common_positions)
    
    def _find_table_blocks(self, sorted_lines, column_positions, tolerance=30):
        """Find contiguous blocks of lines that form tables"""
        blocks = []
        current_block = []
        
        for line in sorted_lines:
            # Check if line aligns with column positions
            aligns = self._check_line_alignment(line, column_positions, tolerance)
            
            if aligns:
                current_block.append(line)
            else:
                if len(current_block) >= 2:
                    blocks.append(current_block.copy())
                current_block = []
        
        # Add last block if exists
        if len(current_block) >= 2:
            blocks.append(current_block)
        
        return blocks
    
    def _check_line_alignment(self, line, column_positions, tolerance):
        """Check if words in a line align with column positions"""
        if len(line['words']) < 2:
            return False
        
        aligned_words = 0
        for word in line['words']:
            word_center = word['left'] + (word['width'] / 2)
            
            # Check if aligns with any column
            for col_pos in column_positions:
                if abs(word_center - col_pos) <= tolerance:
                    aligned_words += 1
                    break
        
        # At least 60% of words should align
        return aligned_words >= len(line['words']) * 0.6
    
    def _build_table_data(self, block, column_positions):
        """Build table data from a block of aligned lines"""
        table_data = []
        
        for line in block:
            # Initialize row with empty cells for each column
            row = [''] * len(column_positions)
            
            # Assign words to columns based on position
            for word in line['words']:
                word_center = word['left'] + (word['width'] / 2)
                
                # Find closest column
                closest_idx = None
                min_distance = float('inf')
                
                for idx, col_pos in enumerate(column_positions):
                    distance = abs(word_center - col_pos)
                    if distance < min_distance:
                        min_distance = distance
                        closest_idx = idx
                
                # If close enough to a column, add to that cell
                if closest_idx is not None and min_distance < 50:
                    if row[closest_idx]:
                        row[closest_idx] += ' ' + word['text']
                    else:
                        row[closest_idx] = word['text']
            
            # Only add row if it has content
            if any(cell.strip() for cell in row):
                # Clean cells
                cleaned_row = [cell.strip() for cell in row]
                table_data.append(cleaned_row)
        
        return table_data
    
    def _get_text_lines_not_in_tables(self, lines, tables):
        """Get text lines that are not part of tables"""
        text_lines = []
        
        # Create ranges of y-positions covered by tables
        table_ranges = []
        for table in tables:
            table_top = table['y']
            table_bottom = table['y'] + table['height']
            table_ranges.append((table_top, table_bottom))
        
        for line in lines:
            line_y = line['y']
            
            # Check if line is within any table
            in_table = False
            for top, bottom in table_ranges:
                if top <= line_y <= bottom:
                    in_table = True
                    break
            
            if not in_table:
                text_lines.append(line)
        
        return text_lines
    
    def cleanup(self):
        """Clean up temporary files"""
        for temp_file in self.temp_files:
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except:
                    pass
        self.temp_files = []

    def __del__(self):
        """Destructor to clean up temp files"""
        self.cleanup()
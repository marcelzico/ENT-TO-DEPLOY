import pytesseract
from pdf2image import convert_from_path
import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
import tempfile
import os
from dataclasses import dataclass
from typing import List, Dict, Any, Tuple
import io

@dataclass
class OCRExtractedItem:
    type: str  # 'text', 'table', 'image'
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

class ScannedPDFExtractor:
    """
    Specialized extractor for scanned/image-based PDFs using OCR
    """
    
    def __init__(self, pdf_path, lang='eng'):
        self.pdf_path = pdf_path
        self.lang = lang
        self.temp_files = []
        
    def extract_with_ocr(self, dpi=300, preprocess=True):
        """
        Extract text, tables, and images from scanned PDF using OCR
        """
        all_content = []
        
        try:
            print(f"Converting PDF to images with DPI={dpi}...")
            # Convert PDF to images
            images = convert_from_path(self.pdf_path, dpi=dpi)
            
            for page_num, pil_image in enumerate(images):
                print(f"Processing page {page_num + 1}/{len(images)}...")
                
                # Preprocess image for better OCR
                if preprocess:
                    processed_image = self._preprocess_image(pil_image)
                else:
                    processed_image = pil_image
                
                # Save processed image temporarily
                img_path = self._save_temp_image(processed_image, page_num)
                self.temp_files.append(img_path)
                
                # Extract text with layout analysis
                page_content = self._extract_page_with_ocr(
                    processed_image, 
                    page_num,
                    img_path
                )
                
                all_content.extend(page_content)
                
                # Also add the page image itself
                all_content.append(OCRExtractedItem(
                    type='image',
                    content=img_path,
                    page=page_num + 1,
                    y_position=0,
                    x_position=0,
                    width=processed_image.width,
                    height=processed_image.height,
                    metadata={
                        'temp_file': True,
                        'format': 'jpg',
                        'source': 'scanned_page',
                        'is_full_page': True,
                        'dpi': dpi
                    }
                ))
                
        except Exception as e:
            print(f"Error in OCR extraction: {e}")
            import traceback
            traceback.print_exc()
        
        # Sort content by page and y-position
        all_content.sort(key=lambda x: (x.page, x.y_position))
        
        print(f"OCR extraction complete: {len(all_content)} items found")
        return all_content
    
    def _preprocess_image(self, image):
        """Preprocess image for better OCR results"""
        try:
            # Convert to grayscale
            if image.mode != 'L':
                image = image.convert('L')
            
            # Enhance contrast
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(1.5)  # Increase contrast by 50%
            
            # Enhance sharpness
            enhancer = ImageEnhance.Sharpness(image)
            image = enhancer.enhance(2.0)  # Double sharpness
            
            # Convert to numpy array for OpenCV processing
            img_array = np.array(image)
            
            # Apply adaptive thresholding
            img_array = cv2.adaptiveThreshold(
                img_array, 
                255, 
                cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                cv2.THRESH_BINARY, 
                11, 
                2
            )
            
            # Remove noise
            img_array = cv2.medianBlur(img_array, 3)
            
            # Convert back to PIL Image
            image = Image.fromarray(img_array)
            
            return image
            
        except Exception as e:
            print(f"Image preprocessing failed, using original: {e}")
            return image
    
    def _save_temp_image(self, image, page_num):
        """Save image to temporary file"""
        with tempfile.NamedTemporaryFile(delete=False, suffix=f'_page_{page_num}.jpg') as tmp_file:
            image.save(tmp_file, format='JPEG', quality=90)
            return tmp_file.name
    
    def _extract_page_with_ocr(self, image, page_num, img_path):
        """Extract content from a single page using OCR"""
        content = []
        
        try:
            # Get image dimensions
            img_width, img_height = image.size
            
            # First, try to extract with layout analysis for tables
            page_content = self._extract_with_layout_analysis(image, page_num, img_width, img_height)
            content.extend(page_content)
            
            # If no structured content found, fall back to regular text extraction
            if not page_content or all(item.type == 'text' for item in page_content):
                text_content = self._extract_text_only(image, page_num, img_width, img_height)
                content.extend(text_content)
                
        except Exception as e:
            print(f"Error in page OCR extraction: {e}")
        
        return content
    
    def _extract_with_layout_analysis(self, image, page_num, img_width, img_height):
        """Extract text with layout analysis for table detection"""
        content = []
        
        try:
            # Use pytesseract with page segmentation mode 6 (uniform block of text)
            # This helps preserve layout
            custom_config = r'--oem 3 --psm 6 -l ' + self.lang
            
            # Get detailed OCR data including positions
            ocr_data = pytesseract.image_to_data(
                image,
                config=custom_config,
                output_type=pytesseract.Output.DICT
            )
            
            # Group words by lines
            lines = self._group_words_into_lines(ocr_data)
            
            # Detect tables based on aligned columns
            tables = self._detect_tables_from_lines(lines, img_width, img_height)
            
            # Add tables to content
            for table_num, table in enumerate(tables):
                if table['data'] and len(table['data']) >= 2:
                    content.append(OCRExtractedItem(
                        type='table',
                        content=table['data'],
                        page=page_num + 1,
                        y_position=table['y'],
                        x_position=table['x'],
                        width=table['width'],
                        height=table['height'],
                        confidence=table.get('confidence', 0),
                        metadata={
                            'table_num': table_num + 1,
                            'rows': len(table['data']),
                            'columns': len(table['data'][0]) if table['data'] else 0,
                            'source': 'ocr_layout',
                            'detection_method': 'column_alignment'
                        }
                    ))
            
            # Add text lines (excluding those that are part of tables)
            text_lines = self._extract_text_lines(lines, tables, img_height)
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
                            'source': 'ocr_layout'
                        }
                    ))
                    
        except Exception as e:
            print(f"Layout analysis failed: {e}")
        
        return content
    
    def _group_words_into_lines(self, ocr_data):
        """Group OCR words into lines based on y-position"""
        lines = {}
        
        for i in range(len(ocr_data['text'])):
            text = ocr_data['text'][i].strip()
            conf = int(ocr_data['conf'][i]) if ocr_data['conf'][i].isdigit() else 0
            
            if text and conf > 60:  # Confidence threshold
                left = ocr_data['left'][i]
                top = ocr_data['top'][i]
                width = ocr_data['width'][i]
                height = ocr_data['height'][i]
                
                # Group by y-position (within tolerance)
                line_key = round(top / 10) * 10  # Group within 10 pixels
                
                if line_key not in lines:
                    lines[line_key] = []
                
                lines[line_key].append({
                    'text': text,
                    'left': left,
                    'top': top,
                    'width': width,
                    'height': height,
                    'right': left + width,
                    'bottom': top + height,
                    'confidence': conf
                })
        
        # Sort lines by y-position
        sorted_lines = []
        for y_pos in sorted(lines.keys()):
            # Sort words in line by x-position
            words_in_line = sorted(lines[y_pos], key=lambda w: w['left'])
            sorted_lines.append({
                'y': y_pos,
                'words': words_in_line,
                'height': max(w['height'] for w in words_in_line) if words_in_line else 0
            })
        
        return sorted_lines
    
    def _detect_tables_from_lines(self, lines, img_width, img_height):
        """Detect tables from aligned text lines"""
        tables = []
        
        if len(lines) < 2:
            return tables
        
        # Analyze column alignment across lines
        column_positions = self._analyze_column_positions(lines)
        
        if len(column_positions) >= 2:
            # Find groups of consecutive lines that share column alignment
            table_groups = self._find_table_groups(lines, column_positions)
            
            for group in table_groups:
                if len(group) >= 2:  # At least 2 rows
                    table_data = self._build_table_from_group(group, column_positions)
                    
                    # Calculate table bounding box
                    min_x = min(word['left'] for line in group for word in line['words'])
                    max_x = max(word['right'] for line in group for word in line['words'])
                    min_y = min(line['y'] for line in group)
                    max_y = max(line['y'] + line['height'] for line in group)
                    
                    tables.append({
                        'data': table_data,
                        'x': min_x,
                        'y': min_y,
                        'width': max_x - min_x,
                        'height': max_y - min_y,
                        'confidence': sum(word['confidence'] for line in group for word in line['words']) / 
                                     sum(1 for line in group for word in line['words']) if any(line['words'] for line in group) else 0
                    })
        
        return tables
    
    def _analyze_column_positions(self, lines):
        """Analyze common column starting positions across lines"""
        all_x_positions = []
        
        for line in lines:
            for word in line['words']:
                all_x_positions.append(round(word['left'], -1))  # Round to nearest 10
        
        if not all_x_positions:
            return []
        
        # Count frequencies
        from collections import Counter
        x_counter = Counter(all_x_positions)
        
        # Find positions that appear in at least 30% of lines
        threshold = len(lines) * 0.3
        common_positions = [pos for pos, count in x_counter.items() if count >= threshold]
        
        return sorted(common_positions)
    
    def _find_table_groups(self, lines, column_positions):
        """Find groups of consecutive lines that form tables"""
        groups = []
        current_group = []
        
        for line in lines:
            # Check if this line aligns with the column positions
            aligns = self._line_aligns_with_columns(line, column_positions)
            
            if aligns and len(line['words']) >= 2:
                current_group.append(line)
            else:
                if len(current_group) >= 2:
                    groups.append(current_group.copy())
                current_group = []
        
        # Add last group if it exists
        if len(current_group) >= 2:
            groups.append(current_group)
        
        return groups
    
    def _line_aligns_with_columns(self, line, column_positions, tolerance=20):
        """Check if words in a line align with column positions"""
        if len(line['words']) < 2:
            return False
        
        aligned_count = 0
        for word in line['words']:
            word_center = word['left'] + (word['width'] / 2)
            
            # Check if word aligns with any column
            for col_pos in column_positions:
                if abs(word_center - col_pos) <= tolerance:
                    aligned_count += 1
                    break
        
        # At least half of the words should align
        return aligned_count >= len(line['words']) * 0.5
    
    def _build_table_from_group(self, group, column_positions):
        """Build table data from a group of aligned lines"""
        table_data = []
        
        for line in group:
            row_data = [''] * len(column_positions)
            
            for word in line['words']:
                word_center = word['left'] + (word['width'] / 2)
                
                # Find which column this word belongs to
                closest_col_idx = None
                min_distance = float('inf')
                
                for idx, col_pos in enumerate(column_positions):
                    distance = abs(word_center - col_pos)
                    if distance < min_distance and distance < 50:  # 50 pixel tolerance
                        min_distance = distance
                        closest_col_idx = idx
                
                if closest_col_idx is not None:
                    if row_data[closest_col_idx]:
                        row_data[closest_col_idx] += ' ' + word['text']
                    else:
                        row_data[closest_col_idx] = word['text']
            
            # Only add row if it has content
            if any(cell for cell in row_data):
                table_data.append(row_data)
        
        return table_data
    
    def _extract_text_lines(self, lines, tables, img_height):
        """Extract text lines that are not part of tables"""
        text_lines = []
        
        # Create set of table y-positions
        table_y_positions = set()
        for table in tables:
            table_top = table['y']
            table_bottom = table['y'] + table['height']
            # Mark a range of y-positions covered by table
            for y in range(int(table_top), int(table_bottom) + 1, 5):
                table_y_positions.add(y)
        
        for line in lines:
            line_y = line['y']
            
            # Check if this line is within any table
            in_table = False
            for table in tables:
                table_top = table['y']
                table_bottom = table['y'] + table['height']
                if table_top <= line_y <= table_bottom:
                    in_table = True
                    break
            
            if not in_table:
                # Combine words in line
                words = sorted(line['words'], key=lambda w: w['left'])
                line_text = ' '.join(w['text'] for w in words)
                
                if line_text.strip():
                    min_x = min(w['left'] for w in words)
                    max_x = max(w['right'] for w in words)
                    min_y = min(w['top'] for w in words)
                    max_y = max(w['bottom'] for w in words)
                    
                    text_lines.append({
                        'text': line_text,
                        'x': min_x,
                        'y': min_y,
                        'width': max_x - min_x,
                        'height': max_y - min_y,
                        'confidence': sum(w['confidence'] for w in words) / len(words) if words else 0
                    })
        
        return text_lines
    
    def _extract_text_only(self, image, page_num, img_width, img_height):
        """Fallback: Extract text only without layout analysis"""
        content = []
        
        try:
            # Use simpler OCR configuration
            custom_config = r'--oem 3 --psm 3 -l ' + self.lang  # Fully automatic page segmentation
            
            text = pytesseract.image_to_string(image, config=custom_config)
            
            if text:
                lines = text.split('\n')
                for line_num, line in enumerate(lines):
                    if line.strip():
                        # Estimate position (lines are sequential)
                        y_position = line_num * 30  # Approximate 30 pixels per line
                        
                        content.append(OCRExtractedItem(
                            type='text',
                            content=line.strip(),
                            page=page_num + 1,
                            y_position=y_position,
                            x_position=50,  # Default left margin
                            width=img_width - 100,
                            height=25,
                            confidence=70,  # Estimated confidence
                            metadata={
                                'line_number': line_num + 1,
                                'source': 'ocr_simple'
                            }
                        ))
                        
        except Exception as e:
            print(f"Simple text extraction failed: {e}")
        
        return content
    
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
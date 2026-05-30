import pdfplumber
import re
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
import numpy as np

@dataclass
class TableData:
    data: List[List[str]]
    bbox: Tuple[float, float, float, float]  # x0, y0, x1, y1
    page: int

class PDFTableExtractor:
    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        
    def extract_tables(self) -> List[TableData]:
        """Extract all tables from PDF"""
        all_tables = []
        
        with pdfplumber.open(self.pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages):
                # Method 1: Use pdfplumber's built-in table extraction
                tables = self._extract_tables_pdfplumber(page, page_num)
                all_tables.extend(tables)
                
                # Method 2: If no tables found, try custom detection
                if not tables:
                    tables = self._extract_tables_custom(page, page_num)
                    all_tables.extend(tables)
        
        return all_tables
    
    def _extract_tables_pdfplumber(self, page, page_num) -> List[TableData]:
        """Extract tables using pdfplumber's built-in methods"""
        tables = []
        
        try:
            # Try with default settings
            page_tables = page.extract_tables()
            table_objects = page.find_tables()
            
            for table_num, (table_data, table_obj) in enumerate(zip(page_tables, table_objects)):
                if table_data:
                    # Clean and validate table data
                    cleaned_table = self._clean_table_data(table_data)
                    if cleaned_table and len(cleaned_table) >= 1:
                        tables.append(TableData(
                            data=cleaned_table,
                            bbox=table_obj.bbox,
                            page=page_num + 1
                        ))
                        
        except Exception as e:
            print(f"Error in pdfplumber table extraction: {e}")
            
        return tables
    
    def _clean_table_data(self, table_data):
        """Clean table data by removing empty rows/columns"""
        if not table_data:
            return []
        
        # Remove None values and strip whitespace
        cleaned = []
        for row in table_data:
            cleaned_row = []
            for cell in row:
                if cell is None:
                    cleaned_row.append("")
                else:
                    cell_str = str(cell).strip()
                    # Remove multiple spaces
                    cell_str = ' '.join(cell_str.split())
                    cleaned_row.append(cell_str)
            
            # Only add row if it has content
            if any(cell for cell in cleaned_row):
                cleaned.append(cleaned_row)
        
        # Remove empty columns (columns where all cells are empty)
        if cleaned:
            transposed = list(zip(*cleaned))
            non_empty_cols = []
            for col in transposed:
                if any(cell for cell in col):
                    non_empty_cols.append(col)
            
            # Transpose back
            if non_empty_cols:
                cleaned = list(zip(*non_empty_cols))
                cleaned = [list(row) for row in cleaned]
        
        return cleaned
    
    def _extract_tables_custom(self, page, page_num) -> List[TableData]:
        """Custom table detection for PDFs without clear table borders"""
        tables = []
        
        try:
            # Extract text with detailed positioning
            words = page.extract_words(
                keep_blank_chars=False,
                use_text_flow=True,
                extra_attrs=["fontname", "size"]
            )
            
            if not words:
                return tables
            
            # Group words by lines based on y-position
            lines = {}
            for word in words:
                line_key = round(word['top'], 1)
                if line_key not in lines:
                    lines[line_key] = []
                lines[line_key].append(word)
            
            # Sort lines by y-position
            sorted_lines = sorted(lines.items(), key=lambda x: x[0])
            
            # Check if this looks like tabular data
            if len(sorted_lines) >= 2:
                # Analyze alignment patterns
                column_positions = self._detect_columns(sorted_lines)
                
                if len(column_positions) >= 2:
                    # Build table from aligned columns
                    table_data = self._build_table_from_columns(sorted_lines, column_positions)
                    
                    if table_data and len(table_data) >= 2:
                        # Calculate table bounding box
                        bbox = self._calculate_table_bbox(sorted_lines, column_positions)
                        
                        tables.append(TableData(
                            data=table_data,
                            bbox=bbox,
                            page=page_num + 1
                        ))
                        
        except Exception as e:
            print(f"Error in custom table extraction: {e}")
            
        return tables
    
    def _detect_columns(self, sorted_lines):
        """Detect column positions from aligned text"""
        # Collect all x-positions
        all_x_positions = []
        for y_pos, words in sorted_lines:
            for word in words:
                all_x_positions.append(round(word['x0'], 1))
        
        if not all_x_positions:
            return []
        
        # Cluster x-positions
        from collections import Counter
        x_counter = Counter(all_x_positions)
        
        # Find common x-positions (potential column starts)
        common_x = []
        for x_pos, count in x_counter.items():
            # X-position appears in at least 50% of rows
            if count >= len(sorted_lines) * 0.5:
                common_x.append(x_pos)
        
        return sorted(common_x)
    
    def _build_table_from_columns(self, sorted_lines, column_positions):
        """Build table data from detected columns"""
        table_data = []
        
        for y_pos, words in sorted_lines:
            # Sort words by x-position
            words.sort(key=lambda w: w['x0'])
            
            row_data = [""] * len(column_positions)
            
            for word in words:
                # Find which column this word belongs to
                word_center = (word['x0'] + word['x1']) / 2
                
                # Find nearest column
                distances = [abs(word_center - col_pos) for col_pos in column_positions]
                min_distance_idx = distances.index(min(distances))
                
                if min(distances) < 50:  # Within 50 points of column
                    if row_data[min_distance_idx]:
                        row_data[min_distance_idx] += " " + word['text']
                    else:
                        row_data[min_distance_idx] = word['text']
            
            # Only add row if it has content
            if any(cell for cell in row_data):
                table_data.append(row_data)
        
        return table_data
    
    def _calculate_table_bbox(self, sorted_lines, column_positions):
        """Calculate bounding box for the table"""
        all_x0 = []
        all_x1 = []
        all_y0 = []
        all_y1 = []
        
        for y_pos, words in sorted_lines:
            for word in words:
                all_x0.append(word['x0'])
                all_x1.append(word['x1'])
            
            # Use the first word's top/bottom for this row
            if words:
                all_y0.append(words[0]['top'])
                all_y1.append(words[0]['bottom'])
        
        if all_x0 and all_x1 and all_y0 and all_y1:
            return (
                min(all_x0),
                min(all_y0),
                max(all_x1),
                max(all_y1)
            )
        else:
            return (0, 0, 100, 100)  # Default bbox
        

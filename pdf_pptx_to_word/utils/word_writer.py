from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import io
from PIL import Image
import os
from dataclasses import dataclass
from typing import List, Any, Dict
import math

@dataclass
class DocumentItem:
    type: str
    content: Any
    page: int
    y_position: float
    x_position: float = 0
    width: float = 0
    height: float = 0
    metadata: Dict = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

class PositionAwareWordWriter:
    def __init__(self, page_width_inches=8.5):
        self.document = Document()
        self.page_width_inches = page_width_inches
        self.page_width_points = page_width_inches * 72  # Convert to points
        self.current_page = 1
        self.current_y_position = 0
        self.set_default_styles()
    
    def set_default_styles(self):
        """Set default document styles"""
        # Set normal style
        style = self.document.styles['Normal']
        style.font.name = 'Calibri'
        style.font.size = Pt(11)
    
    def add_content_with_positions(self, content_items: List[DocumentItem]):
        """Add content to document while preserving relative positions"""
        # Sort by page and y-position
        sorted_items = sorted(content_items, key=lambda x: (x.page, x.y_position))
        
        for item in sorted_items:
            # Handle page breaks
            if item.page > self.current_page:
                self.document.add_page_break()
                self.current_page = item.page
                self.current_y_position = 0
            
            # ---- Improved spacing control ----
            if item.y_position > self.current_y_position:
                spacing_points = item.y_position - self.current_y_position
                if spacing_points > 10:  # Only add spacing if significant
                    # Instead of adding blank paragraphs, we store spacing in item metadata
                    # to be applied as paragraph spacing in _add_positioned_text
                    if item.metadata is None:
                        item.metadata = {}
                    item.metadata['space_before'] = spacing_points
            # ---------------------------------
            
            # Update current_y_position after the item
            self.current_y_position = item.y_position + item.height
            
            # Add the actual content
            if item.type == 'text':
                self._add_positioned_text(item)
            elif item.type == 'table':
                self._add_positioned_table(item)
            elif item.type == 'image':
                self._add_positioned_image(item)
    
    def _add_positioned_text(self, item: DocumentItem):
        """Add text with approximate positioning and heading styles"""
        paragraph = self.document.add_paragraph()
        
        # ---- Apply heading style if detected ----
        if item.metadata and 'heading_level' in item.metadata:
            level = item.metadata['heading_level']
            style_name = f'Heading {level}'  # Word's built-in heading styles
            if style_name in self.document.styles:
                paragraph.style = style_name
        # -----------------------------------------
        
        # ---- Apply space_before from spacing logic ----
        if item.metadata and 'space_before' in item.metadata:
            # Convert points to Pt (python-docx uses Pt)
            # Adjust divisor if needed; 20 is a rough factor
            space_before_pt = item.metadata['space_before'] / 20
            paragraph.paragraph_format.space_before = Pt(space_before_pt)
        # -------------------------------------------------
        
        # Set left indent based on x_position
        if item.x_position > 50:  # Only indent if significantly away from left margin
            indent_points = min(item.x_position, self.page_width_points - 100)
            paragraph.paragraph_format.left_indent = Pt(indent_points / 2)  # Scale down for Word
        
        run = paragraph.add_run(item.content)
        run.font.size = Pt(11)
    
    def _add_positioned_table(self, item: DocumentItem):
        """Add table preserving structure and approximate position"""
        if not item.content or not isinstance(item.content, list):
            return
        
        table_data = item.content
        
        # Calculate table dimensions
        rows = len(table_data)
        if rows == 0:
            return
        
        # Find max columns
        cols = max(len(row) for row in table_data)
        
        # Create table
        table = self.document.add_table(rows=rows, cols=cols)
        table.style = 'Table Grid'
        
        # Set table alignment based on x_position
        if item.x_position > self.page_width_points / 2:
            table.alignment = WD_TABLE_ALIGNMENT.RIGHT
        elif item.x_position > self.page_width_points / 4:
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
        else:
            table.alignment = WD_TABLE_ALIGNMENT.LEFT
        
        # Fill table with data
        for i, row_data in enumerate(table_data):
            # Ensure row has enough cells
            while len(row_data) < cols:
                row_data.append("")
            
            for j, cell_data in enumerate(row_data[:cols]):  # Safety check
                cell = table.cell(i, j)
                cell.text = str(cell_data) if cell_data is not None else ""
                
                # Format cell
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.space_after = Pt(0)
                    paragraph.paragraph_format.space_before = Pt(0)
        
        # Add spacing after table
        self.document.add_paragraph()
    
    def _add_positioned_image(self, item: DocumentItem):
        """Add image with approximate positioning"""
        try:
            if not isinstance(item.content, str) or not os.path.exists(item.content):
                self._add_text_placeholder(f"[Image placeholder - file not found]", item)
                return
            
            # Check if file is an image and get its dimensions
            try:
                with Image.open(item.content) as img:
                    img.verify()
                    
                    # Reopen for dimensions (verify closes the image)
                    img = Image.open(item.content)
                    img_width_px, img_height_px = img.size
                    img.close()
                    
                    # Check if image has valid dimensions
                    if img_width_px == 0 or img_height_px == 0:
                        raise ValueError("Image has zero dimensions")
                        
            except Exception as img_error:
                print(f"Invalid image file {item.content}: {img_error}")
                self._add_text_placeholder(f"[Invalid image file]", item)
                return
            
            # Create paragraph for the image
            paragraph = self.document.add_paragraph()
            
            # Set alignment based on x_position
            if item.x_position > self.page_width_points * 0.66:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif item.x_position > self.page_width_points * 0.33:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            
            # Add the image
            run = paragraph.add_run()
            
            # Calculate appropriate width
            try:
                # Use image's actual pixel width to calculate inches
                # Assume 96 DPI for conversion if no DPI info
                dpi = 96  # Default DPI
                
                # Calculate width in inches from pixels
                width_inches = img_width_px / dpi
                
                # Limit maximum width
                width_inches = min(width_inches, 6.5)  # Max 6.5 inches
                width_inches = max(width_inches, 1.0)  # Min 1.0 inch
                
                width = Inches(width_inches)
                
                # Add picture
                run.add_picture(item.content, width=width)
                
            except Exception as e:
                print(f"Error adding picture {item.content}: {e}")
                # Try with default width
                try:
                    run.add_picture(item.content, width=Inches(4.0))
                except Exception as e2:
                    print(f"Failed with default width too: {e2}")
                    self._add_text_placeholder(f"[Image - Error loading]", item)
                    return
            
            # Add caption if available
            if item.metadata and 'image_num' in item.metadata:
                caption_paragraph = self.document.add_paragraph()
                caption_paragraph.alignment = paragraph.alignment
                caption_run = caption_paragraph.add_run(f"Figure {item.metadata['image_num']}")
                caption_run.italic = True
                caption_run.font.size = Pt(10)
        
        except Exception as e:
            print(f"Error adding image {item.content}: {e}")
            self._add_text_placeholder(f"[Image - Error: {str(e)[:50]}]", item)
    
    def _add_text_placeholder(self, text, item):
        """Add a text placeholder for failed content"""
        paragraph = self.document.add_paragraph()
        
        # Set alignment based on x_position
        if item.x_position > self.page_width_points * 0.66:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        elif item.x_position > self.page_width_points * 0.33:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        run = paragraph.add_run(text)
        run.italic = True
        run.font.color.rgb = RGBColor(255, 0, 0)
    
    def add_page_break(self):
        """Add a page break"""
        self.document.add_page_break()
        self.current_page += 1
        self.current_y_position = 0
    
    def save(self, output_path):
        """Save the document to file"""
        # Ensure directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        self.document.save(output_path)
    
    def get_document_bytes(self):
        """Get document as bytes for HTTP response"""
        buffer = io.BytesIO()
        self.document.save(buffer)
        buffer.seek(0)
        return buffer
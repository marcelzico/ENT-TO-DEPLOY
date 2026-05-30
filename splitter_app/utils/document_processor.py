import os
import uuid
from io import BytesIO
from PyPDF2 import PdfReader, PdfWriter
from docx import Document as DocxDocument
from pptx import Presentation
import tempfile
from django.core.files.base import ContentFile

class DocumentProcessor:
    @staticmethod
    def get_document_type(filename):
        ext = os.path.splitext(filename)[1].lower()
        if ext == '.pdf':
            return 'pdf'
        elif ext in ['.docx', '.doc']:
            return 'docx'
        elif ext in ['.pptx', '.ppt']:
            return 'pptx'
        return None
    
    @staticmethod
    def get_total_pages(file_path, doc_type):
        if doc_type == 'pdf':
            with open(file_path, 'rb') as file:
                pdf_reader = PdfReader(file)
                return len(pdf_reader.pages)
        elif doc_type == 'docx':
            doc = DocxDocument(file_path)
            return len(doc.paragraphs) // 50 + 1  # Approximate pages
        elif doc_type == 'pptx':
            ppt = Presentation(file_path)
            return len(ppt.slides)
        return 0
    
    @staticmethod
    def split_pdf(original_path, start_page, end_page, output_name):
        reader = PdfReader(original_path)
        writer = PdfWriter()
        
        # Convert to 0-based indexing
        start = start_page - 1
        end = min(end_page, len(reader.pages))
        
        for page_num in range(start, end):
            writer.add_page(reader.pages[page_num])
        
        output_buffer = BytesIO()
        writer.write(output_buffer)
        output_buffer.seek(0)
        
        return ContentFile(output_buffer.getvalue(), name=f"{output_name}.pdf")
    
    @staticmethod
    def split_docx(original_path, start_page, end_page, output_name):
        # This is a simplified version - docx splitting is complex
        # In production, you might want to use more advanced libraries
        doc = DocxDocument(original_path)
        new_doc = DocxDocument()
        
        # Approximate splitting based on paragraphs
        # For production, use proper section detection
        total_paras = len(doc.paragraphs)
        paras_per_page = max(1, total_paras // DocumentProcessor.get_total_pages(original_path, 'docx'))
        
        start_para = (start_page - 1) * paras_per_page
        end_para = min(end_page * paras_per_page, total_paras)
        
        for para in doc.paragraphs[start_para:end_para]:
            new_doc.add_paragraph(para.text, para.style)
        
        # Handle tables
        for table in doc.tables:
            new_table = new_doc.add_table(rows=0, cols=len(table.columns))
            for row in table.rows:
                new_row = new_table.add_row().cells
                for i, cell in enumerate(row.cells):
                    new_row[i].text = cell.text
        
        output_buffer = BytesIO()
        new_doc.save(output_buffer)
        output_buffer.seek(0)
        
        return ContentFile(output_buffer.getvalue(), name=f"{output_name}.docx")
    
    @staticmethod
    def split_pptx(original_path, start_page, end_page, output_name):
        ppt = Presentation(original_path)
        new_ppt = Presentation()
        
        # Copy slides
        for i in range(start_page - 1, min(end_page, len(ppt.slides))):
            source_slide = ppt.slides[i]
            slide_layout = new_ppt.slide_layouts[source_slide.slide_layout.index]
            new_slide = new_ppt.slides.add_slide(slide_layout)
            
            # Copy content (simplified)
            for shape in source_slide.shapes:
                new_shape = new_slide.shapes.add_shape(
                    shape.auto_shape_type,
                    shape.left, shape.top,
                    shape.width, shape.height
                )
                if shape.has_text_frame:
                    new_shape.text_frame.text = shape.text
        
        output_buffer = BytesIO()
        new_ppt.save(output_buffer)
        output_buffer.seek(0)
        
        return ContentFile(output_buffer.getvalue(), name=f"{output_name}.pptx")
    
    @staticmethod
    def split_document(original_doc, splits_config):
        """Split document into multiple parts based on configuration"""
        split_files = []
        
        for split in splits_config:
            start = split['start']
            end = split['end']
            name = split['name']
            
            if original_doc.document_type == 'pdf':
                split_file = DocumentProcessor.split_pdf(
                    original_doc.original_file.path,
                    start, end, name
                )
            elif original_doc.document_type == 'docx':
                split_file = DocumentProcessor.split_docx(
                    original_doc.original_file.path,
                    start, end, name
                )
            elif original_doc.document_type == 'pptx':
                split_file = DocumentProcessor.split_pptx(
                    original_doc.original_file.path,
                    start, end, name
                )
            else:
                continue
            
            split_files.append({
                'name': name,
                'file': split_file,
                'start': start,
                'end': end
            })
        
        return split_files
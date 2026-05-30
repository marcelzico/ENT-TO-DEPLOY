import os
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Pt, RGBColor
from datetime import datetime
from django.conf import settings

class DocumentProcessor:
    """Service class for processing Word document headings"""
    
    @staticmethod
    def shift_headings(document_path, shift_amount=1):
        """
        Shift all heading levels in a document
        
        Args:
            document_path: Path to the Word document
            shift_amount: How many levels to shift (default: 1)
        
        Returns:
            processed_document: Document object with shifted headings
            heading_changes: Dictionary of heading changes
        """
        # Load the document
        doc = Document(document_path)
        
        heading_changes = {
            'original': [],
            'processed': [],
            'summary': {}
        }
        
        # Track original and new heading levels
        heading_counts = {}
        
        # Process each paragraph
        for paragraph in doc.paragraphs:
            original_style = paragraph.style.name
            
            # Check if it's a heading
            if original_style.startswith('Heading'):
                try:
                    # Extract the heading level number
                    original_level = int(original_style.replace('Heading ', ''))
                    
                    # Calculate new level
                    new_level = original_level + shift_amount
                    
                    # Don't exceed Heading 9 (maximum in Word)
                    if new_level > 9:
                        new_level = 9
                    
                    # Update the paragraph style
                    new_style_name = f"Heading {new_level}"
                    
                    # Check if the style exists, create if not
                    if new_style_name not in [s.name for s in doc.styles]:
                        # Create new heading style based on the original
                        base_style = doc.styles[f"Heading {original_level}"]
                        new_style = doc.styles.add_style(new_style_name, WD_STYLE_TYPE.PARAGRAPH)
                        
                        # Copy font properties
                        new_style.font.name = base_style.font.name
                        new_style.font.size = base_style.font.size
                        new_style.font.bold = base_style.font.bold
                        new_style.font.color.rgb = base_style.font.color.rgb
                    
                    # Apply the new style
                    paragraph.style = doc.styles[new_style_name]
                    
                    # Record the change
                    heading_text = paragraph.text[:50] + "..." if len(paragraph.text) > 50 else paragraph.text
                    heading_changes['original'].append({
                        'text': heading_text,
                        'level': original_level,
                        'style': original_style
                    })
                    
                    heading_changes['processed'].append({
                        'text': heading_text,
                        'level': new_level,
                        'style': new_style_name
                    })
                    
                    # Update counts
                    heading_counts[original_level] = heading_counts.get(original_level, 0) + 1
                    
                except (ValueError, KeyError):
                    # If it's not a numbered heading or style doesn't exist, skip
                    continue
        
        # Create summary
        heading_changes['summary'] = {
            'total_headings': sum(heading_counts.values()),
            'heading_distribution': heading_counts,
            'shift_amount': shift_amount,
            'processed_at': datetime.now().isoformat()
        }
        
        return doc, heading_changes
    
    @staticmethod
    def process_document(instance):
        """
        Process a DocumentProcess instance
        
        Args:
            instance: DocumentProcess instance
        
        Returns:
            processed_file_path: Path to the processed file
            heading_changes: Dictionary of heading changes
        """
        # Define paths
        original_path = instance.original_file.path
        filename = os.path.basename(original_path)
        processed_filename = f"processed_{filename}"
        processed_path = os.path.join(settings.MEDIA_ROOT, 'processed_docs', processed_filename)
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(processed_path), exist_ok=True)
        
        # Process the document
        processed_doc, heading_changes = DocumentProcessor.shift_headings(original_path)
        
        # Save the processed document
        processed_doc.save(processed_path)
        
        # Update the relative path for the model
        relative_path = os.path.join('processed_docs', processed_filename)
        
        return relative_path, heading_changes
    
    
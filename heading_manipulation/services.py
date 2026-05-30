import os
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Pt, RGBColor
from datetime import datetime
from django.conf import settings

class DocumentProcessor:
    """Service class for processing Word document headings"""
    
    @staticmethod
    def shift_headings_up(document_path, shift_amount=1):
        """
        Shift all heading levels UP (increase level)
        Example: 0→1, 1→2, 2→3
        
        Args:
            document_path: Path to the Word document
            shift_amount: How many levels to shift up (default: 1)
        
        Returns:
            processed_document: Document object with shifted headings
            heading_changes: Dictionary of heading changes
        """
        return DocumentProcessor._shift_headings(document_path, shift_amount, direction='up')
    
    @staticmethod
    def shift_headings_down(document_path, shift_amount=1):
        """
        Shift all heading levels DOWN (decrease level)
        Example: 1→0, 2→1, 3→2
        
        Args:
            document_path: Path to the Word document
            shift_amount: How many levels to shift down (default: 1)
        
        Returns:
            processed_document: Document object with shifted headings
            heading_changes: Dictionary of heading changes
        """
        return DocumentProcessor._shift_headings(document_path, shift_amount, direction='down')
    
    @staticmethod
    def _shift_headings(document_path, shift_amount=1, direction='up'):
        """
        Generic method to shift headings in specified direction
        
        Args:
            document_path: Path to the Word document
            shift_amount: How many levels to shift
            direction: 'up' or 'down'
        
        Returns:
            processed_document: Document object with shifted headings
            heading_changes: Dictionary of heading changes
        """
        # Load the document
        doc = Document(document_path)
        
        heading_changes = {
            'original': [],
            'processed': [],
            'summary': {
                'direction': direction,
                'shift_amount': shift_amount,
                'process_type': 'shift_up' if direction == 'up' else 'shift_down'
            }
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
                    
                    # Calculate new level based on direction
                    if direction == 'up':
                        new_level = original_level + shift_amount
                    else:  # direction == 'down'
                        new_level = original_level - shift_amount
                    
                    # Don't exceed valid heading levels (0-9 in Word)
                    # Note: Some Word versions use 0-9, some use 1-9
                    # We'll handle both
                    if new_level < 0:
                        new_level = 0
                    elif new_level > 9:
                        new_level = 9
                    
                    # Update the paragraph style
                    new_style_name = f"Heading {new_level}"
                    
                    # Check if the style exists, create if not
                    styles_list = [s.name for s in doc.styles]
                    if new_style_name not in styles_list:
                        # Try to find a base style
                        base_style_name = None
                        for level in range(9, -1, -1):
                            test_style = f"Heading {level}"
                            if test_style in styles_list:
                                base_style_name = test_style
                                break
                        
                        if base_style_name:
                            base_style = doc.styles[base_style_name]
                        else:
                            # Create a default heading style
                            base_style = doc.styles['Normal']
                        
                        # Create new heading style
                        new_style = doc.styles.add_style(new_style_name, WD_STYLE_TYPE.PARAGRAPH)
                        
                        # Copy font properties
                        new_style.font.name = base_style.font.name
                        new_style.font.size = base_style.font.size
                        new_style.font.bold = base_style.font.bold
                        if hasattr(base_style.font.color, 'rgb'):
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
                    
                except (ValueError, KeyError) as e:
                    # If it's not a numbered heading or style doesn't exist, skip
                    print(f"Skipping paragraph due to error: {e}")
                    continue
        
        # Create summary
        heading_changes['summary'].update({
            'total_headings': sum(heading_counts.values()),
            'heading_distribution': heading_counts,
            'processed_at': datetime.now().isoformat()
        })
        
        return doc, heading_changes
    
    @staticmethod
    def process_document(instance):
        """
        Process a DocumentProcess instance based on selected process type
        
        Args:
            instance: DocumentProcess instance
        
        Returns:
            processed_file_path: Path to the processed file
            heading_changes: Dictionary of heading changes
        """
        # Define paths
        original_path = instance.original_file.path
        filename = os.path.basename(original_path)
        
        # Create descriptive filename
        if instance.process_type == 'shift_up':
            prefix = 'shifted_up_'
        else:
            prefix = 'shifted_down_'
        
        processed_filename = f"{prefix}{filename}"
        processed_path = os.path.join(settings.MEDIA_ROOT, 'processed_docs', processed_filename)
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(processed_path), exist_ok=True)
        
        # Process the document based on selected type
        if instance.process_type == 'shift_up':
            processed_doc, heading_changes = DocumentProcessor.shift_headings_up(original_path)
        else:  # shift_down
            processed_doc, heading_changes = DocumentProcessor.shift_headings_down(original_path)
        
        # Save the processed document
        processed_doc.save(processed_path)
        
        # Update the relative path for the model
        relative_path = os.path.join('processed_docs', processed_filename)
        
        return relative_path, heading_changes
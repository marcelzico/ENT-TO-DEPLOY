from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
import io

class PPTXExtractor:
    def __init__(self, pptx_path):
        self.pptx_path = pptx_path
        
    def extract_content(self):
        """Extract all content from PPTX file"""
        presentation = Presentation(self.pptx_path)
        all_content = []
        
        for slide_num, slide in enumerate(presentation.slides):
            slide_content = []
            
            for shape in slide.shapes:
                shape_data = self._extract_shape_content(shape, slide_num)
                if shape_data:
                    slide_content.append(shape_data)
            
            if slide_content:
                all_content.append({
                    'slide': slide_num + 1,
                    'content': slide_content
                })
        
        return all_content
    
    def _extract_shape_content(self, shape, slide_num):
        """Extract content from individual shape"""
        shape_type = self._get_shape_type(shape)
        
        if shape.has_text_frame:
            text_lines = []
            for paragraph in shape.text_frame.paragraphs:
                text = paragraph.text.strip()
                if text:
                    text_lines.append(text)
            
            if text_lines:
                return {
                    'type': 'text',
                    'content': text_lines,
                    'position': (shape.left, shape.top),
                    'slide': slide_num + 1
                }
        
        elif shape.shape_type == MSO_SHAPE_TYPE.TABLE:
            table_data = []
            table = shape.table
            
            for row_idx, row in enumerate(table.rows):
                row_data = []
                for cell_idx, cell in enumerate(row.cells):
                    cell_text = cell.text.strip()
                    row_data.append(cell_text)
                table_data.append(row_data)
            
            return {
                'type': 'table',
                'content': table_data,
                'position': (shape.left, shape.top),
                'slide': slide_num + 1
            }
        
        elif shape.shape_type in [MSO_SHAPE_TYPE.PICTURE, MSO_SHAPE_TYPE.GROUP]:
            return {
                'type': 'image',
                'content': shape,
                'position': (shape.left, shape.top),
                'slide': slide_num + 1
            }
        
        return None
    
    def _get_shape_type(self, shape):
        """Get shape type as string"""
        shape_type_map = {
            MSO_SHAPE_TYPE.AUTO_SHAPE: 'auto_shape',
            MSO_SHAPE_TYPE.TABLE: 'table',
            MSO_SHAPE_TYPE.PICTURE: 'picture',
            MSO_SHAPE_TYPE.GROUP: 'group',
            MSO_SHAPE_TYPE.TEXT_BOX: 'text_box',
        }
        return shape_type_map.get(shape.shape_type, 'unknown')
from django import forms
from .models import Document
import os

class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['original_file']
    
    def clean_original_file(self):
        file = self.cleaned_data['original_file']
        ext = os.path.splitext(file.name)[1].lower()
        
        allowed_extensions = ['.pdf', '.docx', '.pptx', '.doc', '.ppt']
        if ext not in allowed_extensions:
            raise forms.ValidationError(
                'Unsupported file format. Please upload PDF, Word, or PowerPoint files.'
            )
        
        # Check file size (10MB limit)
        if file.size > 10 * 1024 * 1024:
            raise forms.ValidationError('File size must be under 10MB.')
        
        return file

class SplitForm(forms.Form):
    splits = forms.CharField(
        widget=forms.Textarea(attrs={
            'placeholder': 'Enter splits in format: split_name:start-end\nExample:\nPart1:1-10\nPart2:11-20',
            'rows': 5
        }),
        help_text="Enter each split on a new line in format: name:start-end"
    )
    
    def clean_splits(self):
        data = self.cleaned_data['splits']
        splits = []
        
        for line in data.strip().split('\n'):
            line = line.strip()
            if not line:
                continue
            
            if ':' not in line:
                raise forms.ValidationError(f"Invalid format for: {line}. Use 'name:start-end'")
            
            name, pages = line.split(':', 1)
            name = name.strip()
            
            if '-' not in pages:
                raise forms.ValidationError(f"Invalid page range: {pages}. Use 'start-end'")
            
            try:
                start, end = map(int, pages.strip().split('-'))
                if start < 1:
                    raise forms.ValidationError(f"Start page must be 1 or greater: {line}")
                if end < start:
                    raise forms.ValidationError(f"End page must be greater than start: {line}")
                
                splits.append({
                    'name': name,
                    'start': start,
                    'end': end
                })
            except ValueError:
                raise forms.ValidationError(f"Invalid page numbers: {line}")
        
        return splits
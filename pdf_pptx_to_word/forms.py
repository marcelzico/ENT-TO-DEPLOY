from django import forms
from .models import Document

class DocumentUploadForm(forms.ModelForm):
    # New heading‑detection fields
    detect_headings = forms.BooleanField(
        required=False,
        initial=True,
        label='Detect and apply heading styles',
        help_text='Automatically apply heading styles based on numbering patterns.'
    )
    heading_patterns = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        label='Custom heading patterns (optional)',
        help_text='JSON dict mapping levels to regex patterns, e.g. {"1": ["^Chapter\\s+\\d+"], "2": ["^\\d+\\.\\d+\\s+"]}'
    )

    class Meta:
        model = Document
        fields = ['original_file', 'document_type', 'detect_headings', 'heading_patterns']
        widgets = {
            'document_type': forms.Select(attrs={'class': 'form-control'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Set initial value to PDF only
        self.fields['document_type'].initial = 'pdf'
        # Remove PPTX option for now
        self.fields['document_type'].choices = [('pdf', 'PDF')]
        # Placeholder for custom patterns
        self.fields['heading_patterns'].widget.attrs['placeholder'] = 'Leave empty to use default patterns'
    
    def clean_original_file(self):
        file = self.cleaned_data.get('original_file')
        if file:
            ext = file.name.split('.')[-1].lower()
            if ext != 'pdf':
                raise forms.ValidationError('Only PDF files are allowed for now.')
            
            # Check file size (limit to 50MB)
            max_size = 50 * 1024 * 1024  # 50MB
            if file.size > max_size:
                raise forms.ValidationError('File size exceeds 50MB limit.')
        return file
    

class OCRUploadForm(DocumentUploadForm):
    use_ocr = forms.BooleanField(
        required=False,
        initial=False,
        label='Use OCR (for scanned documents)'
    )
    ocr_language = forms.ChoiceField(
        choices=[
            ('eng', 'English'),
            ('fra', 'French'),
            ('spa', 'Spanish'),
            ('deu', 'German'),
            ('ita', 'Italian'),
            ('por', 'Portuguese'),
        ],
        initial='eng',
        required=False,
        label='OCR Language'
    )
    
    class Meta(DocumentUploadForm.Meta):
        fields = DocumentUploadForm.Meta.fields + ['use_ocr', 'ocr_language']

        
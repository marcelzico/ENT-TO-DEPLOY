from django import forms
from .models import DocumentProcess

class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = DocumentProcess
        fields = ['original_file']
        widgets = {
            'original_file': forms.FileInput(attrs={
                'accept': '.docx',
                'class': 'form-control'
            })
        }


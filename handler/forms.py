from django import forms
from .models import Document

class MultipleFileInput(forms.widgets.ClearableFileInput):
    allow_multiple_selected = True

class DocumentUploadForm(forms.Form):
    level = forms.ChoiceField(
        choices=Document.LEVEL_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
        label='Niveau'
    )
    unite = forms.CharField(
        max_length=300,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        label="Unité d'enseignement"
    )
    files = forms.FileField(
        widget=MultipleFileInput(attrs={
            'class': 'form-control',
            'multiple': True,
            'accept': '.docx'
        }),
        label='Select Word Documents'
    )
    # files = forms.FileField(
    #     widget=MultipleFileInput(attrs={
    #         'class': 'form-control',
    #         'multiple': True,
    #         'accept': '.docx'
    #     }),
    #     label='Select Word Documents'
    # )

    def clean_files(self):
        files = self.files.getlist('files')
        if not files:
            raise forms.ValidationError("Please select at least one file")
        
        for file in files:
            if not file.name.endswith('.docx'):
                raise forms.ValidationError(f"File {file.name} is not a .docx file")
            if file.size > 50 * 1024 * 1024:
                raise forms.ValidationError(f"File {file.name} exceeds 50MB limit")
        
        return files
    
    def clean_unite(self):
        unite = self.cleaned_data.get('unite', '')
        return unite.strip()
    

class DocumentUploadModelForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['level', 'unite', 'original_file']
        widgets = {
            'level': forms.Select(attrs={'class': 'form-control'}),
            'unite': forms.TextInput(attrs={'class': 'form-control'}),
            'original_file': forms.FileInput(attrs={'class': 'form-control'})
        }

        
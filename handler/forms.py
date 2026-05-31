from django import forms
from .models import Document

# --- Keep your custom widget if you like it, but we'll also show an alternative ---

class MultipleFileInput(forms.widgets.ClearableFileInput):
    # allow_multiple_selected = True # You can keep this or remove it if we explicitly pass 'multiple' in attrs

    def build_attrs(self, base_attrs, extra_attrs=None):
        # Ensure 'multiple' is always part of the attributes if it's expected
        if extra_attrs and 'multiple' in extra_attrs:
            extra_attrs['multiple'] = 'multiple' # Ensure it's the string 'multiple' if needed, though True usually works
        return super().build_attrs(base_attrs, extra_attrs)

    # Alternatively, if you want to ensure 'multiple' is always set for this widget type
    def __init__(self, attrs=None):
        default_attrs = {'multiple': 'multiple'} # Explicitly set it here
        if attrs:
            default_attrs.update(attrs)
        super().__init__(default_attrs) # Pass the merged attrs to the parent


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
    
    # Option A: Using your custom widget, ensuring 'multiple' is passed correctly
    files = forms.FileField(
        widget=MultipleFileInput(attrs={ # Ensure MultipleFileInput is configured to pass 'multiple'
            'class': 'form-control',
            'multiple': True, # Should be handled by MultipleFileInput now
            'accept': '.docx'
        }),
        label='Select Word Documents'
    )
    
    # Option B: Using standard FileInput with 'multiple' in attrs (often sufficient)
    # If Option A doesn't work, try this simpler approach.
    # files = forms.FileField(
    #     widget=forms.FileInput(attrs={ # Using standard FileInput
    #         'class': 'form-control',
    #         'multiple': True,  # Explicitly add 'multiple' attribute here!
    #         'accept': '.docx'
    #     }),
    #     label='Select Word Documents'
    # )


    def clean_files(self):
        # This part is correct and should work if the 'multiple' attribute is present in HTML.
        files = self.files.getlist('files')
        if not files:
            raise forms.ValidationError("Please select at least one file")
        
        for file in files:
            if not file.name.endswith('.docx'):
                raise forms.ValidationError(f"File {file.name} is not a .docx file")
            if file.size > 50 * 1024 * 1024: # 50 MB limit
                raise forms.ValidationError(f"File {file.name} exceeds 50MB limit")
        
        return files
    
    def clean_unite(self):
        unite = self.cleaned_data.get('unite', '')
        return unite.strip()

# DocumentUploadModelForm remains as is, as it's for single uploads.
class DocumentUploadModelForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['level', 'unite', 'original_file']
        widgets = {
            'level': forms.Select(attrs={'class': 'form-control'}),
            'unite': forms.TextInput(attrs={'class': 'form-control'}),
            'original_file': forms.FileInput(attrs={'class': 'form-control'})
        }


from django import forms
from .models import DocumentProcess
from lessoncopy.forms import MultipleFileInput

class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = DocumentProcess
        fields = ['original_file', 'process_type']
        widgets = {
            'original_file': forms.FileInput(attrs={
                'accept': '.docx',
                'class': 'form-control',
                'required': True
            }),
            'process_type': forms.HiddenInput()  # Changed from RadioSelect to HiddenInput
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Set the file field as required
        self.fields['original_file'].required = True


# class MultipleDocumentUploadForm(forms.Form):
#     process_type = forms.ChoiceField(
#         choices=DocumentProcess.PROCESS_TYPE_CHOICES,
#         widget=forms.RadioSelect,
#         initial='shift_up',
#         label='Processing type'
#     )
#     files = forms.FileField(
#         widget=MultipleFileInput(attrs={'multiple': True, 'accept': '.docx'}),
#         label='Select Word documents',
#         help_text='You can select multiple .docx files'
#     )

#     def clean_files(self):
#         files = self.files.getlist('files')
#         if not files:
#             raise forms.ValidationError('Please select at least one file.')
#         for f in files:
#             if not f.name.endswith('.docx'):
#                 raise forms.ValidationError(f'File "{f.name}" is not a .docx file.')
#         return files


class MultipleDocumentUploadForm(forms.Form):
    # Define the widget as an inner class or just inside this file
    class MultipleFileInput(forms.widgets.Input):
        input_type = 'file'
        template_name = 'django/forms/widgets/file.html'
        needs_multipart_form = True

        def __init__(self, attrs=None):
            super().__init__(attrs)

    process_type = forms.ChoiceField(
        choices=DocumentProcess.PROCESS_TYPE_CHOICES,
        widget=forms.RadioSelect,
        initial='shift_up',
        label='Processing type'
    )
    # files = forms.FileField(
    #     widget=forms.FileInput(attrs={'multiple': True, 'accept': '.docx'}),
    #     label='Select Word documents',
    #     help_text='You can select multiple .docx files'
    # )
    files = forms.FileField(
        widget=forms.FileInput(attrs={'accept': '.docx'}),
        label='Select Word documents',
        help_text='You can\'t select multiple .docx files'
    )

    def clean_files(self):
        files = self.files.getlist('files')
        if not files:
            raise forms.ValidationError('Please select at least one file.')
        for f in files:
            if not f.name.endswith('.docx'):
                raise forms.ValidationError(f'File "{f.name}" is not a .docx file.')
        return files

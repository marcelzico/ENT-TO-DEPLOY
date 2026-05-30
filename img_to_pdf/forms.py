from django import forms
from .models import ImageConversion

class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True

class MultipleImageField(forms.ImageField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            result = [single_file_clean(d, initial) for d in data]
        else:
            result = single_file_clean(data, initial)
        return result

class ImageUploadForm(forms.Form):
    title = forms.CharField(max_length=200, required=False, 
                           widget=forms.TextInput(attrs={
                               'placeholder': 'Enter a title for your PDF'
                           }))
    images = MultipleImageField(
        required=False,
        help_text='Select multiple images'
    )
    page_size = forms.ChoiceField(
        choices=[
            ('A4', 'A4'),
            ('Letter', 'Letter'),
            ('Legal', 'Legal'),
            ('A3', 'A3'),
        ],
        initial='A4',
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    orientation = forms.ChoiceField(
        choices=[
            ('portrait', 'Portrait'),
            ('landscape', 'Landscape'),
        ],
        initial='portrait',
        widget=forms.Select(attrs={'class': 'form-control'})
    )



    
# feedback/forms.py
from django import forms
from .models import Feedback, FeedbackResponse, FeedbackAnalytics, FeedbackType
from django.core.exceptions import ValidationError

class FeedbackForm(forms.ModelForm):
    """Formulaire d'envoi de feedback"""
    
    class Meta:
        model = Feedback
        fields = ['user_name', 'user_email', 'user_role', 'feedback_type', 
                  'title', 'description', 'image']
        widgets = {
            'user_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Entrez votre nom complet'
            }),
            'user_email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'votre@email.com'
            }),
            'user_role': forms.Select(attrs={
                'class': 'form-select'
            }),
            'feedback_type': forms.Select(attrs={
                'class': 'form-select'
            }),
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Résumez votre feedback'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': 'Décrivez votre suggestion, réclamation ou autre...'
            }),
            'image': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': 'image/*'
            }),
        }
    
    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image:
            # Vérifier la taille du fichier (max 5MB)
            if image.size > 5 * 1024 * 1024:
                raise ValidationError("L'image ne doit pas dépasser 5MB")
            
            # Vérifier le type de fichier
            valid_extensions = ['.jpg', '.jpeg', '.png', '.gif']
            import os
            ext = os.path.splitext(image.name)[1].lower()
            if ext not in valid_extensions:
                raise ValidationError("Format d'image non supporté. Utilisez JPG, PNG ou GIF")
        
        return image
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Rendre certains champs optionnels pour l'utilisateur non connecté
        if not self.initial.get('user'):
            self.fields['user_name'].required = True
            self.fields['user_email'].required = True

class FeedbackResponseForm(forms.ModelForm):
    """Formulaire de réponse aux feedbacks"""
    
    class Meta:
        model = FeedbackResponse
        fields = ['response_text']
        widgets = {
            'response_text': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Écrivez votre réponse ici...'
            }),
        }

class FeedbackFilterForm(forms.Form):
    """Formulaire de filtrage pour la page analytique"""
    feedback_type = forms.ModelChoiceField(
        queryset=FeedbackType.objects.all(),
        required=False,
        empty_label="Tous les types",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    user_role = forms.ChoiceField(
        choices=[('', 'Tous les rôles')] + list(Feedback.USER_ROLE_CHOICES),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    status = forms.ChoiceField(
        choices=[('', 'Tous les statuts')] + list(Feedback.STATUS_CHOICES),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )




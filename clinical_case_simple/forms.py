from django import forms
from django.forms.models import inlineformset_factory
from .models import Enoncé, QestionRéponse, QCM, VraiFaux, Illustraion

class EnoncéForm(forms.ModelForm):
    class Meta:
        model = Enoncé
        fields = ['anonce_du_sujet', 'publié', 'specialté', 'niveau_cible']
        widgets = {
            'anonce_du_sujet': forms.Textarea(attrs={
                'rows': 4,
                'class': 'form-control',
                'placeholder': 'Entrez l\'annonce du sujet...'
            }),
            'specialté': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Spécialité (ex: Cardiologie, Neurologie...)'
            }),
            'niveau_cible': forms.Select(attrs={'class': 'form-control'}),
            'publié': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'anonce_du_sujet': 'Annonce du sujet',
            'publié': 'Publier',
            'specialté': 'Spécialité',
            'niveau_cible': 'Niveau cible',
        }

class QestionRéponseForm(forms.ModelForm):
    class Meta:
        model = QestionRéponse
        fields = ['question', 'dificulté', 'réponse', 'explication']
        widgets = {
            'question': forms.Textarea(attrs={
                'rows': 2,
                'class': 'form-control',
                'placeholder': 'Entrez la question...'
            }),
            'réponse': forms.Textarea(attrs={
                'rows': 2,
                'class': 'form-control',
                'placeholder': 'Entrez la réponse...'
            }),
            'explication': forms.Textarea(attrs={
                'rows': 2,
                'class': 'form-control',
                'placeholder': 'Entrez l\'explication (optionnel)...'
            }),
            'dificulté': forms.Select(attrs={'class': 'form-control'}),
        }

class QCMForm(forms.ModelForm):
    class Meta:
        model = QCM
        fields = ['question', 'option1', 'option2', 'option3', 'option4', 'option5',
                 'réponse1', 'réponse2', 'réponse3', 'explication']
        widgets = {
            'question': forms.Textarea(attrs={
                'rows': 2,
                'class': 'form-control',
                'placeholder': 'Entrez la question...'
            }),
            'option1': forms.Textarea(attrs={
                'rows': 1,
                'class': 'form-control',
                'placeholder': 'Option 1...'
            }),
            'option2': forms.Textarea(attrs={
                'rows': 1,
                'class': 'form-control',
                'placeholder': 'Option 2...'
            }),
            'option3': forms.Textarea(attrs={
                'rows': 1,
                'class': 'form-control',
                'placeholder': 'Option 3...'
            }),
            'option4': forms.Textarea(attrs={
                'rows': 1,
                'class': 'form-control',
                'placeholder': 'Option 4...'
            }),
            'option5': forms.Textarea(attrs={
                'rows': 1,
                'class': 'form-control',
                'placeholder': 'Option 5 (optionnel)...'
            }),
            'réponse1': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'ex: A, B, C, D, E'
            }),
            'réponse2': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Optionnel'
            }),
            'réponse3': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Optionnel'
            }),
            'explication': forms.Textarea(attrs={
                'rows': 2,
                'class': 'form-control',
                'placeholder': 'Entrez l\'explication (optionnel)...'
            }),
        }

class VraiFauxForm(forms.ModelForm):
    class Meta:
        model = VraiFaux
        fields = ['question', 'réponse', 'explication']
        widgets = {
            'question': forms.Textarea(attrs={
                'rows': 2,
                'class': 'form-control',
                'placeholder': 'Entrez la question...'
            }),
            'réponse': forms.Select(choices=[(True, 'Vrai'), (False, 'Faux')], 
                                   attrs={'class': 'form-control'}),
            'explication': forms.Textarea(attrs={
                'rows': 2,
                'class': 'form-control',
                'placeholder': 'Entrez l\'explication (optionnel)...'
            }),
        }

class IllustrationForm(forms.ModelForm):
    class Meta:
        model = Illustraion
        fields = ['image', 'légende']
        widgets = {
            'légende': forms.Textarea(attrs={
                'rows': 1,
                'class': 'form-control',
                'placeholder': 'Entrez la légende (optionnel)...'
            }),
        }

# Create inline formsets
QestionRéponseFormSet = inlineformset_factory(
    Enoncé, 
    QestionRéponse, 
    form=QestionRéponseForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False
)

QCMFormSet = inlineformset_factory(
    Enoncé, 
    QCM, 
    form=QCMForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False
)

VraiFauxFormSet = inlineformset_factory(
    Enoncé, 
    VraiFaux, 
    form=VraiFauxForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False
)

IllustrationFormSet = inlineformset_factory(
    Enoncé, 
    Illustraion, 
    form=IllustrationForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False
)


class ExamAnswerForm(forms.Form):
    """Dynamic form for exam answers"""
    def __init__(self, *args, **kwargs):
        questions_data = kwargs.pop('questions_data', {})
        super().__init__(*args, **kwargs)
        
        # Add fields for Questions/Réponses
        for qr in questions_data.get('qr', []):
            self.fields[f'qr_{qr.id}'] = forms.CharField(
                required=False,
                widget=forms.Textarea(attrs={
                    'class': 'form-control',
                    'rows': 3,
                    'placeholder': 'Entrez votre réponse...'
                }),
                label=qr.question,
                help_text=f"Difficulté: {qr.dificulté}"
            )
        
        # Add fields for QCMs
        for qcm in questions_data.get('qcm', []):
            choices = [
                ('A', f"A. {qcm.option1}"),
                ('B', f"B. {qcm.option2}"),
                ('C', f"C. {qcm.option3}"),
                ('D', f"D. {qcm.option4}"),
            ]
            if qcm.option5:
                choices.append(('E', f"E. {qcm.option5}"))
            
            self.fields[f'qcm_{qcm.id}'] = forms.MultipleChoiceField(
                required=False,
                widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
                choices=choices,
                label=qcm.question,
                help_text="Sélectionnez une ou plusieurs réponses"
            )
        
        # Add fields for Vrai/Faux
        for vf in questions_data.get('vf', []):
            self.fields[f'vf_{vf.id}'] = forms.ChoiceField(
                required=False,
                widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
                choices=[
                    ('True', 'Vrai'),
                    ('False', 'Faux'),
                ],
                label=vf.question
            )


class ExamFilterForm(forms.Form):
    """Form for filtering available exams"""
    niveau = forms.ChoiceField(
        required=False,
        choices=[('', 'Tous les niveaux')] + list(Enoncé.LEVEL_CHOICES),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    specialite = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Filtrer par spécialité...'
        })
    )



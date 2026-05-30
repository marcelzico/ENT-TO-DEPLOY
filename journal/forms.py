from django import forms
from .models import (
    DiaryEntry, StructuredStudySession, ExternalStudySession, 
    ClinicalCase, ClinicalSkill
)
from lecon.models import Unite, Chapter
from datetime import date


class DiaryEntryForm(forms.ModelForm):
    """Formulaire principal d'entrée journalière - simplifié"""
    
    class Meta:
        model = DiaryEntry
        fields = [
            'date', 'day_type',
            'morning_mood', 'evening_mood', 'highlights', 'challenges',
            'gratitude', 'notes', 'sleep_hours', 'exercise_minutes', 'water_intake',
            'clinical_field', 'clinical_department', 'clinical_supervisor', 
            'shift_type', 'shift_hours',
        ]
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'day_type': forms.Select(attrs={'class': 'form-select'}),
            'morning_mood': forms.Select(attrs={'class': 'form-select'}),
            'evening_mood': forms.Select(attrs={'class': 'form-select'}),
            'highlights': forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 
                'placeholder': 'Quels sont les moments marquants de votre journée?'}),
            'challenges': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                'placeholder': 'Quels défis avez-vous rencontrés?'}),
            'gratitude': forms.Textarea(attrs={'rows': 2, 'class': 'form-control',
                'placeholder': 'Pourquoi êtes-vous reconnaissant(e) aujourd\'hui?'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                'placeholder': 'Notes supplémentaires...'}),
            'sleep_hours': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.5', 'placeholder': 'Heures'}),
            'exercise_minutes': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Minutes'}),
            'water_intake': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Litres'}),
            'clinical_field': forms.Select(attrs={'class': 'form-select'}),
            'clinical_department': forms.TextInput(attrs={'class': 'form-control',
                'placeholder': 'Service spécifique (ex: Cardiologie)'}),
            'clinical_supervisor': forms.TextInput(attrs={'class': 'form-control',
                'placeholder': 'Nom du superviseur'}),
            'shift_type': forms.Select(attrs={'class': 'form-select'}),
            'shift_hours': forms.NumberInput(attrs={'class': 'form-control', 
                'step': '0.5', 'placeholder': 'Heures'}),
        }
    
    def clean(self):
        cleaned_data = super().clean()
        day_type = cleaned_data.get('day_type')
        
        # Les champs cliniques ne sont requis que si c'est un jour clinique ou mixte
        if day_type in ['clinical', 'mixed']:
            if not cleaned_data.get('clinical_field'):
                self.add_error('clinical_field', 'Le domaine clinique est requis pour les jours de stage')
        
        return cleaned_data


class StructuredStudySessionForm(forms.ModelForm):
    """Formulaire pour les sessions d'étude structurées"""
    
    class Meta:
        model = StructuredStudySession
        fields = [
            'session_type', 'status', 'priority',
            'unite', 'chapter',
            'planned_date', 'planned_time',
            'study_date', 'time_spent', 'understanding_level',
            'key_takeaways', 'questions_remaining',
            'encountered_in_clinic', 'clinical_notes',
        ]
        widgets = {
            'session_type': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'unite': forms.Select(attrs={'class': 'form-select', 'id': 'id_unite'}),
            'chapter': forms.Select(attrs={'class': 'form-select', 'id': 'id_chapter'}),
            'planned_date': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'planned_time': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Minutes'}),
            'study_date': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'time_spent': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Minutes'}),
            'understanding_level': forms.Select(attrs={'class': 'form-select'}),
            'key_takeaways': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                'placeholder': 'Principaux apprentissages de ce chapitre...'}),
            'questions_remaining': forms.Textarea(attrs={'rows': 2, 'class': 'form-control',
                'placeholder': 'Points encore flous ou questions en suspens'}),
            'encountered_in_clinic': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'clinical_notes': forms.Textarea(attrs={'rows': 2, 'class': 'form-control',
                'placeholder': 'Comment ce chapitre s\'applique-t-il à votre expérience clinique?'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['chapter'].queryset = Chapter.objects.none()
        
        if 'unite' in self.data:
            try:
                unite_id = int(self.data.get('unite'))
                self.fields['chapter'].queryset = Chapter.objects.filter(ue_id=unite_id, is_active=True)
            except (ValueError, TypeError):
                pass
        elif self.instance.pk and self.instance.unite_id:
            self.fields['chapter'].queryset = self.instance.unite.chapters.filter(is_active=True)


class ExternalStudySessionForm(forms.ModelForm):
    """Formulaire pour les sessions d'étude externes"""
    
    class Meta:
        model = ExternalStudySession
        fields = [
            'session_type', 'status', 'priority',
            'subject', 'topic', 'resource_type', 'resource_name',
            'planned_date', 'planned_time',
            'study_date', 'time_spent', 'understanding_level',
            'summary', 'key_concepts', 'questions_remaining',
            'encountered_in_clinic', 'clinical_relevance',
        ]
        widgets = {
            'session_type': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'subject': forms.TextInput(attrs={'class': 'form-control', 
                'placeholder': 'Ex: Cardiologie, Neurologie, Pédiatrie'}),
            'topic': forms.TextInput(attrs={'class': 'form-control',
                'placeholder': 'Sujet spécifique étudié'}),
            'resource_type': forms.Select(attrs={'class': 'form-select'}),
            'resource_name': forms.TextInput(attrs={'class': 'form-control',
                'placeholder': 'Titre du livre, nom de la vidéo, citation...'}),
            'planned_date': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'planned_time': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Minutes'}),
            'study_date': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'time_spent': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Minutes'}),
            'understanding_level': forms.Select(attrs={'class': 'form-select'}),
            'summary': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                'placeholder': 'Résumé de ce que vous avez appris...'}),
            'key_concepts': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                'placeholder': '• Concept clé 1\n• Concept clé 2\n• Concept clé 3'}),
            'questions_remaining': forms.Textarea(attrs={'rows': 2, 'class': 'form-control',
                'placeholder': 'Questions ou points à approfondir'}),
            'encountered_in_clinic': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'clinical_relevance': forms.Textarea(attrs={'rows': 2, 'class': 'form-control',
                'placeholder': 'Comment cela s\'applique-t-il à votre pratique clinique?'}),
        }


class ClinicalCaseForm(forms.ModelForm):
    """Formulaire pour les cas cliniques détaillés"""
    
    class Meta:
        model = ClinicalCase
        fields = [
            'patient_age', 'patient_gender', 'chief_complaint',
            'history', 'physical_findings', 'differential_diagnosis',
            'final_diagnosis', 'investigations', 'treatment', 'outcome',
            'learning_points', 'would_change', 'complexity',
        ]
        widgets = {
            'patient_age': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '120', 'placeholder': 'Âge'}),
            'patient_gender': forms.Select(attrs={'class': 'form-select'}),
            'chief_complaint': forms.TextInput(attrs={'class': 'form-control', 
                'placeholder': 'Ex: Douleur thoracique depuis 2 heures'}),
            'history': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                'placeholder': 'Histoire de la maladie actuelle...'}),
            'physical_findings': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                'placeholder': 'Signes physiques, examens complémentaires...'}),
            'differential_diagnosis': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                'placeholder': '1. Diagnostic différentiel 1\n2. Diagnostic différentiel 2\n3. Diagnostic différentiel 3'}),
            'final_diagnosis': forms.TextInput(attrs={'class': 'form-control'}),
            'investigations': forms.Textarea(attrs={'rows': 2, 'class': 'form-control',
                'placeholder': 'Examens demandés et résultats'}),
            'treatment': forms.Textarea(attrs={'rows': 2, 'class': 'form-control',
                'placeholder': 'Traitement proposé/administré'}),
            'outcome': forms.Select(attrs={'class': 'form-select'}),
            'learning_points': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                'placeholder': 'Points clés à retenir de ce cas...'}),
            'would_change': forms.Textarea(attrs={'rows': 2, 'class': 'form-control',
                'placeholder': 'Que feriez-vous différemment?'}),
            'complexity': forms.Select(attrs={'class': 'form-select'}),
        }


class ClinicalSkillForm(forms.ModelForm):
    """Formulaire pour les compétences cliniques"""
    
    class Meta:
        model = ClinicalSkill
        fields = [
            'skill_name', 'category', 'entrustability_level',
            'times_performed', 'last_performed', 'notes'
        ]
        widgets = {
            'skill_name': forms.TextInput(attrs={'class': 'form-control', 
                'placeholder': 'Ex: Ponction veineuse, Suturation, ECG'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'entrustability_level': forms.Select(attrs={'class': 'form-select'}),
            'times_performed': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'last_performed': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                'placeholder': 'Notes supplémentaires sur cette compétence...'}),
        }
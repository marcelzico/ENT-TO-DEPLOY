from django.db import models
from django.utils import timezone
from django.urls import reverse
from django.conf import settings
from datetime import date
from django.core.validators import MinValueValidator, MaxValueValidator
from lecon.models import Unite, Chapter


class DiaryEntry(models.Model):
    """Enhanced diary entry for medical students - handles both study and clinical days"""
    
    # Day type choices
    DAY_TYPE_CHOICES = [
        ('study', '📚 Journée d\'étude'),
        ('clinical', '🏥 Stage clinique'),
        ('mixed', '📚🏥 Mixte'),
    ]
    
    # Shift type choices
    SHIFT_TYPE_CHOICES = [
        ('morning', 'Matin (7h30-11h30)'),
        ('afternoon', 'Après-midi (13h30-16h30)'),
        ('on_call', 'Garde (24h)'),
    ]
    
    # Department choices for clinical rotations
    FIELD_CHOICES = [
        ('Médecine', 'Médecine'),
        ('Chirurgie', 'Chirurgie'),
        ('Santé publique', 'Santé publique'),
        ('Pédiatrie', 'Pédiatrie'),
        ('Gynécologie', 'Gynécologie-Obstétrique'),
        ('Urgences', 'Médecine d\'Urgence'),
        ('Psychiatrie', 'Psychiatrie'),
        ('Radiologie', 'Radiologie'),
        ('Anesthésie', 'Anesthésie-Réanimation'),
        ('Laboratoire', 'Biologie Médicale'),
        ('Autre', 'Autre'),
    ]
    
    # Basic info
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='diary_entries')
    date = models.DateField(default=date.today)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    day_type = models.CharField(max_length=20, choices=DAY_TYPE_CHOICES, default='mixed')
    
    # Daily life section (for all day types)
    morning_mood = models.IntegerField(
        choices=[(i, i) for i in range(1, 6)],
        verbose_name="Humeur du matin (1-5)",
        null=True, blank=True
    )
    evening_mood = models.IntegerField(
        choices=[(i, i) for i in range(1, 6)],
        verbose_name="Humeur du soir (1-5)",
        null=True, blank=True
    )
    highlights = models.TextField(verbose_name="Évènements marquants", blank=True)
    challenges = models.TextField(verbose_name="Défis", blank=True)
    gratitude = models.TextField(verbose_name="Gratitude", blank=True)
    notes = models.TextField(verbose_name="Notes supplémentaires", blank=True)
    
    # Health & wellness
    sleep_hours = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    exercise_minutes = models.IntegerField(null=True, blank=True)
    water_intake = models.IntegerField(help_text="En litres", null=True, blank=True)
    
    # Clinical rotation fields (only for clinical/mixed days)
    clinical_field = models.CharField(max_length=50, choices=FIELD_CHOICES, blank=True, null=True)
    clinical_department = models.CharField(max_length=100, blank=True, null=True)
    clinical_supervisor = models.CharField(max_length=200, blank=True, null=True)
    shift_type = models.CharField(max_length=20, choices=SHIFT_TYPE_CHOICES, blank=True, null=True)
    shift_hours = models.DecimalField(max_digits=4, decimal_places=1, blank=True, null=True)
    
    class Meta:
        ordering = ['-date']
        verbose_name_plural = "Entrées du journal"
        indexes = [
            models.Index(fields=['user', 'date']),
            models.Index(fields=['day_type', 'date']),
            models.Index(fields=['clinical_field', 'date']),
        ]
        unique_together = ['user', 'date']
    
    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} - {self.date}"
    
    def get_absolute_url(self):
        return reverse('journal:entry_detail', args=[self.date])
    
    @property
    def is_clinical_day(self):
        return self.day_type in ['clinical', 'mixed']
    
    @property
    def is_study_day(self):
        return self.day_type in ['study', 'mixed']
    
    @property
    def total_study_time(self):
        # Combine time from both structured and external sessions
        structured_time = self.structured_sessions.aggregate(total=models.Sum('time_spent'))['total'] or 0
        external_time = self.external_sessions.aggregate(total=models.Sum('time_spent'))['total'] or 0
        return structured_time + external_time
    
    @property
    def planned_tasks_count(self):
        return self.structured_sessions.filter(status='planned').count() + \
               self.external_sessions.filter(status='planned').count()
    
    @property
    def completed_tasks_count(self):
        return self.structured_sessions.filter(status='completed').count() + \
               self.external_sessions.filter(status='completed').count()


class StructuredStudySession(models.Model):
    """
    For studying STRUCTURED content from your site (Unites & Chapters)
    Serves as BOTH study plan AND study report
    """
    UNDERSTANDING_CHOICES = [
        (1, '😟 Pas compris - À revoir'),
        (2, '😐 Partiellement compris'),
        (3, '🙂 Bien compris'),
        (4, '😊 Très bien compris'),
        (5, '🌟 Maîtrisé - Peux enseigner'),
    ]
    
    STATUS_CHOICES = [
        ('planned', '📋 Planifié'),
        ('in_progress', '🔄 En cours'),
        ('completed', '✅ Terminé'),
        ('cancelled', '❌ Annulé'),
    ]
    
    PRIORITY_CHOICES = [
        ('high', '🔴 Haute priorité'),
        ('medium', '🟡 Priorité moyenne'),
        ('low', '🟢 Basse priorité'),
    ]
    
    SESSION_TYPE_CHOICES = [
        ('plan', '📝 Planification seulement'),
        ('report', '📊 Rapport seulement'),
        ('both', '📋 Planification + Rapport'),
    ]
    
    # Relationships
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='structured_study_sessions')
    unite = models.ForeignKey(Unite, on_delete=models.CASCADE, related_name='study_sessions')
    chapter = models.ForeignKey(Chapter, on_delete=models.CASCADE, related_name='study_sessions')
    diary_entry = models.ForeignKey(DiaryEntry, on_delete=models.CASCADE, related_name='structured_sessions', null=True, blank=True)
    
    # Session metadata
    session_type = models.CharField(max_length=20, choices=SESSION_TYPE_CHOICES, default='both')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='planned')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    
    # Planning fields (when used as a plan)
    planned_date = models.DateTimeField(null=True, blank=True, help_text="Date prévue pour l'étude")
    planned_time = models.IntegerField(null=True, blank=True, help_text="Temps prévu en minutes")
    
    # Actual study tracking (when used as a report)
    study_date = models.DateTimeField(default=date.today, help_text="Date réelle d'étude")
    time_spent = models.IntegerField(help_text="Minutes passées sur ce chapitre", null=True, blank=True)
    understanding_level = models.IntegerField(choices=UNDERSTANDING_CHOICES, default=3)
    
    # Learning outcomes
    key_takeaways = models.TextField(blank=True, help_text="Qu'avez-vous appris de ce chapitre?")
    questions_remaining = models.TextField(blank=True, help_text="Qu'est-ce qui n'est pas encore clair?")
    
    # Clinical connection
    encountered_in_clinic = models.BooleanField(default=False, help_text="Avez-vous rencontré ceci en clinique?")
    clinical_notes = models.TextField(blank=True, help_text="Comment ce chapitre s'applique-t-il à votre expérience clinique?")
    
    # Timestamps
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-study_date', '-planned_date']
        verbose_name_plural = "Sessions d'étude structurées"
        unique_together = ['user', 'chapter', 'study_date']
        indexes = [
            models.Index(fields=['user', 'study_date']),
            models.Index(fields=['user', 'status']),
            models.Index(fields=['unite', 'is_completed']),
            models.Index(fields=['planned_date']),
        ]
    
    def __str__(self):
        if self.status == 'planned' and self.planned_date:
            return f"[Plan] {self.user.username} - {self.chapter.title} - {self.planned_date}"
        else:
            return f"{self.user.username} - {self.chapter.title} - {self.study_date}"
    
    @property
    def mastery_level(self):
        if self.understanding_level >= 4 and self.is_completed:
            return "Maîtrisé"
        elif self.understanding_level >= 3:
            return "En progression"
        else:
            return "À renforcer"
    
    @property
    def is_planned(self):
        return self.status == 'planned' or self.session_type in ['plan', 'both']
    
    @property
    def is_reported(self):
        return self.status == 'completed' or self.session_type in ['report', 'both']
    
    def save(self, *args, **kwargs):
        # Auto-set completed_at when status changes to completed
        if self.status == 'completed' and not self.completed_at:
            self.completed_at = timezone.now()
            self.is_completed = True
            # If no study date set, use today
            if not self.study_date:
                self.study_date = date.today()
        # Auto-set cancelled_at
        if self.status == 'cancelled' and not self.cancelled_at:
            self.cancelled_at = timezone.now()
        super().save(*args, **kwargs)


class ExternalStudySession(models.Model):
    """
    For studying EXTERNAL content (outside your site)
    Serves as BOTH study plan AND study report
    Free text for subject, topic, resource
    """
    UNDERSTANDING_CHOICES = [
        (1, '😟 Pas compris - À revoir'),
        (2, '😐 Partiellement compris'),
        (3, '🙂 Bien compris'),
        (4, '😊 Très bien compris'),
        (5, '🌟 Maîtrisé - Peux enseigner'),
    ]
    
    RESOURCE_TYPE_CHOICES = [
        ('book', '📖 Livre'),
        ('video', '🎥 Vidéo'),
        ('article', '📄 Article scientifique'),
        ('podcast', '🎧 Podcast'),
        ('course', '💻 Cours en ligne'),
        ('other', '📚 Autre'),
    ]
    
    STATUS_CHOICES = [
        ('planned', '📋 Planifié'),
        ('in_progress', '🔄 En cours'),
        ('completed', '✅ Terminé'),
        ('cancelled', '❌ Annulé'),
    ]
    
    PRIORITY_CHOICES = [
        ('high', '🔴 Haute priorité'),
        ('medium', '🟡 Priorité moyenne'),
        ('low', '🟢 Basse priorité'),
    ]
    
    SESSION_TYPE_CHOICES = [
        ('plan', '📝 Planification seulement'),
        ('report', '📊 Rapport seulement'),
        ('both', '📋 Planification + Rapport'),
    ]
    
    # Relationships
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='external_study_sessions')
    diary_entry = models.ForeignKey(DiaryEntry, on_delete=models.CASCADE, related_name='external_sessions', null=True, blank=True)
    
    # Session metadata
    session_type = models.CharField(max_length=20, choices=SESSION_TYPE_CHOICES, default='both')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='planned')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    
    # Planning fields
    planned_date = models.DateTimeField(null=True, blank=True, help_text="Date prévue pour l'étude")
    planned_time = models.IntegerField(null=True, blank=True, help_text="Temps prévu en minutes")
    
    # Free text fields for external content
    subject = models.CharField(max_length=200, help_text="Ex: Cardiologie, Neurologie, Éthique médicale")
    topic = models.CharField(max_length=300, help_text="Sujet spécifique étudié")
    resource_type = models.CharField(max_length=20, choices=RESOURCE_TYPE_CHOICES, default='book')
    resource_name = models.CharField(max_length=500, blank=True, help_text="Titre du livre, nom de la vidéo, citation d'article")
    
    # Actual study tracking
    study_date = models.DateTimeField(default=date.today, help_text="Date réelle d'étude")
    time_spent = models.IntegerField(help_text="Minutes passées", null=True, blank=True)
    understanding_level = models.IntegerField(choices=UNDERSTANDING_CHOICES, default=3)
    
    # Learning outcomes
    summary = models.TextField(help_text="Qu'avez-vous appris?", blank=True)
    key_concepts = models.TextField(help_text="Concepts clés (un par ligne)", blank=True)
    questions_remaining = models.TextField(blank=True, help_text="Questions ou doutes")
    
    # Clinical connection
    encountered_in_clinic = models.BooleanField(default=False)
    clinical_relevance = models.TextField(blank=True, help_text="Comment cela s'applique-t-il à la pratique clinique?")
    
    # Timestamps
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-study_date', '-planned_date']
        verbose_name_plural = "Sessions d'étude externes"
        indexes = [
            models.Index(fields=['user', 'study_date']),
            models.Index(fields=['user', 'status']),
            models.Index(fields=['subject', 'resource_type']),
            models.Index(fields=['planned_date']),
        ]
    
    def __str__(self):
        if self.status == 'planned' and self.planned_date:
            return f"[Plan] {self.user.username} - {self.subject}: {self.topic} - {self.planned_date}"
        else:
            return f"{self.user.username} - {self.subject}: {self.topic} - {self.study_date}"
    
    @property
    def is_planned(self):
        return self.status == 'planned' or self.session_type in ['plan', 'both']
    
    @property
    def is_reported(self):
        return self.status == 'completed' or self.session_type in ['report', 'both']
    
    def save(self, *args, **kwargs):
        if self.status == 'completed' and not self.completed_at:
            self.completed_at = timezone.now()
            if not self.study_date:
                self.study_date = date.today()
        if self.status == 'cancelled' and not self.cancelled_at:
            self.cancelled_at = timezone.now()
        super().save(*args, **kwargs)


class ClinicalCase(models.Model):
    """Detailed clinical case logging - separate model for complex cases"""
    COMPLEXITY_CHOICES = [
        (1, 'Simple - Cas de routine'),
        (2, 'Modéré - Nécessite réflexion'),
        (3, 'Complexe - Nécessite approfondissement/recherche'),
    ]
    
    OUTCOME_CHOICES = [
        ('sortie', 'Sortie'),
        ('hospitalisé', 'Hospitalisation'),
        ('transferé', 'Transféré'),
        ('décedé', 'Décédé'),
        ('autres', 'Autres'),
    ]
    
    diary_entry = models.ForeignKey(DiaryEntry, on_delete=models.CASCADE, related_name='clinical_cases')
    patient_age = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(120)])
    patient_gender = models.CharField(max_length=10, choices=[('M', 'Homme'), ('F', 'Femme'), ('A', 'Autre')])
    chief_complaint = models.CharField(max_length=200, help_text="Motif de consultation/entrée")
    history = models.TextField(blank=True, help_text="Histoire de la maladie actuelle")
    physical_findings = models.TextField(blank=True, help_text="Examen physique (résultats ou examen à demander)")
    
    # Clinical reasoning
    differential_diagnosis = models.TextField(help_text="Listez votre diagnostic différentiel (un par ligne)")
    final_diagnosis = models.CharField(max_length=200, blank=True)
    investigations = models.TextField(blank=True, help_text="Examens complémentaires et résultats")
    treatment = models.TextField(blank=True, help_text="Conduite à tenir (traitements)")
    outcome = models.CharField(max_length=20, choices=OUTCOME_CHOICES, blank=True)
    
    # Educational value
    learning_points = models.TextField(help_text="Qu'avez-vous appris de ce cas?")
    would_change = models.TextField(blank=True, help_text="Que feriez-vous différemment?")
    complexity = models.IntegerField(choices=COMPLEXITY_CHOICES, default=1)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = "Cas cliniques"
        indexes = [
            models.Index(fields=['diary_entry', 'complexity']),
        ]
    
    def __str__(self):
        return f"{self.chief_complaint[:50]} - {self.diary_entry.date}"


class ClinicalSkill(models.Model):
    """Track clinical skills development over time"""
    SKILL_CATEGORIES = [
        ('histoire', 'Maîtrise de l\'interrogatoire'),
        ('examen_physique', 'Examen physique'),
        ('procedure', 'Procédure/acte médical ou infirmier'),
        ('imagerie', 'Interprétation de cliché d\'imagerie'),
        ('laboratoire', 'Interprétation de bilan biologique'),
        ('communication', 'Communication'),
        ('management', 'Gestion des documents'),
    ]
    
    ENTRUSTABILITY_LEVELS = [
        (1, '👀 Niveau 1 : Observateur'),
        (2, '🤝 Niveau 2 : Assistant'),
        (3, '👨‍⚕️ Niveau 3 : Participé sous supervision'),
        (4, '💪 Niveau 4 : Fait indépendamment'),
        (5, '🎓 Niveau 5 : Capable d\'enseigner les autres'),
    ]
    
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='clinical_skills')
    skill_name = models.CharField(max_length=300)
    category = models.CharField(max_length=50, choices=SKILL_CATEGORIES)
    entrustability_level = models.IntegerField(choices=ENTRUSTABILITY_LEVELS, default=1)
    times_performed = models.IntegerField(default=0)
    last_performed = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    
    # Link to diary entry where this skill was practiced
    last_entry = models.ForeignKey(DiaryEntry, on_delete=models.SET_NULL, null=True, blank=True)
    
    class Meta:
        unique_together = ['user', 'skill_name', 'category']
        ordering = ['category', 'skill_name']
        verbose_name_plural = "Compétences cliniques"
    
    def __str__(self):
        return f"{self.skill_name} - Niveau {self.entrustability_level}"
    
    def update_from_entry(self, diary_entry, performed_procedures_text):
        if self.skill_name.lower() in performed_procedures_text.lower():
            self.times_performed += 1
            self.last_performed = diary_entry.date
            self.last_entry = diary_entry
            self.save()




# feedback/models.py
from django.db import models
from utilisateur.models import User
from django.utils import timezone
import os

def upload_feedback_image(instance, filename):
    """Génère un chemin unique pour l'image uploadée"""
    ext = filename.split('.')[-1]
    filename = f"{instance.user.id}_{timezone.now().timestamp()}.{ext}"
    return os.path.join('feedback_images/', filename)

class FeedbackType(models.Model):
    """Modèle pour les types de feedback"""
    TYPE_CHOICES = [
        ('suggestion', 'Suggestion'),
        ('complaint', 'Réclamation'),
        ('bug', 'Bug'),
        ('question', 'Question'),
        ('other', 'Autre'),
    ]
    
    name = models.CharField(max_length=20, choices=TYPE_CHOICES, unique=True)
    label = models.CharField(max_length=50)
    icon = models.CharField(max_length=50, blank=True, null=True)
    
    class Meta:
        verbose_name = "Type de feedback"
        verbose_name_plural = "Types de feedback"
    
    def __str__(self):
        return self.get_name_display()
    
    def get_name_display(self):
        return dict(self.TYPE_CHOICES).get(self.name, self.name)

class Feedback(models.Model):
    """Modèle principal pour les feedbacks"""
    USER_ROLE_CHOICES = [
        ('student', 'Étudiant'),
        ('teacher', 'Enseignant'),
        ('other', 'Autre'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('reviewed', 'Examiné'),
        ('in_progress', 'En cours'),
        ('resolved', 'Résolu'),
        ('closed', 'Fermé'),
    ]
    
    # Informations utilisateur
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Utilisateur")
    user_name = models.CharField(max_length=100, verbose_name="Nom complet")
    user_email = models.EmailField(verbose_name="Email")
    user_role = models.CharField(max_length=20, choices=USER_ROLE_CHOICES, verbose_name="Rôle")
    
    # Contenu du feedback
    feedback_type = models.ForeignKey(FeedbackType, on_delete=models.SET_NULL, null=True, verbose_name="Type")
    title = models.CharField(max_length=200, verbose_name="Titre")
    description = models.TextField(verbose_name="Description")
    image = models.ImageField(upload_to=upload_feedback_image, blank=True, null=True, verbose_name="Image")
    
    # Métadonnées
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Dernière modification")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Statut")
    
    # Métadonnées système
    page_url = models.CharField(max_length=500, blank=True, null=True, verbose_name="Page d'origine")
    user_agent = models.TextField(blank=True, null=True, verbose_name="Navigateur")
    ip_address = models.GenericIPAddressField(blank=True, null=True, verbose_name="Adresse IP")
    
    class Meta:
        verbose_name = "Feedback"
        verbose_name_plural = "Feedbacks"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.user_name} ({self.get_user_role_display()})"
    
    @property
    def feedback_type_display(self):
        return self.feedback_type.get_name_display() if self.feedback_type else "Non défini"
    
    @property
    def short_description(self):
        return self.description[:100] + "..." if len(self.description) > 100 else self.description

class FeedbackResponse(models.Model):
    """Modèle pour les réponses aux feedbacks"""
    feedback = models.ForeignKey(Feedback, on_delete=models.CASCADE, related_name='responses', verbose_name="Feedback")
    admin_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name="Administrateur")
    response_text = models.TextField(verbose_name="Réponse")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    
    class Meta:
        verbose_name = "Réponse au feedback"
        verbose_name_plural = "Réponses aux feedbacks"
        ordering = ['created_at']
    
    def __str__(self):
        return f"Réponse à {self.feedback.title} du {self.created_at.date()}"

class FeedbackAnalytics(models.Model):
    """Modèle pour les analytiques des feedbacks (statistiques)"""
    date = models.DateField(auto_now_add=True)
    total_feedbacks = models.IntegerField(default=0)
    avg_response_time = models.FloatField(default=0)  # en heures
    resolved_feedbacks = models.IntegerField(default=0)
    pending_feedbacks = models.IntegerField(default=0)
    
    class Meta:
        verbose_name = "Analytique"
        verbose_name_plural = "Analytiques"
        ordering = ['-date']
    
    def __str__(self):
        return f"Analytique du {self.date}"
    


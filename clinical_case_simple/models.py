from django.db import models
from utilisateur.models import User
from lecon.models import Chapter, Unite

# Create your models here.

class Enoncé(models.Model):
    LEVEL_CHOICES = Unite.LEVEL_CHOICES
    anonce_du_sujet = models.TextField()
    publié = models.BooleanField(default=False)
    specialté = models.CharField(max_length=50, blank=True, null=True)
    auteur = models.ForeignKey(User, on_delete=models.DO_NOTHING, blank=True, null=True)
    niveau_cible = models.CharField(max_length=20, choices=LEVEL_CHOICES, blank=True, null=True)
    crée_le = models.DateTimeField(auto_now_add=True)
    mis_à_jour_le = models.DateTimeField(auto_now=True)

    unite_associee = models.ForeignKey(
        'lecon.Unite',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='clinical_cases',
        verbose_name="Unité d'enseignement associée"
    )

    def can_be_edited_by(self, user):
        """Vérifie si l'utilisateur peut modifier ce cas clinique"""
        if user.is_superuser:
            return True
        if not user.is_teacher:
            return False
        if not self.unite_associee:
            return False
        return self.unite_associee.is_teacher(user)
    
    def __str__(self):
        return f"Enoncé {self.id}"


class QestionRéponse (models.Model):
    DIFFICULTE_CHOIX = [
        ('Facile', 'Facile'), 
        ('Moyenne', 'Moyenne'),
        ('Difficile', 'Difficile'),
    ]
    enoncé = models.ForeignKey(Enoncé, on_delete=models.CASCADE)
    question = models.TextField()
    dificulté = models.CharField (max_length=15, choices=DIFFICULTE_CHOIX, default='Moyenne')
    réponse = models.TextField()
    explication = models.TextField(blank=True, null=True)
    crée_le = models.DateTimeField(auto_now_add=True)
    mis_à_jour_le = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(f"{self.enoncé} - {self.question[:50]}...")


class QCM (models.Model):
    enoncé = models.ForeignKey(Enoncé, on_delete=models.CASCADE)
    question = models.TextField()
    option1 = models.TextField()
    option2 = models.TextField()
    option3 = models.TextField()
    option4 = models.TextField()
    option5 = models.TextField(blank=True, null=True)

    réponse1 = models.CharField(max_length=2)
    réponse2 = models.CharField(max_length=2, blank=True, null=True)
    réponse3 = models.CharField(max_length=2, blank=True, null=True)
    explication = models.TextField(blank=True, null=True)
    crée_le = models.DateTimeField(auto_now_add=True)
    mis_à_jour_le = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(f"{self.enoncé} - {self.question[:50]}...")
    

class VraiFaux (models.Model):
    enoncé = models.ForeignKey(Enoncé, on_delete=models.CASCADE)
    question = models.TextField()
    réponse = models.BooleanField(default=False)
    explication = models.TextField(blank=True, null=True)
    crée_le = models.DateTimeField(auto_now_add=True)
    mis_à_jour_le = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(f"{self.enoncé} - {self.question[:50]}...")


class Illustraion (models.Model):
    enoncé = models.ForeignKey(Enoncé, on_delete=models.CASCADE)
    image = models.ImageField(upload_to="cas_clinique/")
    légende = models.TextField(blank=True, null=True)
    crée_le = models.DateTimeField(auto_now_add=True)
    mis_à_jour_le = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(f"{self.enoncé}")
    

class ExamAttempt(models.Model):
    """Track each exam attempt by a student"""
    enonce = models.ForeignKey(Enoncé, on_delete=models.CASCADE, related_name='exam_attempts')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='exam_attempts')
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    is_completed = models.BooleanField(default=False)
    
    # Overall statistics
    total_questions = models.IntegerField(default=0)
    correct_answers = models.IntegerField(default=0)
    incorrect_answers = models.IntegerField(default=0)
    unanswered = models.IntegerField(default=0)
    score_percentage = models.FloatField(default=0.0)
    
    class Meta:
        ordering = ['-started_at']
        verbose_name = "Examen"
        verbose_name_plural = "Examens"
    
    def __str__(self):
        status = "Terminé" if self.is_completed else "En cours"
        return f"{self.student.username} - {self.enonce.id} - {status}"


class QuestionResponse(models.Model):
    """Store student's answer for QestionRéponse type questions"""
    exam_attempt = models.ForeignKey(ExamAttempt, on_delete=models.CASCADE, related_name='qr_responses')
    question = models.ForeignKey(QestionRéponse, on_delete=models.CASCADE)
    user_answer = models.TextField(blank=True)
    is_correct = models.BooleanField(default=False)
    
    def __str__(self):
        return f"QR {self.question.id} - {'Correct' if self.is_correct else 'Incorrect'}"
    
    class Meta:
        verbose_name = "Réponse question ouverte"
        verbose_name_plural = "Réponses questions ouvertes"


class QCMResponse(models.Model):
    """Store student's answer for QCM type questions"""
    exam_attempt = models.ForeignKey(ExamAttempt, on_delete=models.CASCADE, related_name='qcm_responses')
    question = models.ForeignKey(QCM, on_delete=models.CASCADE)
    selected_options = models.CharField(max_length=50, blank=True)  # Store like "A,B,C"
    is_correct = models.BooleanField(default=False)
    
    def __str__(self):
        return f"QCM {self.question.id} - {'Correct' if self.is_correct else 'Incorrect'}"
    
    class Meta:
        verbose_name = "Réponse QCM"
        verbose_name_plural = "Réponses QCM"


class VraiFauxResponse(models.Model):
    """Store student's answer for Vrai/Faux type questions"""
    exam_attempt = models.ForeignKey(ExamAttempt, on_delete=models.CASCADE, related_name='vf_responses')
    question = models.ForeignKey(VraiFaux, on_delete=models.CASCADE)
    user_answer = models.BooleanField(default=False)
    is_correct = models.BooleanField(default=False)
    
    def __str__(self):
        return f"VF {self.question.id} - {'Correct' if self.is_correct else 'Incorrect'}"
    
    class Meta:
        verbose_name = "Réponse Vrai/Faux"
        verbose_name_plural = "Réponses Vrai/Faux"



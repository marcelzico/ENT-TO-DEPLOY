from django.contrib import admin
from .models import (Enoncé, QestionRéponse, QCM, VraiFaux, Illustraion,
                      ExamAttempt, QuestionResponse, QCMResponse, 
                      VraiFauxResponse)


class QestionRéponseInline(admin.TabularInline):
    model = QestionRéponse
    extra = 1
    fields = ['question', 'dificulté', 'réponse', 'explication']

class QCMInline(admin.TabularInline):
    model = QCM
    extra = 1
    fields = ['question', 'option1', 'option2', 'option3', 'option4', 'option5', 
             'réponse1', 'réponse2', 'réponse3', 'explication']

class VraiFauxInline(admin.TabularInline):
    model = VraiFaux
    extra = 1
    fields = ['question', 'réponse', 'explication']

class IllustrationInline(admin.TabularInline):
    model = Illustraion
    extra = 1
    fields = ['image', 'légende']

@admin.register(Enoncé)
class EnoncéAdmin(admin.ModelAdmin):
    list_display = ['id', 'truncated_anonce', 'niveau_cible', 'specialté', 'publié', 'auteur', 'crée_le']
    list_filter = ['publié', 'niveau_cible', 'specialté', 'crée_le']
    search_fields = ['anonce_du_sujet', 'specialté']
    list_editable = ['publié']
    inlines = [QestionRéponseInline, QCMInline, VraiFauxInline, IllustrationInline]
    
    def truncated_anonce(self, obj):
        return obj.anonce_du_sujet[:100] + '...' if len(obj.anonce_du_sujet) > 100 else obj.anonce_du_sujet
    truncated_anonce.short_description = 'Annonce'

@admin.register(QestionRéponse)
class QestionRéponseAdmin(admin.ModelAdmin):
    list_display = ['id', 'truncated_question', 'enoncé', 'dificulté', 'crée_le']
    list_filter = ['dificulté', 'crée_le']
    search_fields = ['question', 'réponse']
    
    def truncated_question(self, obj):
        return obj.question[:50] + '...' if len(obj.question) > 50 else obj.question
    truncated_question.short_description = 'Question'

@admin.register(QCM)
class QCMAdmin(admin.ModelAdmin):
    list_display = ['id', 'truncated_question', 'enoncé', 'crée_le']
    list_filter = ['crée_le']
    search_fields = ['question', 'option1', 'option2', 'option3', 'option4', 'option5']
    
    def truncated_question(self, obj):
        return obj.question[:50] + '...' if len(obj.question) > 50 else obj.question
    truncated_question.short_description = 'Question'

@admin.register(VraiFaux)
class VraiFauxAdmin(admin.ModelAdmin):
    list_display = ['id', 'truncated_question', 'enoncé', 'réponse', 'crée_le']
    list_filter = ['réponse', 'crée_le']
    search_fields = ['question']
    
    def truncated_question(self, obj):
        return obj.question[:50] + '...' if len(obj.question) > 50 else obj.question
    truncated_question.short_description = 'Question'

@admin.register(Illustraion)
class IllustraionAdmin(admin.ModelAdmin):
    list_display = ['id', 'enoncé', 'image_preview', 'crée_le']
    list_filter = ['crée_le']
    
    def image_preview(self, obj):
        if obj.image:
            return f'<img src="{obj.image.url}" style="max-height: 50px;" />'
        return ''
    image_preview.short_description = 'Aperçu'
    image_preview.allow_tags = True


@admin.register(ExamAttempt)
class ExamAttemptAdmin(admin.ModelAdmin):
    list_display = ['student', 'enonce', 'score_percentage', 'is_completed', 'completed_at']
    list_filter = ['is_completed', 'enonce__niveau_cible', 'enonce__specialté']
    search_fields = ['student__username', 'student__email', 'enonce__anonce_du_sujet']
    readonly_fields = ['started_at', 'completed_at', 'score_percentage']
    
    fieldsets = (
        ('Informations', {
            'fields': ('enonce', 'student', 'is_completed')
        }),
        ('Dates', {
            'fields': ('started_at', 'completed_at')
        }),
        ('Statistiques', {
            'fields': ('total_questions', 'correct_answers', 'incorrect_answers', 'unanswered', 'score_percentage')
        }),
    )


@admin.register(QuestionResponse)
class QuestionResponseAdmin(admin.ModelAdmin):
    list_display = ['exam_attempt', 'question', 'is_correct']
    list_filter = ['is_correct']
    search_fields = ['question__question', 'user_answer']


@admin.register(QCMResponse)
class QCMResponseAdmin(admin.ModelAdmin):
    list_display = ['exam_attempt', 'question', 'is_correct']
    list_filter = ['is_correct']
    search_fields = ['question__question', 'selected_options']


@admin.register(VraiFauxResponse)
class VraiFauxResponseAdmin(admin.ModelAdmin):
    list_display = ['exam_attempt', 'question', 'is_correct']
    list_filter = ['is_correct']
    search_fields = ['question__question']



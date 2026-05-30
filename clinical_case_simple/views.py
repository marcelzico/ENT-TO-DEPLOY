from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.views.generic import ListView, DetailView
from django.urls import reverse_lazy
from django.db import models
from django.db.models import Q
from django.contrib import messages
from .models import (Enoncé, QestionRéponse, QCM, VraiFaux, Illustraion, 
                ExamAttempt, QuestionResponse, QCMResponse, VraiFauxResponse)
from .forms import (
    EnoncéForm, QestionRéponseFormSet, QCMFormSet, 
    VraiFauxFormSet, IllustrationFormSet, 
    ExamAnswerForm, ExamFilterForm
)
from django.utils import timezone
from django.db import transaction
from django.core.paginator import Paginator
from utilisateur.decorators import non_student_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin



class EnoncéListView(LoginRequiredMixin, ListView):
    model = Enoncé
    template_name = 'clinical_case_simple/enonce_list.html'
    context_object_name = 'enonces'
    paginate_by = 10
    
    def get_queryset(self):
        queryset = Enoncé.objects.all()
        
        # Filter by level if provided
        niveau = self.request.GET.get('niveau')
        if niveau:
            queryset = queryset.filter(niveau_cible=niveau)
            
        # Filter by specialty if provided
        specialite = self.request.GET.get('specialite')
        if specialite:
            queryset = queryset.filter(specialté__icontains=specialite)
            
        # Filter by search term
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(anonce_du_sujet__icontains=search) |
                Q(specialté__icontains=search)
            )
            
        # For non-staff users, only show published enonces
        if not self.request.user.is_staff:
            queryset = queryset.filter(publié=True)
            
        return queryset.order_by('-crée_le')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['niveau_filter'] = self.request.GET.get('niveau', '')
        context['specialite_filter'] = self.request.GET.get('specialite', '')
        context['search_term'] = self.request.GET.get('search', '')
        context['LEVEL_CHOICES'] = Enoncé.LEVEL_CHOICES[1:]  # Exclude empty choice
        return context


class EnoncéDetailView(LoginRequiredMixin, DetailView):
    model = Enoncé
    template_name = 'clinical_case_simple/enonce_detail.html'
    context_object_name = 'enonce'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['questions_reponses'] = QestionRéponse.objects.filter(enoncé=self.object)
        context['qcms'] = QCM.objects.filter(enoncé=self.object)
        context['vrai_faux'] = VraiFaux.objects.filter(enoncé=self.object)
        context['illustrations'] = Illustraion.objects.filter(enoncé=self.object)
        return context

@non_student_required
@login_required
def enonce_create(request):
    """
    Handle creation of a new Enoncé with all related items in one form.
    Uses inline formsets for Questions/Réponses, QCM, Vrai/Faux, and Illustrations.
    """
    if request.method == 'POST':
        # 1. Create the main Enoncé form with POST data
        enonce_form = EnoncéForm(request.POST)
        
        if enonce_form.is_valid():
            # 2. Save the Enoncé instance (but don't commit to DB yet)
            enonce = enonce_form.save(commit=False)
            enonce.auteur = request.user  # Set the current user as author
            enonce.save()  # Now save to DB so we have a primary key
            
            # 3. Create formsets linked to the newly created Enoncé
            # Each formset handles multiple instances of related models
            qr_formset = QestionRéponseFormSet(
                request.POST, 
                instance=enonce,  # Link to the Enoncé
                prefix='qr'  # Unique prefix for form field names
            )
            
            qcm_formset = QCMFormSet(
                request.POST, 
                instance=enonce, 
                prefix='qcm'
            )
            
            vf_formset = VraiFauxFormSet(
                request.POST, 
                instance=enonce, 
                prefix='vf'
            )
            
            ill_formset = IllustrationFormSet(
                request.POST, 
                request.FILES,  # Handle file uploads for images
                instance=enonce, 
                prefix='ill'
            )
            
            # 4. Check if all formsets are valid
            formsets_are_valid = True
            
            if qr_formset.is_valid():
                qr_formset.save()
            else:
                formsets_are_valid = False
                # Collect errors for debugging
                for form in qr_formset:
                    if form.errors:
                        for field, errors in form.errors.items():
                            for error in errors:
                                messages.error(
                                    request, 
                                    f"Erreur Question/Réponse - {field}: {error}"
                                )
            
            if qcm_formset.is_valid():
                qcm_formset.save()
            else:
                formsets_are_valid = False
                for form in qcm_formset:
                    if form.errors:
                        for field, errors in form.errors.items():
                            for error in errors:
                                messages.error(
                                    request, 
                                    f"Erreur QCM - {field}: {error}"
                                )
            
            if vf_formset.is_valid():
                vf_formset.save()
            else:
                formsets_are_valid = False
                for form in vf_formset:
                    if form.errors:
                        for field, errors in form.errors.items():
                            for error in errors:
                                messages.error(
                                    request, 
                                    f"Erreur Vrai/Faux - {field}: {error}"
                                )
            
            if ill_formset.is_valid():
                ill_formset.save()
            else:
                formsets_are_valid = False
                for form in ill_formset:
                    if form.errors:
                        for field, errors in form.errors.items():
                            for error in errors:
                                messages.error(
                                    request, 
                                    f"Erreur Illustration - {field}: {error}"
                                )
            
            # 5. Provide feedback to user based on validation results
            if formsets_are_valid:
                messages.success(
                    request, 
                    "Le cas clinique a été créé avec succès avec tous ses éléments."
                )
                return redirect('clinical_case_simple:enonce_detail', pk=enonce.pk)
            else:
                # If formsets have errors, still save the Enoncé but warn user
                messages.warning(
                    request, 
                    "Le cas a été créé mais certains éléments contiennent des erreurs. "
                    "Vous pouvez les corriger en modifiant le cas."
                )
                return redirect('clinical_case_simple:enonce_update', pk=enonce.pk)
                
        else:
            # Main Enoncé form is invalid
            messages.error(
                request, 
                "Veuillez corriger les erreurs dans le formulaire principal."
            )
            # Continue to show the form with errors
    
    else:
        # GET request - show empty forms for creation
        enonce_form = EnoncéForm()
        
        # Create empty formsets (no instance yet since Enoncé doesn't exist)
        qr_formset = QestionRéponseFormSet(prefix='qr')
        qcm_formset = QCMFormSet(prefix='qcm')
        vf_formset = VraiFauxFormSet(prefix='vf')
        ill_formset = IllustrationFormSet(prefix='ill')
    
    # 6. Prepare context for template
    context = {
        'enonce_form': enonce_form,
        'qr_formset': qr_formset,
        'qcm_formset': qcm_formset,
        'vf_formset': vf_formset,
        'ill_formset': ill_formset,
        'title': 'Créer un nouveau cas clinique',
        'action': 'create',
    }
    
    # 7. Render the template with all forms
    return render(request, 'clinical_case_simple/enonce_complete_form.html', context)


@login_required
@non_student_required
def enonce_update(request, pk):
    """
    Handle updating an existing Enoncé with all related items.
    """
    # Get the existing Enoncé from database
    enonce = get_object_or_404(Enoncé, pk=pk)
    
    if request.method == 'POST':
        # 1. Update the main Enoncé form with POST data
        enonce_form = EnoncéForm(request.POST, instance=enonce)
        
        if enonce_form.is_valid():
            # 2. Save the updated Enoncé
            enonce = enonce_form.save()
            
            # 3. Update all formsets with the existing Enoncé instance
            qr_formset = QestionRéponseFormSet(
                request.POST, 
                instance=enonce, 
                prefix='qr'
            )
            qcm_formset = QCMFormSet(
                request.POST, 
                instance=enonce, 
                prefix='qcm'
            )
            vf_formset = VraiFauxFormSet(
                request.POST, 
                instance=enonce, 
                prefix='vf'
            )
            ill_formset = IllustrationFormSet(
                request.POST, 
                request.FILES, 
                instance=enonce, 
                prefix='ill'
            )
            
            # 4. Save all valid formsets
            formsets_are_valid = True
            
            try:
                if qr_formset.is_valid():
                    qr_formset.save()
                else:
                    formsets_are_valid = False
                    
                if qcm_formset.is_valid():
                    qcm_formset.save()
                else:
                    formsets_are_valid = False
                    
                if vf_formset.is_valid():
                    vf_formset.save()
                else:
                    formsets_are_valid = False
                    
                if ill_formset.is_valid():
                    ill_formset.save()
                else:
                    formsets_are_valid = False
                    
            except Exception as e:
                messages.error(
                    request, 
                    f"Une erreur s'est produite lors de l'enregistrement : {str(e)}"
                )
                formsets_are_valid = False
            
            # 5. Provide feedback
            if formsets_are_valid:
                messages.success(
                    request, 
                    "Le cas clinique a été mis à jour avec succès."
                )
            else:
                messages.warning(
                    request, 
                    "Le cas a été mis à jour mais certains éléments contiennent des erreurs. "
                    "Veuillez les corriger."
                )
            
            return redirect('clinical_case_simple:enonce_detail', pk=enonce.pk)
            
        else:
            # Main form has errors
            messages.error(
                request, 
                "Veuillez corriger les erreurs dans le formulaire principal."
            )
    
    else:
        # GET request - populate forms with existing data
        enonce_form = EnoncéForm(instance=enonce)
        
        # Initialize formsets with existing related objects
        qr_formset = QestionRéponseFormSet(instance=enonce, prefix='qr')
        qcm_formset = QCMFormSet(instance=enonce, prefix='qcm')
        vf_formset = VraiFauxFormSet(instance=enonce, prefix='vf')
        ill_formset = IllustrationFormSet(instance=enonce, prefix='ill')
    
    # 6. Prepare context
    context = {
        'enonce_form': enonce_form,
        'qr_formset': qr_formset,
        'qcm_formset': qcm_formset,
        'vf_formset': vf_formset,
        'ill_formset': ill_formset,
        'enonce': enonce,  # Pass the Enoncé instance for template
        'title': f'Modifier le cas clinique #{enonce.id}',
        'action': 'update',
    }
    
    # 7. Render template
    return render(request, 'clinical_case_simple/enonce_complete_form.html', context)


@login_required
@non_student_required
def enonce_delete(request, pk):
    enonce = get_object_or_404(Enoncé, pk=pk)
    
    if request.method == 'POST':
        enonce.delete()
        messages.success(request, "Le cas clinique a été supprimé avec succès.")
        return redirect('clinical_case_simple:enonce_list')
    
    return render(request, 'clinical_case_simple/enonce_confirm_delete.html', {'enonce': enonce})


class ExamListView(LoginRequiredMixin, ListView):
    """List all available exams for students"""
    model = Enoncé
    template_name = 'clinical_case_simple/exam_list.html'
    context_object_name = 'exams'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Enoncé.objects.filter(publié=True)
        
        # Apply filters
        niveau = self.request.GET.get('niveau')
        if niveau:
            queryset = queryset.filter(niveau_cible=niveau)
        
        specialite = self.request.GET.get('specialite')
        if specialite:
            queryset = queryset.filter(specialté__icontains=specialite)
        
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(anonce_du_sujet__icontains=search) |
                Q(specialté__icontains=search)
            )
        
        return queryset.order_by('-crée_le')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['filter_form'] = ExamFilterForm(self.request.GET)
        
        # Get user's exam statistics
        completed_attempts = ExamAttempt.objects.filter(
            student=self.request.user,
            is_completed=True
        )
        
        context['total_exams_taken'] = completed_attempts.count()
        context['average_score'] = completed_attempts.aggregate(
            avg=models.Avg('score_percentage')
        )['avg'] or 0
        
        # Get best scores per exam
        best_scores = {}
        for exam in context['exams']:
            best_attempt = completed_attempts.filter(
                enonce=exam
            ).order_by('-score_percentage').first()
            if best_attempt:
                best_scores[exam.id] = best_attempt.score_percentage
        
        context['best_scores'] = best_scores
        
        return context


class ExamHistoryView(LoginRequiredMixin, ListView):
    """View user's exam history"""
    model = ExamAttempt
    template_name = 'clinical_case_simple/exam_history.html'
    context_object_name = 'attempts'
    paginate_by = 10
    
    def get_queryset(self):
        return ExamAttempt.objects.filter(
            student=self.request.user,
            is_completed=True
        ).select_related('enonce').order_by('-completed_at')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Calculate overall statistics
        attempts = self.get_queryset()
        context['total_attempts'] = attempts.count()
        context['average_score'] = attempts.aggregate(
            avg=models.Avg('score_percentage')
        )['avg'] or 0
        
        context['best_score'] = attempts.aggregate(
            best=models.Max('score_percentage')
        )['best'] or 0
        
        # Group by specialty
        specialty_stats = {}
        for attempt in attempts:
            specialty = attempt.enonce.specialté or 'Non spécifié'
            if specialty not in specialty_stats:
                specialty_stats[specialty] = {'count': 0, 'total_score': 0}
            specialty_stats[specialty]['count'] += 1
            specialty_stats[specialty]['total_score'] += attempt.score_percentage
        
        context['specialty_stats'] = specialty_stats
        
        return context

 
@login_required
def examen_start(request, pk):
    """Start or resume an exam"""
    enonce = get_object_or_404(Enoncé, pk=pk)
    
    # Check if the enonce is published
    if not enonce.publié and not request.user.is_staff:
        messages.error(request, "Ce cas clinique n'est pas encore publié.")
        return redirect('clinical_case_simple:exam_list')
    
    # Check for existing incomplete attempt
    existing_attempt = ExamAttempt.objects.filter(
        student=request.user,
        enonce=enonce,
        is_completed=False
    ).first()
    
    if existing_attempt:
        # Resume existing exam
        messages.info(request, "Reprise de votre examen précédent.")
        return redirect('clinical_case_simple:examen_take', pk=pk)
    
    # Get questions
    questions_reponses = QestionRéponse.objects.filter(enoncé=enonce)
    qcms = QCM.objects.filter(enoncé=enonce)
    vrai_faux = VraiFaux.objects.filter(enoncé=enonce)
    illustrations = Illustraion.objects.filter(enoncé=enonce)
    
    context = {
        'enonce': enonce,
        'questions_reponses': questions_reponses,
        'qcms': qcms,
        'vrai_faux': vrai_faux,
        'illustrations': illustrations,
        'total_questions': questions_reponses.count() + qcms.count() + vrai_faux.count(),
    }
    
    return render(request, 'clinical_case_simple/examen_start.html', context)


@login_required
def examen_take(request, pk):
    """Take the exam - handles both new and resumed exams"""
    enonce = get_object_or_404(Enoncé, pk=pk)
    
    # Check if the enonce is published
    if not enonce.publié and not request.user.is_staff:
        messages.error(request, "Ce cas clinique n'est pas encore publié.")
        return redirect('clinical_case_simple:exam_list')
    
    # Get or create an incomplete attempt for this user and enonce
    attempt, created = ExamAttempt.objects.get_or_create(
        student=request.user,
        enonce=enonce,
        is_completed=False,
        defaults={
            'started_at': timezone.now()
        }
    )
    
    # If we found an existing completed attempt (shouldn't happen due to is_completed=False)
    if not created and attempt.is_completed:
        # Create a new attempt instead
        attempt = ExamAttempt.objects.create(
            student=request.user,
            enonce=enonce,
            is_completed=False,
            started_at=timezone.now()
        )
    
    # Get all questions
    questions_reponses = QestionRéponse.objects.filter(enoncé=enonce)
    qcms = QCM.objects.filter(enoncé=enonce)
    vrai_faux = VraiFaux.objects.filter(enoncé=enonce)
    illustrations = Illustraion.objects.filter(enoncé=enonce)
    
    # Load existing answers from database
    existing_qr_answers = {
        resp.question_id: resp.user_answer 
        for resp in attempt.qr_responses.select_related('question').all()
    }
    
    existing_qcm_answers = {
        resp.question_id: resp.selected_options 
        for resp in attempt.qcm_responses.select_related('question').all()
    }
    
    existing_vf_answers = {
        resp.question_id: resp.user_answer 
        for resp in attempt.vf_responses.select_related('question').all()
    }
    
    if request.method == 'POST':
        # Process the submitted answers
        with transaction.atomic():
            # Process Questions/Réponses
            for qr in questions_reponses:
                answer_key = f'qr_{qr.id}'
                user_answer = request.POST.get(answer_key, '').strip()
                
                # Simple string comparison for correctness
                is_correct = user_answer.lower() == (qr.réponse or '').lower().strip()
                
                QuestionResponse.objects.update_or_create(
                    exam_attempt=attempt,
                    question=qr,
                    defaults={
                        'user_answer': user_answer,
                        'is_correct': is_correct
                    }
                )
            
            # Process QCMs
            for qcm in qcms:
                answer_key = f'qcm_{qcm.id}'
                selected_options = request.POST.getlist(answer_key)
                selected_str = ','.join(sorted(selected_options))
                
                # Get correct answers
                correct_answers = []
                if qcm.réponse1:
                    correct_answers.append(qcm.réponse1.strip().upper())
                if qcm.réponse2:
                    correct_answers.append(qcm.réponse2.strip().upper())
                if qcm.réponse3:
                    correct_answers.append(qcm.réponse3.strip().upper())
                
                # Check if correct (all options match, order doesn't matter)
                selected_sorted = sorted([opt.upper() for opt in selected_options if opt])
                correct_sorted = sorted(correct_answers)
                is_correct = selected_sorted == correct_sorted
                
                QCMResponse.objects.update_or_create(
                    exam_attempt=attempt,
                    question=qcm,
                    defaults={
                        'selected_options': selected_str,
                        'is_correct': is_correct
                    }
                )
            
            # Process Vrai/Faux
            for vf in vrai_faux:
                answer_key = f'vf_{vf.id}'
                answer = request.POST.get(answer_key)
                
                if answer:
                    user_bool = answer.lower() == 'true'
                    is_correct = user_bool == vf.réponse
                    
                    VraiFauxResponse.objects.update_or_create(
                        exam_attempt=attempt,
                        question=vf,
                        defaults={
                            'user_answer': user_bool,
                            'is_correct': is_correct
                        }
                    )
            
            # Check if this is a final submission (not just saving progress)
            if 'submit_exam' in request.POST:
                # Calculate final statistics
                total_questions = questions_reponses.count() + qcms.count() + vrai_faux.count()
                correct_count = (
                    attempt.qr_responses.filter(is_correct=True).count() +
                    attempt.qcm_responses.filter(is_correct=True).count() +
                    attempt.vf_responses.filter(is_correct=True).count()
                )
                incorrect_count = (
                    attempt.qr_responses.filter(is_correct=False, user_answer__gt='').count() +
                    attempt.qcm_responses.filter(is_correct=False).exclude(selected_options='').count() +
                    attempt.vf_responses.filter(is_correct=False).count()
                )
                unanswered = total_questions - correct_count - incorrect_count
                
                attempt.is_completed = True
                attempt.completed_at = timezone.now()
                attempt.total_questions = total_questions
                attempt.correct_answers = correct_count
                attempt.incorrect_answers = incorrect_count
                attempt.unanswered = unanswered
                attempt.score_percentage = (correct_count / total_questions * 100) if total_questions > 0 else 0
                attempt.save()
                
                messages.success(request, f"Examen terminé! Score: {attempt.score_percentage:.1f}%")
                return redirect('clinical_case_simple:examen_results', pk=enonce.pk, attempt_id=attempt.id)
            else:
                # Just saving progress
                messages.info(request, "Votre progression a été sauvegardée.")
                return redirect('clinical_case_simple:examen_take', pk=enonce.pk)
    
    # Prepare the form with existing answers
    questions_data = {
        'qr': questions_reponses,
        'qcm': qcms,
        'vf': vrai_faux
    }
    
    # Create a simple form manually (not using Django Form for better control)
    context = {
        'enonce': enonce,
        'attempt': attempt,
        'questions_reponses': questions_reponses,
        'qcms': qcms,
        'vrai_faux': vrai_faux,
        'illustrations': illustrations,
        'existing_qr_answers': existing_qr_answers,
        'existing_qcm_answers': existing_qcm_answers,
        'existing_vf_answers': existing_vf_answers,
        'total_questions': questions_reponses.count() + qcms.count() + vrai_faux.count(),
        'total_answered': (
            len(existing_qr_answers) + 
            len([a for a in existing_qcm_answers.values() if a]) + 
            len(existing_vf_answers)
        ),
    }
    
    return render(request, 'clinical_case_simple/examen_take.html', context)


@login_required
def examen_results(request, pk, attempt_id):
    """Show detailed exam results"""
    enonce = get_object_or_404(Enoncé, pk=pk)
    attempt = get_object_or_404(ExamAttempt, pk=attempt_id, student=request.user)
    
    # Get all questions with answers
    all_questions = []
    
    # Questions/Réponses
    for qr in QestionRéponse.objects.filter(enoncé=enonce):
        response = attempt.qr_responses.filter(question=qr).first()
        all_questions.append({
            'type': 'qr',
            'question': qr,
            'user_answer': response.user_answer if response else '',
            'correct_answer': qr.réponse,
            'explanation': qr.explication,
            'is_correct': response.is_correct if response else False,
        })
    
    # QCMs
    for qcm in QCM.objects.filter(enoncé=enonce):
        response = attempt.qcm_responses.filter(question=qcm).first()
        
        correct_options = []
        if qcm.réponse1:
            correct_options.append(qcm.réponse1)
        if qcm.réponse2:
            correct_options.append(qcm.réponse2)
        if qcm.réponse3:
            correct_options.append(qcm.réponse3)
        
        all_questions.append({
            'type': 'qcm',
            'question': qcm,
            'user_answer': response.selected_options.split(',') if response and response.selected_options else [],
            'correct_answer': correct_options,
            'explanation': qcm.explication,
            'is_correct': response.is_correct if response else False,
            'options': [
                qcm.option1, qcm.option2, qcm.option3, qcm.option4, qcm.option5
            ],
        })
    
    # Vrai/Faux
    for vf in VraiFaux.objects.filter(enoncé=enonce):
        response = attempt.vf_responses.filter(question=vf).first()
        all_questions.append({
            'type': 'vf',
            'question': vf,
            'user_answer': 'Vrai' if (response and response.user_answer) else 'Faux' if response else 'Non répondu',
            'correct_answer': 'Vrai' if vf.réponse else 'Faux',
            'explanation': vf.explication,
            'is_correct': response.is_correct if response else False,
        })
    
    context = {
        'enonce': enonce,
        'attempt': attempt,
        'all_questions': all_questions,
    }
    
    return render(request, 'clinical_case_simple/exam_results.html', context)


@login_required
def examen_reset(request, pk):
    """Reset an exam attempt"""
    # Get incomplete attempt
    attempt = ExamAttempt.objects.filter(
        student=request.user,
        enonce_id=pk,
        is_completed=False
    ).first()
    
    if attempt:
        # Delete all responses
        attempt.qr_responses.all().delete()
        attempt.qcm_responses.all().delete()
        attempt.vf_responses.all().delete()
        attempt.delete()
        messages.success(request, "Votre progression a été réinitialisée.")
    else:
        messages.info(request, "Aucun examen en cours à réinitialiser.")
    
    if request.user.is_student:
        return redirect('clinical_case_simple:student_examen_start', pk=pk)
    else:
        return redirect('clinical_case_simple:examen_start', pk=pk)


from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db import models
from django.db.models import Sum, Count, Avg, Q
from django.views.decorators.http import require_http_methods
from django.http import JsonResponse
from datetime import date, timedelta
import json

from .models import (
    DiaryEntry, StructuredStudySession, ExternalStudySession, 
    ClinicalCase, ClinicalSkill
)
from .forms import (
    DiaryEntryForm, StructuredStudySessionForm, ExternalStudySessionForm,
    ClinicalCaseForm, ClinicalSkillForm
)
from lecon.models import Unite, Chapter
from django.urls import reverse
from student.models import StudentProfile


@login_required
def home(request):
    """Dashboard principal"""
    user = request.user
    
    thirty_days_ago = date.today() - timedelta(days=30)
    recent_entries = DiaryEntry.objects.filter(user=user, date__gte=thirty_days_ago).order_by('-date')[:10]
    
    total_entries = DiaryEntry.objects.filter(user=user).count()
    clinical_days = DiaryEntry.objects.filter(user=user, day_type__in=['clinical', 'mixed']).count()
    
    planned_structured = StructuredStudySession.objects.filter(user=user, status='planned').count()
    planned_external = ExternalStudySession.objects.filter(user=user, status='planned').count()
    total_planned = planned_structured + planned_external
    
    completed_structured = StructuredStudySession.objects.filter(user=user, status='completed').count()
    completed_external = ExternalStudySession.objects.filter(user=user, status='completed').count()
    total_completed = completed_structured + completed_external
    
    week_ago = date.today() - timedelta(days=7)
    weekly_study_time = StructuredStudySession.objects.filter(
        user=user, study_date__gte=week_ago, time_spent__isnull=False
    ).aggregate(total=Sum('time_spent'))['total'] or 0
    weekly_external_time = ExternalStudySession.objects.filter(
        user=user, study_date__gte=week_ago, time_spent__isnull=False
    ).aggregate(total=Sum('time_spent'))['total'] or 0
    
    top_subjects = StructuredStudySession.objects.filter(
        user=user
    ).values('unite__title').annotate(
        count=Count('id')
    ).order_by('-count')[:5]
    
    recent_skills = ClinicalSkill.objects.filter(user=user).order_by('-last_performed')[:5]
    streak = calculate_streak(user)
    
    context = {
        'recent_entries': recent_entries,
        'total_entries': total_entries,
        'clinical_days': clinical_days,
        'total_planned': total_planned,
        'total_completed': total_completed,
        'completion_rate': int((total_completed / total_planned * 100)) if total_planned > 0 else 0,
        'weekly_study_time': weekly_study_time + weekly_external_time,
        'top_subjects': top_subjects,
        'recent_skills': recent_skills,
        'streak': streak,
    }
    return render(request, 'journal/home.html', context)


def calculate_streak(user):
    """Calcule la série de jours consécutifs avec entrée"""
    today = date.today()
    entries = DiaryEntry.objects.filter(user=user, date__lte=today).order_by('-date')
    
    if not entries.exists():
        return 0
    
    streak = 0
    current_date = today
    
    for entry in entries:
        if entry.date == current_date:
            streak += 1
            current_date -= timedelta(days=1)
        else:
            break
    
    return streak


@login_required
def entry_create(request):
    """Créer une nouvelle entrée de journal (uniquement les infos de base)"""
    if request.method == 'POST':
        form = DiaryEntryForm(request.POST)
        
        if form.is_valid():
            # Vérifier si une entrée existe déjà pour cette date
            existing_entry = DiaryEntry.objects.filter(
                user=request.user, 
                date=form.cleaned_data['date']
            ).first()
            
            if existing_entry:
                messages.warning(
                    request, 
                    f"⚠️ Vous avez déjà une entrée pour le {existing_entry.date}. "
                    f"<a href='{reverse('journal:entry_detail', args=[existing_entry.date])}'>Cliquez ici pour la modifier</a>"
                )
                return redirect('journal:entry_detail', date=existing_entry.date)
            
            diary_entry = form.save(commit=False)
            diary_entry.user = request.user
            diary_entry.save()
            
            messages.success(
                request, 
                f'✅ Entrée de base créée pour le {diary_entry.date}. '
                f'Vous pouvez maintenant ajouter vos sessions d\'étude et cas cliniques.'
            )
            return redirect('journal:entry_detail', date=diary_entry.date)
        else:
            # Afficher les erreurs du formulaire
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'Erreur dans {field}: {error}')
    else:
        initial_date = request.GET.get('date', date.today())
        form = DiaryEntryForm(initial={'date': initial_date, 'day_type': 'mixed'})
    
    return render(request, 'journal/entry_form.html', {
        'form': form,
        'title': 'Nouvelle entrée journalière'
    })


@login_required
def entry_edit(request, date):
    """Modifier une entrée existante (infos de base uniquement)"""
    diary_entry = get_object_or_404(DiaryEntry, user=request.user, date=date)
    
    if request.method == 'POST':
        form = DiaryEntryForm(request.POST, instance=diary_entry)
        
        if form.is_valid():
            form.save()
            messages.success(request, f'✏️ Entrée du {diary_entry.date} modifiée avec succès!')
            return redirect('journal:entry_detail', date=diary_entry.date)
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'Erreur dans {field}: {error}')
    else:
        form = DiaryEntryForm(instance=diary_entry)
    
    return render(request, 'journal/entry_form.html', {
        'form': form,
        'entry': diary_entry,
        'title': f'Modifier l\'entrée du {date}'
    })



@login_required
def entry_detail(request, date):
    """Voir une entrée spécifique avec toutes ses relations"""
    diary_entry = get_object_or_404(DiaryEntry, user=request.user, date=date)
    
    structured_sessions = diary_entry.structured_sessions.all()
    external_sessions = diary_entry.external_sessions.all()
    clinical_cases = diary_entry.clinical_cases.all()
    
    # Récupérer les compétences récentes (limité à 4 pour l'affichage)
    recent_skills = ClinicalSkill.objects.filter(user=request.user).order_by('-last_performed')[:4]
    
    # Formulaires pour ajouter de nouvelles sessions
    structured_form = StructuredStudySessionForm(initial={
        'study_date': date,
        'session_type': 'both',
        'status': 'planned'
    })
    structured_form.fields['unite'].queryset = Unite.objects.filter(is_active=True)
    structured_form.fields['chapter'].queryset = Chapter.objects.none()
    
    external_form = ExternalStudySessionForm(initial={
        'study_date': date,
        'session_type': 'both',
        'status': 'planned'
    })
    
    case_form = ClinicalCaseForm()
    
    # Statistiques d'étude
    study_stats = {
        'structured_planned': structured_sessions.filter(status='planned').count(),
        'structured_completed': structured_sessions.filter(status='completed').count(),
        'external_planned': external_sessions.filter(status='planned').count(),
        'external_completed': external_sessions.filter(status='completed').count(),
        'total_time': sum(s.time_spent or 0 for s in structured_sessions) + 
                     sum(e.time_spent or 0 for e in external_sessions),
    }
    
    context = {
        'entry': diary_entry,
        'structured_sessions': structured_sessions,
        'external_sessions': external_sessions,
        'clinical_cases': clinical_cases,
        'recent_skills': recent_skills,  # Add this
        'study_stats': study_stats,
        'structured_form': structured_form,
        'external_form': external_form,
        'case_form': case_form,
    }
    return render(request, 'journal/entry_detail.html', context)


@login_required
def entry_delete(request, date):
    """Supprimer une entrée"""
    diary_entry = get_object_or_404(DiaryEntry, user=request.user, date=date)
    
    if request.method == 'POST':
        diary_entry.delete()
        messages.success(request, f'🗑️ Entrée du {date} supprimée avec succès!')
        return redirect('journal:home')
    
    return render(request, 'journal/entry_confirm_delete.html', {'entry': diary_entry})


# ==================== SESSIONS D'ÉTUDE STRUCTURÉES ====================


@login_required
def structured_session_edit(request, pk):
    """Modifier une session d'étude structurée"""
    session = get_object_or_404(StructuredStudySession, pk=pk, user=request.user)
    diary_date = session.diary_entry.date
    
    if request.method == 'POST':
        form = StructuredStudySessionForm(request.POST, instance=session)
        
        if form.is_valid():
            form.save()
            messages.success(request, '✅ Session modifiée avec succès!')
            return redirect('journal:entry_detail', date=diary_date)
        else:
            messages.error(request, 'Veuillez corriger les erreurs ci-dessous.')
    else:
        form = StructuredStudySessionForm(instance=session)
    
    return render(request, 'journal/session_form.html', {
        'form': form,
        'session': session,
        'title': 'Modifier la session d\'étude',
        'type': 'structured'
    })


@login_required
def structured_session_delete(request, pk):
    """Supprimer une session d'étude structurée"""
    session = get_object_or_404(StructuredStudySession, pk=pk, user=request.user)
    diary_date = session.diary_entry.date
    
    if request.method == 'POST':
        session.delete()
        messages.success(request, '🗑️ Session supprimée avec succès!')
        return redirect('journal:entry_detail', date=diary_date)
    
    return render(request, 'journal/session_confirm_delete.html', {
        'session': session,
        'type': 'structured'
    })


# ==================== SESSIONS D'ÉTUDE EXTERNES ====================


@login_required
def external_session_edit(request, pk):
    """Modifier une session d'étude externe"""
    session = get_object_or_404(ExternalStudySession, pk=pk, user=request.user)
    diary_date = session.diary_entry.date
    
    if request.method == 'POST':
        form = ExternalStudySessionForm(request.POST, instance=session)
        
        if form.is_valid():
            form.save()
            messages.success(request, '✅ Session modifiée avec succès!')
            return redirect('journal:entry_detail', date=diary_date)
        else:
            messages.error(request, 'Veuillez corriger les erreurs ci-dessous.')
    else:
        form = ExternalStudySessionForm(instance=session)
    
    return render(request, 'journal/session_form.html', {
        'form': form,
        'session': session,
        'title': 'Modifier la session externe',
        'type': 'external'
    })


@login_required
def external_session_delete(request, pk):
    """Supprimer une session d'étude externe"""
    session = get_object_or_404(ExternalStudySession, pk=pk, user=request.user)
    diary_date = session.diary_entry.date
    
    if request.method == 'POST':
        session.delete()
        messages.success(request, '🗑️ Session supprimée avec succès!')
        return redirect('journal:entry_detail', date=diary_date)
    
    return render(request, 'journal/session_confirm_delete.html', {
        'session': session,
        'type': 'external'
    })


# ==================== CAS CLINIQUES ====================


@login_required
def clinical_case_edit(request, pk):
    """Modifier un cas clinique"""
    case = get_object_or_404(ClinicalCase, pk=pk, diary_entry__user=request.user)
    diary_date = case.diary_entry.date
    
    if request.method == 'POST':
        form = ClinicalCaseForm(request.POST, instance=case)
        
        if form.is_valid():
            form.save()
            messages.success(request, '✅ Cas clinique modifié avec succès!')
            return redirect('journal:entry_detail', date=diary_date)
        else:
            messages.error(request, 'Veuillez corriger les erreurs ci-dessous.')
    else:
        form = ClinicalCaseForm(instance=case)
    
    return render(request, 'journal/case_form.html', {
        'form': form,
        'case': case,
        'title': 'Modifier le cas clinique'
    })


@login_required
def clinical_case_delete(request, pk):
    """Supprimer un cas clinique"""
    case = get_object_or_404(ClinicalCase, pk=pk, diary_entry__user=request.user)
    diary_date = case.diary_entry.date
    
    if request.method == 'POST':
        case.delete()
        messages.success(request, '🗑️ Cas clinique supprimé avec succès!')
        return redirect('journal:entry_detail', date=diary_date)
    
    return render(request, 'journal/case_confirm_delete.html', {'case': case})


def update_clinical_skills_from_case(user, case, diary_entry):
    """Met à jour les compétences cliniques à partir d'un cas"""
    skills_keywords = {
        'Interrogatoire médical': ['interrogatoire', 'anamnèse', 'histoire'],
        'Examen physique': ['examen physique', 'palpation', 'auscultation'],
        'Diagnostic différentiel': ['diagnostic différentiel', 'dd'],
        'Plan de traitement': ['traitement', 'prescription', 'thérapeutique'],
    }
    
    case_text = f"{case.history} {case.physical_findings} {case.differential_diagnosis} {case.treatment}".lower()
    
    for skill_name, keywords in skills_keywords.items():
        if any(keyword in case_text for keyword in keywords):
            skill, created = ClinicalSkill.objects.get_or_create(
                user=user,
                skill_name=skill_name,
                defaults={'category': get_skill_category(skill_name)}
            )
            skill.times_performed += 1
            skill.last_performed = diary_entry.date
            skill.last_entry = diary_entry
            skill.save()


def get_skill_category(skill_name):
    """Détermine la catégorie d'une compétence"""
    categories = {
        'Interrogatoire médical': 'histoire',
        'Examen physique': 'examen_physique',
        'Diagnostic différentiel': 'histoire',
        'Plan de traitement': 'management',
    }
    return categories.get(skill_name, 'procedure')


# ==================== VUES SUPPLÉMENTAIRES ====================

@login_required
def study_dashboard(request):
    """Tableau de bord d'étude avec toutes les sessions"""
    user = request.user
    
    status_filter = request.GET.get('status', '')
    type_filter = request.GET.get('type', '')
    
    structured = StructuredStudySession.objects.filter(user=user)
    if status_filter:
        structured = structured.filter(status=status_filter)
    
    external = ExternalStudySession.objects.filter(user=user)
    if status_filter:
        external = external.filter(status=status_filter)
    
    stats = {
        'planned': structured.filter(status='planned').count() + external.filter(status='planned').count(),
        'in_progress': structured.filter(status='in_progress').count() + external.filter(status='in_progress').count(),
        'completed': structured.filter(status='completed').count() + external.filter(status='completed').count(),
        'cancelled': structured.filter(status='cancelled').count() + external.filter(status='cancelled').count(),
        'total_time': (structured.aggregate(total=Sum('time_spent'))['total'] or 0) +
                      (external.aggregate(total=Sum('time_spent'))['total'] or 0),
    }
    
    subject_progress = structured.values('unite__title').annotate(
        total=Count('id'),
        completed=Count('id', filter=Q(status='completed')),
        avg_understanding=Avg('understanding_level')
    )
    
    context = {
        'structured_sessions': structured.order_by('-planned_date', '-study_date')[:20],
        'external_sessions': external.order_by('-planned_date', '-study_date')[:20],
        'stats': stats,
        'subject_progress': subject_progress,
        'status_filter': status_filter,
    }
    return render(request, 'journal/study_dashboard.html', context)


@login_required
def clinical_timeline(request):
    """Ligne de temps clinique"""
    user = request.user
    
    days = request.GET.get('days', 90)
    try:
        days = int(days)
    except:
        days = 90
    
    start_date = date.today() - timedelta(days=days)
    
    clinical_entries = DiaryEntry.objects.filter(
        user=user,
        day_type__in=['clinical', 'mixed'],
        date__gte=start_date
    ).order_by('-date')
    
    clinical_cases = ClinicalCase.objects.filter(
        diary_entry__user=user,
        diary_entry__date__gte=start_date
    ).select_related('diary_entry').order_by('-created_at')
    
    total_cases = clinical_cases.count()
    cases_by_complexity = clinical_cases.values('complexity').annotate(count=Count('id'))
    
    skills_developed = ClinicalSkill.objects.filter(
        user=user,
        last_performed__gte=start_date
    ).order_by('-last_performed')
    
    context = {
        'clinical_entries': clinical_entries,
        'clinical_cases': clinical_cases,
        'total_cases': total_cases,
        'cases_by_complexity': cases_by_complexity,
        'skills_developed': skills_developed,
        'days': days,
    }
    return render(request, 'journal/clinical_timeline.html', context)


@login_required
def calendar_view(request):
    """Vue calendrier avec distinction jours avec/sans entrée"""
    user = request.user
    
    # Récupérer toutes les entrées de l'utilisateur
    entries = DiaryEntry.objects.filter(user=user)
    entry_dates = {entry.date: entry for entry in entries}
    
    # Date actuelle
    current_date_str = request.GET.get('date', date.today().isoformat())
    current_date = date.fromisoformat(current_date_str)
    
    # Calculer les jours du mois (lundi = premier jour)
    import calendar as cal
    cal_obj = cal.Calendar(firstweekday=0)
    month_days = cal_obj.monthdayscalendar(current_date.year, current_date.month)
    
    # Créer une structure de données enrichie pour chaque jour
    calendar_data = []
    for week in month_days:
        week_data = []
        for day in week:
            if day == 0:
                week_data.append(None)
            else:
                cell_date = date(current_date.year, current_date.month, day)
                entry = entry_dates.get(cell_date)
                week_data.append({
                    'day': day,
                    'date': cell_date,
                    'entry': entry,
                    'has_entry': entry is not None,
                    'is_today': cell_date == date.today(),
                    'is_past': cell_date < date.today(),
                    'is_future': cell_date > date.today(),
                    'day_type': entry.day_type if entry else None,
                    'mood': entry.evening_mood if entry else None,
                })
        calendar_data.append(week_data)
    
    # Statistiques du mois
    month_entries = entries.filter(date__year=current_date.year, date__month=current_date.month)
    month_stats = {
        'total': month_entries.count(),
        'clinical': month_entries.filter(day_type__in=['clinical', 'mixed']).count(),
        'study': month_entries.filter(day_type__in=['study', 'mixed']).count(),
        'avg_mood': month_entries.aggregate(Avg('evening_mood'))['evening_mood__avg'] or 0,
    }
    
    # Mois précédent/suivant
    if current_date.month == 1:
        prev_month = date(current_date.year - 1, 12, 1)
    else:
        prev_month = date(current_date.year, current_date.month - 1, 1)
    
    if current_date.month == 12:
        next_month = date(current_date.year + 1, 1, 1)
    else:
        next_month = date(current_date.year, current_date.month + 1, 1)
    
    context = {
        'calendar_data': calendar_data,
        'current_date': current_date,
        'month_stats': month_stats,
        'prev_month': prev_month,
        'next_month': next_month,
    }
    return render(request, 'journal/calendar.html', context)


# ==================== AJAX ENDPOINTS ====================

@login_required
@require_http_methods(["GET"])
def ajax_get_chapters(request):
    """Récupère les chapitres d'une unité"""
    unite_id = request.GET.get('unite_id')
    if unite_id:
        chapters = Chapter.objects.filter(ue_id=unite_id, is_active=True).values('id', 'title')
        return JsonResponse({'chapters': list(chapters)})
    return JsonResponse({'chapters': []})


@login_required
@require_http_methods(["POST"])
def ajax_update_session_status(request):
    """Met à jour le statut d'une session d'étude"""
    data = json.loads(request.body)
    session_id = data.get('session_id')
    session_type = data.get('session_type')
    new_status = data.get('status')
    
    try:
        if session_type == 'structured':
            session = StructuredStudySession.objects.get(id=session_id, user=request.user)
        else:
            session = ExternalStudySession.objects.get(id=session_id, user=request.user)
        
        session.status = new_status
        session.save()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@login_required
def entry_detail(request, date):
    """Voir une entrée spécifique avec toutes ses relations"""
    diary_entry = get_object_or_404(DiaryEntry, user=request.user, date=date)
    
    structured_sessions = diary_entry.structured_sessions.all()
    external_sessions = diary_entry.external_sessions.all()
    clinical_cases = diary_entry.clinical_cases.all()
    
    # Créer des formulaires vides pour les modals
    structured_form = StructuredStudySessionForm(initial={
        'study_date': date,
        'session_type': 'both',
        'status': 'planned'
    })
    user = request.user
    student = StudentProfile.objects.get(user=user)
    structured_form.fields['unite'].queryset = Unite.objects.filter(level=student.level)
    structured_form.fields['chapter'].queryset = Chapter.objects.none()
    
    external_form = ExternalStudySessionForm(initial={
        'study_date': date,
        'session_type': 'both',
        'status': 'planned'
    })
    
    case_form = ClinicalCaseForm()
    
    # Statistiques d'étude
    study_stats = {
        'structured_planned': structured_sessions.filter(status='planned').count(),
        'structured_completed': structured_sessions.filter(status='completed').count(),
        'external_planned': external_sessions.filter(status='planned').count(),
        'external_completed': external_sessions.filter(status='completed').count(),
        'total_time': sum(s.time_spent or 0 for s in structured_sessions) + 
                     sum(e.time_spent or 0 for e in external_sessions),
    }
    
    context = {
        'entry': diary_entry,
        'structured_sessions': structured_sessions,
        'external_sessions': external_sessions,
        'clinical_cases': clinical_cases,
        'study_stats': study_stats,
        'structured_form': structured_form,
        'external_form': external_form,
        'case_form': case_form,
    }
    return render(request, 'journal/entry_detail.html', context)


@login_required
def structured_session_create(request, date):
    """Ajouter une session d'étude structurée"""
    diary_entry = get_object_or_404(DiaryEntry, user=request.user, date=date)
    
    if request.method == 'POST':
        form = StructuredStudySessionForm(request.POST)
        
        if form.is_valid():
            # Vérifier les doublons
            chapter = form.cleaned_data.get('chapter')
            study_date = form.cleaned_data.get('study_date')
            
            existing = StructuredStudySession.objects.filter(
                user=request.user,
                chapter=chapter,
                study_date=study_date
            ).first()
            
            if existing:
                messages.warning(
                    request, 
                    f"⚠️ Vous avez déjà une session pour le chapitre '{chapter.title}' le {study_date}. "
                    f"Modifiez-la directement depuis la liste."
                )
            else:
                session = form.save(commit=False)
                session.user = request.user
                session.diary_entry = diary_entry
                session.save()
                messages.success(request, f'✅ Session d\'étude structurée ajoutée avec succès!')
        else:
            # Afficher les erreurs du formulaire
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'Erreur dans le champ {field}: {error}')
    
    return redirect('journal:entry_detail', date=date)


@login_required
def external_session_create(request, date):
    """Ajouter une session d'étude externe"""
    diary_entry = get_object_or_404(DiaryEntry, user=request.user, date=date)
    
    if request.method == 'POST':
        form = ExternalStudySessionForm(request.POST)
        
        if form.is_valid():
            # Vérifier les doublons
            subject = form.cleaned_data.get('subject')
            topic = form.cleaned_data.get('topic')
            study_date = form.cleaned_data.get('study_date')
            
            existing = ExternalStudySession.objects.filter(
                user=request.user,
                subject=subject,
                topic=topic,
                study_date=study_date
            ).first()
            
            if existing:
                messages.warning(
                    request, 
                    f"⚠️ Vous avez déjà une session pour '{subject}: {topic}' le {study_date}. "
                    f"Modifiez-la directement depuis la liste."
                )
            else:
                session = form.save(commit=False)
                session.user = request.user
                session.diary_entry = diary_entry
                session.save()
                messages.success(request, f'✅ Session d\'étude externe ajoutée avec succès!')
        else:
            # Afficher les erreurs du formulaire
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'Erreur dans le champ {field}: {error}')
    
    return redirect('journal:entry_detail', date=date)


@login_required
def clinical_case_create(request, date):
    """Ajouter un cas clinique"""
    diary_entry = get_object_or_404(DiaryEntry, user=request.user, date=date)
    
    if request.method == 'POST':
        form = ClinicalCaseForm(request.POST)
        
        if form.is_valid():
            case = form.save(commit=False)
            case.diary_entry = diary_entry
            case.save()
            
            # Mettre à jour les compétences cliniques
            update_clinical_skills_from_case(request.user, case, diary_entry)
            
            messages.success(request, f'✅ Cas clinique ajouté avec succès!')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'Erreur dans le champ {field}: {error}')
    
    return redirect('journal:entry_detail', date=date)


# Add these views to your views.py

# ==================== COMPÉTENCES CLINIQUES ====================

@login_required
def clinical_skill_create(request):
    """Créer une nouvelle compétence clinique"""
    if request.method == 'POST':
        form = ClinicalSkillForm(request.POST)
        if form.is_valid():
            # Vérifier les doublons
            skill_name = form.cleaned_data['skill_name']
            category = form.cleaned_data['category']
            
            existing = ClinicalSkill.objects.filter(
                user=request.user,
                skill_name=skill_name,
                category=category
            ).first()
            
            if existing:
                messages.warning(
                    request,
                    f"⚠️ Vous avez déjà une compétence '{skill_name}' dans cette catégorie. "
                    f"Modifiez-la directement depuis la liste."
                )
                return redirect('journal:clinical_skill_list')
            
            skill = form.save(commit=False)
            skill.user = request.user
            skill.save()
            
            messages.success(request, f'✅ Compétence "{skill.skill_name}" ajoutée avec succès!')
            return redirect('journal:clinical_skill_list')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'Erreur dans {field}: {error}')
    else:
        form = ClinicalSkillForm()
    
    return render(request, 'journal/skill_form.html', {
        'form': form,
        'title': 'Ajouter une compétence clinique'
    })


@login_required
def clinical_skill_edit(request, pk):
    """Modifier une compétence clinique"""
    skill = get_object_or_404(ClinicalSkill, pk=pk, user=request.user)
    
    if request.method == 'POST':
        form = ClinicalSkillForm(request.POST, instance=skill)
        if form.is_valid():
            form.save()
            messages.success(request, f'✏️ Compétence "{skill.skill_name}" modifiée avec succès!')
            return redirect('journal:clinical_skill_list')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'Erreur dans {field}: {error}')
    else:
        form = ClinicalSkillForm(instance=skill)
     
    return render(request, 'journal/skill_form.html', {
        'form': form,
        'skill': skill,
        'title': f'Modifier la compétence: {skill.skill_name}'
    })


@login_required
def clinical_skill_delete(request, pk):
    """Supprimer une compétence clinique"""
    skill = get_object_or_404(ClinicalSkill, pk=pk, user=request.user)
    
    if request.method == 'POST':
        skill_name = skill.skill_name
        skill.delete()
        messages.success(request, f'🗑️ Compétence "{skill_name}" supprimée avec succès!')
        return redirect('journal:clinical_skill_list')
    
    return render(request, 'journal/skill_confirm_delete.html', {'skill': skill})


@login_required
def clinical_skill_increment(request, pk):
    """Incrémenter le compteur d'une compétence (AJAX)"""
    if request.method == 'POST':
        skill = get_object_or_404(ClinicalSkill, pk=pk, user=request.user)
        skill.times_performed += 1
        skill.last_performed = date.today()
        skill.save()
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'times_performed': skill.times_performed,
                'last_performed': skill.last_performed.strftime('%d/%m/%Y')
            })
        
        messages.success(request, f'✅ Pratique de "{skill.skill_name}" enregistrée!')
        return redirect('journal:clinical_skill_list')
    
    return redirect('journal:clinical_skill_list')


@login_required
def ajax_get_skill_stats(request):
    """Récupère les statistiques des compétences pour le dashboard (AJAX)"""
    user = request.user
    
    skills = ClinicalSkill.objects.filter(user=user)
    
    stats = {
        'total_skills': skills.count(),
        'by_category': {},
        'level_distribution': {},
        'recent_practices': []
    }
    
    # Statistiques par catégorie
    for category, label in ClinicalSkill.SKILL_CATEGORIES:
        count = skills.filter(category=category).count()
        if count > 0:
            stats['by_category'][label] = count
    
    # Distribution des niveaux
    for level, label in ClinicalSkill.ENTRUSTABILITY_LEVELS:
        count = skills.filter(entrustability_level=level).count()
        if count > 0:
            stats['level_distribution'][label] = count
    
    # Pratiques récentes
    recent = skills.exclude(last_performed__isnull=True).order_by('-last_performed')[:5]
    for skill in recent:
        stats['recent_practices'].append({
            'name': skill.skill_name,
            'date': skill.last_performed.strftime('%d/%m/%Y'),
            'times': skill.times_performed
        })
    
    return JsonResponse(stats)


@login_required
def clinical_skill_list(request):
    """Liste toutes les compétences cliniques de l'utilisateur"""
    skills = ClinicalSkill.objects.filter(user=request.user).order_by('category', 'skill_name')
    
    # Statistiques par catégorie
    stats_by_category = []
    for category, label in ClinicalSkill.SKILL_CATEGORIES:
        cat_skills = skills.filter(category=category)
        if cat_skills.exists():
            stats_by_category.append({
                'category': category,
                'get_category_display': label,
                'count': cat_skills.count(),
                'avg_level': cat_skills.aggregate(Avg('entrustability_level'))['entrustability_level__avg'] or 0,
                'total_performed': cat_skills.aggregate(Sum('times_performed'))['times_performed__sum'] or 0,
            })
    
    # Statistiques globales
    total_practices = skills.aggregate(Sum('times_performed'))['times_performed__sum'] or 0
    mastered_count = skills.filter(entrustability_level__gte=4).count()
    
    # Pratiques récentes (30 jours)
    thirty_days_ago = date.today() - timedelta(days=30)
    recent_practices_count = skills.filter(last_performed__gte=thirty_days_ago).count()
    
    context = {
        'skills': skills,
        'stats_by_category': stats_by_category,
        'total_practices': total_practices,
        'mastered_count': mastered_count,
        'recent_practices_count': recent_practices_count,
    }
    return render(request, 'journal/skill_list.html', context)


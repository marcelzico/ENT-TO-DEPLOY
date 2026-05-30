# feedback/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Count, Q, Avg
from django.utils import timezone
from datetime import timedelta
from .models import Feedback, FeedbackType, FeedbackResponse
from .forms import FeedbackForm, FeedbackResponseForm, FeedbackFilterForm
import json
from django.core.paginator import Paginator
from django.http import HttpResponse
import csv
from django.core import serializers
from decimal import Decimal


def is_admin(user):
    """Vérifie si l'utilisateur est admin"""
    return user.is_authenticated and user.is_staff

def submit_feedback(request):
    """Page d'envoi de feedback"""
    if request.method == 'POST':
        form = FeedbackForm(request.POST, request.FILES)
        if form.is_valid():
            feedback = form.save(commit=False)
            
            # Si l'utilisateur est connecté
            if request.user.is_authenticated:
                feedback.user = request.user
                feedback.user_name = request.user.get_full_name() or request.user.username
                feedback.user_email = request.user.email
            
            # Capturer les métadonnées
            if request.META.get('HTTP_REFERER'):
                feedback.page_url = request.META.get('HTTP_REFERER')
            feedback.user_agent = request.META.get('HTTP_USER_AGENT')
            
            # Obtenir l'adresse IP
            x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
            if x_forwarded_for:
                feedback.ip_address = x_forwarded_for.split(',')[0]
            else:
                feedback.ip_address = request.META.get('REMOTE_ADDR')
            
            feedback.save()
            messages.success(request, "Merci pour votre feedback ! Il a bien été enregistré.")
            return redirect('feedback:feedback_success')
    else:
        # Pré-remplir avec les infos de l'utilisateur connecté
        initial_data = {}
        if request.user.is_authenticated:
            initial_data = {
                'user_name': request.user.get_full_name() or request.user.username,
                'user_email': request.user.email,
            }
        form = FeedbackForm(initial=initial_data)
    
    feedback_types = FeedbackType.objects.all()
    context = {
        'form': form,
        'feedback_types': feedback_types,
    }
    return render(request, 'feedback/submit_feedback.html', context)

def feedback_success(request):
    """Page de confirmation"""
    return render(request, 'feedback/success.html')

@login_required
@user_passes_test(is_admin)
def feedback_detail(request, pk):
    """Détail d'un feedback avec possibilité de répondre"""
    feedback = get_object_or_404(Feedback, pk=pk)
    
    if request.method == 'POST':
        form = FeedbackResponseForm(request.POST)
        if form.is_valid():
            response = form.save(commit=False)
            response.feedback = feedback
            response.admin_user = request.user
            response.save()
            
            # Mettre à jour le statut si nécessaire
            if 'mark_resolved' in request.POST:
                feedback.status = 'resolved'
                feedback.save()
            elif 'mark_in_progress' in request.POST:
                feedback.status = 'in_progress'
                feedback.save()
            
            messages.success(request, "Réponse ajoutée avec succès !")
            return redirect('feedback:feedback_detail', pk=pk)
    else:
        form = FeedbackResponseForm()
    
    context = {
        'feedback': feedback,
        'form': form,
    }
    return render(request, 'feedback/detail.html', context)

@login_required
@user_passes_test(is_admin)
def update_feedback_status(request, pk):
    """Mettre à jour le statut d'un feedback"""
    if request.method == 'POST':
        feedback = get_object_or_404(Feedback, pk=pk)
        new_status = request.POST.get('status')
        if new_status in dict(Feedback.STATUS_CHOICES):
            feedback.status = new_status
            feedback.save()
            messages.success(request, "Statut mis à jour avec succès !")
    return redirect('feedback:feedback_detail', pk=pk)


@login_required
@user_passes_test(is_admin)
def feedback_list(request):
    """Liste paginée des feedbacks"""
    feedbacks = Feedback.objects.all()
    
    # Recherche et filtres
    q = request.GET.get('q', '')
    if q:
        feedbacks = feedbacks.filter(
            Q(title__icontains=q) |
            Q(description__icontains=q) |
            Q(user_name__icontains=q) |
            Q(user_email__icontains=q)
        )
    
    feedback_type = request.GET.get('type')
    if feedback_type:
        feedbacks = feedbacks.filter(feedback_type_id=feedback_type)
    
    status = request.GET.get('status')
    if status:
        feedbacks = feedbacks.filter(status=status)
    
    role = request.GET.get('role')
    if role:
        feedbacks = feedbacks.filter(user_role=role)
    
    # Pagination
    paginator = Paginator(feedbacks, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'feedbacks': page_obj,
        'page_obj': page_obj,
        'feedback_types': FeedbackType.objects.all(),
        'status_choices': Feedback.STATUS_CHOICES,
    }
    return render(request, 'feedback/feedback_list.html', context)

@login_required
@user_passes_test(is_admin)
def delete_feedback(request, pk):
    """Supprimer un feedback"""
    if request.method == 'POST':
        feedback = get_object_or_404(Feedback, pk=pk)
        feedback.delete()
        messages.success(request, "Feedback supprimé avec succès !")
    return redirect('feedback:feedback_list')

@login_required
@user_passes_test(is_admin)
def export_feedbacks(request):
    """Exporter les feedbacks"""
    if request.method == 'POST':
        format_type = request.POST.get('format', 'csv')
        date_from = request.POST.get('date_from')
        date_to = request.POST.get('date_to')
        feedback_type = request.POST.get('type')
        status = request.POST.get('status')
        include_responses = request.POST.get('include_responses') == 'on'
        include_metadata = request.POST.get('include_metadata') == 'on'
        
        # Filtrer les feedbacks
        feedbacks = Feedback.objects.all()
        
        if date_from:
            feedbacks = feedbacks.filter(created_at__date__gte=date_from)
        if date_to:
            feedbacks = feedbacks.filter(created_at__date__lte=date_to)
        if feedback_type:
            feedbacks = feedbacks.filter(feedback_type_id=feedback_type)
        if status:
            feedbacks = feedbacks.filter(status=status)
        
        if format_type == 'csv':
            response = HttpResponse(content_type='text/csv')
            response['Content-Disposition'] = 'attachment; filename="feedbacks.csv"'
            
            writer = csv.writer(response)
            writer.writerow(['ID', 'Titre', 'Description', 'Auteur', 'Email', 'Rôle', 
                           'Type', 'Statut', 'Date création', 'Image', 'Réponses'])
            
            for feedback in feedbacks:
                responses_text = "\n".join([r.response_text for r in feedback.responses.all()]) if include_responses else ""
                writer.writerow([
                    feedback.id, feedback.title, feedback.description,
                    feedback.user_name, feedback.user_email, feedback.get_user_role_display(),
                    feedback.feedback_type_display, feedback.get_status_display(),
                    feedback.created_at.strftime('%d/%m/%Y %H:%M'),
                    'Oui' if feedback.image else 'Non',
                    responses_text
                ])
            
            return response
        
        elif format_type == 'json':
            data = []
            for feedback in feedbacks:
                feedback_data = {
                    'id': feedback.id,
                    'title': feedback.title,
                    'description': feedback.description,
                    'user_name': feedback.user_name,
                    'user_email': feedback.user_email,
                    'user_role': feedback.user_role,
                    'type': feedback.feedback_type_display,
                    'status': feedback.get_status_display(),
                    'created_at': feedback.created_at.isoformat(),
                    'has_image': bool(feedback.image),
                }
                if include_responses:
                    feedback_data['responses'] = [
                        {'text': r.response_text, 'date': r.created_at.isoformat()}
                        for r in feedback.responses.all()
                    ]
                if include_metadata:
                    feedback_data['metadata'] = {
                        'page_url': feedback.page_url,
                        'ip_address': feedback.ip_address,
                        'user_agent': feedback.user_agent,
                    }
                data.append(feedback_data)
            
            response = HttpResponse(json.dumps(data, indent=2, ensure_ascii=False), 
                                  content_type='application/json')
            response['Content-Disposition'] = 'attachment; filename="feedbacks.json"'
            return response
    
    return redirect('feedback:feedback_list')

def send_confirmation_email(feedback):
    """Envoyer un email de confirmation"""
    from django.core.mail import send_mail
    from django.template.loader import render_to_string
    from django.utils.html import strip_tags
    
    subject = f"Confirmation de votre feedback - SMS #{feedback.id}"
    html_message = render_to_string('feedback/email_template.html', {
        'feedback': feedback,
        'tracking_url': 'https://votre-site.com/feedback/track/' + str(feedback.id),
    })
    plain_message = strip_tags(html_message)
    
    send_mail(
        subject,
        plain_message,
        'noreply@etablissement.com',
        [feedback.user_email],
        html_message=html_message,
        fail_silently=True,
    )







class DecimalEncoder(json.JSONEncoder):
    """Encodage personnalisé pour les Decimal"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)

@login_required
@user_passes_test(is_admin)
def feedback_analytics(request):
    """Page analytique des feedbacks"""
    feedbacks = Feedback.objects.all()
    
    # Filtrage
    filter_form = FeedbackFilterForm(request.GET)
    if filter_form.is_valid():
        cleaned_data = filter_form.cleaned_data
        if cleaned_data.get('feedback_type'):
            feedbacks = feedbacks.filter(feedback_type=cleaned_data['feedback_type'])
        if cleaned_data.get('user_role'):
            feedbacks = feedbacks.filter(user_role=cleaned_data['user_role'])
        if cleaned_data.get('status'):
            feedbacks = feedbacks.filter(status=cleaned_data['status'])
        if cleaned_data.get('date_from'):
            feedbacks = feedbacks.filter(created_at__date__gte=cleaned_data['date_from'])
        if cleaned_data.get('date_to'):
            feedbacks = feedbacks.filter(created_at__date__lte=cleaned_data['date_to'])
    
    # Statistiques globales
    total_feedbacks = feedbacks.count()
    
    # Feedbacks résolus
    resolved_feedbacks = feedbacks.filter(status='resolved').count()
    pending_feedbacks = feedbacks.filter(status='pending').count()
    
    # Calcul du temps moyen de résolution
    avg_resolution_time = 0
    resolved_feedbacks_qs = feedbacks.filter(status='resolved')
    if resolved_feedbacks_qs.exists():
        resolution_times = []
        for fb in resolved_feedbacks_qs:
            responses = fb.responses.all()
            if responses.exists():
                last_response = responses.last()
                time_diff = last_response.created_at - fb.created_at
                resolution_times.append(time_diff.total_seconds() / 3600)
        if resolution_times:
            avg_resolution_time = round(sum(resolution_times) / len(resolution_times), 1)
    
    # Statistiques par type
    stats_by_type = []
    type_stats = feedbacks.values('feedback_type__name').annotate(
        count=Count('id')
    ).order_by('-count')
    
    for stat in type_stats:
        type_name = stat['feedback_type__name']
        if type_name is None:
            type_name = "Non défini"
        elif type_name == 'suggestion':
            type_name = "Suggestion"
        elif type_name == 'complaint':
            type_name = "Réclamation"
        elif type_name == 'bug':
            type_name = "Bug"
        elif type_name == 'question':
            type_name = "Question"
        elif type_name == 'other':
            type_name = "Autre"
        
        stats_by_type.append({
            'label': type_name,
            'count': stat['count']
        })
    
    # Statistiques par rôle
    stats_by_role = []
    role_mapping = {
        'student': 'Étudiant',
        'teacher': 'Enseignant',
        'other': 'Autre'
    }
    role_stats = feedbacks.values('user_role').annotate(count=Count('id')).order_by('-count')
    
    for stat in role_stats:
        role_label = role_mapping.get(stat['user_role'], stat['user_role'] or 'Non défini')
        stats_by_role.append({
            'label': role_label,
            'count': stat['count']
        })
    
    # Statistiques par statut
    stats_by_status = []
    status_mapping = {
        'pending': 'En attente',
        'reviewed': 'Examiné',
        'in_progress': 'En cours',
        'resolved': 'Résolu',
        'closed': 'Fermé'
    }
    status_stats = feedbacks.values('status').annotate(count=Count('id')).order_by('-count')
    
    for stat in status_stats:
        status_label = status_mapping.get(stat['status'], stat['status'])
        stats_by_status.append({
            'label': status_label,
            'count': stat['count']
        })
    
    # Tendance des 30 derniers jours
    last_30_days = timezone.now().date() - timedelta(days=30)
    daily_trend = []
    
    # Créer un dictionnaire des feedbacks par date
    feedbacks_by_date = feedbacks.filter(created_at__date__gte=last_30_days)
    
    # Remplir les 30 jours
    for i in range(30):
        date = last_30_days + timedelta(days=i)
        count = feedbacks_by_date.filter(created_at__date=date).count()
        daily_trend.append({
            'date': date.strftime('%d/%m'),
            'count': count
        })
    
    # Feedbacks récents
    recent_feedbacks = feedbacks[:10]
    
    # Convertir en JSON pour JavaScript
    context = {
        'feedbacks': recent_feedbacks,
        'total_feedbacks': total_feedbacks,
        'avg_resolution_time': avg_resolution_time,
        'resolved_feedbacks': resolved_feedbacks,
        'pending_feedbacks': pending_feedbacks,
        'stats_by_type': json.dumps(stats_by_type, cls=DecimalEncoder),
        'stats_by_role': json.dumps(stats_by_role, cls=DecimalEncoder),
        'stats_by_status': json.dumps(stats_by_status, cls=DecimalEncoder),
        'daily_trend': json.dumps(daily_trend, cls=DecimalEncoder),
        'filter_form': filter_form,
    }
    
    return render(request, 'feedback/analytics.html', context)

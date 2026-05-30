# feedback/templatetags/custom_filters.py
from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Récupère un élément d'un dictionnaire par sa clé"""
    # Si dictionary est une chaîne ou None, retourner la clé ou une valeur par défaut
    if not isinstance(dictionary, dict):
        # Si ce n'est pas un dictionnaire, retourner la clé ou la valeur par défaut
        if key == 'student':
            return 'Étudiant'
        elif key == 'teacher':
            return 'Enseignant'
        elif key == 'other':
            return 'Autre'
        return key or 'Non défini'
    
    return dictionary.get(key, key)
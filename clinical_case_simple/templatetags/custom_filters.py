# clinical_case_simple/templatetags/custom_filters.py

from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Get an item from a dictionary by key"""
    return dictionary.get(key)

@register.filter
def multiply(value, arg):
    """Multiply the value by the argument"""
    return value * arg

@register.filter
def percentage(value, arg):
    """Calculate percentage of value/arg"""
    try:
        return round((value / arg) * 100, 1)
    except (ZeroDivisionError, TypeError):
        return 0
    
@register.filter
def get_item(dictionary, key):
    """Get an item from a dictionary by key"""
    if dictionary is None:
        return None
    return dictionary.get(key)
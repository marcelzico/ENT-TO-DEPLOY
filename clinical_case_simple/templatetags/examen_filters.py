from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Get item from dictionary by key"""
    if dictionary:
        return dictionary.get(key)
    return None

@register.filter
def add_str(str1, str2):
    """Concatenate two strings as template filter"""
    return str(str1) + str(str2)

@register.filter
def get_by_id(items, item_id):
    """Get item from list of dicts by id"""
    if not items:
        return {}
    for item in items:
        if isinstance(item, dict) and item.get('id') == item_id:
            return item
    return {}

@register.filter
def filter_by_type(items, item_type):
    """Filter items by type"""
    if not items:
        return []
    return [item for item in items if isinstance(item, dict) and item.get('type') == item_type]

@register.simple_tag
def get_answer(user_answers, question_type, question_id):
    """Get answer from user_answers dictionary"""
    key = f"{question_type}_{question_id}"
    return user_answers.get(key, '')
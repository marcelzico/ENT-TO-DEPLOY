from django import template

register = template.Library()

@register.filter(name='zip')
def zip_lists(list1, list2):
    """Zip two lists together in template"""
    if list1 and list2:
        return zip(list1, list2)
    return []
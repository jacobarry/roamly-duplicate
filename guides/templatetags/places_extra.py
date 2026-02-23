from django import template
from guides.places import get_photo_url

register = template.Library()

@register.filter
def get_photo_url(place):
    return get_photo_url(place)

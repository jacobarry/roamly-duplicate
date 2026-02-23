# reviews/templatetags/querystring.py
from django import template
from django.utils.http import urlencode

register = template.Library()

@register.simple_tag
def url_replace(request, **kwargs):
    """
    Build a querystring based on the current request.GET,
    replacing or removing keys passed in kwargs.

    Usage in templates:
      ?{% url_replace request page=2 %}
      ?{% url_replace request category=None page=None %}
      ?{% url_replace request rating="__RATING__" %}  # then .replace in JS
    """
    # Copy current query params
    query = request.GET.copy()

    # Treat these as "remove the key"
    _empties = {None, "", "None", "none", "__clear__"}

    for key, value in kwargs.items():
        if value in _empties:
            query.pop(key, None)
        else:
            # allow multiple values if needed; otherwise just set
            query[key] = value

    # Return a proper querystring (no leading '?')
    return urlencode(query, doseq=True)
# reviews/templatetags/url_replace.py
from django import template

register = template.Library()

@register.simple_tag(takes_context=True)
def url_replace(context, maybe_request=None, **kwargs):
    """
    Build a querystring by starting from the current request.GET and
    replacing/removing keys you pass in.

    Usage in templates:
      ?{% url_replace category=5 page=None %}
      ?{% url_replace request category=None sort='newest' %}

    - If a value is None or '', that key is removed from the querystring.
    - You can pass the request explicitly as the first arg OR rely on context.
    """
    request = maybe_request or context.get("request")
    if request is None:
        return ""

    params = request.GET.copy()

    for k, v in kwargs.items():
        if v is None or v == "":
            params.pop(k, None)
        else:
            params[k] = v

    return params.urlencode()
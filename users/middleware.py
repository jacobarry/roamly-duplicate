# users/middleware.py
from users.models import Profile
def ensure_profile_middleware(get_response):
    def mw(request):
        if getattr(request, "user", None) and request.user.is_authenticated:
            Profile.objects.get_or_create(user=request.user)
        return get_response(request)
    return mw
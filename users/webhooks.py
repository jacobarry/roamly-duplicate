# users/webhooks.py
import json
import stripe

from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from users.models import Profile

stripe.api_key = settings.STRIPE_SECRET_KEY

def _ok(payload=None):
    if payload is None:
        return HttpResponse(status=200)
    return JsonResponse(payload, status=200)

def _bad(msg, code=400):
    return JsonResponse({"error": msg}, status=code)

@csrf_exempt
def stripe_webhook(request):
    """Flip Profile.subscription_type based on Stripe events."""
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")
    endpoint_secret = getattr(settings, "STRIPE_WEBHOOK_SECRET", "")

    # Verify signature
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, endpoint_secret)
    except ValueError:
        return _bad("Invalid payload", 400)
    except stripe.error.SignatureVerificationError:
        return _bad("Invalid signature", 400)

    etype = event.get("type")
    data = event.get("data", {}).get("object", {}) or {}

    # 1) Checkout completed (subscription) → grant Ad-Free
    if etype == "checkout.session.completed" and data.get("mode") == "subscription":
        user_id = (data.get("metadata") or {}).get("user_id")
        customer_id = data.get("customer")
        if not user_id or not customer_id:
            return _bad("Missing user_id or customer")

        User = get_user_model()
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return _bad("User not found", 404)

        profile, _ = Profile.objects.get_or_create(user=user)
        profile.subscription_type = "ad_free"
        profile.stripe_customer_id = customer_id
        profile.save(update_fields=["subscription_type", "stripe_customer_id"])
        return _ok()

    # 2) Subscription canceled/deleted → revert to Free
    if etype in ("customer.subscription.deleted",):
        customer_id = data.get("customer")
        if not customer_id:
            return _bad("Missing customer on subscription.deleted")

        try:
            profile = Profile.objects.get(stripe_customer_id=customer_id)
        except Profile.DoesNotExist:
            return _ok()  # nothing to do

        profile.subscription_type = "free"
        profile.save(update_fields=["subscription_type"])
        return _ok()

    # 3) Optional: payment failed → (no change for now)
    # if etype == "invoice.payment_failed": ...

    return _ok()

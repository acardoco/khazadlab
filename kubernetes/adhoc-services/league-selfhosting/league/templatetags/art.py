from django import template
from django.utils.text import slugify

from league.artwork import ART

register = template.Library()


@register.filter
def artwork(faction):
    slug = slugify(faction or "")
    return slug if slug in ART else "aqshy"


@register.simple_tag(takes_context=True)
def photo_url(context, player):
    from django.urls import reverse
    from league.models import Profile

    request = context["request"]
    if not hasattr(request, "league_photos"):
        request.league_photos = dict(Profile.objects.filter(photo__isnull=False)
                                     .values_list("user__username", "user_id"))
    pk = request.league_photos.get(str(player))
    return reverse("player-photo", args=[pk]) if pk else ""

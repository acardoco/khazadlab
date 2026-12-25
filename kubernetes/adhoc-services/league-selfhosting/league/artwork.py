from pathlib import Path

from django.http import FileResponse, Http404
from django.utils.text import slugify
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_safe

from .armies import ICONS

ART = {slugify(name): Path(__file__).parent / "art" / f"{slugify(name)}.jpg" for name in (*ICONS, "Aqshy")}


@require_safe
@cache_control(public=True, max_age=86400)
def faction_image(request, slug):
    if slug not in ART:
        raise Http404
    return FileResponse(ART[slug].open("rb"), content_type="image/jpeg")


@require_safe
@cache_control(private=True, no_cache=True)
def player_photo(request, pk):
    from django.http import HttpResponse
    from django.shortcuts import get_object_or_404
    from .models import Profile

    profile = get_object_or_404(Profile, user_id=pk, photo__isnull=False)
    return HttpResponse(bytes(profile.photo), content_type="image/jpeg")


UNIT_ICONS = {path.stem: path for path in (Path(__file__).parent / "unit_icons").glob("*.png")}


@require_safe
@cache_control(public=True, max_age=86400)
def unit_icon(request, slug):
    if slug not in UNIT_ICONS:
        raise Http404
    return FileResponse(UNIT_ICONS[slug].open("rb"), content_type="image/png")

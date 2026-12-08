from pathlib import Path

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from apps.core import illustrations as art

register = template.Library()
LUCIDE = Path(__file__).resolve().parent.parent / "lucide"
_cache = {}

@register.simple_tag
def lucide(name, size=20, stroke="1.75"):
    """Icône Lucide en ligne (mêmes icônes que le dashboard)."""
    key = (name, size, stroke)
    if key not in _cache:
        path = LUCIDE / f"{name}.svg"
        if not path.exists():
            return ""
        raw = path.read_text(encoding="utf-8")
        inner = raw.split('stroke-linejoin="round"', 1)[1].split(">", 1)[1].rsplit("</svg>", 1)[0].strip()
        _cache[key] = mark_safe(f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{inner}</svg>')
    return _cache[key]

@register.simple_tag
def logo(size=28, bg="#4F46E5"):
    return mark_safe(art.logo(int(size), bg))

@register.simple_tag
def wordmark(dark=True, size=17):
    return mark_safe(art.wordmark(bool(dark), int(size)))

@register.simple_tag
def scene(width=390, height=300, crop=None):
    return mark_safe(art.scene(int(width), int(height), crop=crop))

@register.simple_tag
def site_thumb(name, size=44):
    return mark_safe(art.site(name if name in art.SITES else "Akwa Centre", int(size)))

@register.simple_tag
def bay(code="A-07", color="#38BDF8", width=76, height=64):
    return mark_safe(art.bay(code, color, int(width), int(height)))

@register.simple_tag
def carglyph(color="#4F46E5", width=20, height=36):
    return mark_safe(art.carglyph(color, int(width), int(height)))

@register.simple_tag
def cam_view(plate="LT 214 AB"):
    return mark_safe(art.cam_view(plate))

@register.simple_tag
def barrier(deg="0", width=170, height=96):
    return mark_safe(art.barrier(str(deg), int(width), int(height)))

@register.simple_tag
def plate(value):
    return format_html('<span class="plate"><i></i>{}</span>', value)

@register.simple_tag
def badge(text, kind="m"):
    return format_html('<span class="b {}">{}</span>', kind, text)

@register.filter
def fcfa(value):
    try:
        return f"{int(value):,}".replace(",", "\u202f")
    except (TypeError, ValueError):
        return value

@register.filter
def get_item(mapping, key):
    return mapping.get(key)


@register.simple_tag
def site_cover(name, active=True):
        """Illustration de couverture d'un site (vue aérienne dans les couleurs du site)."""
        bg, cols = art.SITES.get(name, art.SITES["Akwa Centre"])
        if not active:
            svg = art.scene(390, 300, crop="0 70 390 110", bg="#525252", band="#474747", cols=["#D4D4D4", "#A3A3A3", "#E5E5E5"])
        else:
            svg = art.scene(390, 300, crop="0 70 390 110", bg=bg, band=bg, cols=list(cols) + art.CARCOL[:5])
        return mark_safe('<div style="height:104px;overflow:hidden">' + svg.replace('width="100%"', 'width="100%" height="104"', 1) + "</div>")

"""Menus de navigation des trois interfaces (pilotés par le nom de l'URL courante)."""
from django.urls import reverse

EXPLOITANT_MENU = [
    {"type": "group", "label": "Tableau de bord", "icon": "layout-dashboard", "children": [
        ("Vue d'ensemble", "exploitant:dashboard", "bar-chart-3"),
        ("Alertes", "exploitant:alertes", "gauge"),
        ("Réservations", "exploitant:reservations", "shopping-cart")]},
    {"type": "category", "label": "EXPLOITATION"},
    {"type": "link", "label": "Places", "icon": "mail", "url": "exploitant:places"},
    {"type": "link", "label": "Tarifs", "icon": "calendar", "url": "exploitant:tarifs"},
    {"type": "link", "label": "Agents de contrôle", "icon": "bot", "url": "exploitant:agents"},
    {"type": "link", "label": "Incidents", "icon": "check-square", "url": "exploitant:incidents"},
    {"type": "link", "label": "Sites", "icon": "store", "url": "exploitant:sites"},
    {"type": "link", "label": "Clients", "icon": "contact", "url": "exploitant:clients"},
    {"type": "link", "label": "Bornes électriques", "icon": "package", "url": "exploitant:places", "query": "?type=borne"},
    {"type": "link", "label": "Places PMR", "icon": "home", "url": "exploitant:places", "query": "?type=pmr"},
    {"type": "category", "label": "SUPPORT"},
    {"type": "link", "label": "Journal d'audit", "icon": "alert-triangle", "url": "exploitant:audit"},
    {"type": "link", "label": "Aide", "icon": "file-text", "url": "exploitant:aide"},
    {"type": "category", "label": "ADMINISTRATION"},
    {"type": "link", "label": "Zones", "icon": "layers", "url": "exploitant:zones"},
    {"type": "link", "label": "Rôles et permissions", "icon": "shield-check", "url": "exploitant:roles"},
    {"type": "link", "label": "Notifications", "icon": "type", "url": "exploitant:notifications"},
    {"type": "link", "label": "Intégrations", "icon": "app-window", "url": "exploitant:integrations"},
]

def _menu(request, current):
    out = []
    kind = request.GET.get("type", "")
    for item in EXPLOITANT_MENU:
        item = dict(item)
        if item["type"] == "group":
            children = []
            for label, url, icon in item["children"]:
                children.append({"label": label, "icon": icon, "href": reverse(url), "active": current == url})
            item["children"] = children
            item["open"] = any(c["active"] for c in children)
        elif item["type"] == "link":
            q = item.get("query", "")
            item["href"] = reverse(item["url"]) + q
            want = q.split("=")[1] if q else ""
            item["active"] = current == item["url"] and kind == want
        out.append(item)
    return out


def navigation(request):
    match = getattr(request, "resolver_match", None)
    current = f"{match.namespace}:{match.url_name}" if match and match.namespace else (match.url_name if match else "")
    ctx = {"current_url_name": current}
    if current.startswith("exploitant:"):
        ctx["exploitant_menu"] = _menu(request, current)
    return ctx

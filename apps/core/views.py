from django.shortcuts import redirect


def home(request):
    """Redirige chaque utilisateur vers l'interface de son rôle."""
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    return redirect(request.user.home_url_name)

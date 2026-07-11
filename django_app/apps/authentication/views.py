from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from django.urls import reverse_lazy

# Authenticte
from django.contrib.auth import authenticate, login, logout
from django.views.decorators.csrf import csrf_protect

# logger
from django_app.apps.utils.logger import get_logger

logger = get_logger(__name__)

@require_http_methods(["GET", "POST"])
@csrf_protect
def login_user_view(request):
    if request.method == "POST":
        logger.debug(f"Received Authentication request: {request.POST.get('username')}:{request.POST.get('password')}")
        user = authenticate(
            request,
            username=request.POST.get("username"),
            password=request.POST.get("password")
        )
        if user:
            login(request, user)
            logger.debug(f"Authenticated user f{user}")
            redir_url = request.GET.get('next')
            if redir_url:
                return redirect(to=redir_url)
            else:
                return redirect(reverse_lazy("dashboard:dashboard"))
        else:
            logger.debug(f'Authentication failed for user: {request.POST.get("username")}')
    return render(request, 'authentication/login.html')

@csrf_protect
def logout_user_view(request):
    if request.user.is_authenticated:
        logout(request)   
        logger.debug(f"Logged out user {request.user}")
        return redirect(reverse_lazy("authentication:login"))
    
    return redirect(reverse_lazy("dashboard:root"))
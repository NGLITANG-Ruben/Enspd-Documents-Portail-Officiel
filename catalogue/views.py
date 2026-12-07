from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import TypeDocument


@login_required
def liste(request):
    return render(
        request, "catalogue/liste.html", {"documents": TypeDocument.objects.all()}
    )
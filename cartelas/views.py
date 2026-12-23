from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic import TemplateView
from django.views.generic.edit import CreateView
from django.contrib.auth.models import Group
from django.db import transaction
from django.urls import reverse_lazy

from .forms import CadastroForm


@method_decorator(ensure_csrf_cookie, name="dispatch")
class PaginaSorteadorView(TemplateView):
    template_name = "cartelas/sorteador.html"


@method_decorator(ensure_csrf_cookie, name="dispatch")
class PaginaCartelasView(TemplateView):
    template_name = "cartelas/participante.html"


class CadastroView(CreateView):
    form_class = CadastroForm
    template_name = "registration/cadastro.html"
    success_url = reverse_lazy("login")

    @transaction.atomic
    def form_valid(self, form):
        response = super().form_valid(form)
        grupo, _ = Group.objects.get_or_create(name="Usuario")
        self.object.groups.add(grupo)
        return response

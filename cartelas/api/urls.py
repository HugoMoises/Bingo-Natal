from django.urls import path, re_path

from . import views

urlpatterns = [
    re_path(r"^organizador/cartelas/(?P<codigo>[A-Z0-9]{6})/conferir/$", views.ConferirOrganizadorView.as_view(), name="conferir-organizador"),
    path("organizador/cartelas/<uuid:codigo>/conferir/", views.ConferirOrganizadorView.as_view(), name="conferir-organizador-legada"),
    path("estado/", views.EstadoView.as_view(), name="estado"),
    path("imagens/", views.ImagemView.as_view(), name="cadastrar-imagem"),
    path("sortear/", views.SortearView.as_view(), name="sortear"),
    path("reset/", views.ResetView.as_view(), name="reset"),
    path("cartelas/", views.GerarCartelaView.as_view(), name="gerar-cartela"),
    re_path(r"^cartelas/(?P<codigo>[A-Z0-9]{6})/$", views.RecuperarCartelaView.as_view(), name="recuperar-cartela"),
    re_path(r"^cartelas/(?P<codigo>[A-Z0-9]{6})/conferir/$", views.ConferirCartelaView.as_view(), name="conferir-cartela"),
    path("cartelas/<uuid:codigo>/", views.RecuperarCartelaView.as_view(), name="recuperar-cartela-legada"),
    path("cartelas/<uuid:codigo>/conferir/", views.ConferirCartelaView.as_view(), name="conferir-cartela-legada"),
]

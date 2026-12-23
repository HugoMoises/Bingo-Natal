from uuid import UUID

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from cartelas.models import Cartela, Sorteio
from cartelas.services import (
    GeracaoIndisponivel, cadastrar_imagem, estado_bingo, gerar_cartela, resetar_bingo,
    sortear_imagem, verificar_vitoria,
)
from .representations import cartela_json, imagem_json
from .permissions import OrganizadoresApenas
from .serializers import GeracaoSerializer, ImagemSerializer, ResetSerializer


def indisponivel(exc):
    return Response({"erro": str(exc)}, status=status.HTTP_409_CONFLICT)


def localizar_cartela(codigo):
    if isinstance(codigo, UUID):
        return get_object_or_404(Cartela, codigo_legado=codigo)
    return get_object_or_404(Cartela, codigo=codigo)


class EstadoView(APIView):
    def get(self, request):
        imagens, historico = estado_bingo()
        sorteadas = {s.imagem_id for s in historico}
        return Response({
            "imagens": [imagem_json(i) for i in imagens],
            "historico": [imagem_json(s.imagem) for s in historico],
            "restantes": len(imagens) - len(sorteadas),
        })


class ImagemView(APIView):
    permission_classes = [OrganizadoresApenas]

    def post(self, request):
        dados = ImagemSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        try:
            registro = cadastrar_imagem(dados.validated_data["arquivo"])
        except ValidationError:
            return Response({"erro": "Formato de arquivo inválido."}, status=400)
        except OSError:
            return Response({"erro": "Não foi possível armazenar a imagem. Tente novamente."}, status=503)
        return Response(imagem_json(registro), status=201)


class SortearView(APIView):
    permission_classes = [OrganizadoresApenas]

    def post(self, request):
        try:
            sorteio = sortear_imagem()
        except GeracaoIndisponivel as exc:
            return indisponivel(exc)
        return Response(imagem_json(sorteio.imagem), status=201)


class ResetView(APIView):
    permission_classes = [OrganizadoresApenas]

    def post(self, request):
        dados = ResetSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        try:
            resetar_bingo(dados.validated_data["confirmacao"])
        except GeracaoIndisponivel as exc:
            return indisponivel(exc)
        return Response({"mensagem": "Bingo reiniciado."})


class GerarCartelaView(APIView):
    def post(self, request):
        dados = GeracaoSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        try:
            cartela, criada = gerar_cartela(dados.validated_data["participante"])
        except GeracaoIndisponivel as exc:
            return indisponivel(exc)
        return Response({**cartela_json(cartela), "criada": criada}, status=201 if criada else 200)


class RecuperarCartelaView(APIView):
    def get(self, request, codigo):
        return Response(cartela_json(localizar_cartela(codigo)))


class ConferirCartelaView(APIView):
    def get(self, request, codigo):
        cartela = localizar_cartela(codigo)
        ids = set(cartela.celula_set.values_list("imagem_id", flat=True))
        sorteadas = set(Sorteio.objects.filter(imagem_id__in=ids).values_list("imagem_id", flat=True))
        return Response({
            "codigo": str(cartela.codigo),
            "venceu": verificar_vitoria(cartela),
            "sorteadas": len(sorteadas),
            "total": len(ids),
        })


class ConferirOrganizadorView(ConferirCartelaView):
    permission_classes = [OrganizadoresApenas]

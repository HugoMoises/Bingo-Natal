import uuid
import secrets
import string

from django.core.validators import FileExtensionValidator
from django.db import models

LETRAS = string.ascii_uppercase
NUMEROS = string.digits


def gerar_codigo():
    while True:
        codigo = "".join(secrets.choice(LETRAS + NUMEROS) for _ in range(6))
        if any(c in LETRAS for c in codigo) and any(c in NUMEROS for c in codigo):
            return codigo


class BingoLock(models.Model):
    """Singleton usado para serializar alterações no bingo."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)


class Imagem(models.Model):
    arquivo = models.FileField(
        upload_to="bingo/imagens/",
        max_length=1024,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
    )
    criada_em = models.DateTimeField(auto_now_add=True)


class Sorteio(models.Model):
    imagem = models.OneToOneField(Imagem, on_delete=models.CASCADE, related_name="sorteio")
    sorteada_em = models.DateTimeField(auto_now_add=True)


class Cartela(models.Model):
    codigo = models.CharField(max_length=6, default=gerar_codigo, unique=True, editable=False)
    codigo_legado = models.UUIDField(null=True, unique=True, editable=False)
    participante = models.UUIDField(unique=True)
    # IDs ordenados tornam a combinação independente da disposição visual.
    assinatura = models.CharField(max_length=400, unique=True, editable=False)
    criada_em = models.DateTimeField(auto_now_add=True)
    imagens = models.ManyToManyField(Imagem, through="Celula")


class Celula(models.Model):
    cartela = models.ForeignKey(Cartela, on_delete=models.CASCADE)
    imagem = models.ForeignKey(Imagem, on_delete=models.PROTECT)
    posicao = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["cartela", "imagem"], name="celula_imagem_unica"),
            models.UniqueConstraint(fields=["cartela", "posicao"], name="celula_posicao_unica"),
            models.CheckConstraint(condition=models.Q(posicao__lt=16), name="celula_posicao_valida"),
        ]

from itertools import combinations
from math import comb
from random import SystemRandom

from django.db import transaction

from .models import BingoLock, Cartela, Celula, Imagem, Sorteio, gerar_codigo

TAMANHO = 16
random = SystemRandom()


class GeracaoIndisponivel(Exception):
    pass


def bloquear_bingo():
    # No SQLite, atomic inicia uma transação IMMEDIATE. Em outros bancos,
    # select_for_update mantém o bloqueio até o fim da transação.
    BingoLock.objects.get_or_create(pk=1)
    BingoLock.objects.select_for_update().get(pk=1)


@transaction.atomic
def estado_bingo():
    bloquear_bingo()
    return (
        list(Imagem.objects.order_by("pk")),
        list(Sorteio.objects.select_related("imagem").order_by("pk")),
    )


def assinatura(ids):
    return ",".join(str(pk) for pk in sorted(ids))


@transaction.atomic
def cadastrar_imagem(arquivo):
    bloquear_bingo()
    imagem = Imagem(arquivo=arquivo)
    imagem.full_clean()
    imagem.save()
    return imagem


@transaction.atomic
def gerar_cartela(participante):
    bloquear_bingo()
    existente = Cartela.objects.filter(participante=participante).first()
    if existente:
        return existente, False
    ids = list(Imagem.objects.order_by("pk").values_list("pk", flat=True))
    if len(ids) < TAMANHO:
        raise GeracaoIndisponivel("Cadastre pelo menos 16 imagens para gerar uma cartela.")

    total = comb(len(ids), TAMANHO)
    if Cartela.objects.count() >= total:
        raise GeracaoIndisponivel("Todas as combinações únicas disponíveis já foram utilizadas.")

    escolhidas = None
    for _ in range(32):
        tentativa = random.sample(ids, TAMANHO)
        if not Cartela.objects.filter(assinatura=assinatura(tentativa)).exists():
            escolhidas = tentativa
            break
    if escolhidas is None:
        # Garante término mesmo quando restam poucas combinações.
        usadas = set(Cartela.objects.values_list("assinatura", flat=True))
        for candidata in combinations(ids, TAMANHO):
            if assinatura(candidata) not in usadas:
                escolhidas = list(candidata)
                random.shuffle(escolhidas)
                break
    if escolhidas is None:
        raise GeracaoIndisponivel("Todas as combinações únicas disponíveis já foram utilizadas.")

    # O bloqueio compartilhado impede que duas gerações escolham o mesmo código.
    for _ in range(100):
        codigo = gerar_codigo()
        if not Cartela.objects.filter(codigo=codigo).exists():
            break
    else:
        raise GeracaoIndisponivel("Não foi possível reservar um código. Tente novamente.")
    cartela = Cartela.objects.create(
        codigo=codigo, participante=participante, assinatura=assinatura(escolhidas)
    )
    Celula.objects.bulk_create([
        Celula(cartela=cartela, imagem_id=pk, posicao=posicao)
        for posicao, pk in enumerate(escolhidas)
    ])
    return cartela, True


@transaction.atomic
def sortear_imagem():
    bloquear_bingo()
    ids = list(Imagem.objects.filter(sorteio__isnull=True).values_list("pk", flat=True))
    if not ids:
        raise GeracaoIndisponivel("Não há imagens disponíveis para sortear.")
    return Sorteio.objects.create(imagem_id=random.choice(ids))


@transaction.atomic
def resetar_bingo(confirmacao):
    if confirmacao != "RESETAR":
        raise GeracaoIndisponivel("Digite RESETAR para confirmar a exclusão do bingo.")
    bloquear_bingo()
    arquivos = list(Imagem.objects.values_list("arquivo", flat=True))
    from django.core.files.storage import default_storage
    import logging

    Cartela.objects.all().delete()
    Sorteio.objects.all().delete()
    Imagem.objects.all().delete()

    def limpar_arquivos():
        for arquivo in arquivos:
            try:
                default_storage.delete(arquivo)
            except OSError:
                logging.getLogger(__name__).exception("Falha ao excluir mídia %s", arquivo)

    transaction.on_commit(limpar_arquivos)


def verificar_vitoria(cartela):
    ids = list(cartela.celula_set.values_list("imagem_id", flat=True))
    return len(ids) == TAMANHO and Sorteio.objects.filter(imagem_id__in=ids).count() == TAMANHO

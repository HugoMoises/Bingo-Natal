from urllib.parse import urlsplit

from django.conf import settings
from django.core.files.storage import FileSystemStorage, default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cartelas.models import Imagem


class Command(BaseCommand):
    help = "Copia fotos locais para o Blob e atualiza suas URLs no banco selecionado."

    def add_arguments(self, parser):
        parser.add_argument("--media-root", default=str(settings.MEDIA_ROOT))
        parser.add_argument("--executar", action="store_true", help="Efetua a cópia. Sem esta opção, apenas lista as fotos.")

    def handle(self, *args, **options):
        if settings.BINGO_STORAGE != "vercel":
            raise CommandError("Configure BINGO_STORAGE=vercel para usar este comando.")
        origem = FileSystemStorage(location=options["media_root"])
        ids = list(Imagem.objects.exclude(arquivo__startswith="https://").values_list("pk", flat=True))
        self.stdout.write(f"{len(ids)} foto(s) local(is) encontrada(s).")
        if not options["executar"]:
            self.stdout.write("Use --executar para copiar as fotos.")
            return
        for pk in ids:
            with transaction.atomic():
                imagem = Imagem.objects.select_for_update().get(pk=pk)
                nome = imagem.arquivo.name
                if urlsplit(nome).scheme == "https":
                    continue
                if not origem.exists(nome):
                    raise CommandError(f"Arquivo local ausente para a imagem {pk}: {nome}")
                with origem.open(nome, "rb") as arquivo:
                    destino = default_storage.save(nome, arquivo, max_length=1024)
                try:
                    imagem.arquivo = destino
                    imagem.save(update_fields=["arquivo"])
                except Exception:
                    default_storage.delete(destino)
                    raise
                self.stdout.write(f"Imagem {pk} copiada.")
        self.stdout.write(self.style.SUCCESS("Cópia concluída. Os arquivos locais foram preservados."))

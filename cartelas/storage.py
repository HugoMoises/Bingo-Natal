from pathlib import PurePosixPath
from urllib.parse import urlsplit
from uuid import uuid4

from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible
from vercel.blob import BlobError, sync as blob


@deconstructible
class VercelBlobStorage(Storage):
    """Armazena a URL pública retornada pelo Blob no FileField."""

    def save(self, name, content, max_length=None):
        filename = self.get_valid_name(PurePosixPath(name).name)
        pathname = f"bingo/imagens/{uuid4().hex}/{filename}"
        content.seek(0)
        try:
            uploaded = blob.put_blob(pathname, content.read(), access="public")
        except BlobError as exc:
            raise OSError("Falha ao enviar imagem ao Vercel Blob.") from exc
        if max_length and len(uploaded.url) > max_length:
            self.delete(uploaded.url)
            raise OSError("A URL do arquivo excede o limite do banco.")
        return uploaded.url

    def _open(self, name, mode="rb"):
        if mode != "rb":
            raise ValueError("O Blob permite apenas leitura binária.")
        try:
            return ContentFile(blob.get_blob(name, access="public").body, name=name)
        except BlobError as exc:
            raise OSError("Falha ao ler imagem do Vercel Blob.") from exc

    def url(self, name):
        if urlsplit(name).scheme != "https":
            raise ValueError("A imagem não possui uma URL do Vercel Blob.")
        return name

    def delete(self, name):
        try:
            blob.delete_blob(name)
        except BlobError as exc:
            raise OSError("Falha ao excluir imagem do Vercel Blob.") from exc

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from vercel.blob import BlobError

from .models import Imagem
from .services import cadastrar_imagem, resetar_bingo


STORAGES_BLOB = {
    "default": {"BACKEND": "cartelas.storage.VercelBlobStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
URL = "https://store.public.blob.vercel-storage.com/bingo/imagens/foto.jpg"


@override_settings(STORAGES=STORAGES_BLOB, BINGO_STORAGE="vercel")
class BlobStorageTests(TestCase):
    @patch("cartelas.storage.blob.delete_blob")
    @patch("cartelas.storage.blob.put_blob", return_value=SimpleNamespace(url=URL))
    def test_envio_e_reset(self, put, delete):
        imagem = cadastrar_imagem(SimpleUploadedFile("foto.jpg", b"foto"))
        imagem.refresh_from_db()
        self.assertEqual(imagem.arquivo.url, URL)
        self.assertEqual(put.call_args.args[1], b"foto")
        self.assertEqual(put.call_args.kwargs["access"], "public")
        with self.captureOnCommitCallbacks(execute=True):
            resetar_bingo("RESETAR")
        delete.assert_called_once_with(URL)

    @patch("cartelas.storage.blob.put_blob", side_effect=BlobError("falha"))
    def test_falha_nao_cria_imagem(self, put):
        with self.assertRaises(OSError):
            cadastrar_imagem(SimpleUploadedFile("foto.jpg", b"foto"))
        self.assertFalse(Imagem.objects.exists())

    @patch("cartelas.storage.blob.put_blob", return_value=SimpleNamespace(url=URL))
    def test_copia_local_preserva_original(self, put):
        with TemporaryDirectory() as directory:
            arquivo = Path(directory) / "bingo/imagens/foto.jpg"
            arquivo.parent.mkdir(parents=True)
            arquivo.write_bytes(b"foto")
            imagem = Imagem.objects.create(arquivo="bingo/imagens/foto.jpg")
            call_command("enviar_fotos_blob", media_root=directory)
            put.assert_not_called()
            call_command("enviar_fotos_blob", media_root=directory, executar=True)
            imagem.refresh_from_db()
            self.assertEqual(imagem.arquivo.name, URL)
            self.assertTrue(arquivo.exists())
            call_command("enviar_fotos_blob", media_root=directory, executar=True)
            self.assertEqual(put.call_count, 1)

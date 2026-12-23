import uuid
import base64
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from tempfile import TemporaryDirectory
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient

from .models import Cartela, Celula, Imagem, Sorteio
from .services import (
    GeracaoIndisponivel, assinatura, cadastrar_imagem, gerar_cartela,
    resetar_bingo, sortear_imagem, verificar_vitoria,
)


class GeracaoCartelaTests(TestCase):
    def criar_organizador(self):
        usuario = get_user_model().objects.create_user(username="organizador", password="SenhaForte!12345")
        usuario.groups.add(Group.objects.get_or_create(name="Organizador")[0])
        return usuario

    def criar_imagens(self, quantidade):
        return Imagem.objects.bulk_create([
            Imagem(arquivo=f"bingo/imagens/{uuid.uuid4()}.jpg")
            for _ in range(quantidade)
        ])

    def test_exige_16_imagens(self):
        self.criar_imagens(15)
        with self.assertRaisesMessage(GeracaoIndisponivel, "pelo menos 16"):
            gerar_cartela(uuid.uuid4())
        self.assertEqual(Cartela.objects.count(), 0)

    def test_esgotamento_e_ordem_independente(self):
        imagens = self.criar_imagens(16)
        cartela, criada = gerar_cartela(uuid.uuid4())
        self.assertTrue(criada)
        self.assertEqual(Celula.objects.filter(cartela=cartela).count(), 16)
        ids = [imagem.pk for imagem in imagens]
        self.assertEqual(assinatura(ids), assinatura(reversed(ids)))
        with self.assertRaisesMessage(GeracaoIndisponivel, "combinações únicas"):
            gerar_cartela(uuid.uuid4())

    def test_requisicao_repetida_retorna_mesma_cartela(self):
        self.criar_imagens(17)
        participante = uuid.uuid4()
        primeira, _ = gerar_cartela(participante)
        segunda, criada = gerar_cartela(participante)
        self.assertEqual(primeira.pk, segunda.pk)
        self.assertFalse(criada)
        self.assertEqual(Cartela.objects.count(), 1)

    def test_codigo_curto_e_colisao(self):
        self.criar_imagens(17)
        with patch("cartelas.services.gerar_codigo", side_effect=["A1B2C3", "A1B2C3", "D4E5F6"]):
            primeira, _ = gerar_cartela(uuid.uuid4())
            segunda, _ = gerar_cartela(uuid.uuid4())
        self.assertEqual(primeira.codigo, "A1B2C3")
        self.assertEqual(segunda.codigo, "D4E5F6")
        self.assertRegex(segunda.codigo, r"^(?=.*[A-Z])(?=.*[0-9])[A-Z0-9]{6}$")
        legado = uuid.uuid4()
        primeira.codigo_legado = legado
        primeira.save(update_fields=["codigo_legado"])
        self.assertEqual(self.client.get(f"/api/cartelas/{legado}/").json()["codigo"], primeira.codigo)
        self.assertEqual(self.client.get(f"/api/cartelas/{primeira.codigo}/").status_code, 200)

    def test_api_valida_entrada(self):
        resposta = self.client.post("/api/cartelas/", {}, content_type="application/json")
        self.assertEqual(resposta.status_code, 400)

    def test_api_cartela_inexistente(self):
        for codigo in ("ZZ9999", str(uuid.uuid4())):
            for sufixo in ("", "conferir/"):
                with self.subTest(codigo=codigo, sufixo=sufixo):
                    resposta = self.client.get(f"/api/cartelas/{codigo}/{sufixo}")
                    self.assertEqual(resposta.status_code, 404)

    def test_sorteio_e_vitoria_oficial(self):
        self.criar_imagens(16)
        cartela, _ = gerar_cartela(uuid.uuid4())
        for _ in range(15):
            sortear_imagem()
        self.assertFalse(verificar_vitoria(cartela))
        sortear_imagem()
        self.assertTrue(verificar_vitoria(cartela))
        self.assertEqual(Sorteio.objects.values("imagem_id").distinct().count(), 16)
        with self.assertRaises(GeracaoIndisponivel):
            sortear_imagem()
        resposta = self.client.get(f"/api/cartelas/{cartela.codigo}/conferir/")
        self.assertTrue(resposta.json()["venceu"])

    def test_reset_confirma_e_remove_arquivos_apos_commit(self):
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory):
            imagem = cadastrar_imagem(SimpleUploadedFile("foto.jpg", b"imagem de teste"))
            arquivo = Path(directory) / imagem.arquivo.name
            sortear_imagem()
            with self.assertRaises(GeracaoIndisponivel):
                resetar_bingo("cancelar")
            self.assertTrue(arquivo.exists())
            with self.captureOnCommitCallbacks(execute=True):
                resetar_bingo("RESETAR")
            self.assertFalse(arquivo.exists())
            self.assertEqual(Imagem.objects.count(), 0)
            self.assertEqual(Sorteio.objects.count(), 0)
            self.assertEqual(Cartela.objects.count(), 0)

    def test_paginas_e_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.get("/cartelas/").status_code, 200)
        self.assertEqual(client.post("/api/sortear/", {}, format="json").status_code, 403)
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post("/api/sortear/", {}, format="json", HTTP_X_CSRFTOKEN=token).status_code, 403)
        client.force_login(self.criar_organizador())
        client.get("/")
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post("/api/sortear/", {}, format="json").status_code, 403)
        self.assertEqual(client.post("/api/sortear/", {}, format="json", HTTP_X_CSRFTOKEN=token).status_code, 409)

    def test_permissoes_e_cadastro(self):
        self.assertEqual(self.client.get("/login/").status_code, 200)
        self.assertEqual(self.client.get("/cadastro/").status_code, 200)
        resposta = self.client.post("/cadastro/", {
            "username": "participante", "password1": "SenhaSegura!9876", "password2": "SenhaSegura!9876",
        })
        self.assertEqual(resposta.status_code, 302)
        usuario = get_user_model().objects.get(username="participante")
        self.assertTrue(usuario.groups.filter(name="Usuario").exists())
        for autenticado in (False, True):
            if autenticado:
                self.client.force_login(usuario)
            for rota in ("imagens", "sortear", "reset"):
                self.assertEqual(self.client.post(f"/api/{rota}/", {}).status_code, 403)
            self.assertEqual(self.client.get("/api/organizador/cartelas/ABC123/conferir/").status_code, 403)
            self.assertEqual(self.client.get("/cartelas/").status_code, 200)
        self.client.force_login(self.criar_organizador())
        self.assertEqual(self.client.get("/api/organizador/cartelas/ABC123/conferir/").status_code, 404)
        self.assertEqual(self.client.post("/api/sortear/", {}).status_code, 409)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertEqual(self.client.post("/logout/").status_code, 302)

    def test_controles_visiveis_apenas_para_organizador(self):
        def verificar_visibilidade(organizador):
            pagina = self.client.get("/")
            self.assertContains(pagina, "Histórico de sorteios")
            for titulo in ("Preparar sorteio", "Conferir cartela"):
                if organizador:
                    self.assertContains(pagina, titulo)
                else:
                    self.assertNotContains(pagina, titulo)

        verificar_visibilidade(False)
        usuario = get_user_model().objects.create_user(username="comum")
        self.client.force_login(usuario)
        verificar_visibilidade(False)
        self.client.force_login(self.criar_organizador())
        verificar_visibilidade(True)

    def test_login_sessao_e_limite_imagem(self):
        usuario = self.criar_organizador()
        client = APIClient(enforce_csrf_checks=True)
        client.get("/login/")
        dados = {"username": usuario.username, "password": "SenhaForte!12345"}
        self.assertEqual(client.post("/login/", dados).status_code, 403)
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post("/login/", dados, HTTP_X_CSRFTOKEN=token).status_code, 302)
        token = client.cookies["csrftoken"].value
        arquivo = SimpleUploadedFile("foto.jpg", b"\xff\xd8\xff" + b"x" * (3 * 1024 * 1024))
        resposta = client.post("/api/imagens/", {"arquivo": arquivo}, format="multipart", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("3 MiB", str(resposta.json()))

    def test_upload_geracao_e_recuperacao_api(self):
        self.client.force_login(self.criar_organizador())
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII="
        )
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory):
            resposta = self.client.post(
                "/api/imagens/", {"arquivo": SimpleUploadedFile("foto.png", png)}, format="multipart"
            )
            self.assertEqual(resposta.status_code, 201)
            self.assertTrue((Path(directory) / Imagem.objects.get().arquivo.name).exists())
            self.criar_imagens(15)
            resposta = self.client.post("/api/cartelas/", {"participante": str(uuid.uuid4())}, format="json")
            self.assertEqual(resposta.status_code, 201)
            codigo = resposta.json()["codigo"]
            recuperada = self.client.get(f"/api/cartelas/{codigo}/")
            self.assertEqual(len(recuperada.json()["imagens"]), 16)
            self.assertFalse(recuperada.json()["venceu"])


class ConcorrenciaTests(TransactionTestCase):
    def test_geracao_simultanea_nao_repete_combinacao(self):
        if connection.vendor == "sqlite" and "memory" in str(connection.settings_dict["NAME"]):
            self.skipTest("Use DJANGO_TEST_DB com um arquivo SQLite para testar concorrência.")
        Imagem.objects.bulk_create([Imagem(arquivo=f"foto{i}.jpg") for i in range(16)])
        barreira = Barrier(4)

        def gerar(_):
            close_old_connections()
            try:
                barreira.wait(timeout=10)
                try:
                    return str(gerar_cartela(uuid.uuid4())[0].codigo)
                except GeracaoIndisponivel:
                    return None
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=4) as pool:
            resultados = list(pool.map(gerar, range(4)))
        self.assertEqual(sum(codigo is not None for codigo in resultados), 1)
        self.assertEqual(Cartela.objects.count(), 1)

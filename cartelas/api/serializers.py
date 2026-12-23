from rest_framework import serializers


class GeracaoSerializer(serializers.Serializer):
    participante = serializers.UUIDField()


class ImagemSerializer(serializers.Serializer):
    arquivo = serializers.FileField()

    def validate_arquivo(self, arquivo):
        if arquivo.size > 3 * 1024 * 1024:
            raise serializers.ValidationError("O limite por imagem é 3 MiB.")
        header = arquivo.read(12)
        arquivo.seek(0)
        if not (header.startswith(b"\xff\xd8\xff") or
                header.startswith(b"\x89PNG\r\n\x1a\n") or
                (header[:4] == b"RIFF" and header[8:12] == b"WEBP")):
            raise serializers.ValidationError("Envie uma imagem JPG, PNG ou WEBP válida.")
        return arquivo


class ResetSerializer(serializers.Serializer):
    confirmacao = serializers.CharField()

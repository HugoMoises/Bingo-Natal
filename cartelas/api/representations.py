from urllib.parse import unquote, urlsplit

from ..services import verificar_vitoria


def imagem_json(imagem):
    nome = unquote(urlsplit(imagem.arquivo.name).path.rsplit("/", 1)[-1])
    return {"id": imagem.pk, "url": imagem.arquivo.url, "nome": nome}


def cartela_json(cartela):
    return {
        "codigo": str(cartela.codigo),
        "imagens": [
            {**imagem_json(c.imagem), "posicao": c.posicao}
            for c in cartela.celula_set.select_related("imagem").order_by("posicao")
        ],
        "venceu": verificar_vitoria(cartela),
    }

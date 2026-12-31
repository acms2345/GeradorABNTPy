from .origensDados import *

from enum import Enum
from dataclasses import dataclass

class Gravidade (str, Enum):
    INFO = "info"
    ATENCAO = "atencao"          # confira este campo
    INCOMPLETA = "incompleta"    # falta campo obrigatório do tipo

@dataclass(frozen=True)
class Aviso:
    campo: str
    codigo: str                  # estável: é o que testes e frontend usam
    gravidade: Gravidade
    origem: str | None = None    # origem bruta, para depuração


ORIGENS_FRACAS = {   # campo -> {origem: código}
    "type": {ORIGEM_FALLBACK_PADRAO: "TIPO_ASSUMIDO", ORIGEM_PRESUNCAO_DOI: "TIPO_PRESUMIDO"},
    "title": {ORIGEM_H1: "TITULO_FRACO", ORIGEM_TITLE: "TITULO_FRACO"},
    "container-title": {ORIGEM_DOMINIO: "CONTAINER_FRACO",
                        "JSON-LD:publisher": "CONTAINER_FRACO"},
    "author": {ORIGEM_NOMEDOSITE: "AUTOR_INFERIDO"},
}
GRAVIDADE = {"TIPO_ASSUMIDO": Gravidade.ATENCAO, "TIPO_PRESUMIDO": Gravidade.INFO,
             "TITULO_FRACO": Gravidade.ATENCAO, "CONTAINER_FRACO": Gravidade.ATENCAO,
             "AUTOR_INFERIDO": Gravidade.ATENCAO}

OBRIGATORIOS = {
    "article-journal":   ("title", "container-title", "issued"),
    "article-newspaper": ("title", "container-title", "issued"),
    "post-weblog":       ("title", "container-title"),
    "webpage":           ("title",),
    "thesis":            ("title", "author", "publisher", "issued"),
    "report":            ("title", "issued"),
}

def gerarAvisos(dados: dict, fontes: dict) -> list[Aviso]:
    """Essa função gera os avisos referentes a alguns possíveis dados
    mais desconfiáveis."""
    avisos, tipo = [], dados.get("type")
    for campo, origem in fontes.items():
        lista = origem if isinstance(origem, list) else [origem]   # autor é lista
        if ORIGEM_USUARIO in lista:
            continue                      # corrigido pelo usuário: não avisar
        for o in lista:
            cod = ORIGENS_FRACAS.get(campo, {}).get(o)
            if cod:
                avisos.append(Aviso(campo, cod, GRAVIDADE[cod], o))
                break
    for campo in OBRIGATORIOS.get(tipo, ()):
        if not dados.get(campo):
            avisos.append(Aviso(campo, "CAMPO_AUSENTE", Gravidade.INCOMPLETA))
    if not dados.get("author") and tipo not in ("thesis", "report"):
        avisos.append(Aviso("author", "SEM_AUTOR", Gravidade.INFO))
    return avisos
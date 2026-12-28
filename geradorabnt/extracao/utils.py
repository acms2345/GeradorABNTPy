from bs4 import BeautifulSoup
import json

def _nome(valor):
    """Normaliza str | dict | list em str (ou None)."""
    if isinstance(valor, list):
        valor = valor[0] if valor else None
    if isinstance(valor, dict):
        valor = valor.get("name")
    if isinstance(valor, str):
        return valor.strip() or None
    return None

def _meta(soup: BeautifulSoup, *chaves):
    """Procura em name= e property=, na ordem das chaves."""
    for chave in chaves:
        tag = (soup.find("meta", attrs={"name": chave})
               or soup.find("meta", attrs={"property": chave}))
        if tag and tag.get("content", "").strip():
            return tag["content"].strip()
    return None

def _metaComOrigem(soup: BeautifulSoup, *chaves):
    for chave in chaves:
        for atributo in ("name", "property"):
            tag = soup.find("meta", attrs={atributo: chave})
            if tag and tag.get("content", "").strip():
                return tag["content"].strip(), f"meta[{atributo}='{chave}']"
    return None, "ausente"

def carregarJSONLD(jsonldsPuros):
    listaJSONLDs = []
    
    for scriptTag in jsonldsPuros:
        try:
            conversao = json.loads(scriptTag.string)
            listaJSONLDs.append(conversao)
        except (json.JSONDecodeError, TypeError):
            continue
    
    return listaJSONLDs
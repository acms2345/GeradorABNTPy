from urllib.parse import urlparse
from bs4 import BeautifulSoup

import json
from datetime import date, datetime
import re

from citeproc import CitationStylesStyle, CitationStylesBibliography
from citeproc import formatter
from citeproc import Citation, CitationItem
from citeproc.source.json import CiteProcJSON

from importlib.resources import files

import unicodedata

from typing import Literal, TypeAlias



CAMINHO_CSL = files("geradorabnt").joinpath("ibict-abnt.csl")


bibliografiasPorPasta = {} 
dadosPorPasta = {} 

def criarBibliografia(dados_json, idBibliografia, formatador=formatter.plain):
    """Inicializa a fonte de dados e o motor do CSL.
    Ela recebe os dados JSON (obtidos em `obterDadosABNT()`), o ID de acesso à
    pasta da bibliografia em específico, e formatador (com o padrão sendo o `formatter.plain`,
    mas também aceita `formatter.html` e `formatter.rst`)."""


    fonte = CiteProcJSON(dados_json)
    estilo = CitationStylesStyle(CAMINHO_CSL, locale='pt-BR', validate=False)
    
    bibliografia = CitationStylesBibliography(estilo, fonte, formatador)
    bibliografiasPorPasta[idBibliografia] = bibliografia

    return bibliografia


def citacaoInLine(dadosABNT: dict | list[dict], pasta: str, formatador=formatter.plain):
    """Essa função recebe os dados obtidos por  `obterDadosABNT()` e por
    meio desses cria a citação de texto (modelo (FULANO, 2026)) para a fonte. 
    A função aceita a dict dos `dadosABNT` e também aceita uma lista com várias dicts."""

    if isinstance(dadosABNT, list):
        for dictABNT in dadosABNT:
            citacaoInLine(dadosABNT=dictABNT, pasta=pasta, formatador=formatador)
        return

    id = dadosABNT.get('id')

    citacao = Citation([CitationItem(id)])
    dadosBibliograficos = [dadosABNT]

    if pasta in dadosPorPasta:
        if dadosABNT in dadosPorPasta[pasta]:
            bibliografia = bibliografiasPorPasta[pasta]
        else:            
            dadosPorPasta[pasta].append(dadosABNT)

            dadosBibliograficos = dadosPorPasta[pasta]
            bibliografia = criarBibliografia(dados_json=dadosBibliograficos, idBibliografia=pasta, formatador=formatador)
            


    else:
        dadosPorPasta[pasta] = [dadosABNT]  # Cria a lista com o primeiro item
        bibliografia = criarBibliografia(dados_json=dadosBibliograficos, idBibliografia=pasta, formatador=formatador)

        
        bibliografia.register(citacao)

    

    try:
        bibliografia = bibliografiasPorPasta[pasta]
    except KeyError:
        bibliografia = criarBibliografia(dados_json=dadosBibliograficos, idBibliografia=pasta, formatador=formatador)

    
    citacao = Citation([CitationItem(id)])
    bibliografia.register(citacao)

    return bibliografia.cite(citacao, lambda x: None)
    

    
    

def citacaoRef(pasta: str, url: str):
    """Retorna a referência bibliográfica do site.
    
    Por pormenores da biblioteca usada, ela SEMPRE deve ser usada DEPOIS da `citacaoInLine()`."""
    
    bibliografia = bibliografiasPorPasta[pasta]
    if bibliografia is None:
        return "Erro: Você precisa chamar citacaoInLine antes de gerar a referência."
    

    # 1. Encontra a posição (índice) que a chave ocupa dentro daquela bibliografia
    # O citeproc armazena a ordem em 'keys' dentro do objeto do estilo
    indice_no_estilo = bibliografia.keys.index(url.lower())
    #Obs.: foi descoberto em testes que o 'bibliografia.keys' só guarda as
    #coisas em minúsculo. Por isso, há o 'url.lower()'.
    
    
    if indice_no_estilo is not None:
        # 2. Renderiza a lista da bibliografia e extrai exatamente o item daquele índice
        lista_formatada = bibliografia.bibliography()
        
        return str(lista_formatada[indice_no_estilo])

    
    
    
    return "Nenhuma referência encontrada."

def limparPasta(pasta):
    dadosPorPasta.pop(pasta, None)
    bibliografiasPorPasta.pop(pasta, None)



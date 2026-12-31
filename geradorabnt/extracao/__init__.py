from bs4 import BeautifulSoup

from datetime import date
from ..tiposCitacao import TipoCitacao
from .utils import carregarJSONLD
from .obterDados import obterDOI, obterAnoPublicacao, obterAutorABNT, obterContainerTitleABNT, obterPublicadorArtigo, obterTipoCitacao, obterTituloABNT, obterVolumeArtigo
from .avisos import gerarAvisos

__all__ = ["obterDadosABNT", "obterDadosABNTComFontes", "gerarAvisos"]


def obterDadosABNT(soup: BeautifulSoup, 
                   urlSite:str, 
                   debug: bool | None=None, 
                   tipoCitacaoSolicitado: TipoCitacao | None=None) -> dict:
    """Usa o mesmo sistema de `obterDadosABNTComFontes()`, mas retorna apenas
    os dados a serem usados em `citacaoInLine()`."""
    
    dados, _ = obterDadosABNTComFontes(soup=soup, 
                                       urlSite=urlSite, 
                                       debug=debug, 
                                       tipoCitacaoSolicitado=tipoCitacaoSolicitado)
    return dados
    
def obterDadosABNTComFontes(soup: BeautifulSoup, 
                   urlSite:str, 
                   debug: bool | None=None, 
                   tipoCitacaoSolicitado: TipoCitacao | None=None):
    """
    A presente função coleta os dados necessários para criar a
    citação, conforme o solicitado no CSL.

    Os dados obtidos são:

        'author' : autor,
        'title' : tituloCompleto, 
        'accessed' : {a data de acesso - informações no modelo ano-mês-dia}, 
        'URL' : urlSite,
        'container-title' : nomeSite,
        'id' : urlSite,
        'type': tipoCitacao (como exatamente a citação deve ser organizada)

        'DOI',
        'publisher' : publicadorArtigo
    
    Esses são retornados em uma tupla com dois dicionários:
    - Um referente aos dados,
    - E outra referente à origem dos dados.

    Primeiro, é feita a análise para saber se o site possui um JSON-LD, 
    arquivo de indexação de busca que pode servir como base de obtenção.
    Se tiver, coleta-se as informações com base nele.

    Senão, há o fallback individual para cada informação.

    Cada função individual retorna uma tupla de dois valores: 
    o valor em si e a descrição de sua origem (em string).
    """

    autor = []
    tituloCompleto= None
    nomeSite = None
    anoPublicacao = None
    

    dadosSite = None

    JSONLD = soup.find_all('script', type='application/ld+json')

    if JSONLD:
        for dadosSiteTeste in carregarJSONLD(JSONLD):
            try:
                if dadosSiteTeste.get('author', {}) or dadosSiteTeste.get('headline'): 
                    dadosSite = dadosSiteTeste
                    break
                

            except AttributeError:
                
                if isinstance(dadosSiteTeste, list):
                    for dadosTesteIndividual in dadosSiteTeste:
                        if dadosTesteIndividual.get('author') or dadosTesteIndividual.get('headline'):
                            dadosSite = dadosTesteIndividual
                            break
            
            if dadosSite is not None: break

    doi, origemDOI = obterDOI(soup, dadosSite)  
    volumeArtigo, origemVolumeArtigo = obterVolumeArtigo(soup)

    tipoCitacao, origemTipoCitacao = obterTipoCitacao(dadosSite, soup, doiObtido=doi, tipoSolicitado=tipoCitacaoSolicitado)
    tituloCompleto, origemTituloCompleto = obterTituloABNT(soup, dadosSite)
    nomeSite, origemNomeSite = obterContainerTitleABNT(soup=soup, dadosJSONSite=dadosSite, tipoCitacao=tipoCitacao, url=urlSite)
    publicadorArtigo, origemPublicadorArtigo = obterPublicadorArtigo(soup=soup, containerTitle=nomeSite, dadosJSONLDSite=dadosSite, tipo=tipoCitacao)
    anoPublicacao, origemAnoPublicacao = obterAnoPublicacao(dadosSite, soup)
    autor, origemAutor = obterAutorABNT(soup, dadosSite, nomeSite, urlSite)
        
    dataAcessoInfo = date.today()        

       
    #Montagem da lista para retorno

    dados = {
        "title" : tituloCompleto, 
        "accessed" : {"date-parts": [[dataAcessoInfo.year, dataAcessoInfo.month, dataAcessoInfo.day]]}, 
        "URL" : urlSite,
        "publisher" : publicadorArtigo,
        "container-title" : nomeSite,
        "type" : tipoCitacao,
        "id" : urlSite.lower()
    }

    if autor != []:
        dados["author"] = autor

    if anoPublicacao is not None:
        dados['issued'] = {"date-parts" : [[anoPublicacao]]}

    if doi is not None:
        dados["DOI"] = doi

    if volumeArtigo is not None:
        dados['volume'] = volumeArtigo

    if debug:
        print(f"Debug GeradorABNT: Dados extraídos da fonte {urlSite}:")
        print(dados)

    fontesDados = {
        "author": origemAutor,
        "title": origemTituloCompleto,
        "accessed": "data atual",
        "URL": "URL inserida",
        "container-title": origemNomeSite,
        "DOI": origemDOI,
        'volume': origemVolumeArtigo,
        'issued': origemAnoPublicacao,
        "type": origemTipoCitacao,
        "publisher": origemPublicadorArtigo
    }

    return dados, fontesDados
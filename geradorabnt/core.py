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

def _nome(valor):
    """Normaliza str | dict | list em str (ou None)."""
    if isinstance(valor, list):
        valor = valor[0] if valor else None
    if isinstance(valor, dict):
        valor = valor.get("name")
    if isinstance(valor, str):
        return valor.strip() or None
    return None

def _meta(soup, *chaves):
    """Procura em name= e property=, na ordem das chaves."""
    for chave in chaves:
        tag = (soup.find("meta", attrs={"name": chave})
               or soup.find("meta", attrs={"property": chave}))
        if tag and tag.get("content", "").strip():
            return tag["content"].strip()
    return None

def _metaComOrigem(soup, *chaves):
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

def obterDOI(soup: BeautifulSoup, dadosJSONLDSite):
    def verificarDOIdeStr(texto):
        if not isinstance(texto, str):
            return None
        texto_limpo = texto.replace('https://doi.org/', '').replace('http://doi.org/', '').replace('doi.org/', '')
        match = PADRAO_DOI.search(texto_limpo)
        return match.group(0) if match else None

    
    if dadosJSONLDSite:
        PADRAO_DOI = re.compile(r'10\.\d{4,9}/[-._;()/:A-Za-z0-9]+')

        candidatos = [] #Possíveis campos para encontrar o DOI

        identifierMeta = dadosJSONLDSite.get('identifier')
        if isinstance(identifierMeta, dict):
            candidatos.append((identifierMeta.get('value'), "JSON-LD:identifier.value"))
        elif isinstance(identifierMeta, str):
            candidatos.append((identifierMeta, "JSON-LD:identifier"))

        if dadosJSONLDSite.get('@id'):
            candidatos.append((dadosJSONLDSite.get('@id'), "JSON-LD:@id"))
        if dadosJSONLDSite.get('sameAs'):
            candidatos.append((dadosJSONLDSite.get('sameAs'), "JSON-LD:sameAs"))

        for candidato, origem in candidatos:
            verificacaoDOI = verificarDOIdeStr(candidato)
            if verificacaoDOI is not None:
                return verificacaoDOI, origem 
    
    metadadoDOI = soup.find('meta', attrs={'name': 'citation_doi'})

    if metadadoDOI:
        return metadadoDOI.get('content'), "meta[name='citation_doi']"

    return None, "ausente"

def obterVolumeArtigo(soup: BeautifulSoup):
    metaCitVolume = soup.find('meta', attrs={'name': 'citation_volume'})
    if metaCitVolume is not None:
        return metaCitVolume.get('content'), "meta[name='citation_volume']"

    return None, "ausente"

def obterPublicadorArtigo(soup, containerTitle, dadosJSONLDSite, tipo=None):
    candidatos = []

    if tipo == "thesis":
        candidatos.append(_metaComOrigem(soup, "citation_dissertation_institution"))
    elif tipo == "report":
        candidatos.append(_metaComOrigem(soup, "citation_technical_report_institution"))

    if isinstance(dadosJSONLDSite, dict):
        candidatos.append((_nome(dadosJSONLDSite.get("publisher")), "JSON-LD:publisher"))

    candidatos.append(_metaComOrigem(soup, "citation_publisher", "publisher",
                            "DC.publisher", "dc.publisher"))

    publisher, origem = next(((valor, fonte) for valor, fonte in candidatos if valor), (None, "ausente"))

    if (publisher and containerTitle
            and publisher.strip().casefold() == containerTitle.strip().casefold()):
        return None, f"{origem} descartado por ser igual a container-title"
    
    return publisher, origem

TipoCitacao: TypeAlias = Literal[
    "article-newspaper",
    "article-journal",
    "post-weblog",
    "thesis",
    "report",
    "webpage",
]
TIPOS_CITACAO = {
    "article-newspaper",
    "article-journal",
    "post-weblog",
    "thesis",
    "report",
    "webpage",
}

def obterTipoCitacao(dadosJSONSite, soup: BeautifulSoup, doiObtido: str | None=None, tipoSolicitado: TipoCitacao |None=None):
    '''Identifica o tipo de citação (para artigos, para sites, etc.) que deve ser usado
    para esse site.
    
    De acordo com os tipos declarados no CSL.'''

    if tipoSolicitado is not None:
        if tipoSolicitado in TIPOS_CITACAO:
            return tipoSolicitado, "informado internamente no código"

        print("Erro: o tipo de citação solicitado não será usado. Verifique erros de digitação.")

    MAPEAMENTOTIPOSCITACAO: dict[str, TipoCitacao] = {
        "NewsArticle": "article-newspaper",
        "ScholarlyArticle": "article-journal",
        "BlogPosting": "post-weblog"
    }
    if dadosJSONSite:
        if dadosJSONSite.get('@type'):
            tipoCitacaoDeclarado = dadosJSONSite.get('@type')
            if tipoCitacaoDeclarado in MAPEAMENTOTIPOSCITACAO:
                return MAPEAMENTOTIPOSCITACAO[tipoCitacaoDeclarado], "JSON-LD:@type"

    metaCitDissert = soup.find('meta', attrs={'name': 'citation_dissertation_institution'})
    if metaCitDissert is not None:
        return "thesis", "meta[name='citation_dissertation_institution']"
    
    metaCitTechnReport = soup.find('meta', attrs={'name': 'citation_technical_report_institution'})
    if metaCitTechnReport is not None:
        return "report", "meta[name='citation_technical_report_institution']"
    
    if soup.find('meta', attrs={'name': 'citation_journal_title'}):
        return "article-journal", "meta[name='citation_journal_title']"

    if doiObtido is not None:
        return "article-journal", "presumido pela presença do DOI"
    

    return 'webpage', "fallback" #Fallback padrão

def obterTituloABNT(soup: BeautifulSoup, dadosJSONSite):
    metaCitTitle = soup.find('meta', attrs={'name': 'citation_title'})
    if metaCitTitle:
        return metaCitTitle.get('content'), "meta[name='citation_title']"
    if dadosJSONSite:
        if dadosJSONSite.get('name'):
            return dadosJSONSite.get('name'), "JSON-LD:name"
        if dadosJSONSite.get('headline'):
            return dadosJSONSite.get('headline'), "JSON-LD:headline"
    if soup.find('h1'):
        return (soup.find('h1')).get_text(), "<h1>"
    
    #Se tudo falhar...
    return (soup.title).get_text(), "<title>"

def obterAutorABNT(soup: BeautifulSoup, dadosSite, nomeSite: str | None = None, urlSite: str | None = None):
    """Essa função deve retornar o que o ibict-abnt.csl espera:
    
    - Para autores: family: sobrenome e given : restanteDoNome
    - Para organizações: literal: nome """

    def repartirNomeAutor(
        nome: str | None = None,
        given_name: str | None = None,
        family_name: str | None = None,
        tipo: str | None = None,
    ) -> dict[str, str] | None:
        """Focada em nomes de pessoas, é feita a separação do nome em nome ('given') e sobrenome ('family'), 
        conforme o esperado pelo CSL."""

        def limpar(valor: str | None) -> str:
            return valor.strip() if isinstance(valor, str) else ""

        nome = limpar(nome)
        given_name = limpar(given_name)
        family_name = limpar(family_name)
        tipo = limpar(tipo)

        if not nome and not given_name and not family_name:
            return None

        if tipo.lower() == "organization":
            valor_literal = nome or " ".join(
                parte for parte in (given_name, family_name) if parte
            )
            return {"literal": valor_literal.upper()}

        campos_separados_validos = (
            bool(given_name)
            and bool(family_name)
            and "," not in given_name
            and "," not in family_name
            and not (
                nome
                and " ".join((given_name, family_name)).casefold()
                == nome.casefold()
            )
        )

        if campos_separados_validos:
            return {
                "family": family_name.upper(),
                "given": given_name,
            }

        if not nome:
            nome = " ".join(
                parte for parte in (given_name, family_name) if parte
            )

        if not nome:
            return None

        if "," in nome:
            parte_sobrenome, parte_nome = nome.split(",", 1)

            parte_sobrenome = parte_sobrenome.strip()
            parte_nome = parte_nome.strip()

            if not parte_sobrenome or not parte_nome:
                return None

            # Exceção: "João Silva, Jr." não deve ser tratado como
            # "Sobrenome, Nome".
            if parte_nome.casefold() in {
                "jr",
                "jr.",
                "filho",
                "neto",
                "sobrinho",
            }:
                tokens = nome.split()
                if len(tokens) < 2:
                    return None

                return {
                    "family": tokens[-1].upper(),
                    "given": " ".join(tokens[:-1]),
                }

            return {
                "family": parte_sobrenome.upper(),
                "given": parte_nome,
            }

        tokens = nome.split()

        if len(tokens) == 1:
            return {"family": tokens[0].upper(), "given": ""}

        return {
            "family": tokens[-1].upper(),
            "given": " ".join(tokens[:-1]),
        }

    def palavraEstaNaBlacklist(provavelNomeAutor: str):
        blacklist_exata = {
            'admin', 'administrator', 'root', 'system', 'sistema', 'webmaster', 'cms', 'wordpress', 'blogger',
            'none', 'null', 'nil', 'na', 'not applicable', 'unknown', 'desconhecido', 'undefined', 'indefinido',
            'teste', 'test', 'author', 'autor', 'editor', 'writer', 'staff', 'contributor', 'contribuidor', 'colaborador',
            'anonymous', 'anon', 'anonimo', 'user', 'usuario', 'guest', 'visitante', 'convidado', 'profile', 'perfil',
            'membro', 'member', 'site', 'website', 'homepage', 'web'
        }
        if provavelNomeAutor.lower() in blacklist_exata: return True

        return False

    autor = []
    fontes_autor = []

    def adicionarAutor(dadoAutor, origem):
        autor.append(dadoAutor)
        fontes_autor.append(origem)

    tipo_autor = None

        
    if dadosSite:
    
        autorDados = dadosSite.get('author', {})
        
        if autorDados:
            if isinstance(autorDados, list):
                for indice, autorIndividual in enumerate(autorDados):
                    origemAutorIndividual = f"JSON-LD:author[{indice}]"
                    
                    nomeCompleto = autorIndividual.get('name')
                    givenName = autorIndividual.get('givenName')
                    familyName = autorIndividual.get('familyName')

                    if nomeCompleto and palavraEstaNaBlacklist(nomeCompleto): continue

                    tipo_autor = autorIndividual.get('@type')

                    if nomeCompleto is not None and nomeSite and ((tipo_autor == 'Organization') or (nomeCompleto.strip().lower() == nomeSite.strip().lower())):
                        tipo_autor = 'Organization'

                        nomeCompleto = nomeCompleto.upper()

                        #autor.append({'literal' : nomeCompleto})
                        adicionarAutor({'literal' : nomeCompleto}, origemAutorIndividual)
                        continue

                
                    dictAutor = repartirNomeAutor(nomeCompleto, tipo=tipo_autor, given_name=givenName, family_name=familyName)

                    if dictAutor is not None: 
                        adicionarAutor(dictAutor, origemAutorIndividual) 
                    else: continue
        
            if isinstance(autorDados, dict):
                tipo_autor = autorDados.get('@type')
                
                nomeCompleto = autorDados.get('name')
                givenName = autorDados.get('givenName')
                familyName = autorDados.get('familyName')

                if nomeCompleto and not palavraEstaNaBlacklist(nomeCompleto):
                    
                    nomeSiteNorm = (nomeSite or '').strip().lower()
                    if tipo_autor == 'Organization' or (nomeSite is not None and nomeCompleto.strip().lower() == nomeSite.strip().lower()):
                        nomeCompleto = nomeCompleto.upper()
                        adicionarAutor({'literal' : nomeCompleto}, "JSON-LD:author.name")
                    elif nomeSiteNorm and nomeSiteNorm in nomeCompleto:
                        adicionarAutor({'literal' : nomeSite.upper()}, "JSON-LD:author.name")

                    dictAutor = repartirNomeAutor(nomeCompleto, tipo=tipo_autor, given_name=givenName, family_name=familyName)
                    
                    if dictAutor is not None: 
                        adicionarAutor(dictAutor, "JSON-LD:author")
                
    
    #Se, mesmo após a verificação do JSON-LD acima, os dados ainda não foram preenchidos...
    if autor == []:

        seletores_meta = [
        {'name': 'citation_author'},
        {'name': 'author'},
        {'property': 'article:author'}]

        for seletor in seletores_meta:
            # Conversão para lista, para verificar vários autores na mesma página
            if seletor == {'name': 'citation_author'}:
                metadadosAutores = soup.find_all('meta', attrs=seletor)
            else:
                metadado = soup.find('meta', attrs=seletor)
                metadadosAutores = [metadado] if metadado is not None else []
            for metadadosAutor in metadadosAutores:
                if not metadadosAutor or not metadadosAutor.get('content'):
                    continue

                nomeAutorTeste = metadadosAutor.get('content')
                if seletor == {'property': 'article:author'}:
                    if nomeAutorTeste.startswith(('http://', 'https://')):
                        continue
                # Se tem vírgula, pega só a primeira parte
                padrao_limpeza = r",\s*(do jornal|da redação|correspondente|colunista|enviado|especial|o|a)\b.*"

                # Substitui o padrão por nada e limpa espaços extras nas pontas
                nomeAutorTesteLimpo = re.sub(padrao_limpeza, "", nomeAutorTeste, flags=re.IGNORECASE).strip()

                nomeAutorTesteVerif = nomeAutorTesteLimpo.lower()
                nomeAutorTesteVerif = ''.join(c for c in unicodedata.normalize('NFD', nomeAutorTesteVerif)
                    if unicodedata.category(c) != 'Mn')
                
                if palavraEstaNaBlacklist(nomeAutorTesteVerif): continue

                if len(nomeAutorTesteVerif) < 3 or not any(c.isalpha() for c in nomeAutorTesteVerif):
                    continue
                termos_parciais = [
                    r'\bequipe\b', r'\bsuporte\b', r'\batendimento\b', r'\bredacao\b', 
                    r'\breporter\b', r'\breportagem\b', r'\bjornalismo\b', r'\bcomunicacao\b', 
                    r'\bconteudo\b', r'\bagencia\b'
                ]
                
                # Compila os termos em uma única expressão regular separada por "OU" (|)
                regex_parcial = re.compile('|'.join(termos_parciais))
                
                if regex_parcial.search(nomeAutorTesteVerif):
                    continue
                
                
                dictAutor = repartirNomeAutor(nome=nomeAutorTesteLimpo)
                                
                if dictAutor is not None: 
                    adicionarAutor(dictAutor, f"meta[{str(seletor.keys())}={str(seletor.values())}]")

    if autor == [] and nomeSite is not None:
        #A seguir: verificação de sites institucionais
        tlds_institucionais = [
            ".gov.br",
            ".gov",
            ".edu.br",
            ".edu",
            ".jus.br",
            ".leg.br",
        ]
        dominioURL = urlparse(url=urlSite).netloc.lower()

        if any(dominioURL.endswith(tld) for tld in tlds_institucionais):
            adicionarAutor({'literal' : nomeSite}, "nome do site")

            return autor, fontes_autor

    return autor, fontes_autor

        
def obterContainerTitleABNT(soup: BeautifulSoup, dadosJSONSite, tipoCitacao: TipoCitacao):
    '''Essa função obtém o título da obra maior que contém o item citado. 
    O que ela guarda depende do tipo:

    - `article-journal`: nome do periódico
    - `article-newspaper`: nome do jornal
    - webpage e post-weblog: nome do site ou blog
    - thesis e report: não utiliza esse campo.
        '''

    if tipoCitacao in ('thesis', 'report'):
        return None, "não cabe ao conteúdo coletado"
    elif tipoCitacao == 'article-journal':
        metaCitJournalTitle = soup.find('meta', attrs={'name': 'citation_journal_title'})
        if metaCitJournalTitle:
            return metaCitJournalTitle.get('content'), "meta[name='citation_journal_title']"
    
    if dadosJSONSite:
        nomeSiteDados = dadosJSONSite.get('publisher')

        if isinstance(nomeSiteDados, str) and nomeSiteDados.strip():
            return nomeSiteDados.strip(), "JSON-LD:publisher"

        if isinstance(nomeSiteDados, list):
            nomeSiteDados = nomeSiteDados[0] if nomeSiteDados else None
            return (nomeSiteDados.strip(), "JSON-LD:publisher") if nomeSiteDados.strip() else (None, "ausente")

        if isinstance(nomeSiteDados, dict):
            publisherName = nomeSiteDados.get('name')
            if publisherName:
                return publisherName, "JSON-LD:publisher.name"
            
        if dadosJSONSite.get('name'):
            return dadosJSONSite.get('name'), "JSON-LD:name"
    
    meta_site = soup.find("meta", property="og:site_name")

    if meta_site:
        nome_site = meta_site.get("content")
        return nome_site, "meta[og:site_name.content]"

    #Se nenhuma parte acima encontrar valor 
    # (um caso hipotético e provavelmente impossível de ocorrer)...
    return None, "ausente"
    
def obterAnoPublicacao(dadosJSONSite, soup: BeautifulSoup):
    if dadosJSONSite:
        dataPublicacao = dadosJSONSite.get('datePublished')
        if dataPublicacao:
            if isinstance(dataPublicacao, (int, float)):
                return int(dataPublicacao), "JSON-LD:datePublished"
            elif isinstance(dataPublicacao, str):
                verificacao = re.search(r'\d{4}', dataPublicacao)
                if verificacao:
                    return int(verificacao.group(0)), "JSON-LD:datePublished"
                try:
                    return datetime.fromisoformat(dataPublicacao).year, "JSON-LD:datePublished"
                except:
                    pass

    #Se a verificação do JSON-LD falhar... Observa-se os metadados.

    metaDadosPossiveisData = [
        {'name': 'citation_publication_date'},
        {'name': 'citation_date'},
        {'property': 'article:published_time'},
    ]
    for metadado in metaDadosPossiveisData:
        meta_site = soup.find("meta", attrs=metadado)

        if meta_site:
            anoPublicacao = meta_site.get("content")
            if isinstance(anoPublicacao, (int, float)):
                return int(anoPublicacao), f"meta[{str(metadado.keys())}={str(metadado.items())}.content]"  
            elif isinstance(anoPublicacao, str):
                verificacao = re.search(r'\d{4}', anoPublicacao)
                if verificacao:
                    return int(verificacao.group(0)), f"meta[{str(metadado.keys())}={str(metadado.items())}.content]"
                else:
                    try:
                        return datetime.fromisoformat(anoPublicacao).year, f"meta[{str(metadado.keys())}={str(metadado.items())}.content]"
                    except:
                        pass
        else: 
            continue
        
    #Se tudo falhar...
    return None, "ausente"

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
    
    Esses são retornados em um dicionário 
    (para compatibilidade com o citeproc e o CSL).

    Primeiro, é feita a análise para saber se o site possui um JSON-LD, 
    arquivo de indexação de busca que pode servir como base de obtenção.
    Se tiver, coleta-se as informações com base nele.

    Senão, há o fallback individual para cada informação.

    Cada função individual retorna uma tupla de dois valores: 
    o valor em si e a descrição de sua origem (em string).
    """

    #Essa é a estrutura a ser seguida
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
    nomeSite, origemNomeSite = obterContainerTitleABNT(soup=soup, dadosJSONSite=dadosSite, tipoCitacao=tipoCitacao)
    publicadorArtigo, origemPublicadorArtigo = obterPublicadorArtigo(soup=soup, containerTitle=nomeSite, dadosJSONLDSite=dadosSite, tipo=tipoCitacao)
    anoPublicacao, origemAnoPublicacao = obterAnoPublicacao(dadosSite, soup)
    autor, origemAutor = obterAutorABNT(soup, dadosSite, nomeSite, urlSite)
        
    dataAcessoInfo = date.today()        

       
    #Montagem da lista para retorno

    dados = {
        "author" : autor,
        "title" : tituloCompleto, 
        "accessed" : {"date-parts": [[dataAcessoInfo.year, dataAcessoInfo.month, dataAcessoInfo.day]]}, 
        "URL" : urlSite,
        "publisher" : publicadorArtigo,
        "container-title" : nomeSite,
        "type" : tipoCitacao,
        "id" : urlSite.lower()
    }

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



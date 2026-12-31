from geradorabnt import citacaoInLine, citacaoRef, obterDadosABNTComFontes, gerarAvisos
# from geradorabnt.extracao.avisos import Aviso
from citeproc import formatter
import requests
import re
import unicodedata
from bs4 import BeautifulSoup


while True:

    url = input("Insira a URL da fonte (ou digite 'sair' para fechar o programa): ")

    if url == 'sair': break


    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    try:
        doc = requests.get(url, headers=headers)

        if doc.status_code == 200:
            soup = BeautifulSoup(doc.content, 'html.parser')

            pastaEscolha = input("Em qual pasta irás salvar?: ")

            pasta = unicodedata.normalize('NFKD', pastaEscolha).encode('ASCII', 'ignore').decode('ASCII')

            pasta = pasta.replace(" ", "_")

            pasta = re.sub(r'[\\/*?:"<>|]', "", pasta)

            nome_limpo = re.sub(r'[^a-zA-Z0-9_-]', '', pasta)


            dadosABNT, dadosOrigem = obterDadosABNTComFontes(soup=soup, urlSite=url)

            print(citacaoInLine(dadosABNT=dadosABNT, pasta=nome_limpo, formatador=formatter.plain))
            print(citacaoRef(pasta=nome_limpo, url=url))

            print("ORIGEM DOS DADOS:")
            for chave, valor in dadosOrigem.items():
                print(f"{chave}: {valor}")

            print("AVISOS QUANTO A COLETA DOS DADOS:")
            for aviso in gerarAvisos(dados=dadosABNT, fontes=dadosOrigem):
                print(f"'{aviso.campo}': {aviso.codigo} ({aviso.gravidade})")

        else:
            print(f"Erro ao ler fonte. Código do erro: {doc.status_code}")
    except (TypeError, AttributeError, KeyError) as excecao:
        print(f"Erro ao criar a citação: {str(excecao)}")
    except requests.exceptions.RequestException as excecao:
        print(f"Erro ao acessar o site: {str(excecao)}")
    except Exception as excecao:
        print(f"Erro genérico no sistema: {str(excecao)}")




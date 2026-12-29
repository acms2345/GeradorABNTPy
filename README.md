# GeradorABNTPy
![Estatísticas de tempo do Hackatime](https://hackatime.hackclub.com/api/v1/badge/acms2345/acms2345/GeradorABNTPy)

Um sistema para criação de citações, no formato da Associação Brasileira de Normas Técnicas (ABNT), de sites. É obtida a URL, e com ela, o sistema entra no site, coleta os dados necessários e realiza a montagem da citação.
Ele foi feito para ser integrável com outros sistemas e softwares que utilizem a linguagem Python, podendo ser utilizado como biblioteca integrada.

Esse sistema está sendo feito com base na NBR 6023 (3ª edição).

Para testes dos resultados das referências: [https://acms2345.github.io/demos/geradorabnt](https://acms2345.github.io/demos/geradorabnt).

## Sobre a estrutura

### Arquivos

Os arquivos atuais são:
```text
GeradorABNTPy
├── pyproject.toml
├── README.md
├── LICENSE
├── play.py                 # Arquivo para testes da biblioteca
├── .gitignore
└── geradorabnt/
    ├── __init__.py         # Exporta as funções do pacote
    ├── bibliographies.py   # Contém as funções `citacaoInLine`, `citacaoRef`, `criarBibliografia` e `limparPasta`.
    ├── tiposCitacao.py     # Contém a lista dos tipos de citação tratados (utilitário para outros arquivos)
    ├── ibict-abnt.csl      # O arquivo CSL que estrutura as referências e citações
    └── extracao/           # Conjunto de arquivos responsáveis pela coleta dos dados
        ├── __init__.py     # Contém as funções `obterDadosABNT` e `obterDadosABNTComFontes`, e as exporta
        ├── obterDados.py   # Contém as subfunções responsáveis por coletar cada informação
        └── utils.py        # Contém funções utilitárias internas.
```

> Está sendo usado o arquivo CSL (Citation Style Language) feito pelo Instituto Brasileiro de Informação em Ciência e Tecnologia (Ibict) para organizar a citação no formato ABNT; arquivo este que está sob a licença CC BY-SA 3.0 e que foi modificado em poucas linhas quanto a delimitadores de informação para garantir melhor estruturação da citação.
[Link para o estilo ABNT aqui](https://www.zotero.org/styles?q=id%3Ainstituto-brasileiro-de-informacao-em-ciencia-e-tecnologia-abnt).


### "Como usar o código?"

Após baixar o repositório, instale as dependências do código via PIP:

```bash
pip install .
```

O código está adaptado para ser usado anexado a outros códigos. Então, caso desejado, é possível coletar apenas a pasta `geradorabnt/` e importar para seu código:
```python
from geradorabnt import obterDadosABNT, citacaoInLine, citacaoRef

#Outras importações necessárias...
import requests
from bs4 import BeautifulSoup


from geradorabnt import limparPasta, obterDadosABNTComFontes #Opcional, a depender do uso
```
> **As importações do módulo `requests` e da biblioteca `bs4` são necessárias**, já que as funções do `geradorabnt` apenas recebem os dados do site já coletados pelo BS4. 

> A importação `from citeproc import formatter` da biblioteca `citeproc-py` é necessária caso a citação precise sair no formato HTML ou RSV.

Para conferir um fluxo completo de uso, recomendo olhar a estrutura do arquivo `play.py`.

Explicando as principais funções:

| Nome da função  | O que ela faz |
| --------------  | ------------- |
| `obterDadosABNT`| Faz a coleta dos dados do site, e os retorna em dicionário (já no formato para ser usado na função `citacaoInLine`). |
| `obterDadosABNTComFontes` | Faz a mesma coleta de `obterDadosABNT`, mas retorna dois dicionários: um com os valores, e outro com a origem de cada valor na página (ex.: JSON-LD, metadados Highwire). |
| `citacaoInLine` | Ao receber os dados retornados pelas funções de obtenção, gera a chamada (citação de corpo de texto). |
| `citacaoRef` | Depois da função `citacaoInLine` ter sido executada, gera a referência bibliográfica da fonte. |

Para aqueles que apenas querem testar a criação das referências, **há a demonstração online do código** em [https://acms2345.github.io/demos/geradorabnt](https://acms2345.github.io/demos/geradorabnt).

### Sistema de pastas

O sistema atualmente tem uma base mais apropriada para o uso de pastas (você pode, por exemplo, separar referências entre as "pastas" 'quimica' e 'biologia'), mas ainda não conta com um sistema de salvamento local dessas. Há a função `limparPasta()`, mas é apenas feito o gerenciamento de memória dos dados.

## Limitações conhecidas
- Um erro quanto a própria norma vigente que está ocorrendo é o seguinte:
    
    A NBR 6023-2025 diz que:
    > "As referências, ordenadas em uma única lista, devem ser padronizadas quanto ao recurso [...]. **Isso não se aplica às obras sem indicação de autoria, ou de responsabilidade, cujo elemento de entrada seja o próprio título, já destacado pelo uso de letras maiúsculas na primeira palavra, incluindo artigo (definido ou indefinido) e palavra monossilábica iniciais (se houver)**." - Seção 6.7
    
    Porém, atualmente o Gerador não funciona assim.

    Por exemplo, ao obter a referência da Wikipedia, site esse que frequentemente não tem um único autor definido, a referência gerada é algo semelhante a:
    ```html
    ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. <b>Wikimedia Foundation, Inc.</b>. 2005. Disponível em: https://pt.wikipedia.org/wiki/Associa%C3%A7%C3%A3o_Brasileira_de_Normas_T%C3%A9cnicas. Acesso em: 29 dez. 2026.
    ```
    Enquanto, de acordo com a norma, deveria ser algo como:
    ```html
    ASSOCIAÇÃO Brasileira de Normas Técnicas. <b>Wikimedia Foundation, Inc.</b>. 2005. Disponível em: https://pt.wikipedia.org/wiki/Associa%C3%A7%C3%A3o_Brasileira_de_Normas_T%C3%A9cnicas. Acesso em: 29 dez. 2026.
    ```
    Mas, como isso é um erro no arquivo do Ibict, prefiri não alterá-lo e deixar essa falha apenas como conhecida.
- Alguns sites, como Gov.br, IBGE e outros não podem ser acessados pelo sistema por bloqueio de acesso de robôs.
- Atualmente, o algoritmo apenas faz o formato de referência para sites e posts online (HTML). Sites que geram seu HTML via JavaScript não podem ser lidos.

## Licença

Esse repositório está sob a licença MIT. Confira `LICENSE` para mais detalhes.
# Relatório

> [!CAUTION]
>
> - Você <ins>**não**</ins> **pode utilizar ferramentas de IA para escrever este relatório**.

## Identificação

- **Nome**: <mark>`Karina Ribeiro Martins`</mark>
- **Cartão UFRGS:** <mark>`00590451`</mark>

## Dados utilizados

> [!IMPORTANT]
>
> - Os dados utilizados devem ser informados como **links** para as fontes originais.
> - Se houver mais de um conjunto de dados, liste todos separadamente.
> - Para cada conjunto de dados, inclua também uma **descrição curta** explicando os dados.

1. **Dataset 1**: <mark>`https://datacommons.org/browser/Annual_Amount_Emissions_CarbonDioxide`</mark>
    * **Descrição curta**: <mark>`Variável de emissões anuais de CO2 por país, a fonte original é a OECD. Unidade: toneladas por ano. Período usado: 1990-2023`</mark>
2. **Dataset 2**: <mark>`https://datacommons.org/browser/Count_Person`</mark>
    * **Descrição curta**: <mark>`População por país, usada para calcular a emissão por habitante.`</mark>
3. **Dataset 3**: <mark>`https://www.naturalearthdata.com/downloads/110m-cultural-vectors/`</mark>
    * **Descrição curta**: <mark>`Contornos e centro geográfico dos países. Usado para desenhar o mapa.`</mark>

## Código-fonte da visualização

- **Arquivo principal**: <mark>`vis/vis3d.py`</mark>
- **Arquivos complementares (se houver)**: <mark>`vis/baixar_dados.py, vis/requirements.txt, vis/serie_co2.csv, vis/mundo_co2.csv, vis/ne_110m_admin_0_countries.geojson`</mark>

## Imagem da visualização gerada 

![Visualização resultante](vis/vis3d.png)
**Abrir a versão interativa**:<mark> `abrir vis/vis3d.html no navegador`.</mark>

## Descrição da visualização

### Legenda (*caption*)

<mark>`Mapa-múndi com colunas 3D que mostra as emissões anuais de CO₂ por país, de 1990 a 2023 (dados da OECD, obtidos via Data Commons). A altura de cada coluna é proporcional ao total emitido no ano, e a cor indica as emissões por habitante (toneladas por ano), em escala logarítmica de 0,3 a 30 t: quanto mais escura, maior a emissão por habitante (legenda no canto inferior direito do mapa). Abaixo, à esquerda, o ranking mostra os 10 maiores emissores do ano selecionado: o comprimento da barra cinza representa o total em Gt (bilhões de toneladas), e o quadrado ao lado, a emissão por habitante, na mesma escala de cor do mapa. À direita, o gráfico de linhas mostra a evolução dos quatro maiores emissores de 2023 (China, EUA, Índia e Rússia), com o ano no eixo x e as emissões em Gt no eixo y; a linha pontilhada marca o ano selecionado. O ano pode ser escolhido clicando nos números, arrastando o controle deslizante ou usando o botão "Animar", que percorre os anos com transições interpoladas. No mapa, é possível arrastar para girar, usar a roda do mouse para zoom e clicar nos botões de região para aproximar uma área. Ao passar o mouse sobre o topo de uma coluna, aparecem a posição do país, o total, a participação mundial e o valor por habitante. Clicar em uma barra ou quadrado do ranking leva o mapa até o país. Sete países ou territórios sem coordenadas (como Singapura e Bahrein) não têm coluna, e Arábia Saudita, Coreia do Norte, República Democrática do Congo e República do Congo não têm dados de 2021 a 2023.`</mark>

### Conclusão demonstrada pela visualização

<mark>`A China ultrapassou os EUA no total emitido em 2006, mas o menos óbvio aparece nos quadrados do ranking: em 2023, a China já emite mais CO₂ por habitante (8,0 t) que o Japão (7,5 t) e a Alemanha (6,6 t). Em 1990, um chinês emitia em média 1,8 t, menos de um sexto da média alemã (11,8 t). Os EUA ainda emitem 64% mais por habitante que a China (13,1 t contra 8,0 t), mas em 1990 emitiam mais de 10 vezes mais. Ou seja, o total chinês não se explica só pela população grande: por habitante, o país já está acima de várias economias ricas.`</mark>

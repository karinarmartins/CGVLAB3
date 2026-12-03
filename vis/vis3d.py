"""Visualização 3D interativa: quem mais emite CO2 no mundo, e como isso mudou de 1990 a 2023.

Mapa-múndi plano visto em perspectiva, com um cilindro 3D sobre cada país:
  - altura do cilindro = emissões totais de CO2 do país no ano
  - cor do cilindro    = emissões por habitante (t CO2/pessoa)
Um controle deslizante (e o botão ▶) percorre os anos de 1990 a 2023 de forma contínua
(entre dois anos os valores são interpolados; ao soltar, o controle volta ao ano inteiro mais próximo).
À direita: ranking dos 15 maiores emissores do ano escolhido e a evolução dos 4 maiores.

Dados:
  - Data Commons (https://datacommons.org): Annual_Amount_Emissions_CarbonDioxide (OECD), Count_Person
    -> gerados por baixar_dados.py (serie_co2.csv, mundo_co2.csv)
  - Natural Earth 1:110m (domínio público): contornos e centro de cada país
    -> ne_110m_admin_0_countries.geojson

Saídas (nesta pasta):
  - vis3d.html -> visualização interativa (abrir no navegador)
  - vis3d.png  -> imagem estática (ano 2023), para o relatório

Uso:  python vis3d.py
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import shapely
from plotly.subplots import make_subplots
from shapely.geometry import shape

PASTA = Path(__file__).resolve().parent
CSV = PASTA / "serie_co2.csv"
CSV_MUNDO = PASTA / "mundo_co2.csv"
GEOJSON = PASTA / "ne_110m_admin_0_countries.geojson"

N_RANKING = 10  # barras no ranking
N_ROTULOS = 7  # nomes escritos no mapa (maiores emissores do ano)

# geometria da cena: x = longitude, y = latitude (projeção equiretangular), z = altura (0..1)
LAT_MIN, LAT_MAX = -58.0, 84.0  # sem Antártida
Z_MIN, Z_MAX = -0.01, 1.05
AX = 2.4  # largura da cena (unidades normalizadas do plotly)
AY = AX * (LAT_MAX - LAT_MIN) / 360  # mesma escala em x e y -> círculos ficam redondos
AZ = 0.62  # altura da cena (altura do maior cilindro de todo o período)
RAIO = 1.6  # raio dos cilindros, em graus
LADOS = 20  # lados do polígono que aproxima o círculo

TINTA = "#191919"
TINTA_2 = "#666666"
GRADE = "#e7e7e7"
FONTE = "Inter, Segoe UI, Helvetica, Arial, sans-serif"
OCEANO = "#eef2f6"
TERRA = "#d9dee4"
FRONTEIRA = "#b5bec8"

# escala sequencial de uma só matiz (claro -> escuro) para t CO2 por habitante, em log
ESCALA = [[0.0, "#fde4cf"], [0.35, "#f6a56a"], [0.7, "#d9480f"], [1.0, "#7a1f05"]]
PC_MIN, PC_MAX = 0.3, 30  # t/hab nos extremos da escala
TICKS_PC = [0.3, 1, 3, 10, 30]

BARRA = "#c3c9d0"  # barras do ranking em cinza neutro: o comprimento já diz o total
COL_PC = 1.27  # posição (em múltiplos do maior total) da coluna de quadrados "por habitante"

# linhas do gráfico de evolução (paleta categórica validada p/ daltonismo; rótulo direto em cada linha)
LINHAS = {"CHN": "#257de0", "USA": "#f2a600", "IND": "#008a17", "RUS": "#ee7fac"}

# posição do rótulo de países vizinhos, para não sobrepor
POS_ROTULO = {"GBR": "top left", "DEU": "top right", "JPN": "middle right", "KOR": "bottom right",
              "CAN": "top left", "USA": "top right"}

# grafias brasileiras (o Natural Earth usa português europeu em alguns nomes)
NOMES_BR = {"IRN": "Irã", "VNM": "Vietnã", "POL": "Polônia", "KAZ": "Cazaquistão", "EGY": "Egito",
            "NLD": "Países Baixos", "CZE": "Tchéquia", "ROU": "Romênia", "TWN": "Taiwan",
            "USA": "EUA", "GBR": "Reino Unido", "ZAF": "África do Sul", "SAU": "Arábia Saudita"}

# índices fixos dos traços e anotações (o JavaScript depende deles)
T_CILINDROS, T_TOPOS, T_RANKING, T_MARCADOR, T_QUADRADOS = 3, 4, 5, 6, 7
A_TITULO_RANKING, A_ANO = 0, 1


# ---------------------------------------------------------------- dados
def carregar():
    if not CSV.exists() or not CSV_MUNDO.exists():
        import baixar_dados

        baixar_dados.main()
    df = pd.read_csv(CSV)
    mundo = pd.read_csv(CSV_MUNDO).set_index("ano").co2_t

    geo = json.loads(GEOJSON.read_text(encoding="utf-8"))
    props = {}
    for f in geo["features"]:
        p = f["properties"]
        props[p["ADM0_A3"]] = p
        if p.get("ISO_A3") and p["ISO_A3"] != "-99":
            props.setdefault(p["ISO_A3"], p)

    df["lon"] = df.iso3.map(lambda c: props.get(c, {}).get("LABEL_X"))
    df["lat"] = df.iso3.map(lambda c: props.get(c, {}).get("LABEL_Y"))
    df["pais"] = [NOMES_BR.get(c) or props.get(c, {}).get("NAME_PT") or en
                  for c, en in zip(df.iso3, df.pais_en)]
    df["gton"] = df.co2_t / 1e9
    df["mt"] = df.co2_t / 1e6
    df["pc"] = df.co2_t / df.populacao
    df["parcela"] = df.co2_t / df.ano.map(mundo)
    df["posicao"] = df.groupby("ano").co2_t.rank(ascending=False, method="first").astype(int)
    df = df.sort_values(["ano", "posicao"]).reset_index(drop=True)
    return df, mundo, geo


def num(x, casas=1):
    """Formato numérico brasileiro (1.234,5)."""
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def cor_pc(pc):
    return np.log10(np.clip(pc, PC_MIN, PC_MAX))


def lista_paises(df):
    """Países na ordem usada pelo JavaScript (ordem alfabética do código ISO)."""
    return df.drop_duplicates("iso3").sort_values("iso3").reset_index(drop=True)


# ---------------------------------------------------------------- mapa (estático)
def triangulos(g):
    """Triangula um (multi)polígono para preencher a terra com um Mesh3d."""
    saida = []
    for poli in getattr(g, "geoms", [g]):
        try:
            saida += list(shapely.constrained_delaunay_triangles(poli).geoms)
        except shapely.errors.GEOSException:
            # alternativa: Delaunay comum, mantendo só os triângulos dentro do polígono
            saida += [t for t in shapely.delaunay_triangles(poli).geoms
                      if poli.contains(t.representative_point())]
    return saida


def tracos_mapa(geo):
    oceano = go.Mesh3d(
        x=[-180, 180, 180, -180], y=[LAT_MIN, LAT_MIN, LAT_MAX, LAT_MAX], z=[-0.004] * 4,
        i=[0, 0], j=[1, 2], k=[2, 3], color=OCEANO, hoverinfo="skip", name="oceano",
        lighting=dict(ambient=1, diffuse=0, specular=0, fresnel=0), flatshading=True,
    )
    vx, vy, ti, tj, tk = [], [], [], [], []
    bx, by = [], []
    for f in geo["features"]:
        if f["properties"]["ADM0_A3"] == "ATA":
            continue
        g = shapely.make_valid(shape(f["geometry"])).buffer(0)
        for tri in triangulos(g):
            c = list(tri.exterior.coords)[:3]
            n = len(vx)
            for x, y in c:
                vx.append(x)
                vy.append(y)
            ti.append(n)
            tj.append(n + 1)
            tk.append(n + 2)
        for poli in getattr(g, "geoms", [g]):
            for anel in [poli.exterior, *poli.interiors]:
                xs, ys = anel.xy
                bx += list(xs) + [None]
                by += list(ys) + [None]
    terra = go.Mesh3d(
        x=vx, y=vy, z=[0.0] * len(vx), i=ti, j=tj, k=tk, color=TERRA, hoverinfo="skip", name="terra",
        lighting=dict(ambient=1, diffuse=0, specular=0, fresnel=0), flatshading=True,
    )
    fronteiras = go.Scatter3d(
        x=bx, y=by, z=[None if v is None else 0.002 for v in bx], mode="lines",
        line=dict(color=FRONTEIRA, width=1.2), hoverinfo="skip", showlegend=False, name="fronteiras",
    )
    return [oceano, terra, fronteiras]


def malha_cilindros(paises):
    """Vértices x, y e faces i, j, k de um cilindro por país (só os que têm coordenadas).
    Por cilindro: LADOS vértices na base, LADOS no topo e 1 no centro do topo."""
    ang = np.linspace(0, 2 * np.pi, LADOS, endpoint=False)
    x, y, i, j, k = [], [], [], [], []
    for p in paises.itertuples():
        base = len(x)
        cx, cy = p.lon + RAIO * np.cos(ang), p.lat + RAIO * np.sin(ang)
        x += list(cx) + list(cx) + [p.lon]
        y += list(cy) + list(cy) + [p.lat]
        for s in range(LADOS):
            b0, b1 = base + s, base + (s + 1) % LADOS
            t0, t1 = b0 + LADOS, b1 + LADOS
            i += [b0, b0, t0]
            j += [b1, t1, t1]
            k += [t1, t0, base + 2 * LADOS]
    return x, y, i, j, k


# ---------------------------------------------------------------- traços do ano (estado inicial / PNG)
HOVER_TOPOS = (
    "<b>%{customdata[0]}</b> · %{customdata[5]}<br>"
    "%{customdata[1]}º maior emissor<br>"
    "Total: <b>%{customdata[2]} Mt CO₂</b> (%{customdata[3]}% do mundo)<br>"
    "Por habitante: <b>%{customdata[4]} t</b><extra></extra>"
)
HOVER_RANKING = ("<b>%{customdata[2]}</b><br>%{x:.2f} Gt CO₂ (%{customdata[3]}% do mundo)"
                 "<br><i>clique para ir até o país no mapa</i><extra></extra>")


def tracos_ano(df, ano, co2_max):
    """Cilindros, topos (hover + rótulos), ranking, marcador do ano e quadrados por habitante.
    O JavaScript da página recalcula exatamente estes traços para qualquer ano (inclusive fracionário)."""
    cmin, cmax = np.log10(PC_MIN), np.log10(PC_MAX)
    paises = lista_paises(df).dropna(subset=["lat", "lon"])
    ano_df = df[df.ano == ano].set_index("iso3")

    h = paises.iso3.map(ano_df.co2_t).fillna(0).values / co2_max
    cor = cor_pc(paises.iso3.map(ano_df.pc).fillna(PC_MIN).values)
    mx, my, mi, mj, mk = malha_cilindros(paises)
    z, inten = [], []
    for hh, cc in zip(h, cor):
        z += [0.0] * LADOS + [max(hh, 0.0005)] * (LADOS + 1)
        inten += [cc] * (2 * LADOS + 1)
    cilindros = go.Mesh3d(
        x=mx, y=my, z=z, i=mi, j=mj, k=mk, intensity=inten, intensitymode="vertex",
        colorscale=ESCALA, cmin=cmin, cmax=cmax, hoverinfo="skip", name="cilindros",
        lighting=dict(ambient=0.62, diffuse=0.55, specular=0.08, roughness=0.9, fresnel=0.05),
        lightposition=dict(x=-5e4, y=-1e5, z=1e5),
        colorbar=dict(
            title=dict(text="CO₂ por habitante (t/ano)", font=dict(size=12, color=TINTA_2), side="top"),
            tickvals=list(np.log10(TICKS_PC)), ticktext=[num(t, 1 if t < 1 else 0) for t in TICKS_PC],
            tickfont=dict(size=11, color=TINTA_2), orientation="h",
            x=0.99, xanchor="right", y=0.43, yanchor="bottom", len=0.22, thickness=10, outlinewidth=0,
        ),
    )

    d = df[(df.ano == ano)].dropna(subset=["lat", "lon"])
    topos = go.Scatter3d(
        x=d.lon, y=d.lat, z=d.co2_t / co2_max + 0.004,
        mode="markers+text",
        text=[p if pos <= N_ROTULOS else "" for p, pos in zip(d.pais, d.posicao)],
        textposition=[POS_ROTULO.get(c, "top center") for c in d.iso3],
        textfont=dict(size=12, color=TINTA, family=FONTE),
        marker=dict(size=3, color=cor_pc(d.pc.values), colorscale=ESCALA, cmin=cmin, cmax=cmax,
                    line=dict(width=0)),
        customdata=np.stack(
            [d.pais, d.posicao, d.mt.map(lambda v: num(v, 0)), (d.parcela * 100).map(num),
             d.pc.map(num), np.full(len(d), ano)], axis=-1),
        hovertemplate=HOVER_TOPOS, showlegend=False, name="países",
    )

    top = df[(df.ano == ano) & (df.posicao <= N_RANKING)]
    cd_rank = np.stack([top.lat.fillna(0), top.lon.fillna(0), top.pais, (top.parcela * 100).map(num)], axis=-1)
    ranking = go.Bar(
        x=top.gton, y=top.posicao, orientation="h",
        marker=dict(color=BARRA, line=dict(width=0)),
        text=[f"{num(g, 2)} Gt" for g in top.gton],
        textposition="outside", textfont=dict(size=11, color=TINTA), cliponaxis=False,
        customdata=cd_rank, hovertemplate=HOVER_RANKING, showlegend=False, name="ranking",
    )
    marcador = go.Scatter(
        x=[ano, ano], y=[0, 12.5], mode="lines", line=dict(color="#9a9a9a", width=1.5, dash="dot"),
        hoverinfo="skip", showlegend=False, name="ano",
    )
    quadrados = go.Scatter(
        x=np.full(len(top), df.gton.max() * COL_PC), y=top.posicao, mode="markers+text",
        marker=dict(symbol="square", size=13, color=cor_pc(top.pc.values), colorscale=ESCALA,
                    cmin=cmin, cmax=cmax, line=dict(width=0)),
        text=[f"{num(pc)} t" for pc in top.pc], textposition="middle right",
        textfont=dict(size=11, color=TINTA), cliponaxis=False,
        customdata=cd_rank, hovertemplate=HOVER_RANKING, showlegend=False, name="quadrados",
    )
    return [cilindros, topos, ranking, marcador, quadrados], top


def titulo_ranking(ano):
    return (f"<b>{N_RANKING} maiores emissores em {ano}</b>  "
            f"<span style='color:{TINTA_2};font-size:12px'>(barra = total em Gt CO₂)</span>")


# ---------------------------------------------------------------- câmeras
def normaliza(lon, lat, z):
    """Coordenadas de dados -> coordenadas normalizadas da cena (usadas pela câmera do plotly)."""
    return (lon / 360 * AX,
            (lat - (LAT_MIN + LAT_MAX) / 2) / (LAT_MAX - LAT_MIN) * AY,
            (z - (Z_MIN + Z_MAX) / 2) / (Z_MAX - Z_MIN) * AZ)


DY_CAM, DZ_CAM = -1.9, 1.35  # câmera ao sul e acima do ponto observado (vista oblíqua)


Z_ALVO = 0.3  # altura do ponto observado (sobe o enquadramento p/ caber a coluna mais alta)


def camera(lon, lat, zoom):
    cx, cy, cz = normaliza(lon, lat, Z_ALVO)
    return dict(center=dict(x=cx, y=cy, z=cz),
                eye=dict(x=cx, y=cy + DY_CAM / zoom, z=cz + DZ_CAM / zoom),
                up=dict(x=0, y=0, z=1))


VISTAS = {
    "Mundo": (10, 10, 1.85),
    "Ásia": (100, 28, 2.3),
    "América do Norte": (-98, 38, 2.4),
    "Europa": (15, 50, 3.2),
    "América do Sul": (-60, -18, 2.4),
    "Oriente Médio e África": (35, 12, 2.2),
}
ZOOM_PAIS = 3.0  # zoom ao clicar num país do ranking


# ---------------------------------------------------------------- dados para o JavaScript
def dados_js(df, mundo):
    """Séries por país (alinhadas por ano) para o JavaScript interpolar entre anos."""
    anos = sorted(df.ano.unique())
    paises = lista_paises(df)
    co2 = df.pivot(index="iso3", columns="ano", values="mt").reindex(index=paises.iso3, columns=anos)
    pop = df.pivot(index="iso3", columns="ano", values="populacao").reindex(index=paises.iso3, columns=anos)
    limpa = lambda m, casas: [[None if pd.isna(v) else round(float(v), casas) for v in linha] for linha in m.values]
    return dict(
        anos=[int(a) for a in anos],
        paises=[dict(iso=r.iso3, nome=r.pais,
                     lat=None if pd.isna(r.lat) else r.lat, lon=None if pd.isna(r.lon) else r.lon)
                for r in paises.itertuples()],
        co2=limpa(co2, 3),  # Mt CO2
        pop=limpa(pop, 0),
        mundo=[round(float(mundo[a]) / 1e6, 1) for a in anos],  # Mt CO2
        co2max=float(df.mt.max()), lados=LADOS,
        pcmin=PC_MIN, pcmax=PC_MAX, nrot=N_ROTULOS, nrank=N_RANKING, posrot=POS_ROTULO,
        colpc=float(df.gton.max() * COL_PC),
        t=dict(cilindros=T_CILINDROS, topos=T_TOPOS, ranking=T_RANKING, marcador=T_MARCADOR,
               quadrados=T_QUADRADOS),
        a=dict(titulo=A_TITULO_RANKING, ano=A_ANO),
        cam=dict(AX=AX, AY=AY, AZ=AZ, latmin=LAT_MIN, latmax=LAT_MAX, zmin=Z_MIN, zmax=Z_MAX,
                 dy=DY_CAM, dz=DZ_CAM, zoom=ZOOM_PAIS, zalvo=Z_ALVO),
    )


# ---------------------------------------------------------------- figura
def figura(df, mundo, geo):
    anos = sorted(df.ano.unique())
    ano_final = int(anos[-1])
    co2_max = df.co2_t.max()

    # mapa em cima, em toda a largura; ranking e evolução lado a lado embaixo
    # (o espaço entre as duas linhas recebe o controle de anos, posicionado pelo JavaScript)
    fig = make_subplots(
        rows=2, cols=2, column_widths=[0.5, 0.5], row_heights=[0.66, 0.34],
        horizontal_spacing=0.12, vertical_spacing=0.11,
        specs=[[{"type": "scene", "colspan": 2}, None], [{"type": "xy"}, {"type": "xy"}]],
    )
    for t in tracos_mapa(geo):
        fig.add_trace(t, row=1, col=1)
    dinamicos, top_final = tracos_ano(df, ano_final, co2_max)
    fig.add_trace(dinamicos[0], row=1, col=1)  # T_CILINDROS
    fig.add_trace(dinamicos[1], row=1, col=1)  # T_TOPOS
    fig.add_trace(dinamicos[2], row=2, col=1)  # T_RANKING
    fig.add_trace(dinamicos[3], row=2, col=2)  # T_MARCADOR
    fig.add_trace(dinamicos[4], row=2, col=1)  # T_QUADRADOS

    # evolução dos 4 maiores emissores (linhas com rótulo direto)
    for iso, cor in LINHAS.items():
        s = df[df.iso3 == iso].sort_values("ano")
        fig.add_trace(go.Scatter(
            x=s.ano, y=s.gton, mode="lines", line=dict(color=cor, width=2.5), name=s.pais.iloc[0],
            showlegend=False, customdata=s.pc,
            hovertemplate=f"<b>{s.pais.iloc[0]}</b> %{{x}}: %{{y:.2f}} Gt · %{{customdata:.1f}} t/hab<extra></extra>",
        ), row=2, col=2)

    # números da conclusão
    def serie(iso):
        return df[df.iso3 == iso].set_index("ano")

    chn, usa = serie("CHN"), serie("USA")
    ano_cruza = int(chn.index[chn.co2_t > usa.co2_t.reindex(chn.index)].min())
    razao_total = chn.co2_t[ano_final] / usa.co2_t[ano_final]
    razao_pc = usa.pc[ano_final] / chn.pc[ano_final]

    anotacoes = [
        # A_TITULO_RANKING (muda com o ano)
        dict(xref="x domain", yref="y domain", x=0.0, y=1.02, xanchor="left", yanchor="bottom",
             showarrow=False, align="left", font=dict(size=13, color=TINTA), text=titulo_ranking(ano_final)),
        # A_ANO: ano grande sobre o mapa (muda com o ano)
        dict(xref="paper", yref="paper", x=0.0, y=0.955, xanchor="left", yanchor="top", showarrow=False,
             text=f"<b>{ano_final}</b>", font=dict(size=46, color=TINTA)),
        dict(xref="x", yref="y domain", x=float(df.gton.max() * COL_PC), y=1.0, xanchor="left",
             yanchor="bottom", xshift=-8, showarrow=False, align="left", font=dict(size=11, color=TINTA_2),
             text="por hab."),
        dict(xref="x2 domain", yref="y2 domain", x=0.0, y=1.04, xanchor="left", yanchor="bottom",
             showarrow=False, align="left", font=dict(size=13, color=TINTA),
             text=f"<b>Evolução dos 4 maiores</b>  <span style='color:{TINTA_2};font-size:12px'>"
                  f"(Gt CO₂ por ano)</span>"),
        dict(xref="x2", yref="y2", x=ano_cruza, y=float(chn.gton[ano_cruza]),
             text=f"{ano_cruza}: China ultrapassa os EUA", showarrow=True, arrowhead=0,
             arrowcolor=TINTA_2, ax=-75, ay=-40, font=dict(size=11, color=TINTA),
             bgcolor="rgba(255,255,255,0.85)"),
    ] + [
        dict(xref="x2", yref="y2", x=ano_final, y=float(serie(iso).gton[ano_final]),
             text=f"<b>{serie(iso).pais.iloc[0]}</b>", showarrow=False, xanchor="left", xshift=6,
             font=dict(size=11, color=TINTA))
        for iso in LINHAS
    ]

    titulo = (
        f"<b>A China ultrapassou os EUA em {ano_cruza} e hoje emite {num(razao_total)}× mais CO₂ —<br>"
        f"mas cada americano ainda emite {num(razao_pc)}× mais que cada chinês</b>"
        f"<br><span style='font-size:13px;color:{TINTA_2}'>"
        f"Emissões anuais de CO₂ por país, {anos[0]}–{ano_final} · altura do cilindro = total emitido · "
        f"cor = emissão por habitante · fonte: Data Commons (OECD)</span>"
    )

    def botao_camera(nome, v):
        return dict(label=nome, method="relayout", args=[{"scene.camera": camera(*v)}])

    eixo_oculto = dict(visible=False, showspikes=False)
    fig.update_layout(
        template="plotly_white",
        font=dict(family=FONTE, color=TINTA),
        title=dict(text=titulo, x=0.01, y=0.985, yanchor="top", font=dict(size=18)),
        margin=dict(l=10, r=60, t=115, b=30),
        paper_bgcolor="#ffffff",
        uirevision="mapa",  # mantém a câmera escolhida pelo usuário quando os dados mudam
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#c2c2c2",
                        font=dict(family=FONTE, size=12, color=TINTA)),
        scene=dict(
            xaxis=dict(eixo_oculto, range=[-180, 180]),
            yaxis=dict(eixo_oculto, range=[LAT_MIN, LAT_MAX]),
            zaxis=dict(eixo_oculto, range=[Z_MIN, Z_MAX]),
            aspectmode="manual", aspectratio=dict(x=AX, y=AY, z=AZ),
            camera=camera(*VISTAS["Mundo"]), dragmode="turntable", uirevision="mapa",
        ),
        updatemenus=[dict(  # câmeras
            type="buttons", direction="right", x=0.0, xanchor="left", y=1.0, yanchor="bottom",
            pad=dict(t=0, b=4), showactive=True, bgcolor="#f3f3f3", bordercolor="#c2c2c2",
            font=dict(size=12), buttons=[botao_camera(n, v) for n, v in VISTAS.items()],
        )],
        annotations=anotacoes,
    )

    # eixos do ranking (posição numérica 1..15; os nomes são rótulos que mudam por ano)
    fig.update_xaxes(title=dict(text="Gt CO₂ (bilhões de toneladas)", font=dict(size=11, color=TINTA_2)),
                     tickfont=dict(size=11, color=TINTA_2), gridcolor=GRADE,
                     range=[0, co2_max / 1e9 * 1.45], tickvals=[0, 2, 4, 6, 8, 10, 12], row=2, col=1)
    fig.update_yaxes(autorange=False, range=[N_RANKING + 0.6, 0.4], tickfont=dict(size=11, color=TINTA),
                     showgrid=False, tickvals=list(top_final.posicao), ticktext=list(top_final.pais),
                     row=2, col=1)
    # eixos da evolução
    fig.update_xaxes(range=[anos[0] - 0.5, ano_final + 6], tickfont=dict(size=11, color=TINTA_2),
                     gridcolor=GRADE, dtick=5, row=2, col=2)
    fig.update_yaxes(range=[0, 12.5], tickfont=dict(size=11, color=TINTA_2), gridcolor=GRADE,
                     title=dict(text="Gt CO₂", font=dict(size=11, color=TINTA_2)), row=2, col=2)
    return fig, dict(ano_cruza=ano_cruza, razao_total=razao_total, razao_pc=razao_pc)


# ---------------------------------------------------------------- página HTML
PAGINA = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Quem mais emite CO₂ no mundo (1990–2023)</title>
<style>
  html, body { margin: 0; background: #fff; font-family: Inter, "Segoe UI", Helvetica, Arial, sans-serif; color: #191919; }
  #grafico { position: relative; }
  #controles { position: absolute; display: flex; align-items: center; gap: 12px; box-sizing: border-box;
               height: 62px; z-index: 5; }
  button { font-size: 13px; font-family: inherit; padding: 7px 13px; background: #f3f3f3;
           border: 1px solid #c2c2c2; border-radius: 4px; cursor: pointer; color: #191919; white-space: nowrap; }
  button:hover { background: #e9e9e9; }
  #trilho { position: relative; flex: 1; height: 56px; }
  #ano { position: absolute; left: 0; right: 0; top: 6px; width: 100%; margin: 0; accent-color: #d9480f; cursor: pointer; }
  #marcas { position: absolute; left: 8px; right: 8px; top: 30px; height: 22px; }
  #marcas span { position: absolute; transform: translateX(-50%); font-size: 10px; color: #8a8a8a;
                 cursor: pointer; user-select: none; }
  #marcas span.cheio { font-size: 11px; color: #444; font-weight: 600; }
  #marcas span.atual { color: #d9480f; font-weight: 700; }
  #leitura { font-size: 20px; font-weight: 700; min-width: 52px; text-align: right; font-variant-numeric: tabular-nums; }
</style>
</head>
<body>
<div id="grafico">__GRAFICO__
<div id="controles">
  <button id="play">▶ Animar</button>
  <span id="leitura">__ANO_FINAL__</span>
  <div id="trilho">
    <input id="ano" type="range" min="__ANO_INI__" max="__ANO_FINAL__" step="0.01" value="__ANO_FINAL__"
           aria-label="Ano">
    <div id="marcas"></div>
  </div>
</div>
</div>
<script>
const D = __DADOS__;
const gd = document.getElementById('vis');
const A0 = D.anos[0], A1 = D.anos[D.anos.length - 1], NA = D.anos.length;

// ---------- utilidades
const fmt = (v, c) => v.toLocaleString('pt-BR', {minimumFractionDigits: c, maximumFractionDigits: c});
const corPc = pc => Math.log10(Math.min(Math.max(pc || D.pcmin, D.pcmin), D.pcmax));
function interp(s, i, j, f) {
  const a = s[i], b = s[j];
  if (a == null && b == null) return null;
  if (a == null) return b;
  if (b == null) return a;
  return a + (b - a) * f;
}
// países com coordenadas = um cilindro cada, na mesma ordem usada pelo Python
const comCoord = D.paises.map((c, k) => k).filter(k => D.paises[k].lat != null);

// ---------- estado de um ano (fracionário = interpolação linear entre dois anos)
function estado(t) {
  const p = Math.min(Math.max(t - A0, 0), NA - 1);
  const i = Math.floor(p), j = Math.min(i + 1, NA - 1), f = p - i;
  const mundo = interp(D.mundo, i, j, f);
  const porPais = new Array(D.paises.length).fill(null);
  const out = [];
  D.paises.forEach((c, k) => {
    const v = interp(D.co2[k], i, j, f);
    if (v == null) return;
    const pop = interp(D.pop[k], i, j, f);
    const o = {k, v, pc: pop ? v * 1e6 / pop : null, parc: v / mundo};
    out.push(o); porPais[k] = o;
  });
  out.sort((a, b) => b.v - a.v);
  out.forEach((o, r) => o.pos = r + 1);
  return {ord: out, porPais};
}

// ---------- redesenho
let rev = 0;
function desenhar(t) {
  const {ord, porPais} = estado(t), ano = Math.round(t), L2 = D.lados;
  // cilindros: só mudam a altura do topo e a cor
  const z = [], inten = [];
  for (const k of comCoord) {
    const o = porPais[k];
    const h = o ? Math.max(o.v / D.co2max, 0.0005) : 0.0005, cor = o ? corPc(o.pc) : corPc(D.pcmin);
    for (let s = 0; s < L2; s++) z.push(0);
    for (let s = 0; s <= L2; s++) z.push(h);
    for (let s = 0; s < 2 * L2 + 1; s++) inten.push(cor);
  }
  // topos: hover e rótulos
  const tx = [], ty = [], tz = [], tt = [], tp = [], tc = [], cd = [];
  for (const o of ord) {
    const c = D.paises[o.k];
    if (c.lat == null) continue;
    tx.push(c.lon); ty.push(c.lat); tz.push(o.v / D.co2max + 0.004); tc.push(corPc(o.pc));
    tt.push(o.pos <= D.nrot ? c.nome : '');
    tp.push(D.posrot[c.iso] || 'top center');
    cd.push([c.nome, o.pos, fmt(o.v, 0), fmt(o.parc * 100, 1), o.pc ? fmt(o.pc, 1) : '—', ano]);
  }
  const top = ord.slice(0, D.nrank);
  const cdRank = top.map(o => [D.paises[o.k].lat || 0, D.paises[o.k].lon || 0, D.paises[o.k].nome, fmt(o.parc * 100, 1)]);

  const dados = gd.data.slice(), T = D.t;
  dados[T.cilindros] = Object.assign({}, dados[T.cilindros], {z: z, intensity: inten});
  dados[T.topos] = Object.assign({}, dados[T.topos], {x: tx, y: ty, z: tz, text: tt, textposition: tp,
    customdata: cd, marker: Object.assign({}, dados[T.topos].marker, {color: tc})});
  dados[T.ranking] = Object.assign({}, dados[T.ranking], {
    x: top.map(o => o.v / 1000), y: top.map(o => o.pos),
    text: top.map(o => fmt(o.v / 1000, 2) + ' Gt'), customdata: cdRank});
  dados[T.quadrados] = Object.assign({}, dados[T.quadrados], {
    x: top.map(() => D.colpc), y: top.map(o => o.pos), customdata: cdRank,
    text: top.map(o => (o.pc ? fmt(o.pc, 1) : '—') + ' t'),
    marker: Object.assign({}, dados[T.quadrados].marker, {color: top.map(o => corPc(o.pc))})});
  dados[T.marcador] = Object.assign({}, dados[T.marcador], {x: [t, t]});

  const L = gd.layout;
  const anot = L.annotations.slice();
  anot[D.a.titulo] = Object.assign({}, anot[D.a.titulo], {text: anot[D.a.titulo].text.replace(/em \\d{4}/, 'em ' + ano)});
  anot[D.a.ano] = Object.assign({}, anot[D.a.ano], {text: '<b>' + ano + '</b>'});
  const layout = Object.assign({}, L, {
    annotations: anot, datarevision: ++rev,
    yaxis: Object.assign({}, L.yaxis, {tickvals: top.map(o => o.pos), ticktext: top.map(o => D.paises[o.k].nome)})
  });
  return Plotly.react(gd, dados, layout);
}

// ---------- laço de desenho: no máximo um redesenho por quadro de tela
let alvo = A1, desenhado = A1, ocupado = false;
function laco() {
  if (!ocupado && alvo !== desenhado) {
    ocupado = true;
    const t = alvo;
    desenhar(t).then(() => { desenhado = t; ocupado = false; });
  }
  requestAnimationFrame(laco);
}
requestAnimationFrame(laco);

// ---------- controle de ano
const slider = document.getElementById('ano'), leitura = document.getElementById('leitura');
const marcas = document.getElementById('marcas'), botaoPlay = document.getElementById('play');
const spans = {};
D.anos.forEach(a => {
  const s = document.createElement('span');
  const cheio = a % 5 === 0 || a === A0 || a === A1;
  s.textContent = cheio ? a : String(a).slice(2);
  if (cheio) s.className = 'cheio';
  s.style.left = ((a - A0) / (A1 - A0) * 100) + '%';
  s.title = a;
  s.onclick = () => { pararPlay(); irPara(a); };
  marcas.appendChild(s); spans[a] = s;
});
let anoMarcado = null;
function definir(t) {
  alvo = t;
  slider.value = t;
  const ano = Math.round(t);
  leitura.textContent = ano;
  if (anoMarcado !== ano) {
    if (spans[anoMarcado]) spans[anoMarcado].classList.remove('atual');
    spans[ano].classList.add('atual');
    anoMarcado = ano;
  }
}
definir(A1);

// transição suave até um ano inteiro (ao soltar o controle ou clicar num ano)
let tween = null;
function irPara(destino, ms = 350) {
  cancelAnimationFrame(tween);
  const ini = parseFloat(slider.value), t0 = performance.now();
  const passo = agora => {
    const u = Math.min((agora - t0) / ms, 1), e = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
    definir(ini + (destino - ini) * e);
    if (u < 1) tween = requestAnimationFrame(passo);
  };
  tween = requestAnimationFrame(passo);
}
slider.addEventListener('input', () => { pararPlay(); cancelAnimationFrame(tween); definir(parseFloat(slider.value)); });
slider.addEventListener('change', () => irPara(Math.round(parseFloat(slider.value)), 200));

// animação contínua 1990 -> 2023
const ANOS_POR_SEG = 2.2;
let tocando = false, ultimo = 0;
function pararPlay() {
  if (!tocando) return;
  tocando = false; botaoPlay.textContent = '▶ Animar';
  irPara(Math.round(parseFloat(slider.value)), 200);
}
botaoPlay.onclick = () => {
  if (tocando) { pararPlay(); return; }
  cancelAnimationFrame(tween);
  if (parseFloat(slider.value) >= A1 - 0.01) definir(A0);
  tocando = true; botaoPlay.textContent = '⏸ Pausar'; ultimo = performance.now();
  const passo = agora => {
    if (!tocando) return;
    const t = Math.min(parseFloat(slider.value) + (agora - ultimo) / 1000 * ANOS_POR_SEG, A1);
    ultimo = agora;
    definir(t);
    if (t >= A1) { tocando = false; botaoPlay.textContent = '▶ Animar'; return; }
    requestAnimationFrame(passo);
  };
  requestAnimationFrame(passo);
};

// ---------- controle de anos fica logo abaixo do mapa, na largura do mapa
const caixa = document.getElementById('controles');
function posicionarControles() {
  const fl = gd._fullLayout, s = fl._size, dom = fl.scene.domain;
  caixa.style.left = (s.l + 8) + 'px';
  caixa.style.width = Math.min(s.w * 0.75, 1100) + 'px';
  caixa.style.top = (s.t + (1 - dom.y[0]) * s.h + 2) + 'px';
}
posicionarControles();
gd.on('plotly_afterplot', posicionarControles);
window.addEventListener('resize', () => setTimeout(posicionarControles, 50));

// ---------- câmera: clicar numa barra (ou quadrado) do ranking leva até o país no mapa
const C = D.cam;
function cam(lon, lat, zoom) {
  const cx = lon / 360 * C.AX;
  const cy = (lat - (C.latmin + C.latmax) / 2) / (C.latmax - C.latmin) * C.AY;
  const cz = (C.zalvo - (C.zmin + C.zmax) / 2) / (C.zmax - C.zmin) * C.AZ;
  return {center: {x: cx, y: cy, z: cz}, eye: {x: cx, y: cy + C.dy / zoom, z: cz + C.dz / zoom},
          up: {x: 0, y: 0, z: 1}};
}
gd.on('plotly_click', ev => {
  const p = ev.points[0];
  if (p.data.name !== 'ranking' && p.data.name !== 'quadrados') return;
  Plotly.relayout(gd, {'scene.camera': cam(Number(p.customdata[1]), Number(p.customdata[0]), C.zoom)});
});
</script>
</body>
</html>
"""


def main():
    df, mundo, geo = carregar()
    fig, s = figura(df, mundo, geo)

    grafico = fig.to_html(full_html=False, include_plotlyjs=True, div_id="vis",
                          default_height="max(100vh, 860px)", default_width="100%",
                          config={"displaylogo": False, "responsive": True})
    anos = sorted(df.ano.unique())
    pagina = (PAGINA
              .replace("__GRAFICO__", grafico)
              .replace("__DADOS__", json.dumps(dados_js(df, mundo), ensure_ascii=False, separators=(",", ":")))
              .replace("__ANO_INI__", str(anos[0]))
              .replace("__ANO_FINAL__", str(anos[-1])))
    html = PASTA / "vis3d.html"
    html.write_text(pagina, encoding="utf-8")
    print(f"HTML interativo: {html}")
    try:
        fig.write_image(PASTA / "vis3d.png", width=1700, height=1150, scale=2)
        print("Imagem: vis3d.png")
    except Exception as e:  # kaleido/Chrome ausentes
        print(f"(não foi possível exportar PNG: {e})")

    a0, a1 = df.ano.min(), df.ano.max()
    print(f"\nNúmeros para apoiar a análise ({a0}–{a1}):")
    print(f"  China ultrapassa EUA em {s['ano_cruza']}; em {a1}: China/EUA total = {s['razao_total']:.2f}×, "
          f"EUA/China per capita = {s['razao_pc']:.2f}×")
    for iso in ["CHN", "USA", "IND", "RUS", "JPN", "DEU", "GBR"]:
        x = df[df.iso3 == iso].set_index("ano")
        print(f"  {x.pais.iloc[0]:<14} total {x.gton[a0]:5.2f} -> {x.gton[a1]:5.2f} Gt "
              f"({(x.co2_t[a1] / x.co2_t[a0] - 1) * 100:+5.0f}%, pico {x.co2_t.idxmax()}); "
              f"por hab. {x.pc[a0]:4.1f} -> {x.pc[a1]:4.1f} t")
    top3 = df[(df.ano == a1) & (df.posicao <= 3)].parcela.sum() * 100
    print(f"  top 3 em {a1} = {top3:.1f}% do mundo; mundo {mundo[a0]/1e9:.1f} -> {mundo[a1]/1e9:.1f} Gt")


if __name__ == "__main__":
    main()

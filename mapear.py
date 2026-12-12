# Feito com auxílio de IA
"""
Mapear a rede.

Abre a rede de teste no OpenDSS e levanta o que existe nela: as barras, as cargas, a geração fotovoltaica (FV), os
reguladores de tensão e os transformadores. Desenha também o mapa da rede (mapa.png e mapa.pdf).

As funções abrir_rede, mapear e desenhar são usadas pelos notebooks. Rodando este arquivo sozinho
(python mapear.py), ele imprime o resumo da rede e grava o mapa.
"""
import csv
import math
import os
import sys
from pathlib import Path

import matplotlib
if "ipykernel" not in sys.modules:   # fora do notebook, as figuras só são gravadas, sem abrir janela
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import opendssdirect as dss

PASTA = Path(__file__).resolve().parent
REDE = PASTA / "rede" / "ieee34_br_fv.dss"      # a rede com a FV do estudo
POSICOES = PASTA / "rede" / "posicoes_mapa.csv"   # a posição de cada barra no desenho


def abrir_rede():
    """Carrega a rede no OpenDSS."""
    pasta_antes = os.getcwd()          # o OpenDSS muda a pasta de trabalho ao carregar a rede
    dss.Command("clear")
    dss.Command(f'compile "{REDE.as_posix()}"')
    os.chdir(pasta_antes)


def barra_de(elemento):
    """A barra em que um elemento está ligado, sem as fases ('814.3' fica '814')."""
    dss.Circuit.SetActiveElement(elemento)
    return dss.CktElement.BusNames()[0].split(".")[0]


def mapear():
    abrir_rede()

    # barras: nome, tensão entre fases (kV) e fases
    barras = {}
    for b in dss.Circuit.AllBusNames():
        dss.Circuit.SetActiveBus(b)
        barras[b] = dict(kv=round(dss.Bus.kVBase() * math.sqrt(3), 2),
                         fases=sorted(n for n in dss.Bus.Nodes() if n in (1, 2, 3)))

    # cargas: potência ativa (kW) somada por barra
    cargas = {}
    for nome in dss.Loads.AllNames():
        dss.Loads.Name(nome)
        b = barra_de(f"Load.{nome}")
        cargas[b] = cargas.get(b, 0.0) + dss.Loads.kW()

    # FV: potência instalada (kWp) por barra, e se o sistema é trifásico
    fv, fv_tri = {}, {}
    for nome in dss.PVsystems.AllNames():
        dss.PVsystems.Name(nome)
        b = barra_de(f"PVSystem.{nome}")
        fv[b] = fv.get(b, 0.0) + dss.PVsystems.Pmpp()
        fv_tri[b] = dss.CktElement.NumPhases() == 3

    # os trechos de linha: as duas barras e o número de fases
    trechos = []
    for nome in dss.Lines.AllNames():
        dss.Circuit.SetActiveElement(f"Line.{nome}")
        a, b = (n.split(".")[0] for n in dss.CktElement.BusNames()[:2])
        trechos.append((a, b, dss.CktElement.NumPhases()))

    # reguladores de tensão e transformadores
    reguladores = sorted({barra_de(f"Transformer.{dss.RegControls.Transformer()}")
                          for _ in iter_regcontrols()})
    trafos = []
    for nome in dss.Transformers.AllNames():
        if nome.startswith("reg"):
            continue                   # os reguladores já estão na lista acima
        dss.Transformers.Name(nome)
        dss.Circuit.SetActiveElement(f"Transformer.{nome}")
        de, para = (n.split(".")[0] for n in dss.CktElement.BusNames()[:2])
        trafos.append((nome, de, para, dss.Transformers.kVA()))

    # comprimento total das linhas, em km (cada trecho é convertido da unidade em que está no arquivo)
    km = 0.0
    for nome in dss.Lines.AllNames():
        dss.Lines.Name(nome)
        km += dss.Lines.Length() * {"kft": 0.3048, "ft": 0.0003048, "mi": 1.609, "km": 1.0, "m": 0.001}.get(
            unidade_linha(), 1.0)

    return dict(barras=barras, cargas=cargas, fv=fv, fv_tri=fv_tri, trechos=trechos, reguladores=reguladores,
                trafos=trafos, km=km)


def iter_regcontrols():
    i = dss.RegControls.First()
    while i:
        yield i
        i = dss.RegControls.Next()


def unidade_linha():
    """A unidade de comprimento da linha ativa."""
    return {1: "mi", 2: "kft", 3: "km", 4: "m", 5: "ft"}.get(dss.Lines.Units(), "km")


def br(v):
    """Número inteiro no formato brasileiro (1.769)."""
    return f"{v:,.0f}".replace(",", ".")


def mostrar(r):
    """Imprime o resumo da rede."""
    mt = [b for b, d in r["barras"].items() if 1 < d["kv"] < 69]
    tri = [b for b in mt if r["barras"][b]["fases"] == [1, 2, 3]]
    print("REDE IEEE 34 BARRAS")
    print(f"  barras de média tensão (13,8 kV): {len(mt)}, das quais {len(tri)} trifásicas")
    print(f"  comprimento total das linhas: {br(r['km'])} km")
    print(f"  cargas: {len(r['cargas'])} barras, {br(sum(r['cargas'].values()))} kW no total")
    print(f"  FV: {len(r['fv'])} barras, {br(sum(r['fv'].values()))} kWp no total")
    print(f"  reguladores de tensão: nas barras {', '.join(r['reguladores'])}")
    for nome, de, para, kva in r["trafos"]:
        print(f"  transformador {nome}: {de} -> {para}, {br(kva)} kVA")
    print()
    print("  FV por barra (kWp):")
    for b, k in sorted(r["fv"].items(), key=lambda x: -x[1]):
        print(f"    {b:>6}: {k:6.0f}")


def desenhar(r, marcas=None, arquivo="mapa.png", salvar=True):
    """Desenha o mapa da rede: trechos trifásicos grossos e monofásicos finos; a
    subestação, os reguladores e o transformador da indústria com símbolo e nome; as cargas (cinza) e a FV (rosa a
    monofásica, laranja a trifásica) em círculos ao lado da barra, com a área proporcional à potência.
    marcas (do diagnóstico, opcional): dict(tensao=barras com tensão fora da faixa, fd=barras com desequilíbrio acima
    do limite, inversao=kW voltando pela subestação, ou 0). salvar=False: não grava; só devolve a figura."""
    pos = {}
    with open(POSICOES, encoding="utf-8") as f:
        for linha in csv.DictReader(f):
            pos[linha["barra"]] = (float(linha["x"]), float(linha["y"]))
    escuro, cinza = "#4d4d4d", "#8c8c8c"
    fig, ax = plt.subplots(figsize=(14, 9))

    # os trechos de linha
    for a, b, fases in r["trechos"]:
        if a in pos and b in pos:
            ax.plot(*zip(pos[a], pos[b]), color=escuro if fases == 3 else cinza, lw=3.5 if fases == 3 else 1.5,
                    zorder=1, solid_capstyle="round")
    # as barras (sem a fonte de 138 kV) e os nomes
    for b, (x, y) in pos.items():
        if b == "sourcebus":
            continue
        ax.scatter(x, y, s=40, color=escuro, zorder=4)
        # o nome fica à esquerda, embaixo (à direita ficam a carga e a FV), com um fundo branco leve; a 800 fica mais
        # embaixo, fora do quadrado da subestação. 814r e 852r são só a saída dos reguladores (o losango já mostra
        # onde ficam): sem nome
        if b in ("814r", "852r"):
            continue
        # a 852 fica logo acima do losango do regulador 2: o nome vai para a esquerda, na altura da barra
        dy, va = (0.0, "center") if b == "852" else ((0.13 if b == "800" else 0.04), "top")
        ax.text(x - 0.04, y - dy, b, fontsize=15, bbox=dict(facecolor="white", edgecolor="none", pad=0.5, alpha=0.8),
                color="#555555", ha="right", va=va, zorder=6)
    # a subestação
    x, y = pos["800"]
    ax.scatter(x, y, marker="s", s=500, color="black", zorder=5)
    ax.text(x, y + 0.12, "Subestação\n138/13,8 kV", ha="center", va="bottom", fontsize=16)
    # os reguladores e o transformador da indústria: um símbolo no meio da ligação
    for k, b in enumerate(r["reguladores"], 1):
        if b in pos and b + "r" in pos:
            (x1, y1), (x2, y2) = pos[b], pos[b + "r"]
            ax.plot([x1, x2], [y1, y2], color=escuro, lw=3.5, zorder=1)
            xm, ym = (x1 + x2) / 2, (y1 + y2) / 2
            ax.scatter(xm, ym, marker="D", s=180, facecolor="white", edgecolor="black", linewidth=2, zorder=5)
            ax.text(xm + 0.05, ym + 0.06, f"Regulador {k}", fontsize=18, va="bottom")
    for nome, de, para, kva in r["trafos"]:
        if nome != "subxf" and de in pos and para in pos:
            (x1, y1), (x2, y2) = pos[de], pos[para]
            ax.plot([x1, x2], [y1, y2], color=escuro, lw=3.5, zorder=1)
            xm, ym = (x1 + x2) / 2, (y1 + y2) / 2
            ax.scatter(xm, ym, marker="s", s=180, facecolor="white", edgecolor="black", linewidth=2, zorder=5)
            ax.text(xm, ym + 0.07, "Trafo", fontsize=16, ha="center", va="bottom")
    # as cargas (embaixo, à direita) e a FV (em cima, à direita), ligadas à barra por um traço fino
    for b, kw in r["cargas"].items():
        if b in pos:
            x, y = pos[b]
            ax.plot([x, x + 0.07], [y, y - 0.07], color="#bbbbbb", lw=0.8, zorder=2)
            ax.scatter(x + 0.07, y - 0.07, s=0.6 * kw, color="#c8c8c8", edgecolor="#9a9a9a", zorder=3)
    for b, kwp in r["fv"].items():
        if b in pos:
            x, y = pos[b]
            cor, borda = ("#f4a582", "#e8804f") if r["fv_tri"][b] else ("#f4b6cf", "#e88ab0")
            ax.plot([x, x + 0.1], [y, y + 0.1], color=borda, lw=0.8, zorder=2)
            ax.scatter(x + 0.1, y + 0.1, s=0.6 * kwp, color=cor, edgecolor=borda, zorder=3)
            if kwp >= 500:
                ax.text(x + 0.3, y + 0.1, f"Usina FV {kwp / 1000:.0f} MWp", fontsize=16, va="center")

    # o diagnóstico: ponto vermelho na barra com tensão fora da faixa, anel vermelho na barra com desequilíbrio acima do
    # limite e, se a energia volta pela subestação, uma seta e o valor ao lado dela
    vermelho = "#d03c3c"
    marcas = marcas or {}
    for b in marcas.get("tensao", ()):
        if b in pos:
            ax.scatter(*pos[b], s=160, color=vermelho, zorder=5)
    for b in marcas.get("fd", ()):
        if b in pos:
            ax.scatter(*pos[b], s=520, facecolor="none", edgecolor=vermelho, linewidth=2.5, zorder=7)  # por cima dos nomes
    if marcas.get("inversao"):
        x, y = pos["800"]
        ax.annotate("", xy=(x - 0.3, y - 0.3), xytext=(x - 0.05, y - 0.05),
                    arrowprops=dict(arrowstyle="-|>", color=vermelho, lw=2.5, mutation_scale=20), zorder=6)
        ax.text(x - 0.3, y - 0.35, f"inversão de fluxo:\n{marcas['inversao']:,.0f} kW voltando".replace(",", "."),
                color=vermelho, fontsize=10, ha="center", va="top")

    # a legenda, embaixo
    from matplotlib.lines import Line2D
    itens = [Line2D([], [], color=escuro, lw=3.5, label="trecho trifásico"),
             Line2D([], [], color=cinza, lw=1.5, label="trecho monofásico"),
             Line2D([], [], marker="o", ls="none", ms=12, color="#c8c8c8", mec="#9a9a9a", label="carga"),
             Line2D([], [], marker="o", ls="none", ms=12, color="#f4a582", mec="#e8804f", label="FV trifásica"),
             Line2D([], [], marker="o", ls="none", ms=12, color="#f4b6cf", mec="#e88ab0", label="FV monofásica")]
    if marcas.get("tensao"):
        itens.append(Line2D([], [], marker="o", ls="none", ms=12, color=vermelho, label="tensão fora da faixa"))
    if marcas.get("fd"):
        itens.append(Line2D([], [], marker="o", ls="none", ms=16, mfc="none", mec=vermelho, mew=2.5,
                            label="desequilíbrio acima do limite"))
    ax.legend(handles=itens, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3, frameon=False, fontsize=10)
    ax.set_aspect("equal")
    ax.axis("off")
    if not salvar:
        return fig
    fig.savefig(PASTA / arquivo, dpi=150, bbox_inches="tight")
    fig.savefig((PASTA / arquivo).with_suffix(".pdf"), bbox_inches="tight")  # para o artigo (vetorial)
    print(f"\n  mapa salvo em {PASTA / arquivo}")
    return fig

if __name__ == "__main__":
    rede = mapear()
    mostrar(rede)
    desenhar(rede)

"""Genera los gráficos SVG de la memoria a partir de los datos MEDIDOS del repositorio.

- caja.svg   : caja acumulada a 36 meses (negocio/salida/flujo_36_meses.csv)
- tokens.svg : tokens de entrada/salida por agente en la sesión real S-687407ba (logs/trazas.jsonl)
Uso: python docs/memoria/graficos.py
"""
import csv
import json
import math
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
AZUL, AMBAR = "#2F5D9E", "#C27A1A"          # validados con el validador de paletas (CVD y contraste)
TINTA, SUAVE, REJILLA = "#1F2A44", "#6B7280", "#E5E1D8"
FUENTE = "font-family:'Inter',sans-serif"


def _num(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def caja() -> str:
    """Caja acumulada de los dos escenarios (API y servidor GPU): dos series, leyenda y etiquetas directas."""
    filas = list(csv.DictReader(open(RAIZ / "negocio/salida/flujo_36_meses.csv", encoding="utf-8")))
    xs = [int(f["mes"]) for f in filas]
    series = [("API (plan elegido)", [float(f["caja_api"]) for f in filas], AZUL),
              ("Servidor GPU propio", [float(f["caja_servidor"]) for f in filas], AMBAR)]
    W, H, ml, mr, mt, mb = 640, 250, 58, 30, 34, 34
    todos = [v for _, ys, _ in series for v in ys]
    y0 = math.floor(min(todos) / 10000) * 10000
    y1 = math.ceil(max(todos) / 10000) * 10000 + 5000
    def X(m): return ml + (m - 1) / 35 * (W - ml - mr)
    def Y(v): return mt + (y1 - v) / (y1 - y0) * (H - mt - mb)
    s = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Caja acumulada de los dos escenarios">']
    x = ml
    for nom, _, col in series:
        s.append(f'<rect x="{x}" y="6" width="12" height="12" rx="2" fill="{col}"/><text x="{x+18}" y="16" font-size="11.5" fill="{TINTA}" style="{FUENTE}">{nom}</text>')
        x += 190
    for v in range(int(y0), int(y1) + 1, 10000):
        s.append(f'<line x1="{ml}" x2="{W-mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{REJILLA if v else SUAVE}" stroke-width="{1 if v else 1.2}"/>')
        s.append(f'<text x="{ml-8}" y="{Y(v)+4:.1f}" text-anchor="end" font-size="11" fill="{SUAVE}" style="{FUENTE}">{v/1000:,.0f}k €</text>')
    for m in (1, 6, 12, 18, 24, 30, 36):
        s.append(f'<text x="{X(m):.1f}" y="{H-12}" text-anchor="middle" font-size="11" fill="{SUAVE}" style="{FUENTE}">mes {m}</text>')
    for nom, ys, col in series:
        pts = " ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in zip(xs, ys))
        s.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.2" stroke-linejoin="round"/>')
        s.append(f'<circle cx="{X(xs[-1]):.1f}" cy="{Y(ys[-1]):.1f}" r="4" fill="{col}" stroke="#fff" stroke-width="2"/>')
        s.append(f'<text x="{X(xs[-1]):.1f}" y="{Y(ys[-1]) - 9:.1f}" text-anchor="end" font-size="11.5" fill="{TINTA}" style="{FUENTE};font-weight:600">{_num(ys[-1])} €</text>')
        irec = next((i for i, v in enumerate(ys) if v >= 0), None)
        if irec is not None:
            s.append(f'<circle cx="{X(xs[irec]):.1f}" cy="{Y(0):.1f}" r="4" fill="{col}" stroke="#fff" stroke-width="2"/>')
            s.append(f'<text x="{X(xs[irec]) + 6:.1f}" y="{Y(0) + 16:.1f}" font-size="10.5" fill="{TINTA}" style="{FUENTE}">mes {xs[irec]}</text>')
    ys = series[0][1]
    imin = min(range(len(ys)), key=lambda i: ys[i])
    s.append(f'<text x="{X(xs[imin]):.1f}" y="{Y(ys[imin]) - 9:.1f}" text-anchor="middle" font-size="10.5" fill="{TINTA}" style="{FUENTE}">peor mes API: −{_num(-ys[imin])} €</text>')
    s.append("</svg>")
    return "\n".join(s)


def nstar() -> str:
    """Coste mensual del modelo: API (recta desde el origen) frente a GPU (horizontal). Se cortan en N*."""
    r = json.loads((RAIZ / "negocio/salida/resumen.json").read_text(encoding="utf-8"))
    por_com = r["api_sesion_eur"] * r["ses_mes"]
    gpu = r["gpu_mes_eur"]
    nstar_c = r["n_star_comunidades"]
    xmax = 4000
    W, H, ml, mr, mt, mb = 640, 220, 58, 30, 30, 34
    y1 = 900
    def X(v): return ml + v / xmax * (W - ml - mr)
    def Y(v): return mt + (y1 - v) / y1 * (H - mt - mb)
    s = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Coste mensual del modelo: API frente a GPU">',
         f'<rect x="{ml}" y="6" width="12" height="12" rx="2" fill="{AZUL}"/><text x="{ml+18}" y="16" font-size="11.5" fill="{TINTA}" style="{FUENTE}">API: se paga por uso</text>',
         f'<rect x="{ml+190}" y="6" width="12" height="12" rx="2" fill="{AMBAR}"/><text x="{ml+208}" y="16" font-size="11.5" fill="{TINTA}" style="{FUENTE}">GPU propia: se paga aunque nadie pregunte</text>']
    for v in range(0, y1 + 1, 300):
        s.append(f'<line x1="{ml}" x2="{W-mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{REJILLA if v else SUAVE}"/>')
        s.append(f'<text x="{ml-8}" y="{Y(v)+4:.1f}" text-anchor="end" font-size="11" fill="{SUAVE}" style="{FUENTE}">{v} €</text>')
    for v in range(0, xmax + 1, 1000):
        s.append(f'<text x="{X(v):.1f}" y="{H-12}" text-anchor="middle" font-size="11" fill="{SUAVE}" style="{FUENTE}">{_num(v)} com.</text>')
    s.append(f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(xmax):.1f}" y2="{Y(por_com*xmax):.1f}" stroke="{AZUL}" stroke-width="2.2"/>')
    s.append(f'<line x1="{X(0):.1f}" y1="{Y(gpu):.1f}" x2="{X(xmax):.1f}" y2="{Y(gpu):.1f}" stroke="{AMBAR}" stroke-width="2.2"/>')
    s.append(f'<line x1="{X(nstar_c):.1f}" y1="{Y(gpu):.1f}" x2="{X(nstar_c):.1f}" y2="{Y(0):.1f}" stroke="{SUAVE}" stroke-dasharray="4 3"/>')
    s.append(f'<circle cx="{X(nstar_c):.1f}" cy="{Y(gpu):.1f}" r="4.5" fill="{TINTA}" stroke="#fff" stroke-width="2"/>')
    s.append(f'<text x="{X(nstar_c) + 8:.1f}" y="{Y(gpu) + 18:.1f}" font-size="11.5" fill="{TINTA}" style="{FUENTE};font-weight:600">N* ≈ {_num(nstar_c)} comunidades</text>')
    s.append(f'<line x1="{X(307):.1f}" y1="{Y(0):.1f}" x2="{X(307):.1f}" y2="{Y(250):.1f}" stroke="{AZUL}" stroke-dasharray="2 3"/>')
    s.append(f'<text x="{X(307) + 5:.1f}" y="{Y(250) - 4:.1f}" font-size="10.5" fill="{TINTA}" style="{FUENTE}">nuestro mes 36: 307</text>')
    s.append("</svg>")
    return "\n".join(s)


def tokens() -> str:
    ses = [json.loads(l) for l in open(RAIZ / "logs/trazas.jsonl", encoding="utf-8")]
    s0 = next(x for x in ses if x["sesion"] == "S-687407ba")
    filas = [(p["agente"].capitalize() + (" (razona)" if p["think"] else ""), p["tokens_in"], p["tokens_out"])
             for p in s0["pasos"] if p["tipo"] == "llm"]
    W, fila_h, ml, mr, mt = 640, 34, 150, 70, 30
    H = mt + fila_h * len(filas) + 8
    mx = max(a + b for _, a, b in filas)
    def L(v): return v / mx * (W - ml - mr)
    s = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Tokens de entrada y salida por agente">',
         f'<rect x="{ml}" y="6" width="12" height="12" rx="2" fill="{AZUL}"/><text x="{ml+18}" y="16" font-size="11.5" fill="{TINTA}" style="{FUENTE}">tokens de entrada</text>',
         f'<rect x="{ml+140}" y="6" width="12" height="12" rx="2" fill="{AMBAR}"/><text x="{ml+158}" y="16" font-size="11.5" fill="{TINTA}" style="{FUENTE}">tokens de salida (incluye razonamiento)</text>']
    for i, (nom, a, b) in enumerate(filas):
        y = mt + i * fila_h
        s.append(f'<text x="{ml-10}" y="{y+17}" text-anchor="end" font-size="12" fill="{TINTA}" style="{FUENTE}">{nom}</text>')
        s.append(f'<rect x="{ml}" y="{y+5}" width="{L(a):.1f}" height="18" rx="3" fill="{AZUL}"/>')
        s.append(f'<rect x="{ml+L(a)+2:.1f}" y="{y+5}" width="{max(L(b)-2,1):.1f}" height="18" rx="3" fill="{AMBAR}"/>')
        s.append(f'<text x="{ml+L(a)+L(b)+8:.1f}" y="{y+18}" font-size="11.5" fill="{SUAVE}" style="{FUENTE}">{a} + {b}</text>')
    s.append("</svg>")
    return "\n".join(s)


if __name__ == "__main__":
    (OUT / "caja.svg").write_text(caja(), encoding="utf-8")
    (OUT / "tokens.svg").write_text(tokens(), encoding="utf-8")
    (OUT / "nstar.svg").write_text(nstar(), encoding="utf-8")
    print("ok")

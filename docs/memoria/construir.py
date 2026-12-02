"""Construye memoria.pdf: rellena memoria.html con las cifras MEDIDAS y CALCULADAS del repositorio y lo imprime.

Uso (desde la raíz del proyecto):
  python -m negocio.coste_construccion && python -m negocio.modelo_financiero   # cifras al día
  python docs/memoria/construir.py                                             # -> memoria.pdf
Cada {{CLAVE}} de memoria.html sale de un fichero del repositorio: nada se escribe a mano.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))


def num(v, d=0):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def eur(v, d=0):
    return num(v, d) + " €"


def pct(v, d=1):
    return num(v * 100, d) + " %"


def valores() -> dict:
    r = json.loads((RAIZ / "negocio/salida/resumen.json").read_text(encoding="utf-8"))
    s = yaml.safe_load((RAIZ / "negocio/supuestos.yaml").read_text(encoding="utf-8"))
    rag = json.loads((RAIZ / "eval/resultados_rag.json").read_text(encoding="utf-8"))
    m, api, srv = r["medido"], r["escenarios"]["api"], r["escenarios"]["servidor"]
    h = rag["modos"]["hibrido"]
    llm = rag.get("llm")
    v = {
        "GRUPO": os.environ.get("GRUPO", "____________________________________________"),
        "RECALL3": pct(h["acierto@3"]), "ABST_UMBRAL": pct(h["abstencion_correcta"]),
        "CITA_LLM": pct(llm["cita_correcta"]) if llm else "pendiente",
        "ABST_LLM": pct(llm["abstencion_correcta"]) if llm else "pendiente",
        "ABST_IND_LLM": pct(llm["abstencion_indebida"]) if llm else "pendiente",
        "TOK_SESION": num(m["in"] + m["out"]), "N_SES": str(m["n_sesiones"]),
        "TIN": f"{num(m['in'])} / {num(m['in_mediana'])}", "TOUT": f"{num(m['out'])} / {num(m['out_mediana'])}",
        "LLAMADAS": num(m["llm_por_sesion"], 1), "SEG_SESION": num(m["seg_llm"]), "SES_MES": num(r["ses_mes"]),
        "API_SESION": num(r["api_sesion_eur"] * 100, 2) + " céntimos", "API_COM": eur(r["api_sesion_eur"] * r["ses_mes"], 2),
        "MARGEN_PCT": pct(api["margen"] / r["precio"]),
        "GPU_MES": eur(r["gpu_mes_eur"]), "VRAM": num(r["vram_gb"], 1), "CAPACIDAD": num(r["capacidad_gpu"]),
        "NSTAR": num(r["n_star_comunidades"]), "COM36": num(r["comunidades_mes36"]),
        "INVERSION": eur(r["inversion"]),
        "EQ_API": str(api["equilibrio"]), "EQ_SRV": str(srv["equilibrio"]),
        "EQ_API_X15": str(api["equilibrio_x15"]), "EQ_SRV_X15": str(srv["equilibrio_x15"]),
        "MESES_API": f"mes {api['mes_beneficio']} · mes {api['mes_recupera'] or '>36'}",
        "MESES_SRV": f"mes {srv['mes_beneficio']} · mes {srv['mes_recupera'] or '>36'}",
        "NEC_API": eur(api["necesidad"]), "NEC_SRV": eur(srv["necesidad"]),
        "CAJA_API": eur(api["caja_final"]), "CAJA_SRV": eur(srv["caja_final"]),
        "ROI_API": num(api["roi"], 1) + "×", "ROI_SRV": num(srv["roi"], 1) + "×",
        "COSTE_COM": eur(api["coste_comunidad_1x"], 2), "COSTE_10X": eur(api["coste_comunidad_10x"], 2),
        "PCT_FIJO": pct(api["pct_fijo_final"], 0),
        "MES_REC_M": str(api["mes_recupera"]),
        "NSTAR_R": num(round(r["n_star_comunidades"], -2)),
    }
    # presupuesto de un mes (mes 36, API), como la tabla del Tema B
    com = r["comunidades_mes36"]
    partidas = [("Personal: 1/4 de perfil MLOps", r["personal_eur"]),
                ("Inferencia del modelo por API", r["api_sesion_eur"] * r["ses_mes"] * com)]
    nombres = {"marketing": "Marketing", "seguro_rc_y_gestoria": "Seguro y gestoría",
               "software_y_cuentas": "Software y cuentas", "servidor_web_y_dominio": "Servidor web y dominio"}
    partidas += [(nombres.get(k, k), x) for k, x in s["costes_fijos_mes_eur"].items()]
    partidas.append(("Captación de clientes (12 altas × 60 €)", s["altas_nuevas_mes"] * s["cac_eur_por_comunidad"]))
    partidas.sort(key=lambda p: -p[1])
    total = sum(x for _, x in partidas)
    v["PRESUPUESTO"] = "".join(f'<tr><td>{n}</td><td class="num">{eur(x)}</td><td class="num">{pct(x/total, 0)}</td></tr>' for n, x in partidas) + \
        f'<tr><th>Total ({num(com)} comunidades)</th><th class="num">{eur(total)}</th><th class="num">100 %</th></tr>'
    # coste de construcción
    cc = json.loads((RAIZ / "logs/coste_construccion.json").read_text())
    t, p = cc["tokens"], cc["precios_usd_mtok"]
    filas = [("Entrada sin caché", t.get("input_tokens", 0), p["entrada"]), ("Salida", t.get("output_tokens", 0), p["salida"]),
             ("Escritura en caché", t.get("cache_creation_input_tokens", 0), p["cache_escritura"]),
             ("Lectura de caché", t.get("cache_read_input_tokens", 0), p["cache_lectura"])]
    v["COSTE_FILAS"] = "".join(f'<tr><td>{n}</td><td class="num">{num(tok)}</td><td class="num">{num(pr, 2)}</td><td class="num">{num(tok*pr/1e6, 2)}</td></tr>' for n, tok, pr in filas) + \
        (f'<tr><th colspan="3">Total · {cc["respuestas"]} respuestas del modelo · {num(cc["fraccion_cacheada_entrada"]*100, 1)} % de la entrada desde caché</th>'
         f'<th class="num">{num(cc["coste"]["usd"], 2)} $ = {eur(cc["coste"]["eur"], 2)}</th></tr>')
    return v


def barrido() -> str:
    filas = [l for l in (RAIZ / "eval/barrido_trozo.md").read_text(encoding="utf-8").splitlines() if re.match(r"\| \d", l)]
    t = ['<table><tr><th class="num">Tamaño de trozo (caracteres)</th><th class="num">Nº trozos</th><th class="num">Recall@3 híbrido</th>'
         '<th class="num">Recall@3 solo significado</th><th class="num">Recall@3 solo palabras</th></tr>']
    for l in filas:
        c = [x.strip() for x in l.strip("|").split("|")]
        b = c[0] == "1200"
        t.append("<tr>" + "".join(f'<td class="num">{"<b>" if b else ""}{x}{"</b>" if b else ""}</td>'
                                  for x in (num(int(c[0])), c[1], pct(float(c[2])), pct(float(c[3])), pct(float(c[4])))) + "</tr>")
    return "".join(t) + "</table>"


# Formato informe: un solo color de acento (azul oscuro) y grises
SOBRIO = {"#FFFBF3": "#FFFFFF", "#F4F7FC": "#FFFFFF", "#FDF3E0": "#F2F2F2", "#FFF4E5": "#FFFFFF",
          "#E3BE79": "#7A7A7A", "#C27A1A": "#6E6E6E", "#8A5610": "#4A4A4A", "#6b4a12": "#333333",
          "#5b6270": "#555555", "#dbe3f0": "#E6E6E6", "#1F3A68": "#1F2F4A"}


def sobrio(svg: str) -> str:
    for a, b in SOBRIO.items():
        svg = re.sub(re.escape(a), b, svg, flags=re.I)
    return svg


def main() -> None:
    import graficos
    graficos.AZUL, graficos.AMBAR = "#1F2F4A", "#9A9A9A"
    graficos.TINTA, graficos.SUAVE, graficos.REJILLA = "#1A1A1A", "#666666", "#E2E2E2"
    graficos.FUENTE = "font-family:'Source Serif 4',serif"
    html = sobrio((AQUI / "memoria.html").read_text(encoding="utf-8"))
    html = (html.replace("<!--TOKENS-->", graficos.tokens()).replace("<!--CAJA-->", graficos.caja())
                .replace("<!--NSTAR-->", graficos.nstar()).replace("<!--BARRIDO-->", barrido()))
    v = valores()
    for k in ("PRESUPUESTO", "COSTE_FILAS"):
        html = html.replace(f"<!--{k}-->", v.pop(k))
    html = re.sub(r"\{\{(\w+)\}\}", lambda m_: v[m_.group(1)], html)
    html = re.sub(r"(<table[^>]*>\s*)(<tr>\s*<th.*?</tr>)", r"\1<thead>\2</thead>", html, flags=re.S)
    (AQUI / "memoria_final.html").write_text(html, encoding="utf-8")
    subprocess.run(["node", str(AQUI / "imprimir.js"), str(AQUI / "memoria_final.html"), str(RAIZ / "memoria.pdf")], check=True)


if __name__ == "__main__":
    main()

"""Construye slides.pdf (16:9) con las mismas cifras que la memoria. Uso: python docs/slides/construir.py
Nombres: GRUPO, P1, P2, P3 como variables de entorno (si no, "Persona 1/2/3")."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "docs/memoria"))
import construir as M   # noqa: E402  (valores y formatos de la memoria)
import graficos as G    # noqa: E402


def main() -> None:
    v = M.valores()
    r = json.loads((RAIZ / "negocio/salida/resumen.json").read_text(encoding="utf-8"))
    s = yaml.safe_load((RAIZ / "negocio/supuestos.yaml").read_text(encoding="utf-8"))
    com = r["comunidades_mes36"]
    fijos = s["costes_fijos_mes_eur"]
    filas = [("Personal (¼ MLOps)", r["personal_eur"]), ("Captación de clientes", s["altas_nuevas_mes"] * s["cac_eur_por_comunidad"]),
             ("Marketing", fijos["marketing"]), ("Seguro, gestoría, web y cuentas", sum(fijos.values()) - fijos["marketing"]),
             ("Modelo de IA por API", r["api_sesion_eur"] * r["ses_mes"] * com)]
    total = sum(x for _, x in filas)
    v["PRESUPUESTO_CORTO"] = "".join(f'<tr><td>{n}</td><td class="n">{M.eur(x)}</td><td class="n">{M.pct(x/total, 0)}</td></tr>' for n, x in filas) + \
        f'<tr><th>Total</th><th class="n">{M.eur(total)}</th><th class="n">100 %</th></tr>'
    cc = json.loads((RAIZ / "logs/coste_construccion.json").read_text())
    v["CONSTRUCCION"] = M.eur(cc["coste"]["eur"], 0)
    v["MES_REC"] = str(r["escenarios"]["api"]["mes_recupera"])
    v["NSTAR_SVG"], v["CAJA_SVG"] = G.nstar(), G.caja()
    memo = (RAIZ / "docs/memoria/memoria.html").read_text(encoding="utf-8")
    i = memo.index('<svg viewBox="0 -16 660 346"')
    v["DIAGRAMA"] = memo[i:memo.index("</svg>", i) + 6]
    v["GRUPO"] = os.environ.get("GRUPO", "Paloma Dorado · Cristina Heckh · María Dolores de Liñán")
    for k in ("P1", "P2", "P3"):
        v[k] = os.environ.get(k, f"Persona {k[1]}")
    html = (AQUI / "slides.html").read_text(encoding="utf-8")
    html = re.sub(r"\{\{(\w+)\}\}", lambda m: v[m.group(1)], html)
    (AQUI / "slides_final.html").write_text(html, encoding="utf-8")
    capturas = os.environ.get("CAPTURAS", "")
    subprocess.run(["node", str(AQUI / "imprimir_slides.js"), str(AQUI / "slides_final.html"), str(RAIZ / "slides.pdf"), capturas], check=True)


if __name__ == "__main__":
    main()

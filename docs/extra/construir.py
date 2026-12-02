"""Construye guion_pitch.pdf y preguntas_defensa.pdf con el diseño y las cifras de la memoria.
Uso: python docs/extra/construir.py      (nombres: variables de entorno GRUPO, P1, P2, P3)"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "docs/memoria"))
import construir as M   # noqa: E402

EXTRA_CSS = """
  .nota-guion { font: italic 8.6pt 'Lora', serif; color: #7C8391; margin: -4pt 0 8pt; }
  .ref { font: 400 7.9pt 'Poppins', sans-serif; color: #7C8391; margin: -3pt 0 9pt; }
  h4 { text-transform: none; letter-spacing: 0; font-size: 9.6pt; margin-top: 9pt; }
  .ejemplo { font-size: 9.6pt; line-height: 1.55; }
  ol.lista { margin: 2pt 0 7pt; padding-left: 15pt; } ol.lista li { margin-bottom: 3pt; }
"""


def valores() -> dict:
    v = M.valores()
    v.pop("PRESUPUESTO"); v.pop("COSTE_FILAS")
    r = json.loads((RAIZ / "negocio/salida/resumen.json").read_text(encoding="utf-8"))
    cc = json.loads((RAIZ / "logs/coste_construccion.json").read_text())
    rag = json.loads((RAIZ / "eval/resultados_rag.json").read_text(encoding="utf-8"))
    api = r["escenarios"]["api"]
    por_defecto = {"P1": "María Dolores", "P2": "Paloma", "P3": "Cristina"}
    nombres = [os.environ.get(k, por_defecto[k]) for k in ("P1", "P2", "P3")]
    v.update({
        "P1": nombres[0], "P2": nombres[1], "P3": nombres[2], "P2N": nombres[1], "P3N": nombres[2],
        "GRUPO_FRASE": os.environ.get("GRUPO_FRASE", "María Dolores de Liñán, Paloma Dorado y Cristina Heckh"),
        "RECALL3_DICHO": M.num(rag["modos"]["hibrido"]["acierto@3"] * 100) + " %",
        "CITA_DICHA": (M.num(rag["llm"]["cita_correcta"] * 100) + " % de las preguntas") if rag.get("llm") else "[cifra pendiente]",
        "API_COM_DICHO": M.num(r["api_sesion_eur"] * r["ses_mes"] * 100) + " céntimos",
        "CONSTRUCCION_DICHO": M.num(cc["coste"]["eur"]) + " euros",
        "ROI_DICHO": M.num(api["roi"], 1), "NEC_DICHO": M.num(round(api["necesidad"], -3)) + " euros",
        "MES_REC": str(api["mes_recupera"]),
        "NSTAR_DICHO": M.num(round(r["n_star_comunidades"], -2)),
    })
    return v


def construir(nombre_html: str, salida: str, v: dict) -> None:
    memo = (RAIZ / "docs/memoria/memoria.html").read_text(encoding="utf-8")
    cabeza = memo[:memo.index("<body>")].replace("</style>", EXTRA_CSS + "</style>")
    titulo = {"guion": "Conserje IA · Guion del pitch", "preguntas": "Conserje IA · Preguntas de la defensa"}[nombre_html]
    cabeza = re.sub(r"<title>.*?</title>", f"<title>{titulo}</title>", cabeza)
    cuerpo = (AQUI / f"{nombre_html}.html").read_text(encoding="utf-8")
    html = re.sub(r"\{\{(\w+)\}\}", lambda m: v[m.group(1)], cabeza + cuerpo)
    html = re.sub(r"(<table[^>]*>\s*)(<tr>\s*<th.*?</tr>)", r"\1<thead>\2</thead>", html, flags=re.S)
    tmp = AQUI / f"{nombre_html}_final.html"
    tmp.write_text(html, encoding="utf-8")
    subprocess.run(["node", str(RAIZ / "docs/memoria/imprimir.js"), str(tmp), str(salida)], check=True)


if __name__ == "__main__":
    v = valores()
    construir("guion", RAIZ / "docs/extra/guion_pitch.pdf", v)
    construir("preguntas", RAIZ / "docs/extra/preguntas_defensa.pdf", v)

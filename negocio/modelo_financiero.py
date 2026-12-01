"""Modelo financiero de Conserje IA, con las dos formas de servir el modelo (Tema A) y las preguntas del inversor (Tema B).

Entradas MEDIDAS (de la propia app):
  - logs/usage.jsonl              tokens de entrada/salida y ms de cada llamada al LLM, agrupados por sesión
  - logs/coste_construccion.json  tokens de Claude Code usados para construir la app (negocio/coste_construccion.py)
Entradas ESTIMADAS: negocio/supuestos.yaml (cada una con su supuesto al lado).

Salidas:
  negocio/salida/modelo_financiero.md     tabla con etiqueta MEDIDO / ESTIMACIÓN / CALCULADO
  negocio/salida/flujo_36_meses.csv       flujo mensual de los dos escenarios
  negocio/salida/resumen.json             cifras clave (las usa la memoria)
Uso: python -m negocio.modelo_financiero
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from statistics import mean, median

import yaml

from app.config import ruta

M, E, C = "MEDIDO", "ESTIMACIÓN", "CALCULADO"


def consumo_medido() -> dict:
    p = ruta("logs/usage.jsonl")
    if not p.exists():
        raise SystemExit("No hay logs/usage.jsonl: usad la app (chat o bandeja) antes de calcular el modelo.")
    ses = defaultdict(lambda: {"in": 0, "out": 0, "ms": 0, "llm": 0})
    for l in p.read_text(encoding="utf-8").splitlines():
        u = json.loads(l)
        if u.get("canal") not in ("chat", "correo") or not u.get("ok", True):
            continue
        if str(u.get("modelo", "")).startswith("gemini"):
            continue      # se mide sobre qwen3:8b (sesiones completas medidas); Gemini solo se usa en la demo
        s = ses[u["sesion"]]
        s["in"] += u["tokens_in"]; s["out"] += u["tokens_out"]; s["ms"] += u["ms"]; s["llm"] += 1
    v = [s for s in ses.values() if s["llm"] > 0]
    if not v:
        raise SystemExit("logs/usage.jsonl no tiene sesiones de chat/correo con el modelo.")
    return {"n_sesiones": len(v), "in": mean(s["in"] for s in v), "out": mean(s["out"] for s in v),
            "in_mediana": median(s["in"] for s in v), "out_mediana": median(s["out"] for s in v),
            "llm_por_sesion": mean(s["llm"] for s in v), "seg_llm": mean(s["ms"] for s in v) / 1000}


def coste_construccion() -> tuple[float, str]:
    p = ruta("logs/coste_construccion.json")
    if p.exists():
        return json.loads(p.read_text())["coste"]["eur"], M
    return 0.0, "FALTA (ejecutad python -m negocio.coste_construccion)"


def simular(s: dict, fijo_mes: float, var_comunidad: float, precio: float, inversion: float,
            gpu_mes: float = 0.0, capacidad: float = 0.0, ses_mes: float = 45, n_meses: int | None = None,
            mult_altas: float = 1.0) -> dict:
    """Flujo mensual. `gpu_mes` se añade por cada GPU necesaria (escalonado según capacidad)."""
    caja, minimo, clientes = -inversion, -inversion, 0.0
    mes_benef = mes_recupera = None
    flujo = []
    for mes in range(1, (n_meses or s["meses_horizonte"]) + 1):
        altas = (s["comunidades_mes_1"] if mes == 1 else s["altas_nuevas_mes"]) * mult_altas
        clientes = clientes * (1 - s["bajas_mensuales"]) + altas
        gpus = max(1, math.ceil(clientes * ses_mes / capacidad)) if gpu_mes else 0
        ingresos = clientes * precio
        costes = fijo_mes + gpus * gpu_mes + clientes * var_comunidad + altas * s["cac_eur_por_comunidad"]
        beneficio = ingresos - costes
        caja += beneficio
        minimo = min(minimo, caja)
        if mes_benef is None and beneficio > 0:
            mes_benef = mes
        if mes_recupera is None and caja >= 0:
            mes_recupera = mes
        flujo.append({"mes": mes, "comunidades": round(clientes, 1), "gpus": gpus, "ingresos": round(ingresos),
                      "costes": round(costes), "beneficio": round(beneficio), "caja": round(caja)})
    ultimo = flujo[-1]
    fijo_ultimo = fijo_mes + ultimo["gpus"] * gpu_mes
    return {"flujo": flujo, "mes_beneficio": mes_benef, "mes_recupera": mes_recupera, "necesidad": -minimo,
            "caja_final": caja, "roi": caja / -minimo if minimo < 0 else float("inf"),
            "pct_fijo_final": fijo_ultimo / max(ultimo["costes"], 1)}


def main() -> None:
    s = yaml.safe_load(ruta("negocio/supuestos.yaml").read_text(encoding="utf-8"))
    c = consumo_medido()
    build_eur, build_tag = coste_construccion()
    fx = s["cambio_usd_eur"]
    g, a, vf = s["gpu"], s["api"], s["vram_formula"]
    filas: list[tuple[str, str, str, str]] = []
    def f(nombre, valor, etiqueta, nota=""):
        filas.append((nombre, valor, etiqueta, nota))
    def eur(v, d=0):
        return f"{v:,.{d}f} €".replace(",", "X").replace(".", ",").replace("X", ".")

    # ---------------- consumo por comunidad ----------------
    ses_mes = s["viviendas_por_comunidad"] * s["sesiones_por_vivienda_mes"]
    f("Sesiones medidas", f"{c['n_sesiones']}", M, "logs/usage.jsonl, canales chat y correo, qwen3:8b")
    f("Tokens de entrada por sesión (media / mediana)", f"{c['in']:.0f} / {c['in_mediana']:.0f}", M)
    f("Tokens de salida por sesión (media / mediana)", f"{c['out']:.0f} / {c['out_mediana']:.0f}", M, "incluye razonamiento (think)")
    f("Llamadas al modelo por sesión", f"{c['llm_por_sesion']:.1f}", M)
    f("Fracción cacheada", "0 %", M, "Ollama no la informa; con API el system prompt sería cacheable (Tema A)")
    f("Segundos de modelo por sesión (portátil/CPU)", f"{c['seg_llm']:.1f} s", M)
    f("Sesiones por comunidad y mes", f"{ses_mes:.0f}", E, f"{s['viviendas_por_comunidad']} viviendas × {s['sesiones_por_vivienda_mes']}")

    # ---------------- coste por sesión: API vs servidor ----------------
    api_sesion = (c["in"] * a["usd_mtok_entrada"] + c["out"] * a["usd_mtok_salida"]) / 1e6 * fx
    gpu_mes = g["eur_hora"] * g["horas_mes"]
    seg_gpu = c["seg_llm"] / s["aceleracion_gpu_vs_medido"]
    capacidad = g["horas_mes"] * 3600 * g["concurrencia"] * g["utilizacion_objetivo"] / seg_gpu
    vram = vf["P_miles_millones"] * vf["b_bytes_por_parametro"] * (1 + vf["rho"]) + \
        vf["k_mb_por_1000_tokens"] / 1000 * vf["L_miles_tokens"] * vf["c_simultaneas"]
    n_star = gpu_mes / api_sesion
    f("Coste por sesión con API", f"{api_sesion*100:.3f} céntimos", C, f"{a['nombre']}: C = p_in·t_in + p_out·t_out")
    f("Coste del modelo por comunidad y mes con API", eur(api_sesion * ses_mes, 2), C)
    f("Factura de la GPU al mes", eur(gpu_mes), E, f"{g['nombre']}: {g['eur_hora']} €/h × {g['horas_mes']} h")
    f("VRAM necesaria (fórmula del Tema A)", f"{vram:.1f} GB de {g['vram_gb']}", C,
      f"{vf['P_miles_millones']}·{vf['b_bytes_por_parametro']}·(1+{vf['rho']}) + {vf['k_mb_por_1000_tokens']/1000}·{vf['L_miles_tokens']}·{vf['c_simultaneas']}")
    f("Capacidad de una GPU", f"{capacidad:,.0f} sesiones/mes".replace(",", "."), C, f"{seg_gpu:.0f} s por sesión en GPU, concurrencia {g['concurrencia']}, uso {g['utilizacion_objetivo']:.0%}")
    f("Punto de equilibrio API ↔ servidor (N*)", f"{n_star:,.0f} sesiones/mes ≈ {n_star/ses_mes:,.0f} comunidades".replace(",", "."), C,
      "N* = coste del servidor ÷ coste por consulta (Tema A)")

    # ---------------- precio, fijos y personal ----------------
    precio = s["precio_comunidad_mes_eur"]
    fijos = sum(s["costes_fijos_mes_eur"].values())
    personal = s["personal_mlops_usd_mes"] * fx
    f("Precio por comunidad y mes", eur(precio), E)
    f("Costes fijos al mes sin personal ni GPU", eur(fijos), E)
    f("Personal: 1/4 de perfil MLOps", eur(personal), E, "presupuesto de referencia del Tema B (1.238 USD/mes)")

    inversion = build_eur + s["inversion_inicial_extra_eur"] + s["horas_equipo_construccion"] * s["coste_hora_equipo_eur"]
    f("Coste de construcción con Claude Code (Opus 5.5)", eur(build_eur, 2), build_tag, "logs/coste_construccion.json")
    f("Inversión antes del primer euro de ingreso", eur(inversion), C, "construcción + legal, marca y piloto")

    escenarios = {
        "api": dict(fijo_mes=fijos + personal, var_comunidad=api_sesion * ses_mes),
        "servidor": dict(fijo_mes=fijos + personal, var_comunidad=0.0, gpu_mes=gpu_mes, capacidad=capacidad),
    }
    res = {}
    for nombre, kw in escenarios.items():
        r = simular(s, precio=precio, inversion=inversion, ses_mes=ses_mes, **kw)
        margen = precio - kw["var_comunidad"]
        eq = math.ceil((kw["fijo_mes"] + kw.get("gpu_mes", 0)) / margen)
        r.update(equilibrio=eq, margen=margen)
        # Tema B: precio del proveedor × 1,5 y crecer 10×
        kw15 = dict(kw)
        if nombre == "api":
            kw15["var_comunidad"] *= 1.5
        else:
            kw15["gpu_mes"] *= 1.5
        r["equilibrio_x15"] = math.ceil((kw15["fijo_mes"] + kw15.get("gpu_mes", 0)) / (precio - kw15["var_comunidad"]))
        r10 = simular(s, precio=precio, inversion=inversion, ses_mes=ses_mes, mult_altas=10, **kw)
        u10 = r10["flujo"][-1]
        r["coste_comunidad_10x"] = u10["costes"] / max(u10["comunidades"], 1)
        r["coste_comunidad_1x"] = r["flujo"][-1]["costes"] / max(r["flujo"][-1]["comunidades"], 1)
        res[nombre] = r

    etiqueta = {"api": "API", "servidor": "Servidor GPU"}
    for nombre, r in res.items():
        e = etiqueta[nombre]
        f(f"[{e}] Punto de equilibrio", f"{r['equilibrio']} comunidades", C, "(fijos + personal + GPU) ÷ margen por comunidad")
        f(f"[{e}] Margen de contribución por comunidad", f"{eur(r['margen'], 2)} ({r['margen']/precio:.1%})".replace(".", ",", 1), C)
        f(f"[{e}] Primer mes con beneficio · mes en que se recupera la inversión",
          f"mes {r['mes_beneficio'] or '>36'} · mes {r['mes_recupera'] or '>36'}", C)
        f(f"[{e}] Dinero que hay que poner (peor momento de caja)", eur(r["necesidad"]), C)
        f(f"[{e}] Caja acumulada a 36 meses", eur(r["caja_final"]), C)
        f(f"[{e}] ROI a 3 años (caja final ÷ capital puesto)", f"{r['roi']:.1f}x".replace(".", ","), C)
        f(f"[{e}] Si el proveedor sube un 50 %: punto de equilibrio", f"{r['equilibrio_x15']} comunidades", C)
        f(f"[{e}] Coste total por comunidad (mes 36) · si crecemos 10×", f"{eur(r['coste_comunidad_1x'], 2)} · {eur(r['coste_comunidad_10x'], 2)}", C)
        f(f"[{e}] Parte fija del coste (mes 36)", f"{r['pct_fijo_final']:.0%}", C, "(fijos + personal + GPU) ÷ coste total")

    principal = s["escenario_principal"]
    # ---------------- salida ----------------
    out = ruta("negocio/salida")
    out.mkdir(exist_ok=True)
    with open(out / "flujo_36_meses.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["mes", "comunidades", "caja_api", "beneficio_api", "caja_servidor", "beneficio_servidor", "gpus"])
        for fa, fs in zip(res["api"]["flujo"], res["servidor"]["flujo"]):
            w.writerow([fa["mes"], fa["comunidades"], fa["caja"], fa["beneficio"], fs["caja"], fs["beneficio"], fs["gpus"]])
    resumen = {
        "medido": c, "ses_mes": ses_mes, "api_sesion_eur": api_sesion, "gpu_mes_eur": gpu_mes, "vram_gb": vram,
        "capacidad_gpu": capacidad, "n_star_sesiones": n_star, "n_star_comunidades": n_star / ses_mes,
        "precio": precio, "fijos": fijos, "personal_eur": personal, "inversion": inversion, "construccion_eur": build_eur,
        "principal": principal,
        "escenarios": {k: {kk: vv for kk, vv in v.items() if kk != "flujo"} for k, v in res.items()},
        "comunidades_mes36": res["api"]["flujo"][-1]["comunidades"],
    }
    (out / "resumen.json").write_text(json.dumps(resumen, indent=1, ensure_ascii=False), encoding="utf-8")
    md = ["# Modelo financiero — Conserje IA", "",
          "Generado por `python -m negocio.modelo_financiero`. **MEDIDO** = sale de los logs de la app; "
          "**ESTIMACIÓN** = supuesto de `negocio/supuestos.yaml`; **CALCULADO** = combina los anteriores. "
          f"Escenario principal del plan: **{etiqueta[principal]}**.", "",
          "| Concepto | Valor | Tipo | Nota |", "|---|---|---|---|"]
    md += [f"| {a_} | {b} | {t} | {n} |" for a_, b, t, n in filas]
    md += ["", "Flujo mensual de los dos escenarios: `negocio/salida/flujo_36_meses.csv`."]
    (out / "modelo_financiero.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    ancho = max(len(x) for x, *_ in filas)
    for a_, b, t, _ in filas:
        print(f"{a_:<{ancho}}  {b:>34}  [{t}]")


if __name__ == "__main__":
    main()

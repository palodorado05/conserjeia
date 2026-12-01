"""Cliente del modelo de lenguaje: Ollama (local) o Gemini (API de Google), sin SDK, por HTTP.

Proveedor (config.yaml -> llm.proveedor, o LLM_PROVEEDOR en .env):
  - ollama : qwen3:8b en local. Gratis y privado, pero lento sin GPU (1-3 min por mensaje en un portátil).
  - gemini : API de Google (capa gratuita con límites diarios). Mucho más rápido. Los mensajes SALEN a Google.
             Si Gemini falla (red, cuota agotada), se usa Ollama como respaldo (llm.respaldo_ollama).

Cada llamada:
  - usa la semilla fija y la temperatura del tipo de tarea (config.yaml -> esfuerzo),
  - activa o no el razonamiento según el tipo de tarea (`think` en Ollama, `thinkingConfig` en Gemini),
  - registra los tokens que DEVUELVE el proveedor en la traza y en logs/usage.jsonl (MEDIDOS).
Si ningún proveedor responde se lanza LLMNoDisponible: los agentes pasan a modo degradado (reglas + extractos).
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass

import httpx

from .config import cfg
from . import traza


class LLMNoDisponible(RuntimeError):
    pass


@dataclass
class Respuesta:
    texto: str
    razonamiento: str
    tokens_in: int
    tokens_out: int
    ms: int
    tokens_cache: int = 0
    modelo: str = ""

    def json(self) -> dict:
        return extraer_json(self.texto)


def proveedor() -> str:
    return (os.environ.get("LLM_PROVEEDOR") or cfg().get("llm", {}).get("proveedor", "ollama")).strip().lower()


# ---------------------------------------------------------------------------
# Estado (para la cabecera de la web)
# ---------------------------------------------------------------------------
def _ollama_estado() -> dict:
    c = cfg()["ollama"]
    try:
        r = httpx.get(f"{c['url']}/api/tags", timeout=3)
        nombres = {m["name"] for m in r.json().get("models", [])}
        def tiene(m: str) -> bool:
            return m in nombres or f"{m}:latest" in nombres
        return {"ollama": True, "modelo_ok": tiene(c["modelo"]), "embeddings_ok": tiene(c["modelo_embeddings"])}
    except Exception:
        return {"ollama": False, "modelo_ok": False, "embeddings_ok": False}


def disponible() -> dict:
    o = _ollama_estado()
    if proveedor() == "gemini":
        try:
            modelo, ok = _gemini_modelo(), True
        except LLMNoDisponible as e:
            modelo, ok = f"sin conexión ({str(e)[:60]})", False
        return {**o, "proveedor": "gemini", "modelo": modelo, "modelo_ok": ok}
    return {**o, "proveedor": "ollama", "modelo": cfg()["ollama"]["modelo"]}


# ---------------------------------------------------------------------------
# Punto de entrada único que usan los agentes
# ---------------------------------------------------------------------------
def chat(agente: str, tarea: str, mensajes: list[dict], *, json_salida: bool = False) -> Respuesta:
    """Llama al modelo con el esfuerzo configurado para `tarea` (router, legal, ...)."""
    esf = cfg()["esfuerzo"][tarea]
    t = traza.actual()
    intentos = [proveedor()]
    if intentos[0] == "gemini" and cfg().get("llm", {}).get("respaldo_ollama", True):
        intentos.append("ollama")
    ultimo_error = None
    for prov in intentos:
        t0 = time.time()
        try:
            r = (_gemini if prov == "gemini" else _ollama)(mensajes, esf, json_salida)
        except LLMNoDisponible as e:
            ultimo_error = e
            if t:
                nombre = cfg()["ollama"]["modelo"] if prov == "ollama" else _GEMINI_ELEGIDO.get("modelo", "gemini")
                t.llm(agente, tarea, 0, 0, int((time.time() - t0) * 1000), esf["think"], nombre, ok=False, error=str(e)[:200])
            continue
        if t:
            t.llm(agente, tarea, r.tokens_in, r.tokens_out, r.ms, esf["think"], r.modelo, tokens_cache=r.tokens_cache)
        return r
    raise LLMNoDisponible(str(ultimo_error))


# ---------------------------------------------------------------------------
# Ollama (local)
# ---------------------------------------------------------------------------
def _ollama(mensajes: list[dict], esf: dict, json_salida: bool) -> Respuesta:
    c = cfg()
    oc = c["ollama"]
    cuerpo = {
        "model": oc["modelo"], "messages": mensajes, "stream": False, "think": esf["think"],
        "options": {"seed": c["semilla"], "temperature": esf["temperatura"], "num_ctx": oc["num_ctx"]},
    }
    if json_salida:
        cuerpo["format"] = "json"
    t0 = time.time()
    try:
        r = httpx.post(f"{oc['url']}/api/chat", json=cuerpo, timeout=oc["timeout_s"])
        r.raise_for_status()
        d = r.json()
    except Exception as e:
        raise LLMNoDisponible(f"ollama: {e}") from e
    msg = d.get("message", {})
    return Respuesta(texto=_limpiar(msg.get("content", "")), razonamiento=msg.get("thinking", "") or "",
                     tokens_in=int(d.get("prompt_eval_count", 0)), tokens_out=int(d.get("eval_count", 0)),
                     ms=int((time.time() - t0) * 1000), modelo=oc["modelo"])


# ---------------------------------------------------------------------------
# Gemini (API REST de Google AI Studio)
# ---------------------------------------------------------------------------
_GEMINI_ELEGIDO: dict = {}           # modelo elegido (se resuelve una vez)
_SIN_THINKING: set[str] = set()      # modelos que rechazan thinkingConfig


def _gemini_cfg() -> dict:
    return cfg().get("gemini", {})


def _gemini_clave() -> str:
    k = os.environ.get("GEMINI_API_KEY", "").strip()
    if not k:
        raise LLMNoDisponible("falta GEMINI_API_KEY en .env")
    return k


def _version(nombre: str) -> float:
    m = re.search(r"gemini-(\d+(?:\.\d+)?)", nombre)
    return float(m.group(1)) if m else 0.0


def _gemini_modelo() -> str:
    """Modelo configurado o, con 'auto', el Flash-Lite estable más nuevo que ofrezca la cuenta.
    (Los nombres y los límites gratuitos cambian a menudo: mejor preguntarle a la API qué hay.)"""
    gc = _gemini_cfg()
    pedido = os.environ.get("GEMINI_MODELO") or gc.get("modelo", "auto")
    if pedido != "auto":
        return pedido
    if "modelo" in _GEMINI_ELEGIDO:
        return _GEMINI_ELEGIDO["modelo"]
    try:
        r = httpx.get(f"{gc['url']}/models", params={"pageSize": 200},
                      headers={"x-goog-api-key": _gemini_clave()}, timeout=15)
        r.raise_for_status()
        modelos = r.json().get("models", [])
    except LLMNoDisponible:
        raise
    except Exception as e:
        raise LLMNoDisponible(f"gemini: no se pudo listar modelos: {e}") from e
    nombres = [m["name"].split("/", 1)[-1] for m in modelos
               if "generateContent" in m.get("supportedGenerationMethods", [])]
    raros = ("tts", "image", "audio", "live", "embedding", "vision", "learnlm", "gemma")
    def candidatos(familia: str) -> list[str]:
        c = [n for n in nombres if familia in n and not any(x in n for x in raros)]
        # primero los estables (sin preview/exp), luego la versión más alta
        return sorted(c, key=lambda n: ("preview" in n or "exp" in n, -_version(n), len(n)))
    eleccion = (candidatos("flash-lite") or candidatos("flash") or nombres)
    if not eleccion:
        raise LLMNoDisponible("gemini: la cuenta no ofrece ningún modelo de texto")
    _GEMINI_ELEGIDO["modelo"] = eleccion[0]
    return eleccion[0]


def _gemini(mensajes: list[dict], esf: dict, json_salida: bool) -> Respuesta:
    c, gc = cfg(), _gemini_cfg()
    modelo = _gemini_modelo()
    sistema = "\n\n".join(m["content"] for m in mensajes if m["role"] == "system")
    contenido = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                 for m in mensajes if m["role"] != "system"]
    gen = {"temperature": esf["temperatura"], "seed": c["semilla"]}
    if json_salida:
        gen["responseMimeType"] = "application/json"
    if modelo not in _SIN_THINKING:
        # la generación 2.5 usa un presupuesto de tokens; las posteriores, un nivel
        gen["thinkingConfig"] = ({"thinkingBudget": -1 if esf["think"] else 0} if modelo.startswith("gemini-2.5")
                                 else {"thinkingLevel": "high" if esf["think"] else "low"})
    cuerpo = {"contents": contenido, "generationConfig": gen}
    if sistema:
        cuerpo["systemInstruction"] = {"parts": [{"text": sistema}]}

    url = f"{gc['url']}/models/{modelo}:generateContent"
    t0 = time.time()
    for intento in range(int(gc.get("max_reintentos_429", 2)) + 2):
        try:
            r = httpx.post(url, json=cuerpo, headers={"x-goog-api-key": _gemini_clave()}, timeout=gc.get("timeout_s", 60))
        except Exception as e:
            raise LLMNoDisponible(f"gemini: {e}") from e
        if r.status_code == 400 and "thinking" in r.text.lower() and "thinkingConfig" in gen:
            _SIN_THINKING.add(modelo)            # este modelo no acepta razonamiento configurable: se quita y se reintenta
            gen.pop("thinkingConfig")
            continue
        if r.status_code in (429, 503) and intento < int(gc.get("max_reintentos_429", 2)):
            time.sleep(min(_espera(r.text), float(gc.get("espera_max_s", 20))))
            continue
        if r.status_code >= 300:
            raise LLMNoDisponible(f"gemini {r.status_code}: {r.text[:200]}")
        break
    d = r.json()
    partes = ((d.get("candidates") or [{}])[0].get("content") or {}).get("parts", [])
    texto = "".join(p.get("text", "") for p in partes if not p.get("thought"))
    pensado = "".join(p.get("text", "") for p in partes if p.get("thought"))
    u = d.get("usageMetadata", {})
    return Respuesta(texto=_limpiar(texto), razonamiento=pensado,
                     tokens_in=int(u.get("promptTokenCount", 0)),
                     tokens_out=int(u.get("candidatesTokenCount", 0)) + int(u.get("thoughtsTokenCount", 0)),
                     tokens_cache=int(u.get("cachedContentTokenCount", 0)),
                     ms=int((time.time() - t0) * 1000), modelo=f"gemini/{modelo}")


def _espera(texto_error: str) -> float:
    """Segundos que pide Google antes de reintentar (RetryInfo.retryDelay, p. ej. '12s')."""
    m = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', texto_error)
    return float(m.group(1)) if m else 5.0


# ---------------------------------------------------------------------------
# Embeddings (siempre locales con Ollama: son baratos y la ley no es un dato personal)
# ---------------------------------------------------------------------------
def embeddings(textos: list[str]) -> list[list[float]]:
    oc = cfg()["ollama"]
    try:
        r = httpx.post(f"{oc['url']}/api/embed",
                       json={"model": oc["modelo_embeddings"], "input": textos}, timeout=oc["timeout_s"])
        r.raise_for_status()
        return r.json()["embeddings"]
    except Exception as e:
        raise LLMNoDisponible(str(e)) from e


def _limpiar(texto: str) -> str:
    # por si alguna versión devuelve el razonamiento dentro del contenido
    return re.sub(r"<think>.*?</think>", "", texto, flags=re.S).strip()


def extraer_json(texto: str) -> dict:
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", texto, flags=re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    return {}

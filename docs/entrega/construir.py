"""Monta la carpeta Entrega_Conserje_IA/ con versiones editables:
  1_Memoria.docx/.pdf · 2_Slides.pptx/.pdf · 3_Guion_pitch.docx/.pdf · 4_Preguntas_defensa.docx/.pdf

Los .docx salen de los mismos HTML que los PDF (con las cifras ya rellenadas), convertidos con pandoc y una
plantilla de Word sobria. Los diagramas y gráficos van como imágenes. El .pptx lleva cada diapositiva como
imagen y el guion de cada una en las notas del orador.
Uso (desde la raíz):  python docs/memoria/construir.py && python docs/slides/construir.py &&
                      python docs/extra/construir.py && python docs/entrega/construir.py
"""
import html as H
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
AQUI = Path(__file__).resolve().parent
SALIDA = RAIZ / "Entrega_Conserje_IA"
SIGLAS = ["IA", "MCP", "RAG", "LPH", "AI", "ACT", "API", "GPU", "LLM", "RGPD", "ROI", "SFT", "VRAM", "DAFO", "N*"]


# ---------------------------------------------------------------------------
# Plantilla de Word sobria
# ---------------------------------------------------------------------------
def plantilla() -> Path:
    destino = AQUI / "plantilla_word.docx"
    tmp = Path(tempfile.mkdtemp())
    base = tmp / "base.docx"
    subprocess.run(["pandoc", "-o", str(base), "--print-default-data-file", "reference.docx"], check=True)
    carpeta = tmp / "x"
    zipfile.ZipFile(base).extractall(carpeta)
    st = (carpeta / "word/styles.xml").read_text(encoding="utf-8")
    fuente = '<w:rFonts w:ascii="Georgia" w:hAnsi="Georgia" w:eastAsia="Georgia" w:cs="Georgia" />'
    st = re.sub(r"<w:rFonts [^>]*/>", fuente, st)
    st = re.sub(r'<w:color w:val="[0-9A-Fa-f]{6}"\s*/>', '<w:color w:val="1A1A1A" />', st)
    st = st.replace('<w:lang w:val="en-US" w:eastAsia="en-US" w:bidi="ar-SA" />', '<w:lang w:val="es-ES" w:eastAsia="es-ES" w:bidi="ar-SA" />')
    st = st.replace('<w:sz w:val="24" />\n        <w:szCs w:val="24" />', '<w:sz w:val="21" />\n        <w:szCs w:val="21" />', 1)

    def estilo(sid: str, ppr: str, rpr: str) -> None:
        nonlocal st
        m = re.search(r'(<w:style [^>]*w:styleId="%s".*?)(</w:style>)' % sid, st, re.S)
        if not m:
            return
        bloque = m.group(1)
        bloque = re.sub(r"<w:pPr>.*?</w:pPr>", "", bloque, flags=re.S)
        bloque = re.sub(r"<w:rPr>.*?</w:rPr>", "", bloque, flags=re.S)
        st = st[:m.start()] + bloque + f"<w:pPr>{ppr}</w:pPr><w:rPr>{fuente}{rpr}</w:rPr>" + m.group(2) + st[m.end():]

    negro = '<w:color w:val="1A1A1A" />'
    estilo("Title", '<w:keepNext /><w:spacing w:before="0" w:after="80" /><w:jc w:val="center" />', f'<w:b />{negro}<w:sz w:val="36" />')
    estilo("Subtitle", '<w:spacing w:before="0" w:after="60" /><w:jc w:val="center" />', '<w:i /><w:color w:val="555555" /><w:sz w:val="20" />')
    estilo("Heading1", '<w:keepNext /><w:keepLines /><w:pBdr><w:bottom w:val="single" w:sz="8" w:space="2" w:color="1A1A1A" /></w:pBdr><w:spacing w:before="360" w:after="120" /><w:outlineLvl w:val="0" />',
           f'<w:b /><w:caps />{negro}<w:spacing w:val="16" /><w:sz w:val="24" />')
    estilo("Heading2", '<w:keepNext /><w:keepLines /><w:spacing w:before="240" w:after="80" /><w:outlineLvl w:val="1" />', f'<w:b />{negro}<w:sz w:val="23" />')
    estilo("Heading3", '<w:keepNext /><w:keepLines /><w:spacing w:before="160" w:after="60" /><w:outlineLvl w:val="2" />', f'<w:b /><w:i />{negro}<w:sz w:val="21" />')
    estilo("BodyText", '<w:spacing w:before="0" w:after="120" w:line="276" w:lineRule="auto" /><w:jc w:val="both" />', "")
    estilo("FirstParagraph", '<w:spacing w:before="0" w:after="120" w:line="276" w:lineRule="auto" /><w:jc w:val="both" />', "")
    estilo("Compact", '<w:spacing w:before="20" w:after="20" />', '<w:sz w:val="19" />')
    estilo("Caption", '<w:spacing w:before="40" w:after="200" /><w:jc w:val="center" />', '<w:color w:val="555555" /><w:sz w:val="18" />')
    estilo("ImageCaption", '<w:spacing w:before="40" w:after="200" /><w:jc w:val="center" />', '<w:color w:val="555555" /><w:sz w:val="18" />')
    estilo("BlockText", '<w:pBdr><w:left w:val="single" w:sz="12" w:space="8" w:color="1A1A1A" /></w:pBdr><w:spacing w:before="60" w:after="120" /><w:ind w:left="240" w:right="0" /><w:jc w:val="left" />', '<w:sz w:val="20" />')
    # tablas: filete arriba y abajo y líneas finas entre filas
    st = re.sub(r'(<w:style w:type="table" w:default="1" w:styleId="Table">.*?<w:tblPr>)',
                r'\1<w:tblBorders><w:top w:val="single" w:sz="10" w:color="1A1A1A" /><w:bottom w:val="single" w:sz="10" w:color="1A1A1A" />'
                r'<w:insideH w:val="single" w:sz="2" w:color="CCCCCC" /></w:tblBorders>', st, count=1, flags=re.S)
    (carpeta / "word/styles.xml").write_text(st, encoding="utf-8")
    # página A4 con márgenes de 2,2 cm
    doc = (carpeta / "word/document.xml").read_text(encoding="utf-8")
    doc = re.sub(r"<w:pgSz[^>]*/>", '<w:pgSz w:w="11906" w:h="16838" />', doc)
    doc = re.sub(r"<w:pgMar[^>]*/>", '<w:pgMar w:top="1247" w:right="1247" w:bottom="1134" w:left="1247" w:header="567" w:footer="567" w:gutter="0" />', doc)
    (carpeta / "word/document.xml").write_text(doc, encoding="utf-8")
    if destino.exists():
        destino.unlink()
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(carpeta.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(carpeta).as_posix())
    return destino


# ---------------------------------------------------------------------------
# HTML -> Word
# ---------------------------------------------------------------------------
def frase(texto: str) -> str:
    """'EL PROBLEMA Y DE QUIÉN ES' -> 'El problema y de quién es', respetando siglas."""
    t = texto.strip().lower()
    for s in SIGLAS:
        t = re.sub(r"(?<![\wáéíóúñ])" + re.escape(s.lower()) + r"(?![\wáéíóúñ])", s if s != "ACT" else "Act", t)
    t = t[:1].upper() + t[1:]
    t = t.replace("Tema a", "Tema A").replace("Tema b", "Tema B").replace("Ai Act", "AI Act")
    for n in ("María Dolores", "Paloma", "Cristina"):
        t = re.sub(r"(?<![\wáéíóúñ])" + n.lower() + r"(?![\wáéíóúñ])", n, t, flags=re.I)
    return t


def a_word(html_final: Path, docx: Path, imagenes: Path, prefijo: str, ref: Path) -> None:
    s = html_final.read_text(encoding="utf-8")
    n = int(subprocess.run(["node", str(AQUI / "capturar_svg.js"), str(html_final), str(imagenes), prefijo],
                           check=True, capture_output=True, text=True).stdout.strip() or 0)
    cuerpo = s[s.index("<body>") + 6: s.rindex("</body>")]
    k = iter(range(1, n + 1))
    cuerpo = re.sub(r"<svg.*?</svg>", lambda m: f'<p><img src="{imagenes / f"{prefijo}_{next(k)}.png"}" style="width:15.5cm"/></p>', cuerpo, flags=re.S)
    cuerpo = re.sub(r"<thead>|</thead>", "", cuerpo)
    # títulos
    cuerpo = re.sub(r"<h1>(.*?)</h1>", r'<div custom-style="Title"><p>\1</p></div>', cuerpo, flags=re.S)
    cuerpo = re.sub(r'<div class="subtitulo">(.*?)</div>', r'<div custom-style="Subtitle"><p>\1</p></div>', cuerpo, flags=re.S)
    cuerpo = re.sub(r'<div class="grupo">(.*?)</div>', lambda m: '<div custom-style="Subtitle">' + "".join(
        f"<p>{x}</p>" for x in re.split(r"<br\s*/?>", m.group(1))) + "</div>", cuerpo, flags=re.S)
    cuerpo = re.sub(r'<div class="banda[^"]*">(.*?)</div>', lambda m: f"<h1>{frase(H.unescape(re.sub('<[^>]+>', '', m.group(1))))}</h1>", cuerpo, flags=re.S)
    cuerpo = re.sub(r'<h3><span class="n">(.*?)</span><span class="t">(.*?)</span></h3>',
                    lambda m: f"<h2>{m.group(1).strip()} {frase(H.unescape(m.group(2)))}</h2>", cuerpo, flags=re.S)
    cuerpo = re.sub(r"<h4>(.*?)</h4>", r"<h3>\1</h3>", cuerpo, flags=re.S)
    # etiquetas y citas
    cuerpo = re.sub(r'<span class="pill [a-z]+">(.*?)</span>', lambda m: f"<em>[{m.group(1).lower()}]</em>", cuerpo)
    cuerpo = re.sub(r'<span class="cita-lph">(.*?)</span>', r"<strong>[\1]</strong>", cuerpo)
    cuerpo = re.sub(r'<p class="pie">(.*?)</p>', r'<div custom-style="Image Caption"><p>\1</p></div>', cuerpo, flags=re.S)
    cuerpo = re.sub(r'<p class="(nota-guion|ref)">(.*?)</p>', r'<div custom-style="Image Caption"><p>\2</p></div>', cuerpo, flags=re.S)
    cuerpo = re.sub(r'<p class="fuentes">(.*?)</p>', r'<div custom-style="Image Caption"><p>\1</p></div>', cuerpo, flags=re.S)
    # recuadros -> cita con filete a la izquierda
    cuerpo = re.sub(r'<div class="idea"><div class="et">(.*?)</div>(.*?)</div>',
                    r'<div custom-style="Block Text"><p><strong>\1.</strong></p>\2</div>', cuerpo, flags=re.S)
    cuerpo = re.sub(r'<div class="ejemplo">(.*?)</div>(?=\s*(<h|<p|<div|<table|<ul|<ol))',
                    lambda m: '<div custom-style="Block Text">' + re.sub(r'<div class="quien"[^>]*>(.*?)</div>', r"<p><strong>\1</strong></p><p>", m.group(1)) + "</p></div>",
                    cuerpo, flags=re.S)
    # cifras clave -> tabla de una fila
    def bloques(m):
        celdas = re.findall(r'<div class="bloque[^"]*"><span class="v">(.*?)</span>(.*?)</div>', m.group(0), re.S)
        return "<table><tr>" + "".join(f"<th><strong>{v}</strong></th>" for v, _ in celdas) + "</tr><tr>" + "".join(f"<td>{t}</td>" for _, t in celdas) + "</tr></table>"
    cuerpo = re.sub(r'<div class="bloques"[^>]*>.*?</div>\s*</div>', bloques, cuerpo, flags=re.S)
    # tarjetas -> título en negrita + contenido
    cuerpo = re.sub(r'<div class="tarjetas[^"]*">', "", cuerpo)
    cuerpo = re.sub(r'<div class="tarjeta"><div class="tt">(.*?)</div>', r"<h3>\1</h3><div>", cuerpo, flags=re.S)
    tmp = docx.with_suffix(".tmp.html")
    tmp.write_text(f'<html><head><meta charset="utf-8"></head><body>{cuerpo}</body></html>', encoding="utf-8")
    subprocess.run(["pandoc", str(tmp), "-f", "html", "-t", "docx", "--reference-doc", str(ref), "-o", str(docx)], check=True)
    tmp.unlink()
    ancho_completo(docx)


def ancho_completo(docx: Path) -> None:
    """Todas las tablas al 100 % del ancho de la página (pandoc las deja estrechas)."""
    tmpd = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(docx) as z:
        z.extractall(tmpd)
        nombres = z.namelist()
    d = (tmpd / "word/document.xml").read_text(encoding="utf-8")
    d = re.sub(r"<w:tblW [^>]*/>", '<w:tblW w:type="pct" w:w="5000" />', d)
    (tmpd / "word/document.xml").write_text(d, encoding="utf-8")
    docx.unlink()
    with zipfile.ZipFile(docx, "w", zipfile.ZIP_DEFLATED) as z:
        for n in nombres:
            if not n.endswith("/"):
                z.write(tmpd / n, n)


# ---------------------------------------------------------------------------
# Slides -> PowerPoint (imagen por diapositiva + guion en las notas)
# ---------------------------------------------------------------------------
def notas_del_guion() -> dict[int, str]:
    g = (RAIZ / "docs/extra/guion_final.html").read_text(encoding="utf-8")
    notas = {}
    for m in re.finditer(r'<h3><span class="n">(\d+)</span><span class="t">(.*?)</span></h3>\s*<div class="ejemplo">(.*?)</div>', g, re.S):
        texto = re.sub(r"<br\s*/?>", "\n", m.group(3))
        texto = H.unescape(re.sub(r"<[^>]+>", "", texto))
        notas[int(m.group(1))] = f"{frase(H.unescape(m.group(2)))}\n\n" + re.sub(r"\n{3,}", "\n\n", texto).strip()
    return notas


def a_pptx(capturas: Path, destino: Path) -> None:
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    notas = notas_del_guion()
    for i, png in enumerate(sorted(capturas.glob("slide_*.png"), key=lambda p: int(p.stem.split("_")[1])), 1):
        sl = prs.slides.add_slide(prs.slide_layouts[6])
        sl.shapes.add_picture(str(png), 0, 0, width=prs.slide_width, height=prs.slide_height)
        sl.notes_slide.notes_text_frame.text = notas.get(i, "")
    prs.save(destino)


def main() -> None:
    SALIDA.mkdir(exist_ok=True)
    ref = plantilla()
    img = Path(tempfile.mkdtemp())
    a_word(RAIZ / "docs/memoria/memoria_final.html", SALIDA / "1_Memoria.docx", img, "memoria", ref)
    a_word(RAIZ / "docs/extra/guion_final.html", SALIDA / "3_Guion_pitch.docx", img, "guion", ref)
    a_word(RAIZ / "docs/extra/preguntas_final.html", SALIDA / "4_Preguntas_defensa.docx", img, "preguntas", ref)
    capt = Path(tempfile.mkdtemp())
    subprocess.run(["node", str(RAIZ / "docs/slides/imprimir_slides.js"), str(RAIZ / "docs/slides/slides_final.html"), str(capt / "x.pdf"), str(capt)], check=True)
    a_pptx(capt, SALIDA / "2_Slides.pptx")
    shutil.copy(RAIZ / "memoria.pdf", SALIDA / "1_Memoria.pdf")
    shutil.copy(RAIZ / "slides.pdf", SALIDA / "2_Slides.pdf")
    shutil.copy(RAIZ / "docs/extra/guion_pitch.pdf", SALIDA / "3_Guion_pitch.pdf")
    shutil.copy(RAIZ / "docs/extra/preguntas_defensa.pdf", SALIDA / "4_Preguntas_defensa.pdf")
    print("ok:", sorted(p.name for p in SALIDA.iterdir()))


if __name__ == "__main__":
    main()

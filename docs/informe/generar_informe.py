#!/usr/bin/env python3
"""
Une las 6 secciones del informe en un solo Markdown listo para imprimir.

  python docs/informe/generar_informe.py            # borrador: resalta los [PENDIENTE]
  python docs/informe/generar_informe.py --final    # falla si queda algún [PENDIENTE]
  python docs/informe/generar_informe.py --final --reducido   # versión corta (informe-reducido.md)

Escribe `informe-completo.md` en la carpeta de salida (por defecto, una carpeta temporal,
para no versionar copias). Luego se convierte a PDF; ver docs/informe/README.md.

Ajustes que hace al unir:
- La portada (1.1) pasa a ser una página propia, sin encabezado.
- El anexo (6.A.x) se numera como 6.2.x, dentro de la sección 6.
- En modo borrador, cada [PENDIENTE...] se resalta en amarillo.
- Párrafos justificados con sangría de primera línea; los pies de figura y las líneas
  solo en negrita van sin sangría.
Solo biblioteca estándar.
"""

import argparse
import html
import re
import sys
import tempfile
from pathlib import Path

DIR = Path(__file__).resolve().parent
SECCIONES = [
    "01-preliminares.md",
    "02-objetivos.md",
    "03-diagramas.md",
    "04-impresiones.md",
    "05-conclusiones.md",
    "06-demo-funcional.md",
    "06-anexo-configuraciones.md",
]
PENDIENTE = re.compile(r"\[PENDIENTE[^\]]*\]")
VALLA = re.compile(r"^(`{3,}|~{3,})")


def fuera_de_codigo(texto, funcion):
    """Aplica `funcion` a cada línea que no esté dentro de un bloque de código."""
    salida, valla = [], None
    for linea in texto.split("\n"):
        m = VALLA.match(linea)
        if valla is None and m:
            valla = m.group(1)[0] * len(m.group(1))
            salida.append(linea)
        elif valla is not None and linea.startswith(valla):
            valla = None
            salida.append(linea)
        elif valla is not None:
            salida.append(linea)
        else:
            salida.append(funcion(linea))
    return "\n".join(salida)


def md_en_linea(texto):
    """Negrita, cursiva y código de una línea de la portada, a HTML."""
    texto = html.escape(texto, quote=False)
    texto = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", texto)
    texto = re.sub(r"\*(.+?)\*", r"<em>\1</em>", texto)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", texto)


# make-pdf alinea los párrafos a la izquierda con reglas de impresión; el estilo en línea gana.
CENTRO = "text-align:center !important;text-indent:0 !important"


def portada_html(bloque):
    partes = []
    for linea in bloque.strip().split("\n"):
        linea = linea.strip()
        if not linea:
            partes.append('<div class="espacio"></div>')
        elif linea == "---":
            partes.append("<hr>")
        elif linea.startswith("# "):
            partes.append(f'<p class="titulo" style="{CENTRO}">{md_en_linea(linea[2:])}</p>')
        else:
            partes.append(f'<p style="{CENTRO}">{md_en_linea(linea)}</p>')
    estilo = (
        "<style>"
        ".portada{text-align:center;break-after:page;page-break-after:always;padding-top:0.5in}"
        ".portada p{margin:0.15em 0}"
        ".portada .titulo{font-size:1.7em;font-weight:bold;line-height:1.25;margin:0.6em 0}"
        ".portada .espacio{height:1.1em}"
        ".portada hr{width:40%;margin:1.4em auto}"
        "mark{background:#fff3a3;padding:0 0.15em}"
        # Párrafos justificados con sangría; make-pdf los deja a la izquierda, por eso !important.
        "p{text-align:justify !important;text-indent:1.25em !important;hyphens:auto !important;-webkit-hyphens:auto !important}"
        "li,li p,blockquote p{text-align:justify !important;text-indent:0 !important;hyphens:auto !important;-webkit-hyphens:auto !important}"
        "p.pie,p.sin-sangria,td p,th p,.portada p{text-indent:0 !important}"
        "p.sin-sangria{break-after:avoid;page-break-after:avoid}"
        "p:has(> img),p:has(> figure){text-indent:0 !important;text-align:center !important}"
        ".captura-pendiente{border:2px dashed #999;color:#555;text-align:center;padding:2.2em 1em;margin:0.8em 0}"
        "</style>"
    )
    return estilo + '\n<div class="portada">\n' + "\n".join(partes) + "\n</div>\n"


def preparar_preliminares(texto):
    m = re.search(r"## 1\.1 Portada\s*\n(.*?)\n## 1\.2 ", texto, re.S)
    if not m:
        raise SystemExit("No encontré la portada (## 1.1 Portada … ## 1.2) en 01-preliminares.md")
    div = re.search(r'<div align="center">(.*?)</div>', m.group(1), re.S)
    if not div:
        raise SystemExit('La portada debe estar dentro de <div align="center"> … </div>')
    resto = texto[: m.start()] + "## 1.2 " + texto[m.end():]
    return portada_html(div.group(1)), resto


def preparar_anexo(texto):
    """'# 6. Demo funcional — Anexo…' -> '## 6.2 Anexo…'; baja un nivel el resto; 6.A.n -> 6.2.n."""
    lineas = texto.split("\n")
    if not lineas[0].startswith("# 6."):
        raise SystemExit("06-anexo-configuraciones.md debe empezar con '# 6. …'")
    cuerpo = "\n".join(lineas[1:])

    def bajar(linea):
        if re.match(r"#{1,5} ", linea):
            linea = "#" + linea
        return linea.replace("6.A.", "6.2.")

    return "## 6.2 Anexo de configuraciones clave\n" + fuera_de_codigo(cuerpo, bajar)


IMAGEN = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")


def resolver_imagenes(linea, final):
    """Rutas relativas -> absolutas (el Markdown unido vive en otra carpeta).
    En borrador, una captura que aún no existe se muestra como un recuadro con su nombre."""
    def cambiar(m):
        alt, ruta = m.group(1), m.group(2)
        if re.match(r"[a-z]+://", ruta):
            return m.group(0)
        absoluta = (DIR / ruta).resolve()
        if absoluta.is_file():
            return f"![{alt}]({absoluta.as_posix()})"
        if final:
            raise SystemExit(f"Falta la imagen {ruta} ({alt})")
        return (f'<div class="captura-pendiente">📷 Captura pendiente: <code>{html.escape(Path(ruta).name)}</code>'
                f"<br>{html.escape(alt)}</div>")
    return IMAGEN.sub(cambiar, linea)


PIE = re.compile(r"^\*\*Figura .*")
SOLO_NEGRITA = re.compile(r"^\*\*[^*]+\*\*$")


def marcar_parrafos(linea):
    """Pies de figura y líneas solo en negrita -> <p> con clase, para quitarles la sangría."""
    # Líneas vacías alrededor: un bloque HTML se traga las líneas que lo siguen sin separación,
    # y una lista pegada debajo saldría como texto plano.
    if PIE.match(linea):
        return f'\n<p class="pie">{md_en_linea(linea)}</p>\n'
    if SOLO_NEGRITA.match(linea):
        return f'\n<p class="sin-sangria">{md_en_linea(linea)}</p>\n'
    return linea


def unir(final=False, reducido=False):
    secciones = ["informe-reducido.md"] if reducido else SECCIONES
    textos = {n: (DIR / n).read_text(encoding="utf-8") for n in secciones}
    primera = secciones[0]
    portada, textos[primera] = preparar_preliminares(textos[primera])
    if not reducido:
        textos["06-anexo-configuraciones.md"] = preparar_anexo(textos["06-anexo-configuraciones.md"])

    pendientes = [(n, p) for n, t in textos.items() for p in PENDIENTE.findall(t)]
    pendientes += [("01-preliminares.md (portada)", p) for p in PENDIENTE.findall(portada)]
    if final and pendientes:
        print(f"Quedan {len(pendientes)} marcadores [PENDIENTE]; el informe no está listo:", file=sys.stderr)
        for n, p in pendientes:
            print(f"  {n}: {p}", file=sys.stderr)
        raise SystemExit(1)

    cuerpo = "\n\n".join(textos[n].strip() for n in secciones)
    # Los separadores --- entre bloques sobran en papel: cada sección empieza en página nueva.
    cuerpo = fuera_de_codigo(cuerpo, lambda l: "" if l.strip() == "---" else l)
    cuerpo = fuera_de_codigo(cuerpo, lambda l: resolver_imagenes(l, final))
    cuerpo = fuera_de_codigo(cuerpo, marcar_parrafos)
    if not final:
        resaltar = lambda l: PENDIENTE.sub(lambda m: f"<mark>{html.escape(m.group(0), quote=False)}</mark>", l)
        cuerpo = fuera_de_codigo(cuerpo, resaltar)
        portada = PENDIENTE.sub(lambda m: f"<mark>{m.group(0)}</mark>", portada)
    # lang="es" permite la división en sílabas al justificar. La portada va dentro del mismo
    # contenedor: si queda fuera, su salto de página y el del primer título no se unen
    # y aparece una página en blanco.
    return '<div lang="es">\n\n' + portada + "\n" + cuerpo + "\n\n</div>\n", len(pendientes)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--final", action="store_true", help="falla si queda algún [PENDIENTE] y no resalta nada")
    ap.add_argument("--salida", type=Path, default=Path(tempfile.gettempdir()) / "informe-monitoreo",
                    help="carpeta donde escribir informe-completo.md")
    ap.add_argument("--reducido", action="store_true", help="une la versión corta (informe-reducido.md)")
    args = ap.parse_args()

    texto, n = unir(final=args.final, reducido=args.reducido)
    args.salida.mkdir(parents=True, exist_ok=True)
    destino = args.salida / ("informe-reducido.md" if args.reducido else "informe-completo.md")
    destino.write_text(texto, encoding="utf-8", newline="\n")
    print(destino)
    if not args.final:
        print(f"Borrador con {n} marcadores [PENDIENTE] resaltados.", file=sys.stderr)


if __name__ == "__main__":
    main()

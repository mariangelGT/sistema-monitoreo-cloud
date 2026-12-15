#!/usr/bin/env python3
"""
Prepara las figuras de la sección 4 a partir de las capturas de docs/evidencias/.

- Tapa la IP pública: en los mensajes, el enlace "Ver panel" se reemplaza por
  http://<IP_AZURE>:3000/d/monitoreo-cloud; la barra del navegador se recorta.
- Une las capturas de Telegram y Discord de un mismo evento en una sola figura.

Las capturas originales no se modifican. Uso:  python docs/informe/preparar_figuras.py
Requiere Pillow (pip install pillow).
"""

from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[2]
EVID = RAIZ / "docs" / "evidencias"
SALIDA = RAIZ / "docs" / "informe" / "figuras"
URL_SEGURA = "http://<IP_AZURE>:3000/d/monitoreo-cloud"
FUENTE = "C:/Windows/Fonts/segoeui.ttf"


def es_enlace(p):
    """Azul claro de los enlaces de Telegram y Discord."""
    r, g, b = p[:3]
    return b >= 200 and g >= 120 and b - r >= 80


def es_texto_claro(p):
    """Texto blanco o gris claro (no enlace)."""
    r, g, b = p[:3]
    return min(r, g, b) >= 150 and not es_enlace(p)


def bandas_de_enlace(im):
    """Filas consecutivas con texto azul de enlace -> [(y0, y1)]."""
    px = im.load()
    w, h = im.size
    filas = [y for y in range(h) if sum(es_enlace(px[x, y]) for x in range(w)) >= 6]
    bandas, inicio, prev = [], None, None
    for y in filas:
        if inicio is None:
            inicio = prev = y
        elif y - prev <= 3:
            prev = y
        else:
            bandas.append((inicio, prev))
            inicio = prev = y
    if inicio is not None:
        bandas.append((inicio, prev))
    return [b for b in bandas if b[1] - b[0] >= 6]


def tapar_url(im):
    """Reemplaza cada URL azul (la más ancha de su línea) por la URL con <IP_AZURE>."""
    im = im.convert("RGB")
    px = im.load()
    dibujo = ImageDraw.Draw(im)
    tapadas = 0
    for y0, y1 in bandas_de_enlace(im):
        cols = sorted({x for x in range(im.size[0]) for y in range(y0, y1 + 1) if es_enlace(px[x, y])})
        grupos, actual = [], [cols[0]]
        for x in cols[1:]:
            if x - actual[-1] <= 14:
                actual.append(x)
            else:
                grupos.append(actual)
                actual = [x]
        grupos.append(actual)
        x0, x1 = max(((g[0], g[-1]) for g in grupos), key=lambda g: g[1] - g[0])
        if x1 - x0 < 150:
            continue  # no es una URL
        # En una URL casi todo el texto es azul; en el texto blanco el azul es solo el
        # borde del suavizado (ClearType), así que se descarta.
        azules = sum(es_enlace(px[x, y]) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1))
        claros = sum(es_texto_claro(px[x, y]) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1))
        if azules < 3 * claros:
            continue
        caja = (x0 - 2, y0 - 3, x1 + 3, y1 + 3)
        fondo = Counter(px[x, y] for x in range(caja[0], caja[2]) for y in range(caja[1], caja[3])
                        if not es_enlace(px[x, y])).most_common(1)[0][0]
        azul = Counter(px[x, y] for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)
                       if es_enlace(px[x, y])).most_common(1)[0][0]
        dibujo.rectangle(caja, fill=fondo)
        # Tamaño de letra que ocupe el mismo ancho que la URL original
        tamano = max(t for t in range(8, 48)
                     if ImageFont.truetype(FUENTE, t).getlength(URL_SEGURA) <= x1 - x0 + 4)
        fuente = ImageFont.truetype(FUENTE, tamano)
        dibujo.text((x0, (y0 + y1) / 2), URL_SEGURA, fill=azul, font=fuente, anchor="lm")
        tapadas += 1
    return im, tapadas


def unir(imagenes, columnas, separacion=16, fondo=(255, 255, 255)):
    """Cuadrícula simple, alineada arriba a la izquierda."""
    filas = [imagenes[i:i + columnas] for i in range(0, len(imagenes), columnas)]
    anchos = [max(f[c].size[0] for f in filas if c < len(f)) for c in range(columnas)]
    altos = [max(i.size[1] for i in f) for f in filas]
    lienzo = Image.new("RGB", (sum(anchos) + separacion * (columnas - 1),
                               sum(altos) + separacion * (len(filas) - 1)), fondo)
    y = 0
    for f, alto in zip(filas, altos):
        x = 0
        for c, im in enumerate(f):
            lienzo.paste(im, (x, y))
            x += anchos[c] + separacion
        y += alto + separacion
    return lienzo


def abrir(nombre):
    return Image.open(EVID / nombre).convert("RGB")


def chat(nombre):
    im, n = tapar_url(abrir(nombre))
    if n == 0:
        raise SystemExit(f"{nombre}: no se encontró el enlace a tapar")
    return im


def main():
    SALIDA.mkdir(exist_ok=True)
    figuras = {
        "4-3-grafana-reposo.png": abrir("03-grafana-baseline.png"),
        "4-4-prometheus-targets.png": abrir("12-prometheus-targets-up.png"),
        # Se recorta la barra del navegador, que muestra la IP
        "4-5-grafana-cpu-estres.png": abrir("04-grafana-cpu-stress.png").crop((0, 32, 1024, 507)),
        "4-6-alerta-cpu-telegram-discord.png": unir([chat("05-alerta-cpu-telegram.png"),
                                                     chat("06-alerta-cpu-discord.png")], 2),
        "4-7-grafana-memoria-estres.png": abrir("07-alerta-ram.png"),
        "4-8-alerta-memoria-telegram-discord.png": unir([chat("07b-alerta-ram-telegram.png"),
                                                         chat("07c-alerta-ram-discord.png")], 2),
        "4-9-resueltas-cpu-memoria.png": unir([chat("08a-alerta-cpu-resolved-telegram.png"),
                                               chat("08b-alerta-cpu-resolved-discord.png"),
                                               chat("08c-alerta-ram-resolved-telegram.png"),
                                               chat("08d-alerta-ram-resolved-discord.png")], 2),
        "4-10-prometheus-alertmanager-caida.png": unir([abrir("09-prometheus-alerts-firing.png"),
                                                        abrir("09b-alertmanager-firing.png")], 1),
        "4-11-alerta-caida-telegram-discord.png": unir([chat("10b-alerta-caida-telegram.png"),
                                                        chat("10a-alerta-caida-discord.png")], 2),
        "4-12-caida-resuelta-telegram-discord.png": unir([chat("11b-alerta-caida-resolved-telegram.png"),
                                                          chat("11a-alerta-caida-resolved-discord.png")], 2),
        "4-13-grafana-disponibilidad.png": abrir("14-grafana-disponibilidad.png"),
        "4-14-prometheus-alertas-inactivas.png": abrir("12b-prometheus-alerts-inactive.png"),
        "4-15-asistente-telegram.png": abrir("15b-asistente-telegram-estado.png"),
        # Se recorta la última línea (el enlace con la IP)
        "4-16-asistente-discord.png": abrir("15-asistente-discord-estado.png").crop((0, 0, 1024, 470)),
    }
    for nombre, im in figuras.items():
        im.save(SALIDA / nombre, optimize=True)
        print(f"{nombre:45s} {im.size[0]}x{im.size[1]}")


if __name__ == "__main__":
    main()

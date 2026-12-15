#!/usr/bin/env python3
"""
Genera docs/informe/06-anexo-configuraciones.md copiando las configuraciones reales del repositorio.

  python docs/informe/generar_anexo.py              # reescribe el anexo
  python docs/informe/generar_anexo.py --comprobar  # falla si el anexo no coincide con los archivos (CI)

Editar este script, no el anexo: el anexo se sobrescribe. Solo biblioteca estándar.
"""

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DESTINO = RAIZ / "docs/informe/06-anexo-configuraciones.md"


def leer(ruta):
    return (RAIZ / ruta).read_text(encoding="utf-8").rstrip("\n")


def bloque(ruta, lenguaje, intro):
    return f"### `{ruta}`\n\n{intro}\n\n```{lenguaje}\n{leer(ruta)}\n```\n"


def existe(ruta):
    return (RAIZ / ruta).is_file()


def tabla_dashboard(ruta):
    dash = json.loads(leer(ruta))
    filas = []
    for p in dash["panels"]:
        exprs = " · ".join(f"`{t['expr'].replace('|', chr(92) + '|')}`" for t in p["targets"])
        filas.append(f"| {p['title']} | {p['type']} | {exprs} |")
    return dash, filas


def generar():
    dash, filas = tabla_dashboard("grafana/dashboards/dashboard_proyecto.json")
    ingles = ""
    if existe("grafana/dashboards/dashboard_project_en.json"):
        ingles = (" Existe además una versión en inglés con los mismos paneles y consultas "
                  "(`dashboard_project_en.json`), generada desde la misma definición por "
                  "`grafana/generar_dashboards.py`; cada versión tiene un enlace a la otra.")

    plantillas = ""
    if existe("alertmanager/templates/notificaciones.tmpl"):
        plantillas = bloque(
            "alertmanager/templates/notificaciones.tmpl", "go",
            "Da forma a los mensajes de Telegram y Discord: ícono según la severidad, título y descripción "
            "en lenguaje sencillo, aviso de recuperación y enlace al panel. Cada mensaje existe en español "
            "(`.es`) y en inglés (`.en`); el idioma se elige con la variable `ALERT_LANG` del `.env` "
            "(vacía = español) y el enlace usa `GRAFANA_URL`.") + "\n"

    if existe("docker-compose.yml"):
        compose = bloque(
            "docker-compose.yml", "yaml",
            "Levanta los servicios en la red `monitoring-net`. Cada uno tiene imagen con versión fija y límite de "
            "memoria (`mem_limit`). Solo Grafana (3000) y la app (8080) se publican hacia fuera; Prometheus, "
            "Alertmanager y cAdvisor quedan atados a `127.0.0.1` y se consultan por túnel SSH.")
    else:
        compose = ("[PENDIENTE: dato de A] Fragmento de `docker-compose.yml` con los servicios, imágenes, "
                   "`mem_limit`, puertos y montajes, cuando esté fusionado en `main`.\n")

    asistente = ""
    if existe("asistente/asistente.py"):
        lineas = len(leer("asistente/asistente.py").splitlines())
        asistente = f"""
## 6.A.5 Asistente de Telegram y Discord

El código (`asistente/asistente.py`, {lineas} líneas, solo biblioteca estándar de Python) no se reproduce completo por su extensión. Sus piezas clave:

- **Consultas:** usa las mismas expresiones PromQL del dashboard y de las reglas de alerta, así que el asistente y el panel muestran el mismo número.
- **Silencios:** `POST /api/v2/silences` en Alertmanager, con un único `matcher` por `alertname`, un máximo de 24 horas y el nombre de quien lo pidió en `createdBy`.
- **Seguridad:** ignora cualquier chat distinto de `TELEGRAM_CHAT_ID`, escapa el texto del usuario antes de responder y nunca escribe el token en los registros.
- **Configuración** (variables de entorno del servicio `asistente-telegram` en `docker-compose.yml`): `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `ALERT_LANG`, `GRAFANA_URL`, `PROMETHEUS_URL`, `ALERTMANAGER_URL` y, para Discord (opcionales), `DISCORD_BOT_TOKEN` y `DISCORD_CHANNEL_ID`.
- **Discord:** lee el canal de `DISCORD_CHANNEL_ID` cada 3 s por la API REST (sin puertos abiertos), acepta `/` o `!`, ignora bots y webhooks y no menciona a nadie. Al arrancar se identifica una sola vez en el gateway de Discord, como exige su API.
- **Pruebas:** `asistente/test_asistente.py` levanta servidores falsos de Prometheus, Alertmanager, Telegram y Discord (y un gateway WebSocket falso) y recorre cada comando de principio a fin; la CI las ejecuta en cada PR.
"""

    return f"""# 6. Demo funcional — Anexo de configuraciones clave

Este anexo reúne las configuraciones que hacen funcionar el monitoreo, copiadas tal cual del repositorio (rama `main`). El guion de la demo de 5 minutos está en la sección 6.1 (`06-demo-funcional.md`).

> Los secretos (token de Telegram, chat ID y webhook de Discord) **no aparecen** en este anexo: viven solo en el `.env` de la VM y se insertan al desplegar.

## 6.A.1 Prometheus

{bloque("prometheus/prometheus.yml", "yaml", "Define cada cuánto se recogen las métricas (15 s), a qué 4 servicios se les piden y a dónde se envían las alertas.")}
{bloque("prometheus/alert_rules.yml", "yaml", "Las 3 reglas de alerta obligatorias y una alerta predictiva de disco. Cada regla tiene una condición en PromQL, un tiempo mínimo (`for`) que debe cumplirse antes de dispararse, una severidad y textos en español e inglés para el mensaje.")}
## 6.A.2 Alertmanager

{bloque("alertmanager/alertmanager.yml.tmpl", "yaml", "Plantilla con un único receptor que envía cada alerta a Telegram y a Discord a la vez, incluido el aviso de recuperación (`send_resolved: true`). Los valores `${{...}}` se rellenan en la VM.")}
Alertmanager no lee variables de entorno, así que la plantilla se convierte en el archivo final en la VM, antes de levantar los contenedores (`AGENTS.md` §8.1):

```bash
set -a && source .env && set +a
envsubst < alertmanager/alertmanager.yml.tmpl > alertmanager/alertmanager.generated.yml
```

El archivo generado contiene los secretos reales, por eso está en `.gitignore` y nunca se sube al repositorio.

{plantillas}## 6.A.3 Grafana

{bloque("grafana/provisioning/datasources/datasource.yml", "yaml", "Conecta Grafana con Prometheus al arrancar, sin configuración manual. El `uid: prometheus` es el identificador que usan todos los paneles.")}
{bloque("grafana/provisioning/dashboards/dashboard.yml", "yaml", "Le indica a Grafana que cargue automáticamente los dashboards de la carpeta `/var/lib/grafana/dashboards`.")}
### `grafana/dashboards/dashboard_proyecto.json`

El dashboard completo es un JSON extenso, así que aquí se resume panel por panel con la consulta PromQL que usa. Se refresca cada {dash["refresh"]} y muestra por defecto los últimos 30 minutos.{ingles}

| Panel | Tipo | Consulta PromQL |
| :--- | :--- | :--- |
{chr(10).join(filas)}

## 6.A.4 Docker Compose

{compose}{asistente}"""


def main():
    ap = argparse.ArgumentParser(description="Genera el anexo de configuraciones del informe.")
    ap.add_argument("--comprobar", action="store_true", help="no escribe; falla si el anexo está desactualizado")
    args = ap.parse_args()
    nuevo = generar()
    if args.comprobar:
        actual = DESTINO.read_text(encoding="utf-8") if DESTINO.exists() else ""
        if actual != nuevo:
            print("El anexo está desactualizado. Ejecuta: python docs/informe/generar_anexo.py", file=sys.stderr)
            raise SystemExit(1)
        print("Anexo al día.")
        return
    DESTINO.write_text(nuevo, encoding="utf-8", newline="\n")
    print(DESTINO.relative_to(RAIZ))


if __name__ == "__main__":
    main()

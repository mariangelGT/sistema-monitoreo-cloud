#!/usr/bin/env python3
"""
Genera los dashboards de Grafana del proyecto en español e inglés.

  grafana/dashboards/dashboard_proyecto.json   (es, uid monitoreo-cloud)
  grafana/dashboards/dashboard_project_en.json (en, uid monitoreo-cloud-en)

Uso:  python grafana/generar_dashboards.py
Los JSON generados son los que se versionan; editar este script y volver a ejecutarlo
en lugar de editar los JSON a mano. Solo biblioteca estándar.
"""

import json
from pathlib import Path

DIR = Path(__file__).resolve().parent / "dashboards"
DS = {"type": "prometheus", "uid": "prometheus"}  # AGENTS.md §8.2

# Paleta categórica (pasos para superficie oscura) en orden fijo; colores de estado reservados.
SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23"]
GOOD, WARNING, CRITICAL = "#0aac23", "#fbb315", "#dc3c3d"
# El 7.º contenedor no recibe un tono generado: va en gris neutro, con su nombre en la leyenda.
NEUTRO = "#8e8e8e"

CONTAINERS = ["prometheus", "grafana", "cadvisor", "alertmanager", "node-exporter", "app-objetivo"]

CPU = '100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100)'
RAM = '(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100'
SWAP = '(1 - (node_memory_SwapFree_bytes / node_memory_SwapTotal_bytes)) * 100'
DISK = '100 - (node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"} * 100)'

IDIOMAS = {
    "es": {
        "archivo": "dashboard_proyecto.json", "uid": "monitoreo-cloud",
        "titulo": "Monitoreo Cloud — VM Azure",
        "descripcion": "Host, contenedores y app objetivo del proyecto de monitoreo (Prometheus + Grafana).",
        "tags": ["azure", "prometheus", "monitoreo"],
        "otro": {"uid": "monitoreo-cloud-en", "texto": "🌐 English"},
        "sin_datos": "Sin datos", "arriba": "ARRIBA", "caida": "CAÍDA",
        "p": {
            "app": ("App objetivo", "Estado del target app_objetivo (alerta AppObjetivoCaida si es 0 durante 15s)."),
            "alertas": ("Alertas disparadas", "Número de alertas en estado firing evaluadas por Prometheus."),
            "cpu_stat": ("CPU de la VM", "Uso de CPU del host. Umbral de alerta HostUsoAltoCPU: 75% durante 30s."),
            "ram_stat": ("Memoria de la VM", "Uso de RAM del host. Umbral de alerta HostUsoAltoMemoria: 80% durante 30s."),
            "swap_stat": ("Swap usada", "Porcentaje del swap (2 GB) en uso."),
            "disco_stat": ("Disco raíz usado", "Porcentaje usado del sistema de archivos raíz."),
            "cpu_ts": ("Uso de CPU de la VM (%)", "Línea discontinua: umbral de la alerta HostUsoAltoCPU (75%)."),
            "ram_ts": ("Uso de memoria de la VM (%)", "Línea discontinua: umbral de la alerta HostUsoAltoMemoria (80%)."),
            "disponibilidad": ("Disponibilidad de la app objetivo", "ARRIBA/CAÍDA del target app_objetivo a lo largo del tiempo."),
            "peticiones": ("Peticiones HTTP a la app (req/s)", "Requiere la directiva metrics de Caddy (métricas HTTP por servidor)."),
            "cpu_cont": ("CPU por contenedor (% de un núcleo)", "Fuente: cAdvisor. 100% equivale a un núcleo completo."),
            "ram_cont": ("Memoria por contenedor", "Fuente: cAdvisor (working set). Presupuesto total del stack: 848 MB."),
            "swap_ts": ("Swap usada (%)", ""),
            "disco_ts": ("Disco raíz usado (%)", ""),
            "red": ("Tráfico de red (bytes/s)", "Interfaces vistas por node-exporter (sin loopback)."),
        },
        "leyendas": {"cpu": "CPU", "ram": "Memoria", "peticiones": "Peticiones", "swap": "Swap",
                     "disco": "Disco /", "rx": "Recibido", "tx": "Enviado"},
    },
    "en": {
        "archivo": "dashboard_project_en.json", "uid": "monitoreo-cloud-en",
        "titulo": "Cloud Monitoring — Azure VM",
        "descripcion": "Host, containers and target app of the monitoring project (Prometheus + Grafana).",
        "tags": ["azure", "prometheus", "monitoring"],
        "otro": {"uid": "monitoreo-cloud", "texto": "🌐 Español"},
        "sin_datos": "No data", "arriba": "UP", "caida": "DOWN",
        "p": {
            "app": ("Target app", "State of the app_objetivo target (AppObjetivoCaida alert if 0 for 15s)."),
            "alertas": ("Firing alerts", "Number of alerts in firing state evaluated by Prometheus."),
            "cpu_stat": ("VM CPU", "Host CPU usage. HostUsoAltoCPU alert threshold: 75% for 30s."),
            "ram_stat": ("VM memory", "Host RAM usage. HostUsoAltoMemoria alert threshold: 80% for 30s."),
            "swap_stat": ("Swap used", "Percentage of the swap (2 GB) in use."),
            "disco_stat": ("Root disk used", "Percentage used of the root filesystem."),
            "cpu_ts": ("VM CPU usage (%)", "Dashed line: HostUsoAltoCPU alert threshold (75%)."),
            "ram_ts": ("VM memory usage (%)", "Dashed line: HostUsoAltoMemoria alert threshold (80%)."),
            "disponibilidad": ("Target app availability", "UP/DOWN of the app_objetivo target over time."),
            "peticiones": ("HTTP requests to the app (req/s)", "Requires Caddy's metrics directive (per-server HTTP metrics)."),
            "cpu_cont": ("CPU per container (% of one core)", "Source: cAdvisor. 100% equals one full core."),
            "ram_cont": ("Memory per container", "Source: cAdvisor (working set). Total stack budget: 848 MB."),
            "swap_ts": ("Swap used (%)", ""),
            "disco_ts": ("Root disk used (%)", ""),
            "red": ("Network traffic (bytes/s)", "Interfaces seen by node-exporter (no loopback)."),
        },
        "leyendas": {"cpu": "CPU", "ram": "Memory", "peticiones": "Requests", "swap": "Swap",
                     "disco": "Disk /", "rx": "Received", "tx": "Sent"},
    },
}


def construir(lang):
    L = IDIOMAS[lang]
    P, LEY = L["p"], L["leyendas"]
    contador = {"id": 0}

    def nid():
        contador["id"] += 1
        return contador["id"]

    def target(expr, legend="", ref="A", instant=False):
        return {"datasource": DS, "refId": ref, "expr": expr, "legendFormat": legend or "__auto",
                "range": not instant, "instant": instant}

    def thresholds(*steps):
        return {"mode": "absolute", "steps": [{"color": c, "value": v} for v, c in steps]}

    def stat(clave, expr, x, unit="percent", steps=None, mappings=None, decimals=1):
        title, desc = P[clave]
        return {
            "id": nid(), "type": "stat", "title": title, "description": desc, "datasource": DS,
            "gridPos": {"h": 4, "w": 4, "x": x, "y": 0},
            "targets": [target(expr, instant=True)],
            "fieldConfig": {"defaults": {
                "unit": unit, "decimals": decimals, "noValue": L["sin_datos"],
                "color": {"mode": "thresholds"},
                "thresholds": steps or thresholds((None, GOOD)),
                "mappings": mappings or [],
            }, "overrides": []},
            "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                        "colorMode": "value", "graphMode": "none", "textMode": "value",
                        "justifyMode": "center", "orientation": "auto", "wideLayout": True,
                        "showPercentChange": False},
        }

    def ts(clave, targets, grid, unit="percent", maxv=None, threshold=None, overrides=None, legend=False):
        title, desc = P[clave]
        custom = {"drawStyle": "line", "lineWidth": 2, "lineInterpolation": "smooth",
                  "fillOpacity": 0, "gradientMode": "none", "showPoints": "never",
                  "pointSize": 8, "spanNulls": False, "axisSoftMin": 0,
                  "stacking": {"mode": "none", "group": "A"},
                  "thresholdsStyle": {"mode": "dashed" if threshold is not None else "off"}}
        defaults = {"unit": unit, "min": 0, "custom": custom,
                    "color": {"mode": "fixed", "fixedColor": SERIES[0]},
                    "thresholds": thresholds((None, "transparent"),
                                             *([(threshold, WARNING)] if threshold is not None else []))}
        if maxv is not None:
            defaults["max"] = maxv
        return {
            "id": nid(), "type": "timeseries", "title": title, "description": desc, "datasource": DS,
            "gridPos": grid, "targets": targets,
            "fieldConfig": {"defaults": defaults, "overrides": overrides or []},
            "options": {"legend": {"showLegend": legend, "displayMode": "list", "placement": "bottom", "calcs": []},
                        "tooltip": {"mode": "multi" if legend else "single", "sort": "desc"}},
        }

    def color_override(regex, color):
        return {"matcher": {"id": "byRegexp", "options": regex},
                "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": color}}]}

    # Color fijo por contenedor (sigue a la entidad, no al ranking).
    container_overrides = [color_override(f".*{n}.*", SERIES[i]) for i, n in enumerate(CONTAINERS)]
    # Gris + línea punteada: el gris solo se confunde con el rosa en daltonismo deutan; el trazo lo distingue.
    asistente = color_override(".*asistente-telegram.*", NEUTRO)
    asistente["properties"].append({"id": "custom.lineStyle", "value": {"fill": "dash", "dash": [10, 10]}})
    container_overrides.append(asistente)
    up_mappings = [{"type": "value", "options": {
        "0": {"text": L["caida"], "color": CRITICAL, "index": 0},
        "1": {"text": L["arriba"], "color": GOOD, "index": 1}}}]

    panels = [
        stat("app", 'up{job="app_objetivo"}', 0, unit="none", decimals=0, mappings=up_mappings,
             steps=thresholds((None, CRITICAL), (1, GOOD))),
        stat("alertas", 'count(ALERTS{alertstate="firing"}) or vector(0)', 4, unit="none", decimals=0,
             steps=thresholds((None, GOOD), (1, CRITICAL))),
        stat("cpu_stat", CPU, 8, steps=thresholds((None, GOOD), (75, WARNING))),
        stat("ram_stat", RAM, 12, steps=thresholds((None, GOOD), (80, WARNING))),
        stat("swap_stat", SWAP, 16),
        stat("disco_stat", DISK, 20),

        ts("cpu_ts", [target(CPU, LEY["cpu"])], {"h": 8, "w": 12, "x": 0, "y": 4}, maxv=100, threshold=75),
        ts("ram_ts", [target(RAM, LEY["ram"])], {"h": 8, "w": 12, "x": 12, "y": 4}, maxv=100, threshold=80),

        {
            "id": nid(), "type": "state-timeline", "title": P["disponibilidad"][0],
            "description": P["disponibilidad"][1], "datasource": DS,
            "gridPos": {"h": 6, "w": 12, "x": 0, "y": 12},
            "targets": [target('up{job="app_objetivo"}', "app-objetivo")],
            "fieldConfig": {"defaults": {"color": {"mode": "thresholds"},
                                         "thresholds": thresholds((None, CRITICAL), (1, GOOD)),
                                         "mappings": up_mappings, "custom": {"lineWidth": 0, "fillOpacity": 80}},
                            "overrides": []},
            "options": {"showValue": "auto", "mergeValues": True, "rowHeight": 0.8, "alignValue": "center",
                        "legend": {"showLegend": False, "displayMode": "list", "placement": "bottom"},
                        "tooltip": {"mode": "single", "sort": "none"}},
        },
        ts("peticiones", [target("sum(rate(caddy_http_requests_total[1m]))", LEY["peticiones"])],
           {"h": 6, "w": 12, "x": 12, "y": 12}, unit="reqps"),

        ts("cpu_cont",
           [target('sum by(name) (rate(container_cpu_usage_seconds_total{name!=""}[1m])) * 100', "{{name}}")],
           {"h": 8, "w": 12, "x": 0, "y": 18}, overrides=container_overrides, legend=True),
        ts("ram_cont",
           [target('sum by(name) (container_memory_working_set_bytes{name!=""})', "{{name}}")],
           {"h": 8, "w": 12, "x": 12, "y": 18}, unit="bytes", overrides=container_overrides, legend=True),

        ts("swap_ts", [target(SWAP, LEY["swap"])], {"h": 8, "w": 8, "x": 0, "y": 26}, maxv=100),
        ts("disco_ts", [target(DISK, LEY["disco"])], {"h": 8, "w": 8, "x": 8, "y": 26}, maxv=100),
        ts("red",
           [target('sum(rate(node_network_receive_bytes_total{device!="lo"}[1m]))', LEY["rx"], "A"),
            target('sum(rate(node_network_transmit_bytes_total{device!="lo"}[1m]))', LEY["tx"], "B")],
           {"h": 8, "w": 8, "x": 16, "y": 26}, unit="Bps", legend=True,
           overrides=[color_override(f"^{LEY['rx']}$", SERIES[0]), color_override(f"^{LEY['tx']}$", SERIES[1])]),
    ]

    for p in panels:  # contrato §8.2
        assert p["datasource"] == DS and all(t["datasource"] == DS for t in p["targets"]), p["title"]

    return {
        "uid": L["uid"],
        "title": L["titulo"],
        "description": L["descripcion"],
        "tags": L["tags"],
        "timezone": "browser",
        "editable": True,
        "graphTooltip": 1,
        "refresh": "10s",
        "time": {"from": "now-30m", "to": "now"},
        "timepicker": {"refresh_intervals": ["5s", "10s", "30s", "1m", "5m"]},
        "schemaVersion": 39,
        "version": 1,
        "templating": {"list": []},
        "annotations": {"list": [{
            "builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"}, "enable": True,
            "hide": True, "iconColor": "rgba(0, 211, 255, 1)", "name": "Annotations & Alerts", "type": "dashboard"}]},
        "links": [{"title": L["otro"]["texto"], "type": "link", "url": f"/d/{L['otro']['uid']}",
                   "icon": "dashboard", "targetBlank": False, "keepTime": True, "includeVars": False,
                   "asDropdown": False, "tags": [], "tooltip": ""}],
        "panels": panels,
    }


def main():
    for lang, L in IDIOMAS.items():
        destino = DIR / L["archivo"]
        with open(destino, "w", encoding="utf-8", newline="\n") as f:
            json.dump(construir(lang), f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(f"{lang}: {destino.relative_to(DIR.parent.parent)}")


if __name__ == "__main__":
    main()

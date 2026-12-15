# 6. Demo funcional — Anexo de configuraciones clave

Este anexo reúne las configuraciones que hacen funcionar el monitoreo, copiadas tal cual del repositorio (rama `main`). El guion de la demo de 5 minutos está en la sección 6.1 (`06-demo-funcional.md`).

> Los secretos (token de Telegram, chat ID y webhook de Discord) **no aparecen** en este anexo: viven solo en el `.env` de la VM y se insertan al desplegar.

## 6.A.1 Prometheus

### `prometheus/prometheus.yml`

Define cada cuánto se recogen las métricas (15 s), a qué 4 servicios se les piden y a dónde se envían las alertas.

```yaml
# =============================================================================
# Prometheus v2.53.0 — Configuración de scrapeo y alertas
# Contrato: AGENTS.md §2 (servicios), §3 (job_name y targets), §8.3 (Caddy)
# Todos los targets se resuelven por nombre dentro de la red Docker monitoring-net.
# =============================================================================

global:
  scrape_interval: 15s
  evaluation_interval: 15s
  scrape_timeout: 10s
  external_labels:
    monitor: "azure-vm-monitoring"

# Ruta relativa a este archivo: funciona montado en /etc/prometheus/ (VM y CI).
rule_files:
  - "alert_rules.yml"

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]

scrape_configs:
  # 1. Autoscrapeo de Prometheus
  - job_name: "prometheus"
    static_configs:
      - targets: ["prometheus:9090"]

  # 2. Métricas del host (VM Ubuntu en Azure): CPU, RAM, swap, disco, red
  - job_name: "node_exporter"
    static_configs:
      - targets: ["node-exporter:9100"]

  # 3. Métricas por contenedor Docker
  - job_name: "cadvisor"
    static_configs:
      - targets: ["cadvisor:8080"]

  # 4. App objetivo (Caddy): endpoint nativo de métricas en el puerto admin 2019
  - job_name: "app_objetivo"
    metrics_path: /metrics
    static_configs:
      - targets: ["app-objetivo:2019"]
```

### `prometheus/alert_rules.yml`

Las 3 reglas de alerta obligatorias y una alerta predictiva de disco. Cada regla tiene una condición en PromQL, un tiempo mínimo (`for`) que debe cumplirse antes de dispararse, una severidad y textos en español e inglés para el mensaje.

```yaml
# =============================================================================
# Reglas de alerta — Contrato AGENTS.md §3
# Las 3 reglas obligatorias conservan expresión, "for" y severidad exactos;
# no modificarlas sin PR con [REV] del Integrante A.
#
# Textos bilingües: summary_es / description_es / summary_en / description_en.
# Alertmanager elige el idioma con ALERT_LANG (alertmanager/templates/notificaciones.tmpl).
# =============================================================================

groups:
  - name: app_objetivo
    rules:
      - alert: AppObjetivoCaida
        expr: up{job="app_objetivo"} == 0
        for: 15s
        labels:
          severity: critical
        annotations:
          summary_es: "La app objetivo está caída"
          description_es: "Prometheus no logra conectarse con la app ({{ $labels.instance }}) desde hace al menos 15 segundos. Los usuarios no pueden abrir la página."
          summary_en: "The target app is down"
          description_en: "Prometheus cannot reach the app ({{ $labels.instance }}) for at least 15 seconds. Users cannot open the page."

  - name: host_azure_vm
    rules:
      - alert: HostUsoAltoCPU
        expr: 100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100) > 75
        for: 30s
        labels:
          severity: warning
        annotations:
          summary_es: "CPU alta en la VM"
          description_es: "La CPU de la VM está al {{ $value | printf \"%.1f\" }}%. Lleva más de 30 segundos por encima del límite del 75%."
          summary_en: "High CPU on the VM"
          description_en: "The VM CPU is at {{ $value | printf \"%.1f\" }}%. It has been above the 75% limit for more than 30 seconds."

      - alert: HostUsoAltoMemoria
        expr: (1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100 > 80
        for: 30s
        labels:
          severity: warning
        annotations:
          summary_es: "Memoria alta en la VM"
          description_es: "La VM está usando el {{ $value | printf \"%.1f\" }}% de su memoria. Lleva más de 30 segundos por encima del límite del 80%."
          summary_en: "High memory on the VM"
          description_en: "The VM is using {{ $value | printf \"%.1f\" }}% of its memory. It has been above the 80% limit for more than 30 seconds."

  # Alerta predictiva (adicional al contrato): avisa ANTES de que ocurra el problema.
  - name: prediccion
    rules:
      - alert: HostDiscoLlenoPronto
        expr: predict_linear(node_filesystem_avail_bytes{mountpoint="/"}[1h], 6 * 3600) < 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary_es: "El disco de la VM se llenará pronto"
          description_es: "Al ritmo de la última hora, el disco principal de la VM se quedará sin espacio en menos de 6 horas."
          summary_en: "The VM disk will fill up soon"
          description_en: "At the rate of the last hour, the VM main disk will run out of space in less than 6 hours."
```

## 6.A.2 Alertmanager

### `alertmanager/alertmanager.yml.tmpl`

Plantilla con un único receptor que envía cada alerta a Telegram y a Discord a la vez, incluido el aviso de recuperación (`send_resolved: true`). Los valores `${{...}}` se rellenan en la VM.

```yaml
# =============================================================================
# Alertmanager v0.27.0 — PLANTILLA (no contiene secretos)
# Contrato: AGENTS.md §4 (notificación dual) y §8.1 (renderizado con envsubst)
#
# Alertmanager NO expande variables de entorno. En la VM (Integrante A):
#   set -a && source .env && set +a && \
#   envsubst < alertmanager/alertmanager.yml.tmpl > alertmanager/alertmanager.generated.yml
# El archivo generado está en .gitignore y se monta en el contenedor.
#
# IMPORTANTE: chat_id va SIN comillas (Alertmanager exige int64).
#
# Mensajes: alertmanager/templates/notificaciones.tmpl (montado en
# /etc/alertmanager/templates). Variables opcionales del .env:
#   ALERT_LANG=es|en   idioma de los mensajes (vacío = es)
#   GRAFANA_URL=...    p. ej. http://<IP_AZURE>:3000, para el enlace al panel
# =============================================================================

templates:
  - "/etc/alertmanager/templates/*.tmpl"

route:
  receiver: "telegram-y-discord"
  group_by: ["alertname", "instance"]
  group_wait: 10s
  group_interval: 30s
  repeat_interval: 1h

receivers:
  - name: "telegram-y-discord"
    telegram_configs:
      - bot_token: "${TELEGRAM_BOT_TOKEN}"
        chat_id: ${TELEGRAM_CHAT_ID}
        parse_mode: "HTML"
        send_resolved: true
        message: '{{ template "telegram.${ALERT_LANG}" . }}{{ template "enlace.${ALERT_LANG}" "${GRAFANA_URL}" }}'
    discord_configs:
      - webhook_url: "${DISCORD_WEBHOOK_URL}"
        send_resolved: true
        title: '{{ template "discord.titulo.${ALERT_LANG}" . }}'
        message: '{{ template "discord.${ALERT_LANG}" . }}{{ template "enlace.${ALERT_LANG}" "${GRAFANA_URL}" }}'
```

Alertmanager no lee variables de entorno, así que la plantilla se convierte en el archivo final en la VM, antes de levantar los contenedores (`AGENTS.md` §8.1):

```bash
set -a && source .env && set +a
envsubst < alertmanager/alertmanager.yml.tmpl > alertmanager/alertmanager.generated.yml
```

El archivo generado contiene los secretos reales, por eso está en `.gitignore` y nunca se sube al repositorio.

### `alertmanager/templates/notificaciones.tmpl`

Da forma a los mensajes de Telegram y Discord: ícono según la severidad, título y descripción en lenguaje sencillo, aviso de recuperación y enlace al panel. Cada mensaje existe en español (`.es`) y en inglés (`.en`); el idioma se elige con la variable `ALERT_LANG` del `.env` (vacía = español) y el enlace usa `GRAFANA_URL`.

```go
{{/*
=============================================================================
Plantillas de notificación — Alertmanager v0.27.0 (Telegram + Discord)
Idiomas: español (es) e inglés (en). Se elige con ALERT_LANG en el .env de la VM;
alertmanager.yml.tmpl llama a "telegram.<idioma>", "discord.<idioma>", etc.
Sin ALERT_LANG (valor vacío) se usa español: ver los alias "<nombre>." al final.

Textos de cada alerta: anotaciones summary_es / description_es / summary_en /
description_en de prometheus/alert_rules.yml.
Montaje esperado: ./alertmanager/templates -> /etc/alertmanager/templates
=============================================================================
*/}}

{{/* ---------- Utilidades ---------- */}}
{{ define "icono" }}{{ if eq . "critical" }}🔴{{ else }}🟠{{ end }}{{ end }}
{{ define "severidad.es" }}{{ if eq . "critical" }}CRÍTICA{{ else if eq . "warning" }}ADVERTENCIA{{ else }}{{ . }}{{ end }}{{ end }}
{{ define "severidad.en" }}{{ if eq . "critical" }}CRITICAL{{ else if eq . "warning" }}WARNING{{ else }}{{ . }}{{ end }}{{ end }}

{{/* Enlace al dashboard. Recibe la URL de Grafana como texto; si está vacía no escribe nada. */}}
{{ define "enlace.es" }}{{ if . }}
📊 Ver panel: {{ . }}/d/monitoreo-cloud{{ end }}{{ end }}
{{ define "enlace.en" }}{{ if . }}
📊 Open dashboard: {{ . }}/d/monitoreo-cloud{{ end }}{{ end }}

{{/* ---------- Telegram (parse_mode HTML) ---------- */}}
{{ define "telegram.es" }}
{{- range .Alerts.Firing }}{{ template "icono" .Labels.severity }} <b>{{ template "severidad.es" .Labels.severity }} · {{ .Annotations.summary_es }}</b>
{{ .Annotations.description_es }}
{{ end }}
{{- range .Alerts.Resolved }}✅ <b>RESUELTA · {{ .Annotations.summary_es }}</b>
Todo volvió a la normalidad.
{{ end }}
{{- end }}

{{ define "telegram.en" }}
{{- range .Alerts.Firing }}{{ template "icono" .Labels.severity }} <b>{{ template "severidad.en" .Labels.severity }} · {{ .Annotations.summary_en }}</b>
{{ .Annotations.description_en }}
{{ end }}
{{- range .Alerts.Resolved }}✅ <b>RESOLVED · {{ .Annotations.summary_en }}</b>
Everything is back to normal.
{{ end }}
{{- end }}

{{/* ---------- Discord (título + mensaje en Markdown) ---------- */}}
{{ define "discord.titulo.es" }}{{ if eq .Status "firing" }}{{ template "icono" .CommonLabels.severity }} {{ template "severidad.es" .CommonLabels.severity }} · {{ .CommonAnnotations.summary_es }}{{ else }}✅ RESUELTA · {{ .CommonAnnotations.summary_es }}{{ end }}{{ end }}
{{ define "discord.titulo.en" }}{{ if eq .Status "firing" }}{{ template "icono" .CommonLabels.severity }} {{ template "severidad.en" .CommonLabels.severity }} · {{ .CommonAnnotations.summary_en }}{{ else }}✅ RESOLVED · {{ .CommonAnnotations.summary_en }}{{ end }}{{ end }}

{{ define "discord.es" }}
{{- range .Alerts.Firing }}{{ .Annotations.description_es }}
{{ end }}
{{- range .Alerts.Resolved }}**{{ .Annotations.summary_es }}:** todo volvió a la normalidad.
{{ end }}
{{- end }}

{{ define "discord.en" }}
{{- range .Alerts.Firing }}{{ .Annotations.description_en }}
{{ end }}
{{- range .Alerts.Resolved }}**{{ .Annotations.summary_en }}:** everything is back to normal.
{{ end }}
{{- end }}

{{/* ---------- Alias: ALERT_LANG vacío -> español ---------- */}}
{{ define "telegram." }}{{ template "telegram.es" . }}{{ end }}
{{ define "discord." }}{{ template "discord.es" . }}{{ end }}
{{ define "discord.titulo." }}{{ template "discord.titulo.es" . }}{{ end }}
{{ define "enlace." }}{{ template "enlace.es" . }}{{ end }}
```

## 6.A.3 Grafana

### `grafana/provisioning/datasources/datasource.yml`

Conecta Grafana con Prometheus al arrancar, sin configuración manual. El `uid: prometheus` es el identificador que usan todos los paneles.

```yaml
# =============================================================================
# Grafana 11.1.0 — Datasource auto-aprovisionado
# Contrato: AGENTS.md §8.2 (uid fijo "prometheus"; todos los paneles lo referencian)
# Montaje esperado: ./grafana/provisioning -> /etc/grafana/provisioning
# =============================================================================

apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    uid: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 15s
      httpMethod: POST
```

### `grafana/provisioning/dashboards/dashboard.yml`

Le indica a Grafana que cargue automáticamente los dashboards de la carpeta `/var/lib/grafana/dashboards`.

```yaml
# =============================================================================
# Grafana 11.1.0 — Proveedor de dashboards auto-aprovisionados
# Montaje esperado: ./grafana/dashboards -> /var/lib/grafana/dashboards
# =============================================================================

apiVersion: 1

providers:
  - name: "monitoreo-cloud"
    orgId: 1
    folder: "Monitoreo Cloud"
    type: file
    disableDeletion: true
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards
      foldersFromFilesStructure: false
```

### `grafana/dashboards/dashboard_proyecto.json`

El dashboard completo es un JSON extenso, así que aquí se resume panel por panel con la consulta PromQL que usa. Se refresca cada 10s y muestra por defecto los últimos 30 minutos.

| Panel | Tipo | Consulta PromQL |
| :--- | :--- | :--- |
| App objetivo | stat | `up{job="app_objetivo"}` |
| Alertas disparadas | stat | `count(ALERTS{alertstate="firing"}) or vector(0)` |
| CPU de la VM | stat | `100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100)` |
| Memoria de la VM | stat | `(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100` |
| Swap usada | stat | `(1 - (node_memory_SwapFree_bytes / node_memory_SwapTotal_bytes)) * 100` |
| Disco raíz usado | stat | `100 - (node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"} * 100)` |
| Uso de CPU de la VM (%) | timeseries | `100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100)` |
| Uso de memoria de la VM (%) | timeseries | `(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100` |
| Disponibilidad de la app objetivo | state-timeline | `up{job="app_objetivo"}` |
| Peticiones HTTP a la app (req/s) | timeseries | `sum(rate(caddy_http_requests_total[1m]))` |
| CPU por contenedor (% de un núcleo) | timeseries | `sum by(name) (rate(container_cpu_usage_seconds_total{name!=""}[1m])) * 100` |
| Memoria por contenedor | timeseries | `sum by(name) (container_memory_working_set_bytes{name!=""})` |
| Swap usada (%) | timeseries | `(1 - (node_memory_SwapFree_bytes / node_memory_SwapTotal_bytes)) * 100` |
| Disco raíz usado (%) | timeseries | `100 - (node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"} * 100)` |
| Tráfico de red (bytes/s) | timeseries | `sum(rate(node_network_receive_bytes_total{device!="lo"}[1m]))` · `sum(rate(node_network_transmit_bytes_total{device!="lo"}[1m]))` |

## 6.A.4 Docker Compose

[PENDIENTE: dato de A] Fragmento de `docker-compose.yml` con los servicios, imágenes, `mem_limit`, puertos y montajes, cuando esté fusionado en `main`.

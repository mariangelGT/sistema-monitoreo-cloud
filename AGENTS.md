# AGENTS.md — Contrato de Arquitectura y Reglas para Agentes IA (Antigravity + Claude)

Este archivo define las reglas inquebrantables de arquitectura, seguridad, versiones y división de trabajo para el proyecto académico **"Instalar y Configurar un Sistema de Monitoreo en la Nube"**.
Tanto **Antigravity** (Integrante A) como **Claude** (Integrante B) deben leer y respetar estrictamente este contrato antes de generar o modificar cualquier archivo.

---

## 1. Regla de Oro: Enfoque *Cloud-First, Local-Light*

1. **Prohibición de ejecución pesada local:** Queda estrictamente prohibido instalar Docker Desktop, levantar máquinas virtuales locales (VirtualBox/VMware) o compilar contenedores en las laptops de los integrantes (**Dell Inspiron 15** y **HP EliteBook i5 8va gen**).
2. **Entorno de ejecución:** El 100% de los contenedores y pruebas de estrés (`stress-ng`) se ejecutan en una máquina virtual **Ubuntu Server 24.04 LTS** desplegada en **Microsoft Azure (Azure for Students)**.
3. **Cero secretos en Git:** Ningún token real de Telegram, URL real de Webhook de Discord, contraseña de producción ni llave SSH (`.pem`) puede escribirse en archivos rastreados por Git. Todo secreto reside únicamente en el archivo `.env` dentro de la VM de Azure.
4. **Prohibición de acceso a `.env` por agentes IA:** Ningún agente (ni **Antigravity** ni **Claude Code**) puede leer, mostrar, imprimir en terminal (`cat`, `Get-Content`, `grep`) ni editar archivos `.env` o `.env.*` (salvo `.env.example`). Solo los integrantes humanos crean o editan `.env`; los agentes únicamente pueden comprobar su existencia (`test -f .env`).

---

## 2. Mapa Oficial del Stack, Versiones Fijas y Límites de Memoria

Está **prohibido** el uso de la etiqueta `:latest`. Todos los servicios deben declararse en `docker-compose.yml` dentro de la red bridge `monitoring-net` con los siguientes nombres exactos, imágenes, puertos y límites de RAM (`mem_limit`):

| Nombre del Servicio (`docker-compose`) | Imagen Oficial Fija | `mem_limit` | Bind de Puerto en Host VM | Acceso en Firewall Azure (NSG) | Función Principal |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `prometheus` | `prom/prometheus:v2.53.0` | `256m` | `127.0.0.1:9090:9090` | **Cerrado** (Acceso vía Túnel SSH) | TSDB, motor de scrapeo Pull y evaluación de alertas |
| `grafana` | `grafana/grafana:11.1.0` | `256m` | `0.0.0.0:3000:3000` | **Abierto (`TCP 3000`)** | Visualización de dashboards en tiempo real |
| `cadvisor` | `gcr.io/cadvisor/cadvisor:v0.49.1` | `128m` | `127.0.0.1:8081:8080` | **Cerrado** (Acceso vía red Docker) | Métricas de contenedores Docker (`--housekeeping_interval=15s --docker_only=true`) |
| `alertmanager` | `prom/alertmanager:v0.27.0` | `64m` | `127.0.0.1:9093:9093` | **Cerrado** (Acceso vía Túnel SSH) | Enrutamiento simultáneo de alertas a **Telegram + Discord** |
| `node-exporter` | `prom/node-exporter:v1.8.1` | `64m` | Sin bind externo (`9100` interno) | **Cerrado** (Solo red interna Docker) | Métricas de hardware/OS de la VM Azure (CPU, RAM, Swap, Disco, Red) |
| `app-objetivo` | `caddy:2.8-alpine` | `32m` | `0.0.0.0:8080:80` (`2019` interno) | **Abierto (`TCP 8080`)** | Aplicación web objetivo de la demo con endpoint nativo `/metrics` en `:2019/metrics` |
| `asistente-telegram` | `python:3.12.8-alpine3.21` | `48m` | Sin puertos (solo conexiones salientes) | **Cerrado** (no expone nada) | Asistente ChatOps: responde comandos en Telegram consultando Prometheus y crea silencios en Alertmanager (`asistente/README.md`) |

> **Presupuesto total máximo de RAM del stack:** `848 MB` (800 MB del stack base + 48 MB del asistente; operación normal en reposo: ~450–550 MB). En la VM de Azure se configurará además un archivo **Swap de 2 GB** (`/swapfile`).

---

## 3. Nombres de Jobs en `prometheus.yml` y Umbrales de Alerta (`alert_rules.yml`)

Para garantizar que las consultas PromQL, las alertas y los Dashboards de Grafana funcionen sin errores de nombres, **Claude** y **Antigravity** deben usar exactamente estos identificadores de `job_name` en `prometheus/prometheus.yml`:

1. `job_name: "prometheus"` -> `targets: ["prometheus:9090"]`
2. `job_name: "node_exporter"` -> `targets: ["node-exporter:9100"]`
3. `job_name: "cadvisor"` -> `targets: ["cadvisor:8080"]`
4. `job_name: "app_objetivo"` -> `targets: ["app-objetivo:2019"]`

### SLIs y Reglas de Alerta Obligatorias (`prometheus/alert_rules.yml`)
1. **`AppObjetivoCaida` (Severidad: `critical`)**
   - **Expresión PromQL:** `up{job="app_objetivo"} == 0`
   - **Duración (`for`):** `15s` (optimizado para demostración académica en vivo).
2. **`HostUsoAltoCPU` (Severidad: `warning`)**
   - **Expresión PromQL:** `100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100) > 75`
   - **Duración (`for`):** `30s` (se dispara con `stress-ng --cpu 2`).
3. **`HostUsoAltoMemoria` (Severidad: `warning`)**
   - **Expresión PromQL:** `(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100 > 80`
   - **Duración (`for`):** `30s` (se dispara con `stress-ng --vm 1 --vm-bytes 400M`).

---

## 4. Notificaciones Duales (Telegram + Discord) en Alertmanager

- El archivo `alertmanager/alertmanager.yml` (o su plantilla procesada al arrancar) debe enviar **todas las alertas en simultáneo** a:
  1. **Telegram** (`telegram_configs` nativo de Alertmanager v0.27.0) usando `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`.
  2. **Discord** (`discord_configs` nativo de Alertmanager v0.27.0) usando `DISCORD_WEBHOOK_URL`.
- Debe estar habilitado `send_resolved: true` en ambos canales para evidenciar la recuperación del servicio durante la demo.

---

## 5. Estructura de Directorios del Repositorio

```text
sistema-monitoreo-cloud/
├── .env.example
├── .gitignore
├── AGENTS.md
├── README.md
├── docker-compose.yml
├── prometheus/
│   ├── prometheus.yml
│   └── alert_rules.yml
├── alertmanager/
│   └── alertmanager.yml.tmpl
├── grafana/
│   ├── provisioning/
│   │   ├── datasources/
│   │   │   └── datasource.yml
│   │   └── dashboards/
│   │       └── dashboard.yml
│   └── dashboards/
│       └── dashboard_proyecto.json
├── app-objetivo/
│   ├── Caddyfile
│   └── index.html
├── asistente/
│   ├── asistente.py
│   ├── test_asistente.py
│   └── README.md
├── scripts/
│   ├── setup-azure-vm.sh
│   └── run-stress-test.sh
└── docs/
    └── evidencias/
```

---

## 6. Estructura Oficial del Informe Final (Exigida por el Profesor)

Toda documentación o borrador generado por **Claude** o **Antigravity** para el informe final debe organizarse estrictamente en estas **6 secciones**:

1. **Preliminares** (Portada institucional, Índice, Introducción breve al monitoreo Cloud-Native).
2. **Objetivos** (Objetivo General + 4 Objetivos Específicos medibles).
3. **Diagramas** (Arquitectura Cloud/Azure + Flujo Pull de Métricas y Pipeline Dual de Alertas Telegram/Discord).
4. **Impresiones** (Doble alcance: **Impresiones de pantalla comentadas** de la instalación, dashboards y pruebas + **Impresiones técnicas y análisis de resultados** del consumo real de recursos).
5. **Conclusiones** (Vinculadas 1 a 1 con los objetivos y escalabilidad futura).
6. **Demo funcional** (Guion de 5 minutos ejecutado en vivo + anexo de configuraciones clave).


---

## 7. División Oficial de Trabajo y Flujo Git/PRs (Integrante A vs. Integrante B)

### 7.1 Roles y accesos

| | **Integrante A** (Mariangel) | **Integrante B** (Compañero) |
| :--- | :--- | :--- |
| Equipo / IA | Dell Inspiron 15 + **Antigravity** | HP EliteBook i5 8va gen + **Claude Code** |
| Azure | **100% Azure Portal, NSG y acceso SSH exclusivo** a la VM. Gestiona el `.env` real y los túneles SSH | Sin cuenta Azure ni SSH. Valida por web: `http://<IP_AZURE>:3000` (Grafana) y `:8080` (App) |
| Trabajo en repo | Ramas/PRs | Ramas/PRs |

### 7.2 Propiedad de archivos

| Propietario | Archivos / carpetas |
| :--- | :--- |
| **A** | `docker-compose.yml`, `app-objetivo/*`, `scripts/setup-azure-vm.sh`, `scripts/run-stress-test.sh`, `docs/evidencias/*`, `.agents/` |
| **B** | `prometheus/*`, `alertmanager/alertmanager.yml.tmpl`, `grafana/**`, `asistente/**`, diagramas e informe en `docs/` |
| **Compartidos** (cambio solo vía PR con `[REV]` del otro) | `AGENTS.md`, `README.md`, `.gitignore`, `.github/*`, `CLAUDE.md`, `.claude/*` |

### 7.3 Flujo Git

- Ramas: `feat/a-<tema>`, `feat/b-<tema>`, `fix/<tema>`, `docs/<tema>`. Prohibido commitear directo a `main`.
- Todo PR requiere **revisión cruzada `[REV]`** (el otro integrante) y CI verde (`validate-stack.yml`) antes de fusionar.
- Un agente IA no edita archivos del otro integrante salvo solicitud explícita o corrección en revisión de PR.

---

## 8. Contratos Técnicos de Integración (Interfaces A ↔ B)

Permiten trabajar en paralelo sin bloquearse.

### 8.1 Alertmanager (B escribe la plantilla, A la monta)
- `alertmanager/alertmanager.yml.tmpl` usa los placeholders `${TELEGRAM_BOT_TOKEN}`, `${TELEGRAM_CHAT_ID}` y `${DISCORD_WEBHOOK_URL}`.
- `chat_id: ${TELEGRAM_CHAT_ID}` va **SIN comillas** (Alertmanager v0.27.0 exige `int64`; con comillas falla con `cannot unmarshal !!str into int64`).
- Alertmanager no expande variables de entorno y su imagen no trae `envsubst`. El renderizado se hace **en el host Ubuntu** (paquete `gettext-base`):
  ```bash
  set -a && source .env && set +a && envsubst < alertmanager/alertmanager.yml.tmpl > alertmanager/alertmanager.generated.yml
  ```
- `docker-compose.yml` monta `./alertmanager/alertmanager.generated.yml:/etc/alertmanager/alertmanager.yml:ro` (el archivo generado está en `.gitignore`).

### 8.2 Grafana provisioning
- `datasource.yml` fija `uid: prometheus` (url `http://prometheus:9090`).
- Todos los paneles de `dashboard_proyecto.json` usan `"datasource": { "type": "prometheus", "uid": "prometheus" }`.

### 8.3 Caddy / `app-objetivo` (A escribe, B consume)
- Web pública en `:80` del contenedor (publicada `0.0.0.0:8080:80`).
- Métricas nativas accesibles dentro de `monitoring-net` en `app-objetivo:2019/metrics` (para `job_name: "app_objetivo"`).

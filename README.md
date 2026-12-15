# Sistema de Monitoreo en la Nube (Azure + Docker + Prometheus + Grafana)

Proyecto de la asignatura **Computación en la Nube**: Instalación, configuración y validación de un sistema de monitoreo y alerta temprana en tiempo real bajo el enfoque **Cloud-First, Local-Light**, desplegado en **Microsoft Azure** con notificaciones simultáneas hacia **Telegram** y **Discord**.

---

## Arquitectura de la Solución

```mermaid
flowchart TB
    subgraph Local["Equipos Locales (Local-Light)"]
        A["Integrante A (Dell Inspiron 15)<br/>Antigravity + Terminal SSH"]
        B["Integrante B (HP EliteBook i5)<br/>Claude + Navegador Web"]
    end

    subgraph Azure["Microsoft Azure (VM Ubuntu Server 24.04 LTS)"]
        NSG["Azure Network Security Group (Firewall)<br/>Abiertos: 22 (SSH), 3000 (Grafana), 8080 (App Web)<br/>Cerrados: 9090, 9093, 9100, 8081"]
        
        subgraph Docker["Red Docker (monitoring-net)"]
            APP["App Objetivo Web<br/>(Caddy 2.8 Alpine)<br/>:8080 / :2019/metrics"]
            NE["Node Exporter v1.8.1<br/>(Métricas Host VM)<br/>:9100"]
            CAD["cAdvisor v0.49.1<br/>(Métricas Contenedores)<br/>:8081"]
            PROM["Prometheus v2.53.0<br/>(TSDB + Reglas Alerta)<br/>127.0.0.1:9090"]
            AM["Alertmanager v0.27.0<br/>(Enrutador Dual)<br/>127.0.0.1:9093"]
            GRAF["Grafana 11.1.0<br/>(Dashboards Visuales)<br/>0.0.0.0:3000"]
            ASIS["Asistente Telegram<br/>(Python 3.12, ChatOps)<br/>sin puertos"]
        end
    end

    subgraph Alertas["Notificaciones en Tiempo Real"]
        TG["Telegram Bot"]
        DC["Discord Webhook"]
    end

    A -->|"SSH (:22) + Túnel (:9090, :9093)"| NSG
    B -->|"HTTP (:3000 Grafana / :8080 App)"| NSG
    NSG -->|":3000"| GRAF
    NSG -->|":8080"| APP
    PROM -->|"Scrape Pull (15s)"| NE
    PROM -->|"Scrape Pull (15s)"| CAD
    PROM -->|"Scrape Pull (15s)"| APP
    PROM -->|"Evalúa Reglas"| AM
    GRAF -->|"PromQL"| PROM
    AM -->|"Alerta + Resolved"| TG
    AM -->|"Alerta + Resolved"| DC
    ASIS -->|"PromQL"| PROM
    ASIS -->|"Silencios"| AM
    ASIS -->|"Long polling (saliente)"| TG
```

---

## Componentes y Política de Puertos

| Servicio | Imagen | Límite RAM | Puerto Expuesto | Visibilidad |
| :--- | :--- | :--- | :--- | :--- |
| **Prometheus** | `prom/prometheus:v2.53.0` | `256 MB` | `127.0.0.1:9090` | Privado (Túnel SSH) |
| **Grafana** | `grafana/grafana:11.1.0` | `256 MB` | `0.0.0.0:3000` | Público (Azure NSG) |
| **cAdvisor** | `gcr.io/cadvisor/cadvisor:v0.49.1` | `128 MB` | `127.0.0.1:8081` | Privado (Red Docker) |
| **Alertmanager** | `prom/alertmanager:v0.27.0` | `64 MB` | `127.0.0.1:9093` | Privado (Túnel SSH) |
| **Node Exporter** | `prom/node-exporter:v1.8.1` | `64 MB` | `9100` (Interno) | Privado (Red Docker) |
| **App Objetivo** | `caddy:2.8-alpine` | `32 MB` | `0.0.0.0:8080` | Público (Azure NSG) |
| **Asistente Telegram** | `python:3.12.8-alpine3.21` | `48 MB` | Ninguno (solo salida) | Privado |

**Presupuesto total:** 848 MB (800 MB de monitoreo + 48 MB del asistente) en una VM de 4 GiB con 2 GB de swap.

---

## Más allá del mínimo

Además de lo pedido (métricas, dashboard y alertas duales), el proyecto incluye:

- **Asistente en Telegram (ChatOps).** El grupo de alertas también responde comandos: `/estado`, `/alertas`, `/silenciar cpu 30m` e `/idioma en`. No abre puertos y solo responde al grupo del proyecto. Detalles en [`asistente/README.md`](./asistente/README.md).
- **Mensajes que se entienden, en español o inglés.** Cada alerta llega con un ícono según la gravedad, qué pasa en lenguaje sencillo, el aviso de recuperación y un enlace al panel. El idioma se elige con `ALERT_LANG`.
- **Alerta predictiva de disco.** `predict_linear` avisa si, al ritmo de la última hora, el disco se llenaría en menos de 6 horas.
- **Dashboard en español e inglés**, generados desde una sola definición (`grafana/generar_dashboards.py`).
- **CI en cada PR:**
  - valida Prometheus, Alertmanager y `docker-compose.yml`;
  - renderiza los mensajes de alerta en ambos idiomas;
  - prueba el asistente.

---

## Despliegue en la VM

Todo corre en la VM de Azure; en los equipos locales no se instala Docker.

```bash
# 1. Preparar la VM una sola vez: swap de 2 GB, Docker, envsubst, stress-ng y jq
sudo bash scripts/setup-azure-vm.sh     # luego cerrar la sesión SSH y volver a entrar

# 2. Crear el .env con los valores reales (nunca se sube a Git)
cp .env.example .env && nano .env

# 3. Generar la configuración de Alertmanager desde la plantilla (Alertmanager no lee variables de entorno)
set -a && source .env && set +a
envsubst < alertmanager/alertmanager.yml.tmpl > alertmanager/alertmanager.generated.yml

# 4. Levantar el stack y comprobarlo
docker compose up -d
docker compose ps                        # los 7 servicios en "Up"
```

**Comprobaciones:**

- **Grafana:** `http://<IP_AZURE>:3000`. El dashboard "Monitoreo Cloud — VM Azure" aparece solo; tiene un enlace a su versión en inglés.
- **Prometheus y Alertmanager:** por túnel SSH, con `ssh -L 9090:127.0.0.1:9090 -L 9093:127.0.0.1:9093 <usuario>@<IP_AZURE>`. En `http://localhost:9090/targets` deben verse los 4 targets en `UP`.
- **Asistente:** escribir `/estado` en el grupo de Telegram.

**Pruebas de alertas:** `bash scripts/run-stress-test.sh cpu|ram|down|all`. Para tomar los tiempos y las capturas del informe, seguir [`docs/informe/guia-mediciones-fase3.md`](./docs/informe/guia-mediciones-fase3.md).

> Si se cambia algo del `.env`, hay que repetir el paso 3 y reiniciar Alertmanager con `docker compose restart alertmanager`.

---

## Estructura del Proyecto

* [`AGENTS.md`](./AGENTS.md): Contrato técnico y reglas de coordinación para los agentes de IA (**Antigravity** y **Claude**).
* [`CLAUDE.md`](./CLAUDE.md) y `.claude/`: Harness de **Claude Code** (Integrante B): reglas, permisos y comandos slash.
* [`docs/PLAN_Y_DIVISION_TAREAS.md`](./docs/PLAN_Y_DIVISION_TAREAS.md): Plan maestro, división de tareas A/B y checklist por fases.
* [`.agents/skills/`](./.agents/skills/): Skills de **Antigravity** (operación Azure, auditoría de PRs, evidencias de pruebas).
* [`.github/`](./.github/): Plantilla de Pull Request y CI de validación (`validate-stack.yml`).
* [`.env.example`](./.env.example): Plantilla de variables de entorno para Grafana, Telegram Bot y Discord Webhook.
* `prometheus/`: Configuración de scrapeo (`prometheus.yml`) y umbrales de alerta (`alert_rules.yml`).
* `alertmanager/`: Plantilla de envío dual a Telegram y Discord (`alertmanager.yml.tmpl`) y plantillas de mensajes en español e inglés (`templates/`).
* `grafana/`: Auto-aprovisionamiento del datasource y de los dashboards en español e inglés, más su generador.
* `app-objetivo/`: Servidor web ligero con métricas nativas de Prometheus para simulación de caídas.
* `asistente/`: Asistente ChatOps de Telegram (solo biblioteca estándar de Python) y sus pruebas.
* `scripts/`: Scripts de preparación de la VM en Azure (Swap 2 GB + Docker + `stress-ng`).
* `docs/informe/`: Informe final en sus 6 secciones, diagramas como imagen y generadores del documento imprimible.
* `docs/defensa/`: Hoja de repaso para la defensa oral.
* `docs/evidencias/`: Capturas de la VM y de las pruebas.

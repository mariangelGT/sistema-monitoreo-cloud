# Sistema de Monitoreo en la Nube (Azure + Docker + Prometheus + Grafana)

Proyecto de la asignatura **Computación en la Nube**: Instalación, configuración y validación de un sistema de monitoreo y alerta temprana en tiempo real bajo el enfoque **Cloud-First, Local-Light**, desplegado en **Microsoft Azure** con notificaciones simultáneas hacia **Telegram** y **Discord**.

---

## Arquitectura de la Solución

```mermaid
flowchart TB
    subgraph Local["Equipos Locales (Local-Light)"]
        A["Integrante A (Dell Inspiron 15)\nAntigravity + Terminal SSH"]
        B["Integrante B (HP EliteBook i5)\nClaude + Navegador Web"]
    end

    subgraph Azure["Microsoft Azure (VM Ubuntu Server 24.04 LTS)"]
        NSG["Azure Network Security Group (Firewall)\nAbiertos: 22 (SSH), 3000 (Grafana), 8080 (App Web)\nCerrados: 9090, 9093, 9100, 8081"]
        
        subgraph Docker["Red Docker (monitoring-net)"]
            APP["App Objetivo Web\n(Caddy 2.8 Alpine)\n:8080 / :2019/metrics"]
            NE["Node Exporter v1.8.1\n(Métricas Host VM)\n:9100"]
            CAD["cAdvisor v0.49.1\n(Métricas Contenedores)\n:8081"]
            PROM["Prometheus v2.53.0\n(TSDB + Reglas Alerta)\n127.0.0.1:9090"]
            AM["Alertmanager v0.27.0\n(Enrutador Dual)\n127.0.0.1:9093"]
            GRAF["Grafana 11.1.0\n(Dashboards Visuales)\n0.0.0.0:3000"]
        end
    end

    subgraph Alertas["Notificaciones en Tiempo Real"]
        TG["Telegram Bot"]
        DC["Discord Webhook"]
    end

    A -->|"SSH (:22) + Túnel (:9090, :9093)"| NSG
    B -->|"HTTP (:3000 Grafana / :8080 App)"| NSG
    PROM -->|"Scrape Pull (15s)"| NE
    PROM -->|"Scrape Pull (15s)"| CAD
    PROM -->|"Scrape Pull (15s)"| APP
    PROM -->|"Evalúa Reglas"| AM
    GRAF -->|"PromQL"| PROM
    AM -->|"Alerta + Resolved"| TG
    AM -->|"Alerta + Resolved"| DC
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

---

## Estructura del Proyecto

* [`AGENTS.md`](./AGENTS.md): Contrato técnico y reglas de coordinación para los agentes de IA (**Antigravity** y **Claude**).
* [`CLAUDE.md`](./CLAUDE.md) y `.claude/`: Harness de **Claude Code** (Integrante B): reglas, permisos y comandos slash.
* [`docs/PLAN_Y_DIVISION_TAREAS.md`](./docs/PLAN_Y_DIVISION_TAREAS.md): Plan maestro, división de tareas A/B y checklist por fases.
* [`.agents/skills/`](./.agents/skills/): Skills de **Antigravity** (operación Azure, auditoría de PRs, evidencias de pruebas).
* [`.github/`](./.github/): Plantilla de Pull Request y CI de validación (`validate-stack.yml`).
* [`.env.example`](./.env.example): Plantilla de variables de entorno para Grafana, Telegram Bot y Discord Webhook.
* `prometheus/`: Configuración de scrapeo (`prometheus.yml`) y umbrales de alerta (`alert_rules.yml`).
* `alertmanager/`: Configuración de envío dual de alertas a Telegram y Discord.
* `grafana/`: Auto-aprovisionamiento de Datasource Prometheus y Dashboards JSON.
* `app-objetivo/`: Servidor web ligero con métricas nativas de Prometheus para simulación de caídas.
* `scripts/`: Scripts de preparación de la VM en Azure (Swap 2 GB + Docker + `stress-ng`).
* `docs/`: Evidencias y recursos para el informe final (*Preliminares, Objetivos, Diagramas, Impresiones, Conclusiones y Demo funcional*).

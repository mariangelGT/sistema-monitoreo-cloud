---
description: Genera las configuraciones de Prometheus, Alertmanager y Grafana según el contrato AGENTS.md
---

Construye la capa de observabilidad. Lee primero `AGENTS.md` (§2, §3, §4, §8).

1. Crea la rama `feat/b-observability-config` (o la que indique: $ARGUMENTS).
2. Genera, sin tocar archivos del Integrante A:
   - `prometheus/prometheus.yml`: scrape 15s, 4 jobs exactos (`prometheus`, `node_exporter`, `cadvisor`, `app_objetivo`) con los targets de §3, `rule_files` y `alerting` hacia `alertmanager:9093`.
   - `prometheus/alert_rules.yml`: `AppObjetivoCaida` (critical, 15s), `HostUsoAltoCPU` (warning, 30s), `HostUsoAltoMemoria` (warning, 30s) con las expresiones exactas.
   - `alertmanager/alertmanager.yml.tmpl`: un receiver con `telegram_configs` (`chat_id: ${TELEGRAM_CHAT_ID}` SIN comillas) y `discord_configs`, ambos con `send_resolved: true`.
   - `grafana/provisioning/datasources/datasource.yml` (`uid: prometheus`), `grafana/provisioning/dashboards/dashboard.yml`, `grafana/dashboards/dashboard_proyecto.json` (CPU, RAM, swap, disco, red, CPU/RAM por contenedor, `up` de la app).
3. No ejecutes Docker. Valida sintaxis YAML/JSON con herramientas ligeras; la validación completa la hace el CI.
4. Verifica cada punto del contrato y resume qué quedó cumplido antes de proponer el PR.

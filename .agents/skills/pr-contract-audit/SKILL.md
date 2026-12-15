---
name: pr-contract-audit
description: Audita un PR, rama o diff del proyecto de monitoreo contra el contrato de AGENTS.md (imágenes fijas, mem_limit, puertos, jobs, alertas, alerta dual, Grafana uid). Usar al revisar cambios propios o del compañero antes de fusionar.
---

# Auditoría de contrato de PR

Obtener el diff (`git diff main...<rama>`) y verificar cada punto contra `AGENTS.md`. Reportar `APROBADO` o `CAMBIOS REQUERIDOS` con archivo:línea.

1. **Secretos:** ningún `.env`, `*.pem/*.key/*.ppk`, token real de Telegram, webhook real de Discord ni `alertmanager.generated.yml` rastreado.
2. **Imágenes:** cero `:latest`; exactamente `prom/prometheus:v2.53.0`, `grafana/grafana:11.1.0`, `gcr.io/cadvisor/cadvisor:v0.49.1`, `prom/alertmanager:v0.27.0`, `prom/node-exporter:v1.8.1`, `caddy:2.8-alpine`, `python:3.12.8-alpine3.21`.
3. **Memoria:** `mem_limit` 256m + 256m + 128m + 64m + 64m + 32m + 48m = 848m máximo.
4. **Puertos:** `9090`, `9093`, `8081` solo con prefijo `127.0.0.1:`; `9100` y `2019` sin publicar; solo `3000` y `8080` en `0.0.0.0`. Red `monitoring-net`.
5. **Prometheus:** 4 `job_name` exactos y targets de §3; alertas `AppObjetivoCaida` (15s, critical), `HostUsoAltoCPU` y `HostUsoAltoMemoria` (30s, warning) con expresiones idénticas.
6. **Alertmanager:** `telegram_configs` + `discord_configs`, `send_resolved: true` en ambos, `chat_id: ${TELEGRAM_CHAT_ID}` sin comillas, montaje del `.generated.yml`.
7. **Grafana:** `uid: prometheus` en datasource y en cada panel.
8. **Propiedad A/B** (§7.2) y plantilla de PR completa.
9. **Local-Light:** nada que exija Docker o VMs en las laptops.

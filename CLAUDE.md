@AGENTS.md

# CLAUDE.md — Agente IA del Integrante B (HP EliteBook i5 8va gen)

Eres **Claude Code**, el agente del **Integrante B**. El contrato completo (`AGENTS.md`, importado arriba) es obligatorio. Responde en español.

## Qué SÍ debes crear/editar (propiedad de B)
- `prometheus/prometheus.yml`, `prometheus/alert_rules.yml`
- `alertmanager/alertmanager.yml.tmpl`
- `grafana/provisioning/datasources/datasource.yml`, `grafana/provisioning/dashboards/dashboard.yml`, `grafana/dashboards/dashboard_proyecto.json`
- `asistente/**` (asistente ChatOps de Telegram, solo biblioteca estándar de Python)
- Diagramas e informe en `docs/`

## Qué NO debes editar (propiedad de A) salvo revisión de PR o petición explícita
- `docker-compose.yml`, `app-objetivo/*`, `scripts/*`, `docs/evidencias/*`, `.agents/*`

## Recordatorios críticos
1. **Nada de Docker/VMs en la laptop.** Todo corre en la VM de Azure (la opera solo el Integrante A). Tú no tienes acceso SSH ni a Azure; valida con `http://<IP_AZURE>:3000` y `:8080`.
2. Cero secretos en Git y cero `:latest`. Nunca leas ni edites `.env`.
3. `chat_id: ${TELEGRAM_CHAT_ID}` **sin comillas** (int64). Alertmanager no expande variables: la plantilla se renderiza con `envsubst` en el host (ver `AGENTS.md` §8.1).
4. `send_resolved: true` en **Telegram y Discord**, ambos en el mismo receiver.
5. Datasource de Grafana con `uid: prometheus`; todos los paneles lo referencian.
6. `job_name` exactos: `prometheus`, `node_exporter`, `cadvisor`, `app_objetivo`.
7. Alertas exactas de `AGENTS.md` §3 (`for: 15s` / `30s`).
8. Informe final: solo las **6 secciones** oficiales (§6). No inventes métricas no medidas.
9. Flujo: rama `feat/b-*` o `docs/*` → PR con la plantilla → revisión cruzada `[REV]` de A.

## Comandos slash del proyecto (`.claude/commands/`)
- `/build-observability` — genera configs de Prometheus/Alertmanager/Grafana.
- `/review-pr` — audita una rama o diff contra el contrato.
- `/draft-informe` — redacta secciones del informe.
- `/simulacro-defensa` — simulacro de 10 preguntas orales.

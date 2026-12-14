# Plan Maestro y División de Tareas

Fuente de verdad técnica: [`AGENTS.md`](../AGENTS.md). Este documento organiza **quién hace qué y cuándo**.

Etiquetas: `[H-A]` Mariangel, `[H-B]` compañero, `[H-AMBOS]`, `[IA-A]` Antigravity, `[IA-C]` Claude Code, `[REV]` revisión cruzada.

## 1. Roles y accesos

| | Integrante A (Mariangel) | Integrante B (Compañero) |
| :--- | :--- | :--- |
| Equipo / IA | Dell Inspiron 15 + Antigravity | HP EliteBook i5 + Claude Code |
| Azure | Portal, NSG, VM y SSH **exclusivos**; `.env` real; túneles SSH | Sin cuenta ni SSH. Valida por web `http://<IP_AZURE>:3000` y `:8080` |
| Código | `docker-compose.yml`, `app-objetivo/`, `scripts/` | `prometheus/`, `alertmanager/`, `grafana/` |
| Informe | Evidencias, métricas reales, demo en vivo | Redacción principal, diagramas, defensa |

## 2. Ramas y paralelismo

Gracias a los contratos de `AGENTS.md` §8, ambos trabajan en paralelo desde hoy.

| Rama | Dueño | Contenido |
| :--- | :--- | :--- |
| `feat/a-infra-scripts` | A | `scripts/setup-azure-vm.sh`, `scripts/run-stress-test.sh` |
| `feat/a-docker-compose-caddy` | A | `docker-compose.yml`, `app-objetivo/` |
| `feat/b-prometheus-alertmanager` | B | `prometheus/*`, `alertmanager/alertmanager.yml.tmpl` |
| `feat/b-grafana-provisioning` | B | `grafana/**` |
| `docs/b-informe-base` | B | `docs/informe/` (6 secciones), diagramas |
| `docs/a-evidencias-y-demo` | A | `docs/evidencias/`, anexos de demo |

Cada PR: plantilla de `.github/`, CI verde y `[REV]` del otro antes de fusionar a `main`.

## 3. Checklist maestro

### Fase 0 — Preparación
- [x] `[H-AMBOS]` Elegir Azure for Students, definir SLIs y alertas duales
- [x] `[H-A]` `AGENTS.md`, `.gitignore`, `.env.example`, estructura del repo
- [x] `[IA-A]` AI Harness dual (`CLAUDE.md`, `.claude/`, `.agents/skills/`) y CI/PR template
- [ ] `[H-AMBOS]` Fusionar este harness a `main` y que B haga `git pull`
- [ ] `[H-A]` Crear bot de Telegram (@BotFather) y webhook de Discord; pasar a B solo el *formato* (nunca valores)

### Fase 1 — Infraestructura Azure (solo A)
- [ ] `[H-A]` Crear VM Ubuntu Server 24.04 LTS (tamaño económico) y llave SSH fuera del repo
- [ ] `[H-A]` NSG: abrir solo `22`, `3000`, `8080`
- [ ] `[H-A][IA-A]` `scripts/setup-azure-vm.sh`: Swap 2 GB, Docker, Compose, `stress-ng`, `gettext-base` → `[REV]`
- [ ] `[H-A]` Captura de VM, NSG y recursos (`docs/evidencias/`)
- [ ] `[H-A]` Compartir con B la IP pública (cambia si se desasigna la VM)

### Fase 2 — Construcción en paralelo
- [ ] `[H-A][IA-A]` `app-objetivo/` (Caddy `:80` + `:2019/metrics`) y `docker-compose.yml` → `[REV]` de B
- [ ] `[H-B][IA-C]` `prometheus/prometheus.yml` + `alert_rules.yml` → `[REV]` de A
- [ ] `[H-B][IA-C]` `alertmanager/alertmanager.yml.tmpl` (Telegram + Discord) → `[REV]` de A
- [ ] `[H-B][IA-C]` `grafana/` datasource + dashboard auto-provisionados → `[REV]` de A

### Fase 3 — Despliegue y validación
- [ ] `[H-A]` Clonar en la VM, crear `.env`, renderizar Alertmanager, `docker compose up -d` (skill `azure-vm-ops`)
- [ ] `[H-A]` Verificar 4 targets `up` por túnel SSH
- [ ] `[H-B]` Validar Grafana `:3000` y App `:8080` desde su laptop
- [ ] `[H-A]` Ejecutar los 3 escenarios (skill `stress-test-evidence`) y confirmar alertas en Telegram y Discord con `Resolved`
- [ ] `[H-AMBOS]` Ajustar umbrales o configs según resultados (por PR)

### Fase 4 — Informe final (6 secciones)
| Sección | Redacta | Aporta |
| :--- | :--- | :--- |
| 1. Preliminares | B | A: datos institucionales |
| 2. Objetivos | B | A: revisión |
| 3. Diagramas | B | A: validar contra la VM |
| 4. Impresiones (capturas comentadas + análisis de recursos) | A | B: redacción y análisis |
| 5. Conclusiones (1 a 1 con objetivos) | B | A: revisión |
| 6. Demo funcional (guion 5 min + anexo de configs) | A | B: anexo de configs |

### Fase 5 — Defensa
- [ ] `[H-AMBOS]` Guion de 5 minutos con tiempos y roles
- [ ] `[H-A]` Ensayo con hotspot móvil; VM encendida y alertas activas antes de la demo
- [ ] `[H-B][IA-C]` `/simulacro-defensa` y refuerzo de puntos débiles
- [ ] `[H-AMBOS]` Desasignar la VM tras la entrega (ahorrar créditos)

## 4. Cómo empieza cada uno hoy

**Mariangel (Antigravity):** revisa y haz commit/push del harness a `main` (o por PR). Crea `feat/a-infra-scripts`, pide a Antigravity el script de la VM y usa las skills `azure-vm-ops`, `pr-contract-audit` y `stress-test-evidence`.

**Compañero (Claude Code):**
1. `git clone https://github.com/mariangelGT/sistema-monitoreo-cloud.git` y `git pull`.
2. Abrir Claude Code en la carpeta (carga `CLAUDE.md` y `AGENTS.md` solos).
3. `git checkout -b feat/b-prometheus-alertmanager` y ejecutar `/build-observability`.
4. Antes de pedir revisión: `/review-pr`. Para el informe: `/draft-informe <sección>`. Para ensayar: `/simulacro-defensa`.

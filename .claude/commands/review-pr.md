---
description: Audita una rama o diff de PR contra el contrato AGENTS.md
---

Audita `$ARGUMENTS` (rama o diff; si está vacío, usa `git diff main...HEAD`). Comprueba:

- [ ] Sin secretos, `.env`, llaves ni `alertmanager.generated.yml` rastreados.
- [ ] Sin `:latest`; las 6 imágenes y versiones coinciden con `AGENTS.md` §2.
- [ ] `mem_limit` por servicio correctos; suma ≤ 800m.
- [ ] `9090`, `9093`, `8081` solo en `127.0.0.1`; `9100` y `2019` sin publicar; solo `3000` y `8080` en `0.0.0.0`.
- [ ] 4 `job_name` exactos; 3 alertas con expresión y `for` exactos.
- [ ] Alertmanager: Telegram + Discord, `send_resolved: true` en ambos, `chat_id` sin comillas.
- [ ] Grafana: `uid: prometheus` en datasource y paneles.
- [ ] Red `monitoring-net`; sin ejecución Docker local requerida.
- [ ] Archivos editados respetan la propiedad A/B (§7.2).

Emite un dictamen: **APROBADO** o **CAMBIOS REQUERIDOS**, con lista de hallazgos (archivo:línea y corrección sugerida).

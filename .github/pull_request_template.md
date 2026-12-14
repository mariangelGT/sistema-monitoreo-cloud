## Resumen
<!-- Qué cambia y por qué. -->

**Fase del proyecto:** <!-- 0-5 -->

## Autoría y revisión
- Autor: [ ] Integrante A + Antigravity  [ ] Integrante B + Claude Code
- Revisor cruzado `[REV]` (@usuario): 

## Checklist de contrato (AGENTS.md)
- [ ] Cero secretos, llaves ni `.env` en el diff
- [ ] Cero `:latest`; imágenes y versiones fijas según §2
- [ ] `mem_limit` respetados (suma ≤ 800m)
- [ ] `9090`, `9093`, `8081` solo en `127.0.0.1`; solo `3000` y `8080` públicos
- [ ] `job_name` exactos y alertas con expresión y `for` exactos
- [ ] Alertmanager dual (Telegram + Discord) con `send_resolved: true`; `chat_id` sin comillas
- [ ] Grafana con `uid: prometheus`
- [ ] Respeta la propiedad de archivos A/B (§7.2) y los contratos (§8)
- [ ] No requiere Docker ni VMs locales
- [ ] CI (`validate-stack`) en verde

## Evidencia / cómo se probó
<!-- Salida de CI, capturas o comandos en la VM. -->

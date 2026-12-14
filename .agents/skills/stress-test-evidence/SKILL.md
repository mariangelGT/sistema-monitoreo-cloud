---
name: stress-test-evidence
description: Protocolo para ejecutar en la VM de Azure los 3 escenarios de prueba (baseline, estrés CPU/RAM con stress-ng, caída de app-objetivo) y recolectar evidencias para la sección Impresiones del informe. Usar al validar alertas o capturar evidencias.
---

# Pruebas y evidencias (Integrante A, en la VM por SSH)

Registrar la hora de cada transición. Guardar capturas en `docs/evidencias/` con los nombres sugeridos.

## Escenario 1 — Baseline (5 min en reposo)
```bash
docker stats --no-stream; free -h
```
Evidencias: `01-azure-vm-nsg.png`, `02-baseline-docker-stats.png`, `03-grafana-baseline.png`.

## Escenario 2 — Estrés CPU y memoria
```bash
stress-ng --cpu 2 --timeout 75s
stress-ng --vm 1 --vm-bytes 400M --timeout 75s
```
Registrar `Normal → Pending → Firing → Telegram + Discord → Resolved` para `HostUsoAltoCPU` y `HostUsoAltoMemoria`. Evidencias: `04-grafana-cpu-stress.png`, `05-alerta-cpu-telegram.png`, `06-alerta-cpu-discord.png`, `07-alerta-ram.png`, `08-alerta-resolved.png`.

## Escenario 3 — Caída del servicio
```bash
docker compose stop app-objetivo   # esperar >15s: AppObjetivoCaida (critical)
docker compose start app-objetivo  # verificar Resolved
```
Evidencias: `09-prometheus-alerts-firing.png`, `10-alerta-caida-dual.png`, `11-alerta-caida-resolved.png`.

## Verificación
Confirmar que cada alerta llegó a **ambos** canales (Telegram y Discord) y que llegó el mensaje de resuelto. Anotar los valores reales en una tabla para la Sección 4 del informe y compartirla con el Integrante B. Pedir confirmación antes de cualquier acción que reinicie la VM.

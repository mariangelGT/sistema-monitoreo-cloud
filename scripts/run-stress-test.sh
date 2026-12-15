#!/usr/bin/env bash
# =============================================================================
# run-stress-test.sh — Escenarios de prueba y evidencias en la VM de Azure
# Propiedad: Integrante A (AGENTS.md §3 y §7.2)
# Uso: bash scripts/run-stress-test.sh [baseline|cpu|ram|down|all]
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/.."

STRESS_CPU_WORKERS="${STRESS_CPU_WORKERS:-2}"
STRESS_VM_BYTES="${STRESS_VM_BYTES:-85%}"
STRESS_DURATION="${STRESS_DURATION:-120s}"
DOWN_WAIT_SECONDS="${DOWN_WAIT_SECONDS:-60}"

timestamp() {
  date '+%Y-%m-%d %H:%M:%S'
}

usage() {
  cat <<'EOF'
Uso: bash scripts/run-stress-test.sh <escenario>

Escenarios disponibles:
  baseline   Registra estado de contenedores, docker stats, free -h y targets Prometheus
  cpu        Estrés de CPU (stress-ng --cpu 2 --timeout 120s) -> HostUsoAltoCPU (>75%, for 30s)
  ram        Estrés de RAM (stress-ng --vm 1 --vm-bytes 85% --timeout 120s) -> HostUsoAltoMemoria (>80%, for 30s)
  down       Detiene app-objetivo 60s y la reinicia -> AppObjetivoCaida (critical, for 15s)
  all        Ejecuta baseline -> cpu -> ram -> down con pausas de recuperación

Variables opcionales:
  STRESS_VM_BYTES=85%      Porcentaje de RAM disponible o tamaño fijo (ej. 2800M en B2als v2 de 4 GiB)
  STRESS_DURATION=120s     Duración de carga en stress-ng
  DOWN_WAIT_SECONDS=60     Segundos que app-objetivo permanece detenida
EOF
}

run_baseline() {
  printf '\n=== [%s] ESCENARIO 1: BASELINE ===\n' "$(timestamp)"
  docker compose ps
  echo ""
  docker stats --no-stream
  echo ""
  free -h
  echo ""
  echo "Targets en Prometheus (127.0.0.1:9090):"
  if command -v jq >/dev/null 2>&1; then
    curl -fsS http://127.0.0.1:9090/api/v1/targets \
      | jq -r '.data.activeTargets[] | "\(.labels.job)\t\(.scrapeUrl)\t\(.health)"' \
      || echo "No se pudo consultar Prometheus en 127.0.0.1:9090"
  else
    curl -fsS http://127.0.0.1:9090/api/v1/targets | head -c 500 || echo "No se pudo consultar Prometheus"
  fi
}

run_cpu_stress() {
  printf '\n=== [%s] ESCENARIO 2A: ESTRES CPU ===\n' "$(timestamp)"
  echo "Ejecutando: stress-ng --cpu ${STRESS_CPU_WORKERS} --timeout ${STRESS_DURATION}"
  echo "Umbral esperado: HostUsoAltoCPU > 75% durante 30s"
  stress-ng --cpu "${STRESS_CPU_WORKERS}" --timeout "${STRESS_DURATION}" --metrics-brief
  printf '[%s] Carga CPU finalizada. Verifica notificación Resolved en Telegram y Discord.\n' "$(timestamp)"
}

run_ram_stress() {
  printf '\n=== [%s] ESCENARIO 2B: ESTRES MEMORIA ===\n' "$(timestamp)"
  echo "Ejecutando: stress-ng --vm 1 --vm-bytes ${STRESS_VM_BYTES} --timeout ${STRESS_DURATION}"
  echo "Umbral esperado: HostUsoAltoMemoria > 80% durante 30s"
  stress-ng --vm 1 --vm-bytes "${STRESS_VM_BYTES}" --timeout "${STRESS_DURATION}" --metrics-brief
  printf '[%s] Carga RAM finalizada. Verifica notificación Resolved en Telegram y Discord.\n' "$(timestamp)"
}

run_service_down() {
  printf '\n=== [%s] ESCENARIO 3: CAIDA DE SERVICIO (app-objetivo) ===\n' "$(timestamp)"
  echo "Deteniendo app-objetivo por ${DOWN_WAIT_SECONDS}s (umbral AppObjetivoCaida: for 15s)..."
  docker compose stop app-objetivo
  sleep "${DOWN_WAIT_SECONDS}"
  printf '[%s] Verificando inicio de recuperación...\n' "$(timestamp)"
  docker compose start app-objetivo
  printf '[%s] app-objetivo iniciada nuevamente. Verifica alerta Firing y luego Resolved.\n' "$(timestamp)"
}

case "${1:-help}" in
  baseline)
    run_baseline
    ;;
  cpu)
    run_cpu_stress
    ;;
  ram)
    run_ram_stress
    ;;
  down)
    run_service_down
    ;;
  all)
    run_baseline
    run_cpu_stress
    echo "Esperando 45s para estabilización..."
    sleep 45
    run_ram_stress
    echo "Esperando 45s para estabilización..."
    sleep 45
    run_service_down
    ;;
  *)
    usage
    exit 1
    ;;
esac

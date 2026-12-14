#!/usr/bin/env bash
# =============================================================================
# setup-azure-vm.sh — Preparación de la VM Ubuntu Server 24.04 LTS en Azure
# Propiedad: Integrante A (AGENTS.md §7.2)
# Uso: sudo bash scripts/setup-azure-vm.sh
# =============================================================================
set -euo pipefail

if [ "${EUID}" -ne 0 ]; then
  echo "ERROR: Ejecuta este script con sudo: sudo bash scripts/setup-azure-vm.sh" >&2
  exit 1
fi

TARGET_USER="${SUDO_USER:-}"

log() {
  printf '\n[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"
}

setup_swap() {
  log "1/4 Configurando archivo Swap de 2 GB (/swapfile)..."
  if swapon --show | grep -q '/swapfile'; then
    echo "Swap /swapfile ya está activo."
  else
    if [ ! -f /swapfile ]; then
      fallocate -l 2G /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=2048 status=progress
    fi
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
  fi

  if ! grep -q '^/swapfile ' /etc/fstab; then
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
  fi

  cat <<'EOF' > /etc/sysctl.d/99-swap.conf
vm.swappiness=10
EOF
  sysctl -p /etc/sysctl.d/99-swap.conf >/dev/null
}

install_base_packages() {
  log "2/4 Instalando paquetes base (gettext-base, stress-ng, jq, curl)..."
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -y
  apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    gnupg \
    lsb-release \
    gettext-base \
    stress-ng \
    jq
}

install_docker() {
  log "3/4 Instalando Docker Engine y plugin Docker Compose..."
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    echo "Docker y Docker Compose ya están instalados."
  else
    install -m 0755 -d /etc/apt/keyrings
    if [ ! -f /etc/apt/keyrings/docker.asc ]; then
      curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
      chmod a+r /etc/apt/keyrings/docker.asc
    fi

    . /etc/os-release
    echo \
      "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
      > /etc/apt/sources.list.d/docker.list

    apt-get update -y
    apt-get install -y --no-install-recommends \
      docker-ce \
      docker-ce-cli \
      containerd.io \
      docker-buildx-plugin \
      docker-compose-plugin
  fi

  systemctl enable --now docker

  if [ -n "${TARGET_USER}" ] && [ "${TARGET_USER}" != "root" ]; then
    usermod -aG docker "${TARGET_USER}"
    echo "Usuario '${TARGET_USER}' agregado al grupo docker."
  fi
}

verify_environment() {
  log "4/4 Diagnóstico final del servidor..."
  lsb_release -ds || true
  free -h
  swapon --show
  df -h /
  docker --version
  docker compose version
  stress-ng --version | head -n 1
  envsubst --version | head -n 1

  cat <<'EOF'

Listo. Siguientes pasos:
1. Cierra y vuelve a abrir tu sesión SSH (o ejecuta 'newgrp docker') para usar Docker sin sudo.
2. Crea tu .env real en la VM: cp .env.example .env && chmod 600 .env && nano .env
EOF
}

setup_swap
install_base_packages
install_docker
verify_environment

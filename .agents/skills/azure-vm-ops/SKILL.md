---
name: azure-vm-ops
description: Runbook para operar la VM Ubuntu 24.04 en Azure por SSH, desplegar el stack Docker de monitoreo sin exponer secretos y abrir túneles SSH a Prometheus/Alertmanager. Usar cuando se pida desplegar, diagnosticar o reiniciar el stack en la VM.
---

# Operación de la VM Azure (solo Integrante A)

## Regla de aprobación
Pedir confirmación explícita al usuario ANTES de: `az vm create/delete`, cambios de NSG, `docker system prune`, borrar volúmenes, `rm -rf`, o cualquier acción que consuma créditos de Azure for Students. **PROHIBIDO** leer (`read_file`, `cat`, `Get-Content`, `grep`), imprimir o editar `.env` o `.env.*` (salvo `.env.example`), tokens o llaves `.pem`: solo verificar que `.env` existe con `test -f .env`. Nunca commitear secretos.

## 1. Diagnóstico post-aprovisionamiento
```bash
lsb_release -a; free -h; swapon --show; df -h /
docker --version; docker compose version; ss -tulpn
```
Esperado: Ubuntu 24.04, swap `/swapfile` de 2 GB, Docker y Compose instalados.

## 2. Despliegue seguro
```bash
cd ~/sistema-monitoreo-cloud && git pull
chmod 600 .env
set -a && source .env && set +a
envsubst < alertmanager/alertmanager.yml.tmpl > alertmanager/alertmanager.generated.yml
docker compose config -q
docker compose up -d
docker compose ps
curl -s http://127.0.0.1:9090/api/v1/targets | head -c 600
```
Validación: los 4 jobs (`prometheus`, `node_exporter`, `cadvisor`, `app_objetivo`) en estado `up`.

## 3. Túnel SSH (desde PowerShell en Windows)
```powershell
ssh -i <ruta-llave-fuera-del-repo> -L 9090:127.0.0.1:9090 -L 9093:127.0.0.1:9093 <usuario>@<IP_AZURE>
```
Luego abrir `http://localhost:9090` y `http://localhost:9093`. No abrir esos puertos en el NSG (solo 22, 3000, 8080).

## 4. Apagar para ahorrar créditos
Desasignar la VM desde el portal (Stop/Deallocate) cuando no se use; confirmar con el usuario.

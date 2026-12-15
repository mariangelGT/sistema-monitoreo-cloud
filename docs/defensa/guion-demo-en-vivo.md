# Guion Detallado para la Defensa y Demo en Vivo (5 minutos)

Guía paso a paso para **Mariangel (Integrante A — Azure + Terminal SSH)** y **David (Integrante B — Paneles y Chat)** durante la presentación frente al profesor.

---

## 1. Los 7 contenedores del sistema (qué hace cada uno)

Todo corre dentro de la VM **Ubuntu Server 24.04 LTS** en **Microsoft Azure** (`Standard B2als v2`: 2 vCPU, 4 GiB RAM + 2 GB de Swap), dentro de la red Docker `monitoring-net`:

| # | Servicio / Contenedor | Imagen fija | Límite RAM | Puerto | Qué hace (explicación rápida para el profesor) |
| :- | :--- | :--- | :---: | :--- | :--- |
| 1 | **`prometheus`** | `prom/prometheus:v2.53.0` | `256m` | `127.0.0.1:9090` *(túnel SSH)* | Corazón del monitoreo. Pide métricas cada 15s (modelo *pull*), guarda series temporales por 7 días y evalúa las reglas de alerta. |
| 2 | **`grafana`** | `grafana/grafana:11.1.0` | `256m` | `0.0.0.0:3000` *(público)* | Visualización en tiempo real. Lee de Prometheus y muestra el dashboard auto-aprovisionado (refresco cada 10s). |
| 3 | **`cadvisor`** | `gcr.io/cadvisor/cadvisor:v0.49.1` | `128m` | `127.0.0.1:8081` *(interno)* | Mide cuánta CPU, memoria y red consume **cada contenedor** Docker por separado. |
| 4 | **`alertmanager`** | `prom/alertmanager:v0.27.0` | `64m` | `127.0.0.1:9093` *(túnel SSH)* | Recibe las alertas disparadas por Prometheus, las agrupa y las envía **al mismo tiempo** a Telegram y Discord (incluyendo el aviso `RESUELTA`). |
| 5 | **`node-exporter`** | `prom/node-exporter:v1.8.1` | `64m` | `:9100` *(solo red interna)* | Mide el hardware y sistema operativo de la VM Ubuntu: CPU total, RAM disponible, Swap y disco raíz. |
| 6 | **`app-objetivo`** | `caddy:2.8-alpine` | `32m` | `0.0.0.0:8080` *(público)* | Nuestra aplicación web de prueba. Sirve la página en `:8080` y expone métricas nativas para Prometheus en `:2019/metrics`. |
| 7 | **`asistente-telegram`** | `python:3.12.8-alpine3.21` | `48m` | *Sin puertos* *(solo saliente)* | Asistente ChatOps en **Telegram y Discord**. Permite consultar `/estado`, `/alertas` o silenciar alertas (`/silenciar`) sin abrir puertos. |

- **Presupuesto máximo total:** `848 MB` (consumo real medido en reposo: **`~164 MiB`**, pico tras pruebas: **`~230 MiB`**).
- **Seguridad de red (Azure NSG):** solo están abiertos al exterior **`22` (SSH)**, **`3000` (Grafana)** y **`8080` (App)**. Prometheus (`9090`), Alertmanager (`9093`), cAdvisor (`8081`) y Node Exporter (`9100`) están cerrados al público.

---

## 2. Preparación 15 minutos antes de presentar

### A. Verificar la VM en Azure
1. Abre el **Azure Portal** → máquina virtual `vm-monitoreo-cloud`.
2. Confirma que está **Running** (si la apagaste antes para ahorrar créditos, enciéndela 10 min antes y **anota la IP Pública nueva**; en nuestra prueba fue `20.102.225.131`).
3. Si cambió la IP pública, entra por SSH y confirma que los 7 contenedores estén `Up` (`docker compose ps`).

### B. Abrir las 2 terminales en VS Code (en tu laptop)
- **Terminal 1 (PowerShell LOCAL — Túnel SSH):** déjala abierta toda la presentación (no la cierres):
  ```powershell
  ssh -i "C:\Users\maria\.ssh\vm-monitoreo-cloud_key.pem" -L 9090:127.0.0.1:9090 -L 9093:127.0.0.1:9093 azureuser@<IP_PUBLICA_AZURE>
  ```
- **Terminal 2 (PowerShell → SSH dentro de la VM):** aquí es donde vas a ejecutar los comandos de la demo:
  ```powershell
  ssh -i "C:\Users\maria\.ssh\vm-monitoreo-cloud_key.pem" azureuser@<IP_PUBLICA_AZURE>
  ```
  Y una vez dentro de Ubuntu, entra a la carpeta del proyecto:
  ```bash
  cd ~/sistema-monitoreo-cloud
  ```

### C. Dejar abiertas estas ventanas/pestañas en pantalla
1. **Navegador — Pestaña 1:** `Azure Portal` (`vm-monitoreo-cloud` → Overview o Networking/NSG).
2. **Navegador — Pestaña 2:** **Grafana** → `http://<IP_PUBLICA_AZURE>:3000` (ya logueada, en *Monitoreo Cloud — VM Azure*, rango `Last 15 minutes`, refresco `10s`).
3. **Navegador — Pestaña 3:** **App objetivo** → `http://<IP_PUBLICA_AZURE>:8080`.
4. **Navegador — Pestaña 4:** **Prometheus** (vía túnel SSH) → `http://localhost:9090/targets` (y ten a mano `/alerts`).
5. **Navegador — Pestaña 5:** **Alertmanager** (vía túnel SSH) → `http://localhost:9093`.
6. **Apps de Chat:** **Telegram** (grupo de alertas) y **Discord** (canal de alertas) visibles.

---

## 3. Guion paso a paso en vivo (5 minutos)

### Paso 1 (0:00 – 0:45) · Arquitectura en la nube y estado del stack
- **Qué mostrar en pantalla:** Pestaña 1 (**Azure Portal**) → luego cambia a **Terminal 2 (SSH en la VM)** → luego Pestaña 4 (**Prometheus `/targets`**).
- **Qué ejecutar en Terminal 2 (SSH en la VM):**
  ```bash
  docker compose ps
  ```
- **Qué explicar al profesor:**
  - *"Todo corre en esta VM Ubuntu 24.04 en Azure (`Standard B2als v2`), nada corre localmente en nuestras laptops."*
  - Señala en el NSG que solo `22`, `3000` y `8080` son públicos; Prometheus y Alertmanager están cerrados y los vemos por túnel SSH.
  - Muestra en **Prometheus (`http://localhost:9090/targets`)** los **4 targets en verde `UP`**.

---

### Paso 2 (0:45 – 1:25) · Dashboard de Grafana y App Objetivo en reposo
- **Qué mostrar en pantalla:** Pestaña 3 (**App objetivo `:8080`**) → luego Pestaña 2 (**Grafana `:3000`**).
- **Comandos:** ninguno.
- **Qué explicar al profesor:**
  - Muestra la página web de la app objetivo funcionando en `:8080`.
  - Cambia a Grafana (`:3000`): muestra el estado en reposo (**ARRIBA**, `0` alertas, CPU ~1%, RAM ~20%), las líneas discontinuas de los umbrales (`75%` CPU y `80%` RAM) y las gráficas por contenedor.
  - Comenta que el dashboard se carga automáticamente como código al iniciar Grafana.

---

### Paso 3 (1:25 – 2:30) · Escenario 1 en vivo: Estrés de CPU (`HostUsoAltoCPU`)
- **Qué ejecutar en Terminal 2 (SSH en la VM):**
  ```bash
  STRESS_DURATION=95s bash scripts/run-stress-test.sh cpu
  ```
  *(Nota: `95s` es suficiente para verla dispararse en vivo; si prefieres margen total, déjalo en `120s` sin variable).*
- **Qué mostrar en pantalla mientras corre:**
  1. Cambia rápido a **Grafana (`:3000`)**: el profesor verá la curva de **Uso de CPU de la VM** subir al **100%** y cruzar la línea amarilla del **75%**.
  2. Cambia a **Prometheus (`http://localhost:9090/alerts`)**: verás `HostUsoAltoCPU` pasar a amarillo (**Pending**) y a los 30s a rojo (**Firing**).
  3. Muestra **Telegram y Discord**: llega la alerta **`ADVERTENCIA · CPU alta en la VM`** a los dos canales al mismo tiempo.

---

### Paso 4 (2:30 – 3:45) · Escenario 2 en vivo: Caída de la App (`AppObjetivoCaida`)
- **Qué ejecutar en Terminal 2 (SSH en la VM):**
  ```bash
  DOWN_WAIT_SECONDS=55 bash scripts/run-stress-test.sh down
  ```
- **Qué mostrar en pantalla mientras está caída:**
  1. Recarga **App objetivo (`http://<IP_PUBLICA_AZURE>:8080`)**: el profesor ve que la página **no carga**.
  2. En **Grafana (`:3000`)**: el panel **App objetivo** pasa a rojo (**CAÍDA**) y **Alertas disparadas** sube.
  3. En **Telegram y Discord**: llega la alerta **`CRÍTICA · La app objetivo está caída`**.
  4. Al cumplirse los 55s el script levanta la app solo: recarga `:8080` para mostrar que volvió, y muestra el mensaje **`✅ RESUELTA`** en Telegram y Discord.

---

### Paso 5 (3:45 – 4:30) · Asistente ChatOps en Telegram y Discord
- **Qué mostrar en pantalla:** **Telegram** o **Discord**.
- **Qué escribir en el chat (en vivo):**
  1. Escribe **`/estado`** (en Telegram) o **`!estado`** (en Discord) → responde en segundos con el estado de la app, barras de CPU/RAM/Disco/Swap y enlace directo a Grafana.
  2. *(Opcional si da tiempo)* Escribe **`/idioma en`** y luego **`/estado`** para mostrar que es bilingüe, y **`/silenciar cpu 15m`** para demostrar silencio en Alertmanager sin tocar la consola.

---

### Paso 6 (4:30 – 5:00) · Cierre: eficiencia de recursos
- **Qué ejecutar en Terminal 2 (SSH en la VM):**
  ```bash
  docker stats --no-stream
  ```
- **Qué explicar al profesor:**
  - Muestra que los **7 contenedores** juntos consumen alrededor de **164–230 MiB** (menos de un tercio del presupuesto de `848 MB`), gracias a usar imágenes Alpine/oficiales fijas y límites `mem_limit`.
  - Cierra resumiendo la experiencia de diseñar un sistema operable, seguro y claro para el usuario final.

---

## 4. Plan B (Contingencia) y Tips de Defensa

- **Si el Wi-Fi de la universidad bloquea el puerto `22`, `3000` o `8080`:** comparte Internet desde los **datos móviles de tu celular (Hotspot)** a tu laptop; ya validamos que Azure responde sin restricciones desde datos móviles.
- **Si Azure falla o no hay Internet:** abre [informe-reducido.pdf](../informe/informe-reducido.pdf) y la carpeta [`docs/evidencias/`](../evidencias/) donde están las 23 capturas reales y los logs de tiempos de todas las pruebas ya ejecutadas.
- **Para repasar preguntas teóricas posibles del profesor:** lee [`hoja-de-repaso.md`](./hoja-de-repaso.md) (Pull vs Push, TSDB, Swap, `for`, seguridad de `.env` y NSG).
- **Al terminar la defensa:** entra al Azure Portal y presiona **Stop (Deallocate)** en `vm-monitoreo-cloud` para no seguir consumiendo créditos.

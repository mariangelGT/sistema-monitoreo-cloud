# Guía de mediciones — Fase 3 (pruebas en la VM)

Objetivo: correr las 3 pruebas **una sola vez** y salir con todas las capturas y números que necesitan las secciones 4 (Impresiones), 5 (Conclusiones) y 6 (Demo) del informe.

Complementa la skill `stress-test-evidence` de A: usa los mismos nombres de captura, pero **corrige los tiempos** (con los de la skill las alertas no se disparan de forma confiable, ver revisión del PR #2) y agrega cómo sacar los números.

---

## 0. Antes de empezar

### Reparto (las pruebas salen mejor entre dos)

| Quién | Dónde | Qué hace |
| :--- | :--- | :--- |
| **A** | SSH en la VM (2 terminales) | Corre las pruebas y el registro de tiempos; toma capturas de Prometheus por túnel. |
| **B** | Laptop: navegador + Telegram + Discord | Mira Grafana en `http://<IP_AZURE>:3000` y toma capturas de Grafana y de los mensajes. |

Para esto B necesita:
- Estar en el **grupo de Telegram** de alertas y en el **canal de Discord** `#alertas-monitoreo`.
- La **contraseña de Grafana** (la de `GF_SECURITY_ADMIN_PASSWORD` del `.env`), pasada en privado y nunca escrita en el repo ni en el informe.

### Checklist

- [ ] Stack levantado y los **4 targets en `up`** (ver paso 1).
- [ ] Token del bot y webhook de Discord **rotados** si alguna vez se mostraron en capturas o chats.
- [ ] Ninguna captura muestra token, URL de webhook, `.env` ni contraseñas. (La captura de `getUpdates` de Telegram **no** va al informe: muestra el token en la URL.)
- [ ] Hora local: en cada terminal SSH ejecutar `export TZ=America/Caracas`, para que los registros coincidan con la hora del teléfono.
- [ ] Carpeta para los datos en la VM: `mkdir -p ~/evidencias`.

---

## 1. Registro de tiempos (dejarlo corriendo todo el rato)

En una **segunda terminal SSH**, antes de la primera prueba, deja corriendo este bucle. Cada 2 s le pregunta a Prometheus qué alertas hay y **solo escribe una línea cuando algo cambia**, con la hora exacta:

```bash
export TZ=America/Caracas
prev=""
while true; do
  s=$(curl -s http://127.0.0.1:9090/api/v1/alerts \
      | jq -c '[.data.alerts[] | {alerta: .labels.alertname, estado: .state}]')
  if [ "$s" != "$prev" ]; then
    echo "$(date '+%H:%M:%S') $s" | tee -a ~/evidencias/linea-de-tiempo.log
    prev="$s"
  fi
  sleep 2
done
```

Así queda, para cada alerta, la hora en que pasó a **pending**, a **firing** y en que **desapareció** (resuelta). Se detiene con `Ctrl+C` al final.

---

## 2. Escenario 1 — Línea base (reposo)

Esperar **5 minutos** con el stack levantado y sin carga. Luego, en la terminal principal:

```bash
export TZ=America/Caracas
cd ~/sistema-monitoreo-cloud

# Targets (evidencia del OE2)
curl -s http://127.0.0.1:9090/api/v1/targets \
  | jq -r '.data.activeTargets[] | "\(.labels.job)\t\(.health)\t\(.scrapeUrl)"' \
  | tee ~/evidencias/targets.txt

# Consumo por contenedor (evidencia del OE1)
docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}" \
  | tee ~/evidencias/baseline-docker-stats.txt

# Total de memoria del stack en MB, según cAdvisor
curl -s http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=sum(container_memory_working_set_bytes{name!=""}) / 1024 / 1024' \
  | jq -r '.data.result[0].value[1]' | tee ~/evidencias/baseline-stack-mb.txt

# Estado del host
{ free -m; echo; swapon --show; echo; df -h /; echo; uptime; } | tee ~/evidencias/baseline-host.txt
```

**Capturas:**
- `02-baseline-docker-stats.png` — la salida de `docker stats`.
- `03-grafana-baseline.png` — dashboard completo en reposo (B, rango "Last 15 minutes").
- `12-prometheus-targets-up.png` — `http://localhost:9090/targets` por túnel, con los 4 jobs en `UP`. *(Nueva: es la evidencia directa del OE2.)*
- `13-grafana-contenedores.png` — paneles "CPU por contenedor" y "Memoria por contenedor". *(Nueva: evidencia del presupuesto de 848 MB.)*

---

## 3. Escenario 2A — Estrés de CPU

```bash
STRESS_DURATION=120s bash scripts/run-stress-test.sh cpu
```

**Por qué 120 s:** la alerta promedia el último minuto (`rate(...[1m])`), así que tarda unos 45 s en superar el 75 % y luego necesita 30 s más (`for`). Con 75 s la carga se corta casi justo cuando iba a dispararse.

**Capturas:**
- `04-grafana-cpu-stress.png` — panel "Uso de CPU de la VM", con la curva cruzando la línea discontinua del 75 % (B).
- `05-alerta-cpu-telegram.png` y `06-alerta-cpu-discord.png` — el mensaje de alerta en cada canal (B).
- El mensaje **resolved** de CPU en ambos canales (va dentro de `08-alerta-resolved.png`).

Esperar a que llegue el resolved y a que la CPU vuelva a reposo (**~2 min**) antes de seguir.

---

## 4. Escenario 2B — Estrés de memoria

La VM tiene 4 GiB, así que `400M` no alcanza el 80 %. Este comando calcula cuánto reservar para dejar la RAM en ~88 % de uso:

```bash
VM_BYTES=$(awk '/MemTotal/{t=$2} /MemAvailable/{a=$2} END{printf "%dM", (a - 0.12*t)/1024}' /proc/meminfo)
echo "Se reservarán: $VM_BYTES" | tee ~/evidencias/ram-vm-bytes.txt
STRESS_VM_BYTES=$VM_BYTES STRESS_DURATION=120s bash scripts/run-stress-test.sh ram
```

Anotar el valor de `VM_BYTES`: va en el informe.

**Capturas:**
- `07-alerta-ram.png` — panel "Uso de memoria de la VM" sobre la línea del 80 % y el mensaje en ambos canales.
- `08-alerta-resolved.png` — mensajes resolved de CPU y RAM en Telegram y Discord.

Esperar el resolved antes de seguir.

---

## 5. Escenario 3 — Caída de la app

```bash
DOWN_WAIT_SECONDS=60 bash scripts/run-stress-test.sh down
```

**Por qué 60 s:** la alerta necesita que la app siga caída hasta ~45 s (detección + evaluación + `for: 15s`). Con 25 s casi nunca llega a dispararse.

Mientras la app está caída, B puede abrir `http://<IP_AZURE>:8080` y verá que no carga.

**Capturas:**
- `09-prometheus-alerts-firing.png` — `http://localhost:9090/alerts` por túnel, con `AppObjetivoCaida` en FIRING.
- `10-alerta-caida-dual.png` — el mensaje critical en Telegram y Discord.
- `11-alerta-caida-resolved.png` — el resolved en ambos.
- `14-grafana-disponibilidad.png` — panel "Disponibilidad de la app objetivo", con el tramo rojo de la caída. *(Nueva.)*

---

## 5b. Extensión — Asistente en Telegram (B, sin terminal)

Con el sistema ya en reposo, B escribe en el grupo de Telegram:

1. `/estado`
2. `/alertas`
3. `/silenciar cpu 30m`
4. `/idioma en` y luego `/status`
5. `/idioma es`, para dejarlo en español

**Captura:**
- `15-asistente-telegram.png` — la conversación con las respuestas.

Si el asistente no responde, A revisa `docker compose logs asistente-telegram`. Debe aparecer "Asistente iniciado" y ningún error de token.

> El silencio de prueba vence solo a los 30 minutos. Si se va a repetir la prueba de CPU antes de eso, A lo borra desde Alertmanager (`http://localhost:9093/#/silences` por túnel), porque si no, la alerta de CPU no llegará.

---

## 6. Al terminar

En la terminal del registro: `Ctrl+C`. Luego:

```bash
# Cuántas notificaciones envió Alertmanager por canal y cuántas fallaron (evidencia del OE4)
curl -s http://127.0.0.1:9093/metrics \
  | grep -E '^alertmanager_notifications_(failed_)?total\{integration="(telegram|discord)"' \
  | tee ~/evidencias/notificaciones.txt

# Pico de memoria del stack en la última hora (MB)
curl -s http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=max_over_time(sum(container_memory_working_set_bytes{name!=""})[1h:15s]) / 1024 / 1024' \
  | jq -r '.data.result[0].value[1]' | tee ~/evidencias/pico-stack-mb.txt
```

Copiar la carpeta a la laptop de A (desde PowerShell):

```powershell
scp -i <ruta-llave-fuera-del-repo> -r <usuario>@<IP_AZURE>:~/evidencias .\evidencias-fase3
```

Antes de subir los archivos de texto a `docs/evidencias/`, revisar que **no contengan** tokens, URLs de webhook ni la IP pública.

---

## 7. Tabla para el informe (A la llena, B la usa en las secciones 4 y 5)

Las horas salen de `linea-de-tiempo.log` (pending/firing/resuelta) y de la hora de los mensajes en Telegram y Discord. Telegram y Discord solo muestran horas y minutos; anotarlas así.

| Escenario | Inicio de la falla | Pending | Firing | Mensaje Telegram | Mensaje Discord | Fin de la falla | Resuelta | Resolved Telegram | Resolved Discord |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| CPU (`HostUsoAltoCPU`) | | | | | | | | | |
| RAM (`HostUsoAltoMemoria`) | | | | | | | | | |
| Caída (`AppObjetivoCaida`) | | | | | | | | | |

**Otros datos:**

| Dato | Valor | Fuente |
| :--- | :--- | :--- |
| Memoria del stack en reposo (MB) | | `baseline-stack-mb.txt` |
| Pico de memoria del stack (MB) | | `pico-stack-mb.txt` |
| RAM usada por el host en reposo | | `baseline-host.txt` |
| Swap usada en reposo | | `baseline-host.txt` |
| `VM_BYTES` usado en la prueba de RAM | | `ram-vm-bytes.txt` |
| Notificaciones enviadas / fallidas (Telegram) | | `notificaciones.txt` |
| Notificaciones enviadas / fallidas (Discord) | | `notificaciones.txt` |

---

## Resumen de capturas

| Archivo | Qué muestra | Quién | Objetivo |
| :--- | :--- | :--- | :--- |
| `01-azure-vm-overview.jpg` ✅ | VM en Azure | A | OE1 |
| `01b-azure-vm-nsg.png` ✅ | Reglas del NSG | A | OE1 |
| `02-baseline-docker-stats.png` | Consumo por contenedor en reposo | A | OE1 |
| `03-grafana-baseline.png` | Dashboard en reposo | B | OE3 |
| `04-grafana-cpu-stress.png` | CPU cruzando el 75 % | B | OE3, OE4 |
| `05-alerta-cpu-telegram.png` | Alerta CPU en Telegram | B | OE4 |
| `06-alerta-cpu-discord.png` | Alerta CPU en Discord | B | OE4 |
| `07-alerta-ram.png` | RAM sobre el 80 % + mensajes | B | OE4 |
| `08-alerta-resolved.png` | Resolved de CPU y RAM en ambos canales | B | OE4 |
| `09-prometheus-alerts-firing.png` | `AppObjetivoCaida` en FIRING | A | OE4 |
| `10-alerta-caida-dual.png` | Alerta de caída en ambos canales | B | OE4 |
| `11-alerta-caida-resolved.png` | Resolved de la caída | B | OE4 |
| `12-prometheus-targets-up.png` | 4 targets en UP | A | OE2 |
| `13-grafana-contenedores.png` | CPU/RAM por contenedor | B | OE1 |
| `14-grafana-disponibilidad.png` | Tramo rojo de la caída | B | OE3, OE4 |
| `15-asistente-telegram.png` | Respuestas del asistente (`/estado`, `/silenciar`, inglés) | B | Extensión |

# 4. Impresiones

Esta sección tiene dos partes:

- **4.1 Impresiones de pantalla comentadas:** las capturas de la instalación, los dashboards y las pruebas, con lo que muestra cada una.
- **4.2 Impresiones técnicas y análisis de resultados:** el consumo real de recursos, los tiempos medidos de las alertas y lo aprendido al construir el sistema.

> **Estado del borrador.** Las capturas y los datos de las pruebas se obtienen en la Fase 3 siguiendo `guia-mediciones-fase3.md`. Mientras tanto, cada figura pendiente indica **qué debe verse** en ella; ese texto se reemplaza por el comentario real cuando exista la captura. No se escriben resultados que no se hayan medido.

---

## 4.1 Impresiones de pantalla comentadas

### Infraestructura en Azure

![Figura 4.1 — Resumen de la VM en Azure](figuras/4-1-azure-vm-resumen.png)

**Figura 4.1 — Máquina virtual `vm-monitoreo-cloud` en el portal de Azure.** La VM está en estado *Running* dentro del grupo de recursos `rg-monitoreo-cloud`, en la suscripción *Azure for Students*, región *North Central US*. Usa Ubuntu 24.04 sobre el tamaño **Standard B2als v2 (2 vCPU, 4 GiB de memoria)**, una serie *burstable* de bajo costo, adecuada para una carga que pasa la mayor parte del tiempo en reposo. En la captura se taparon la IP pública, el ID de la suscripción y la cuenta: la IP cambia si la VM se desasigna, y ninguno de esos datos debe publicarse junto a un puerto SSH abierto.

![Figura 4.2 — Reglas de entrada del NSG](figuras/4-2-azure-nsg.png)

**Figura 4.2 — Reglas de entrada del grupo de seguridad de red `vm-monitoreo-cloud-nsg`.** Solo hay tres reglas propias que permiten tráfico: **22** (SSH, prioridad 300), **3000** (Grafana, prioridad 310) y **8080** (aplicación objetivo, prioridad 320). Todo lo demás lo bloquea la regla por defecto `DenyAllInBound`, así que Prometheus (9090), Alertmanager (9093), cAdvisor (8081) y Node Exporter (9100) no son accesibles desde Internet. Azure marca la regla SSH con una advertencia porque admite cualquier origen (*Any*); restringirla a la IP del administrador es una mejora directa (ver 5.6).

### Línea base (reposo)

![Figura 4.3 — Consumo por contenedor en reposo](../evidencias/02-baseline-docker-stats.png)

**Figura 4.3 — Salida de `docker stats` con el stack en reposo.** [PENDIENTE: captura de A]
*Qué debe verse:* los 7 contenedores en ejecución, con su uso de CPU y de memoria frente a su límite (`mem_limit`). Comentar cuánto usa cada uno respecto a su límite y la suma total frente al presupuesto de 800 MB.

![Figura 4.4 — Dashboard de Grafana en reposo](../evidencias/03-grafana-baseline.png)

**Figura 4.4 — Dashboard "Monitoreo Cloud — VM Azure" con el sistema en reposo.** [PENDIENTE: captura de B]
*Qué debe verse:* la app en **ARRIBA**, **0** alertas disparadas, CPU y memoria por debajo de sus umbrales (líneas discontinuas del 75 % y 80 %) y curvas estables.

![Figura 4.5 — Targets de Prometheus](../evidencias/12-prometheus-targets-up.png)

**Figura 4.5 — Página *Targets* de Prometheus (por túnel SSH).** [PENDIENTE: captura de A]
*Qué debe verse:* los 4 jobs (`prometheus`, `node_exporter`, `cadvisor`, `app_objetivo`) en estado **UP**, con la hora del último scrape y su duración.

![Figura 4.6 — Consumo por contenedor en Grafana](../evidencias/13-grafana-contenedores.png)

**Figura 4.6 — Paneles "CPU por contenedor" y "Memoria por contenedor".** [PENDIENTE: captura de B]
*Qué debe verse:* una línea por contenedor, cada uno con su color. Comentar cuál consume más y si alguno se acerca a su límite.

### Escenario 2A — Estrés de CPU

![Figura 4.7 — CPU durante el estrés](../evidencias/04-grafana-cpu-stress.png)

**Figura 4.7 — Panel "Uso de CPU de la VM" durante `stress-ng --cpu 2`.** [PENDIENTE: captura de B]
*Qué debe verse:* la curva sube y cruza la línea discontinua del 75 %, se mantiene arriba y baja al terminar la carga. La subida no es instantánea porque la consulta promedia el último minuto.

![Figura 4.8 — Alerta de CPU en Telegram](../evidencias/05-alerta-cpu-telegram.png)

**Figura 4.8 — Notificación `HostUsoAltoCPU` en el grupo de Telegram.** [PENDIENTE: captura de B]
*Qué debe verse:* el mensaje de alerta (*firing*) con su severidad *warning* y la descripción con el porcentaje de CPU.

![Figura 4.9 — Alerta de CPU en Discord](../evidencias/06-alerta-cpu-discord.png)

**Figura 4.9 — La misma notificación en el canal `#alertas-monitoreo` de Discord.** [PENDIENTE: captura de B]
*Qué debe verse:* el mensaje enviado por el webhook "Alertmanager Cloud" a la misma hora que el de Telegram.

### Escenario 2B — Estrés de memoria

![Figura 4.10 — Alerta de memoria](../evidencias/07-alerta-ram.png)

**Figura 4.10 — Memoria por encima del 80 % y su notificación.** [PENDIENTE: captura de B]
*Qué debe verse:* el panel "Uso de memoria de la VM" sobre la línea del 80 % y la notificación `HostUsoAltoMemoria` en ambos canales.

![Figura 4.11 — Mensajes de recuperación](../evidencias/08-alerta-resolved.png)

**Figura 4.11 — Mensajes *resolved* de CPU y memoria.** [PENDIENTE: captura de B]
*Qué debe verse:* el aviso de recuperación de cada alerta en Telegram y en Discord, que confirma que `send_resolved: true` funciona en los dos canales.

### Escenario 3 — Caída de la aplicación

![Figura 4.12 — Alerta disparada en Prometheus](../evidencias/09-prometheus-alerts-firing.png)

**Figura 4.12 — Página *Alerts* de Prometheus con `AppObjetivoCaida` en FIRING.** [PENDIENTE: captura de A]
*Qué debe verse:* la regla en estado **FIRING**, severidad *critical*, con la hora desde la que está activa.

![Figura 4.13 — Alerta de caída en ambos canales](../evidencias/10-alerta-caida-dual.png)

**Figura 4.13 — Notificación `AppObjetivoCaida` en Telegram y Discord.** [PENDIENTE: captura de B]
*Qué debe verse:* el mensaje *critical* en los dos canales.

![Figura 4.14 — Recuperación de la app](../evidencias/11-alerta-caida-resolved.png)

**Figura 4.14 — Mensaje *resolved* tras reiniciar la app.** [PENDIENTE: captura de B]
*Qué debe verse:* el aviso de recuperación en ambos canales después de `docker compose start app-objetivo`.

![Figura 4.15 — Disponibilidad de la app](../evidencias/14-grafana-disponibilidad.png)

**Figura 4.15 — Panel "Disponibilidad de la app objetivo".** [PENDIENTE: captura de B]
*Qué debe verse:* una franja verde (ARRIBA) con un tramo rojo (CAÍDA) del largo de la prueba, y de nuevo verde al recuperarse.

### Extensión — Asistente en Telegram

![Figura 4.16 — Asistente respondiendo en Telegram](../evidencias/15-asistente-telegram.png)

**Figura 4.16 — El asistente responde `/estado`, `/alertas` y `/silenciar` en el grupo de Telegram.** [PENDIENTE: captura de B]
*Qué debe verse:*
- la respuesta a `/estado`, con la app 🟢 arriba, los porcentajes de CPU, memoria, disco y swap, "4/4 respondiendo" y el enlace al panel;
- la confirmación de `/silenciar cpu 30m`;
- de ser posible, la misma respuesta en inglés tras `/idioma en`.

---

## 4.2 Impresiones técnicas y análisis de resultados

### Superficie de red comprobada desde Internet

El 14 de diciembre de 2026, a las 22:20 (hora de Caracas), con el stack completo en ejecución, se intentó abrir cada puerto de la VM desde una red externa, como lo haría cualquier persona en Internet. Se usó `curl` desde el equipo del Integrante B, con un tiempo de espera de 5 a 8 segundos por puerto.

| Puerto | Servicio | Debe estar | Resultado |
| :--- | :--- | :--- | :--- |
| 3000 | Grafana | Abierto | ✅ Responde: `/api/health` devuelve 200 en 0,20 s (Grafana 11.1.0, base de datos `ok`) |
| 8080 | App objetivo | Abierto | ✅ Responde: la página y `/health` devuelven 200 en 0,19–0,23 s |
| 9090 | Prometheus | Cerrado | ✅ Sin respuesta |
| 9093 | Alertmanager | Cerrado | ✅ Sin respuesta |
| 8081 | cAdvisor | Cerrado | ✅ Sin respuesta |
| 9100 | Node Exporter | Cerrado | ✅ Sin respuesta |
| 2019 | Métricas de Caddy | Cerrado | ✅ Sin respuesta |

El puerto 22 (SSH) no se incluyó en esta prueba. Está abierto a propósito y es por donde el Integrante A administra la VM.

**Análisis:** desde Internet solo se alcanzan los dos servicios que deben verse: el panel y la aplicación. Los servicios internos están protegidos de dos formas, así que un error en una capa no los expone:

- **Prometheus, Alertmanager y cAdvisor** están atados a `127.0.0.1` en la VM (capa 1) y además el NSG bloquea sus puertos (capa 2).
- **Node Exporter y las métricas de Caddy** ni siquiera se publican: solo existen dentro de la red Docker.

### Consumo de recursos

**Memoria por contenedor en reposo frente a su límite**

| Contenedor | Límite (`mem_limit`) | Uso en reposo | % del límite |
| :--- | ---: | ---: | ---: |
| prometheus | 256 MB | [PENDIENTE] | [PENDIENTE] |
| grafana | 256 MB | [PENDIENTE] | [PENDIENTE] |
| cadvisor | 128 MB | [PENDIENTE] | [PENDIENTE] |
| alertmanager | 64 MB | [PENDIENTE] | [PENDIENTE] |
| node-exporter | 64 MB | [PENDIENTE] | [PENDIENTE] |
| app-objetivo | 32 MB | [PENDIENTE] | [PENDIENTE] |
| asistente-telegram | 48 MB | [PENDIENTE] | [PENDIENTE] |
| **Total del stack** | **848 MB** | [PENDIENTE] | [PENDIENTE] |

Fuente: `baseline-docker-stats.txt` y `baseline-stack-mb.txt`.

**Estado de la VM**

| Dato | En reposo | Pico durante las pruebas |
| :--- | :--- | :--- |
| Memoria del stack (MB) | [PENDIENTE] | [PENDIENTE] |
| RAM usada por la VM | [PENDIENTE] | — |
| Swap usada | [PENDIENTE] | [PENDIENTE] |
| Disco raíz usado | [PENDIENTE] | — |

**Análisis a redactar con los datos:**
- ¿El stack completo cabe en el presupuesto de 848 MB? ¿Cuánto margen queda?
- ¿Qué contenedor consume más y por qué? (Se espera que Prometheus y Grafana sean los mayores: uno guarda las series de tiempo y el otro sirve la interfaz web.)
- ¿Qué proporción de los 4 GiB de la VM ocupa el monitoreo? ¿Se usó swap?

### Tiempos de detección y notificación

Valores tomados de `linea-de-tiempo.log` y de la hora de los mensajes (Telegram y Discord muestran horas y minutos).

| Escenario | Inicio de la falla | Firing | Mensaje Telegram | Mensaje Discord | Tiempo hasta el aviso | Resolved |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| CPU (`HostUsoAltoCPU`) | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] |
| RAM (`HostUsoAltoMemoria`) | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] |
| Caída (`AppObjetivoCaida`) | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] | [PENDIENTE] |

| Dato | Telegram | Discord |
| :--- | :--- | :--- |
| Notificaciones enviadas | [PENDIENTE] | [PENDIENTE] |
| Notificaciones fallidas | [PENDIENTE] | [PENDIENTE] |

**Análisis a redactar con los datos:**
- Comparar el tiempo medido de `AppObjetivoCaida` con el rango teórico de **25 a 55 s** de la sección 3.3.
- Explicar por qué la alerta de CPU tarda más que la de memoria: la expresión de CPU promedia un minuto (`rate(...[1m])`), mientras que la de memoria lee un valor instantáneo.
- Confirmar que los avisos llegaron a los dos canales prácticamente al mismo tiempo y que ninguno falló.

### Lecciones técnicas del proceso

Hallazgos reales que surgieron al construir y revisar el sistema, antes de las pruebas:

1. **Alertmanager no lee variables de entorno.** Su archivo de configuración no admite `${VARIABLE}`, y su imagen no trae `envsubst`. Para no escribir secretos en el repositorio, la configuración se mantiene como plantilla (`alertmanager.yml.tmpl`) y se genera en la VM con `envsubst` justo antes de levantar el stack. El archivo generado está excluido de Git.
2. **El tipo de dato importa en YAML.** Telegram exige que `chat_id` sea un número entero. Si la plantilla lo escribe entre comillas, Alertmanager lo lee como texto y no arranca (`cannot unmarshal !!str into int64`). Por eso va sin comillas.
3. **Los tiempos de prueba tienen que superar el tiempo de detección.** Al revisar el script de pruebas se vio que, con los valores iniciales, las alertas casi nunca llegaban a dispararse:
   - Una caída de 25 s es más corta que el peor caso de detección (~45 s).
   - Una carga de CPU de 75 s apenas alcanza, porque la alerta promedia un minuto y además exige 30 s sostenidos.
   - Reservar 400 MB no llega al 80 % en una VM de 4 GiB.

   La lección es que la configuración de detección (intervalos, ventanas y `for`) define cuánto debe durar una falla para ser visible.
4. **El aislamiento de contenedores cambia lo que se mide.** Node Exporter corre dentro de la red Docker, así que el panel de tráfico de red muestra la interfaz del contenedor y no la de toda la VM. Medir la VM completa exigiría publicar el puerto 9100 en el host, lo que contradice la política de puertos del proyecto. Se dejó así como limitación conocida.
5. **Los secretos se filtran por los canales más informales.** El repositorio está protegido contra secretos (reglas de `.gitignore`, validación en CI y bloqueo de `.env` para los agentes de IA), pero el token del bot y el webhook circularon en capturas por mensajería, por lo que se recomendó rotarlos antes del despliegue. [PENDIENTE: confirmar que A los rotó] La protección tiene que cubrir también la forma en que el equipo se comunica, no solo el código.

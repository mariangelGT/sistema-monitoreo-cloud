# Hoja de repaso para la defensa

Preguntas que probablemente haga el profesor, con una respuesta corta para cada una. Sigue los 10 temas de `/simulacro-defensa` y agrega las extensiones del proyecto y algunas preguntas trampa.

**Cómo usarla:** lee la pregunta, responde en voz alta sin mirar y después compara. Si tu respuesta no cabe en tres frases, todavía no la dominas.

## Datos que hay que saberse de memoria

| Dato | Valor |
| :--- | :--- |
| VM | `vm-monitoreo-cloud`: Standard B2als v2 (2 vCPU, 4 GiB), Ubuntu 24.04, North Central US |
| Swap | 2 GB (`/swapfile`) |
| Contenedores | 7: prometheus, grafana, cadvisor, alertmanager, node-exporter, app-objetivo y asistente-telegram |
| Memoria | `mem_limit` 256 + 256 + 128 + 64 + 64 + 32 = 800 MB de monitoreo, + 48 MB del asistente = **848 MB** |
| Puertos abiertos en el NSG | 22 (SSH), 3000 (Grafana), 8080 (app); todo lo demás bloqueado por `DenyAllInBound` |
| Solo por túnel SSH | 9090 (Prometheus), 9093 (Alertmanager), 8081 (cAdvisor) |
| Scrape / evaluación | cada 15 s / cada 15 s |
| Refresco del dashboard | 10 s |
| Alertas | caída `for` 15 s (crítica), CPU > 75 % `for` 30 s, memoria > 80 % `for` 30 s, disco predictivo `for` 10 min |
| Alertmanager | `group_wait` 10 s · `group_interval` 30 s · `repeat_interval` 1 h |
| Tiempo teórico de aviso de caída | 25 a 55 s |

## Reparto para responder

| Temas | Responde primero |
| :--- | :--- |
| Azure, NSG, VM, swap, `docker-compose.yml`, scripts de prueba | **A** |
| Prometheus, PromQL, reglas, Alertmanager, Grafana, mensajes, informe | **B** |

El otro completa solo si falta algo importante. Dos personas hablando a la vez se ven peor que una respuesta incompleta.

---

## 1. Modelo *pull* vs *push*

**¿Qué significa que Prometheus use *pull*?**
Prometheus va a buscar las métricas: cada 15 s hace `GET /metrics` a cada objetivo. Los servicios no envían nada; solo exponen un endpoint HTTP.

**¿Por qué *pull* y no *push*?**
- Prometheus controla el ritmo, así que un servicio con problemas no puede saturarlo.
- Saber si algo está caído sale gratis: si el scrape falla, la métrica `up` vale 0. En eso se basa la alerta `AppObjetivoCaida`.
- Agregar un objetivo es solo una línea en `prometheus.yml`.

**¿Cuándo convendría *push*?**
Para trabajos cortos, como un script que dura segundos y termina antes del próximo scrape. Para eso existe el **Pushgateway**. No es nuestro caso: todos nuestros servicios corren todo el tiempo.

## 2. TSDB

**¿Qué es una TSDB?**
Una base de datos de series de tiempo. Guarda pares (instante, valor) para cada serie.

**¿Qué es una serie en Prometheus?**
El nombre de la métrica más sus etiquetas. Por ejemplo, `node_cpu_seconds_total{cpu="0",mode="idle"}` es una serie distinta de la que tiene `mode="user"`.

**¿Cómo guarda Prometheus los datos?**
- Lo más reciente vive en memoria y en un registro en disco (*WAL*), para no perderlo si se reinicia.
- Cada 2 horas se escribe un bloque comprimido en disco.
- Los bloques viejos se compactan y se borran según la retención configurada.

**¿Qué pasa si se borra el contenedor de Prometheus?**
Los datos están en un volumen de Docker (`prometheus_data`), no dentro del contenedor, así que sobreviven a recrearlo.

## 3. Exporters

**¿Qué mide cada componente?**
- **node-exporter:** la máquina (CPU, memoria, swap, disco y red de la VM). Lee `/proc` y `/sys` del host, montados en solo lectura.
- **cAdvisor:** cada contenedor (CPU y memoria de cada uno). Con él se ve cuál consume más y si respeta su `mem_limit`.
- **Caddy:** la propia app trae métricas nativas en `:2019/metrics` (peticiones HTTP), sin un exporter aparte.

**¿Por qué no basta con node-exporter?**
Porque ve la VM como un todo. Si la memoria sube, no dice qué contenedor la está usando; cAdvisor sí.

**¿Qué es `rate()`?**
Los contadores solo suben, por ejemplo los segundos de CPU acumulados. `rate(x[1m])` calcula cuánto subieron por segundo en el último minuto. La alerta de CPU usa la tasa de tiempo inactivo (`idle`) y la resta de 100.

## 4. Azure y NSG

**¿Qué puertos están abiertos y por qué?**
Solo el 22 (para administrar por SSH), el 3000 (Grafana, para ver el dashboard) y el 8080 (la app que se monitorea). Lo demás lo bloquea la regla por defecto `DenyAllInBound`.

**¿Y cómo se llega a Prometheus o Alertmanager?**
Con un túnel SSH, por ejemplo `ssh -L 9090:127.0.0.1:9090 usuario@IP_AZURE`. Están atados a `127.0.0.1` dentro de la VM. Aunque alguien abriera el puerto en el NSG, Docker no los publica hacia fuera: hay **dos capas** de protección.

**¿Qué mejorarías?**
Hoy el SSH acepta cualquier origen, y Azure lo marca con advertencia. Se debería restringir a la IP del administrador, o usar Azure Bastion. También agregaría HTTPS delante de Grafana.

## 5. `mem_limit` y el presupuesto de 848 MB

**¿Qué hace `mem_limit`?**
Le pone un techo de memoria al contenedor, mediante *cgroups* del kernel. Si lo supera, el kernel mata ese contenedor (*OOM kill*), no a toda la VM.

**¿Por qué 848 MB en total?**
La VM tiene 4 GiB y el monitoreo no debe comerse la máquina que vigila. El stack base tiene 800 MB y el asistente suma 48 MB. Queda espacio de sobra para el sistema y para la prueba de estrés de memoria.

**¿Se cumplió?**
[Responder con el dato medido en la sección 4.2: memoria total del stack en reposo y en el pico.]

## 6. Swap de 2 GB

**¿Para qué el swap?**
Es un colchón: si la memoria se llena, el sistema mueve páginas poco usadas al disco en lugar de matar procesos. Es clave en la prueba de memoria, que lleva la RAM por encima del 80 % a propósito.

**¿El swap no impide que se dispare la alerta de memoria?**
No. La alerta usa `MemAvailable`, que solo cuenta RAM. Además, el dashboard muestra el swap en un panel aparte.

## 7. Ciclo de una alerta

**¿Por qué estados pasa una alerta?**
- **Inactiva.**
- **Pendiente:** la condición se cumple en una evaluación.
- **Disparada:** la condición se mantuvo durante todo el `for`; recién ahí se envía a Alertmanager.
- **Resuelta:** la condición dejó de cumplirse.

**¿Para qué sirve el `for`?**
Para no avisar por un pico. Una CPU al 90 % durante 5 s no es un problema; durante 30 s seguidos, sí.

**¿Por qué 15 s para la caída y 30 s para CPU y memoria?**
- Una caída es grave y binaria (la app responde o no), así que se avisa rápido.
- La CPU y la memoria fluctúan normalmente, así que se exige más tiempo para evitar falsas alarmas.
- Son tiempos cortos a propósito para la demo; en producción serían de minutos.

**¿Cuánto tarda en llegar el aviso de una caída?**
Entre 25 y 55 s en teoría: hasta 15 s para el próximo scrape, hasta 15 s para la próxima evaluación, 15 s de `for` y 10 s de `group_wait`. [Dar también el tiempo medido en la sección 4.2.]

## 8. Alertmanager y notificación dual

**¿Por qué existe Alertmanager si Prometheus ya evalúa las reglas?**
Prometheus decide **qué** está mal. Alertmanager decide **a quién, cómo y cada cuánto** avisar: agrupa, evita repeticiones, permite silenciar y envía a los canales.

**¿Cómo se envía a Telegram y Discord a la vez?**
Con un único receptor (`telegram-y-discord`) que tiene las dos configuraciones. Cada alerta va a ambos canales al mismo tiempo.

**¿Para qué dos canales?**
Redundancia: si uno falla o nadie lo está mirando, el otro avisa.

**¿Qué es `send_resolved`?**
Que también se avise cuando el problema se resuelve. Sin eso, el equipo no sabe si puede dejar de preocuparse.

**¿Qué hacen `group_wait` y `repeat_interval`?**
- `group_wait` (10 s): espera un momento para juntar alertas relacionadas en un solo mensaje.
- `repeat_interval` (1 h): si la alerta sigue activa, la recuerda cada hora en lugar de insistir sin parar.

## 9. Secretos

**¿Dónde están el token de Telegram y el webhook de Discord?**
Solo en el archivo `.env` de la VM, que nunca se sube a Git. En el repositorio hay una **plantilla** con marcadores `${TELEGRAM_BOT_TOKEN}`.

**¿Cómo llegan al contenedor?**
Alertmanager no lee variables de entorno. En la VM, `envsubst` reemplaza los marcadores y genera `alertmanager.generated.yml`. Ese archivo está en `.gitignore` y se monta en el contenedor.

**¿Algún problema que hayan tenido?**
Sí: el `chat_id` debe ir **sin comillas**, porque Alertmanager exige un número entero (int64) y con comillas no arranca. [Mencionar también la lección 5 de la sección 4.2 sobre exposición de credenciales.]

**¿Qué harían en producción?**
Usar Azure Key Vault en lugar de un archivo `.env`.

## 10. Costos y escalabilidad

**¿Cuánto cuesta?**
- Azure for Students da crédito sin tarjeta.
- La VM consume crédito mientras está encendida, así que se **desasigna** cuando no se usa. El disco sigue cobrando aunque la VM esté apagada.
- Se eligió la serie B (*burstable*) porque es barata y el monitoreo pasa la mayor parte del tiempo en reposo.

**¿Cómo escalaría a muchas VMs?**
- **Descubrir objetivos:** `azure_sd_configs` para que Prometheus encuentre las VMs solo.
- **Más retención y alta disponibilidad:** `remote_write` a un almacenamiento central (Thanos, Mimir o Azure Monitor managed Prometheus).
- **Monitoreo desde fuera:** Blackbox exporter.
- **Infraestructura como código:** Bicep o Terraform con cloud-init.

---

## Extensiones del proyecto ("ir más allá")

**¿Qué agregaron además de lo pedido?**
- **Mensajes legibles y bilingües:** las notificaciones dicen qué pasa en lenguaje sencillo, con ícono de gravedad, aviso de recuperación y enlace al panel. Se cambian entre español e inglés con una variable (`ALERT_LANG`).
- **Dashboard también en inglés,** generado desde la misma definición que el español.
- **Alerta predictiva de disco:** `predict_linear` proyecta la tendencia de la última hora y avisa si el disco se llenaría en menos de 6 horas, **antes** de que ocurra.
- **Asistente en Telegram:** `/estado`, `/alertas`, `/silenciar cpu 30m` e `/idioma en`. No abre puertos, porque consulta a Telegram (*long polling*), y solo responde al grupo del proyecto.

**¿Cómo funciona `predict_linear`?**
Ajusta una recta (regresión lineal) a los valores de la última hora y calcula el valor dentro de 6 horas. Si da menor que 0, el disco se acabaría antes.

**¿Por qué no se prueba en vivo?**
Habría que llenar el disco durante una hora. Se explica con el gráfico de disco.

**¿Cómo se eligió el idioma sin duplicar reglas?**
Las reglas tienen los textos en los dos idiomas (`summary_es` y `summary_en`). La plantilla de mensajes tiene una versión por idioma, y `envsubst` pone el nombre de la versión elegida.

---

## Preguntas trampa

**¿Quién vigila al vigilante? ¿Qué pasa si se cae Prometheus?**
En este proyecto nadie lo vigila: si Prometheus o Alertmanager caen, no llegan alertas. La solución es una alerta *watchdog* que siempre está disparada y que un servicio externo espera recibir; si deja de llegar, el problema es el propio monitoreo. También se puede usar Azure Monitor sobre la VM. Es una limitación conocida, y reconocerla suma puntos.

**¿Por qué no usaron `:latest`?**
Porque cambia sin avisar. Un `docker compose pull` podría traer otra versión con otra configuración y romper la demo. Con versiones fijas, el sistema es reproducible.

**¿El panel de red mide el tráfico de la VM?**
No exactamente. node-exporter está en la red bridge de Docker, así que mide la interfaz del contenedor. Para medir la tarjeta de la VM habría que ponerlo en `network_mode: host`, pero eso rompería el nombre `node-exporter:9100` que usa Prometheus. Está documentado como limitación.

**¿Grafana es seguro con el puerto 3000 abierto?**
Tiene usuario y contraseña, y el registro de usuarios está desactivado. Pero va por HTTP sin cifrar: la mejora es HTTPS con un proxy inverso, o restringir el puerto a IPs conocidas.

**¿Por qué Prometheus y no Azure Monitor?**
- El objetivo era instalar y entender el monitoreo por dentro.
- Prometheus es el estándar *cloud-native*, es portable a cualquier nube y no tiene costo de licencia.
- En producción, Azure Monitor managed Prometheus combina ambas cosas.

**Si la CPU llega a 100 % por 20 s, ¿se dispara la alerta?**
No: no alcanza el `for` de 30 s. Además, `rate(...[1m])` promedia el último minuto, así que un pico de 20 s apenas mueve el valor.

**¿Por qué la prueba de memoria no usa 400 MB como dice el plan original?**
Porque la VM tiene 4 GiB: 400 MB más no alcanzan el 80 %. Se usó un porcentaje de la memoria disponible. [Dar el valor real usado en la Fase 3.]

# 4. Impresiones

Esta sección tiene dos partes:

- **4.1 Impresiones de pantalla comentadas:** capturas de la instalación, del dashboard y de las pruebas, con lo que muestra cada una.
- **4.2 Impresiones técnicas y análisis de resultados:** el consumo real de recursos, los tiempos de las alertas y lo aprendido al construir el sistema.

Las pruebas se hicieron el 14 de diciembre de 2026 en la VM de Azure, siguiendo la guía de mediciones del proyecto.

> **Sobre las horas.** Telegram, Discord y los ejes de Grafana muestran la hora del equipo desde el que se tomaron las capturas, configurado en UTC−5. Las tablas de 4.2 usan la **hora de Caracas (UTC−4)**, la misma de los registros de la VM. Por eso la alerta de CPU aparece a las 9:34 p. m. en la Figura 4.6 y a las 22:34 en la tabla de tiempos: es el mismo evento. En todas las figuras se reemplazó la IP pública de la VM por `<IP_AZURE>`.

---

## 4.1 Impresiones de pantalla comentadas

### Infraestructura en Azure

![Figura 4.1 — Resumen de la VM en Azure](figuras/4-1-azure-vm-resumen.png)

**Figura 4.1 — Máquina virtual `vm-monitoreo-cloud` en el portal de Azure.**
- **Ubicación:** suscripción *Azure for Students*, grupo de recursos `rg-monitoreo-cloud`, región *North Central US*. La VM está en estado *Running*.
- **Configuración:** Ubuntu 24.04 en el tamaño **Standard B2als v2 (2 vCPU, 4 GiB)**, una serie económica pensada para cargas que pasan la mayor parte del tiempo en reposo.
- **Datos tapados:** la IP pública, el ID de la suscripción y la cuenta.

![Figura 4.2 — Reglas de entrada del NSG](figuras/4-2-azure-nsg.png)

**Figura 4.2 — Reglas de entrada del grupo de seguridad de red.**
- **Permitidos:** solo tres puertos, **22** (SSH), **3000** (Grafana) y **8080** (aplicación).
- **Bloqueado:** todo lo demás, por la regla por defecto `DenyAllInBound`.
- **Advertencia de Azure:** marca la regla SSH porque acepta cualquier origen. Se retoma como mejora en 5.6.

### Línea base: el sistema en reposo

![Figura 4.3 — Dashboard de Grafana en reposo](figuras/4-3-grafana-reposo.png)

**Figura 4.3 — Dashboard "Monitoreo Cloud — VM Azure" con el sistema estable.**
- **Indicadores superiores:** app **ARRIBA**, **0** alertas, CPU al 1,2 %, memoria al 22 %, swap al 0 % y disco al 21,6 %. Todos en verde.
- **Gráficos:** las líneas discontinuas marcan los umbrales de las alertas (75 % para la CPU y 80 % para la memoria). A la derecha del gráfico de CPU se ve el pico de una prueba de estrés ya terminada y cómo la VM vuelve sola al reposo.
- **Configuración:** el dashboard se cargó automáticamente al iniciar Grafana y se refresca cada 10 s.

![Figura 4.4 — Targets de Prometheus](figuras/4-4-prometheus-targets.png)

**Figura 4.4 — Página *Targets* de Prometheus, consultada por túnel SSH.**
- Los cuatro jobs (`app_objetivo`, `cadvisor`, `node_exporter` y `prometheus`) están en **UP** y sin errores.
- Ningún "último scrape" pasa de 15 s, lo que confirma el intervalo de recolección configurado.

### Escenario 1: estrés de CPU

![Figura 4.5 — CPU durante el estrés](figuras/4-5-grafana-cpu-estres.png)

**Figura 4.5 — Grafana durante `stress-ng --cpu 2`.**
- La CPU llega al **100 %** y cruza la línea del 75 %.
- El indicador de alertas pasa a **1** (en rojo).
- La notificación de Telegram aparece en la esquina inferior derecha.
- La memoria no cambia: la prueba solo carga el procesador.

![Figura 4.6 — Alerta de CPU en Telegram y Discord](figuras/4-6-alerta-cpu-telegram-discord.png)

**Figura 4.6 — Alerta `HostUsoAltoCPU` en Telegram (izquierda) y Discord (derecha).**
- **Llegada:** el mismo aviso llega a los dos canales en el mismo minuto.
- **Contenido:**
  - la severidad (🟠 ADVERTENCIA);
  - qué pasa en lenguaje sencillo: la CPU al 100 % durante más de 30 s;
  - el enlace al panel.

### Escenario 2: estrés de memoria

![Figura 4.7 — Memoria durante el estrés](figuras/4-7-grafana-memoria-estres.png)

**Figura 4.7 — Grafana durante el estrés de memoria.**
- La memoria sube al **88,9 %**, por encima de la línea del 80 %.
- La VM empieza a usar swap (11,3 %): Linux mueve páginas al disco para seguir funcionando.
- La CPU también sube, al 81,3 %, porque `stress-ng` escribe en la memoria que reserva.

![Figura 4.8 — Alerta de memoria en Telegram y Discord](figuras/4-8-alerta-memoria-telegram-discord.png)

**Figura 4.8 — Alerta `HostUsoAltoMemoria` en ambos canales.** El mensaje indica que la VM usa el **90,7 %** de su memoria. Esto confirma que reservar el 85 % de la memoria disponible basta para superar el umbral en esta VM.

![Figura 4.9 — Mensajes de recuperación](figuras/4-9-resueltas-cpu-memoria.png)

**Figura 4.9 — Avisos de recuperación (✅ RESUELTA) de la CPU (arriba) y la memoria (abajo), en Telegram y Discord.**
- Llegan unos segundos después de terminar cada prueba.
- Confirman que `send_resolved: true` funciona en los dos canales: el equipo sabe no solo cuándo empieza un problema, sino también cuándo termina.

### Escenario 3: caída de la aplicación

![Figura 4.10 — Alerta de caída en Prometheus y Alertmanager](figuras/4-10-prometheus-alertmanager-caida.png)

**Figura 4.10 — `AppObjetivoCaida` disparada, vista en Prometheus (arriba) y en Alertmanager (abajo).**
- **Prometheus:** la regla está en **FIRING**; las otras tres siguen inactivas.
- **Alertmanager:** recibió la alerta, con severidad `critical`, y la asignó al receptor `telegram-y-discord`, el que envía a los dos canales a la vez.

![Figura 4.11 — Alerta de caída en ambos canales](figuras/4-11-alerta-caida-telegram-discord.png)

**Figura 4.11 — Alerta crítica (🔴) de caída en Telegram y Discord.** El mensaje explica que Prometheus no puede conectarse con la app desde hace al menos 15 s y que los usuarios no pueden abrir la página.

![Figura 4.12 — Recuperación de la app](figuras/4-12-caida-resuelta-telegram-discord.png)

**Figura 4.12 — Aviso de recuperación tras `docker compose start app-objetivo`.** En los dos canales, el mensaje de recuperación llega justo debajo de la alerta original, un minuto después.

![Figura 4.13 — Disponibilidad de la app](figuras/4-13-grafana-disponibilidad.png)

**Figura 4.13 — Panel "Disponibilidad de la app objetivo".**
- La franja es verde mientras la app responde. Cada tramo rojo es un periodo en que Prometheus no pudo leerla.
- Al terminar las pruebas, todo vuelve a verde y la memoria baja al 17,6 %.

![Figura 4.14 — Alertas inactivas al terminar](figuras/4-14-prometheus-alertas-inactivas.png)

**Figura 4.14 — Estado final en Prometheus.** Las cuatro reglas están inactivas y no hay alertas pendientes ni disparadas: el sistema volvió por sí solo a su estado normal.

### Extensión: asistente en Telegram y Discord

![Figura 4.15 — Asistente en Telegram](figuras/4-15-asistente-telegram.png)

**Figura 4.15 — El asistente responde `/estado` en Telegram.**
- **Contenido:** el estado de la app, los 4 servicios que responden, las alertas disparadas y el uso de CPU, memoria, disco y swap con barras, más el enlace al panel.
- **Funcionamiento:** usa las mismas consultas del dashboard, así que los números coinciden con los de Grafana.

![Figura 4.16 — Asistente en Discord](figuras/4-16-asistente-discord.png)

**Figura 4.16 — El mismo asistente responde `!estado` en el canal de Discord.** Es el mismo contenedor y la misma lógica: solo cambia el canal y el formato del texto.

---

## 4.2 Impresiones técnicas y análisis de resultados

### Superficie de red comprobada desde Internet

Con el stack en ejecución, se intentó abrir cada puerto de la VM desde una red externa, como lo haría cualquier persona en Internet. Se usó `curl` desde el equipo del Integrante B (14/12/2026, 22:20).

| Puerto | Servicio | Debe estar | Resultado |
| :--- | :--- | :--- | :--- |
| 3000 | Grafana | Abierto | ✅ Responde en 0,20 s (Grafana 11.1.0, base de datos `ok`) |
| 8080 | App objetivo | Abierto | ✅ Responde en 0,19–0,23 s (página y `/health`) |
| 9090 | Prometheus | Cerrado | ✅ Sin respuesta |
| 9093 | Alertmanager | Cerrado | ✅ Sin respuesta |
| 8081 | cAdvisor | Cerrado | ✅ Sin respuesta |
| 9100 | Node Exporter | Cerrado | ✅ Sin respuesta |
| 2019 | Métricas de Caddy | Cerrado | ✅ Sin respuesta |

El puerto 22 (SSH) no se probó: está abierto a propósito para administrar la VM.

**Análisis:** desde Internet solo se alcanzan el panel y la aplicación. Los servicios internos tienen dos capas de protección:
- **Prometheus, Alertmanager y cAdvisor:** solo escuchan en `127.0.0.1` dentro de la VM y, además, el NSG bloquea sus puertos.
- **Node Exporter y las métricas de Caddy:** ni siquiera se publican; solo existen dentro de la red Docker.

### Consumo de recursos

**Memoria por contenedor frente a su límite** (`docker stats`)

| Contenedor | Límite | En reposo | % del límite | Tras las pruebas | % del límite |
| :--- | ---: | ---: | ---: | ---: | ---: |
| grafana | 256 MiB | 55,3 MiB | 21,6 % | 77,6 MiB | 30,3 % |
| prometheus | 256 MiB | 35,8 MiB | 14,0 % | 48,1 MiB | 18,8 % |
| cadvisor | 128 MiB | 23,0 MiB | 18,0 % | 31,4 MiB | 24,6 % |
| alertmanager | 64 MiB | 15,2 MiB | 23,7 % | 20,9 MiB | 32,6 % |
| asistente-telegram | 48 MiB | 13,9 MiB | 29,0 % | 18,2 MiB | 38,0 % |
| app-objetivo | 32 MiB | 12,8 MiB | 39,9 % | 18,6 MiB | 58,0 % |
| node-exporter | 64 MiB | 8,0 MiB | 12,5 % | 15,2 MiB | 23,7 % |
| **Total del stack** | **848 MiB** | **164,0 MiB** | **19,3 %** | **230,0 MiB** | **27,1 %** |

**Estado de la VM**

| Dato | En reposo | Durante las pruebas |
| :--- | :--- | :--- |
| Memoria usada por toda la VM | 863 MiB de 3.906 MiB (22 %) | Pico de 88,9–90,7 % con el estrés de memoria |
| Swap usada | 0 de 2 GiB | 11–12 % durante y después del estrés de memoria |
| Disco raíz | 6,1 GB de 29 GB (22 %) | Sin cambios |
| Carga promedio (1 min) | 0,28 | — |

**Análisis**
- **El stack cabe con mucho margen.** En reposo usa 164 MiB, menos de una quinta parte de su presupuesto de 848 MiB. Después de las tres pruebas sube a 230 MiB (27 %). Ningún contenedor se acercó a su límite, así que Docker no tuvo que detener ninguno.
- **Grafana y Prometheus son los que más consumen,** como se esperaba: uno sirve la interfaz web y el otro guarda las series de tiempo. Tras las pruebas crecen porque Grafana atendió más consultas y Prometheus acumuló más datos.
- **La app objetivo es la más ajustada en proporción** (58 % de su límite tras las pruebas), aunque en valor absoluto es pequeña. Si la app recibiera tráfico real, sería el primer límite a revisar.
- **El monitoreo es una fracción pequeña de la VM.** De los 863 MiB que usa la VM en reposo, el stack ocupa 164; el resto es el sistema operativo, Docker y los agentes de Azure. Quedan más de 3 GiB libres.
- **El swap cumplió su función.** Con el estrés de memoria la VM llegó al 90 % y empezó a usar swap, y los siete contenedores siguieron en ejecución dentro de sus límites.

### Tiempos de detección y notificación

Tomados de la línea de tiempo registrada en la VM (una lectura cada ~15 s), del registro de Alertmanager y de la hora de los mensajes. Todas las horas son de Caracas.

| Escenario | Cruza el umbral (*pending*) | Se dispara (*firing*) | Aviso en Telegram y Discord | Aviso de recuperación |
| :--- | :--- | :--- | :--- | :--- |
| CPU > 75 % | 22:33:47 | 22:34:17 | 22:34 | 22:35 |
| Memoria > 80 % | 22:37:00 *(se reinició)* y 22:37:31 | 22:38:01 | 22:38 | 22:39 |
| Caída de la app | ~23:23:05 *(15 s antes del disparo)* | 23:23:20 | 23:23 | 23:24 |

| Notificaciones (registro de Alertmanager) | Telegram | Discord |
| :--- | ---: | ---: |
| Enviadas | 6 | 6 |
| Fallidas | 0 | 0 |

**Análisis**
- **Las alertas respetan exactamente su `for`.** La CPU y la memoria pasaron de *pending* a *firing* en 30 s, y la caída en 15 s, tal como dicen las reglas.
- **El aviso llega casi de inmediato.** En los tres casos, el mensaje llegó en el mismo minuto en que se disparó la alerta, lo que coincide con la espera de agrupación de Alertmanager (`group_wait` de 10 s).
- **El `for` evita falsas alarmas.** Durante el estrés de memoria, el uso osciló alrededor del 80 %. La alerta entró en *pending* a las 22:37:00, bajó del umbral a los 16 s y su cuenta se reinició; solo se disparó cuando el uso se mantuvo alto 30 s seguidos. Lo mismo pasó con la CPU durante esa prueba: entró en *pending* a las 22:38:17, pero bajó antes de 30 s y no generó aviso.
- **Los dos canales son igual de confiables.** Se enviaron 6 notificaciones a cada uno: alerta y recuperación de los tres escenarios. Ninguna falló.
- **Límite de la medición:** los mensajes de chat solo muestran horas y minutos, y la hora exacta en que se detuvo la app no quedó registrada. Por eso no se puede dar el tiempo total desde la falla hasta el mensaje con precisión de segundos. El rango teórico calculado en 3.3 (25 a 55 s para la caída) es coherente con lo observado: disparo a los 15 s de detectar la falla y aviso dentro del mismo minuto.

### Lecciones técnicas del proceso

1. **Alertmanager no lee variables de entorno.** Su configuración no admite `${VARIABLE}` y su imagen no trae `envsubst`. Para no escribir secretos en el repositorio, la configuración se guarda como plantilla y se genera en la VM al desplegar. El archivo generado está excluido de Git.
2. **El tipo de dato importa en YAML.** Telegram exige que `chat_id` sea un número. Si la plantilla lo pone entre comillas, Alertmanager lo lee como texto y no arranca. Por eso va sin comillas.
3. **La duración de una prueba tiene que superar el tiempo de detección.** Con los valores iniciales del script de pruebas, las alertas casi no llegaban a dispararse:
   - una caída de 25 s era más corta que el peor caso de detección;
   - reservar 400 MB no alcanzaba el 80 % en una VM de 4 GiB.

   Se ajustaron a 60 s de caída, 120 s de carga y el 85 % de la memoria disponible. Con esos valores, las tres alertas se dispararon y se resolvieron (4.1).
4. **El aislamiento de contenedores cambia lo que se mide.** Node Exporter corre dentro de la red Docker, así que el panel de red muestra la interfaz del contenedor y no la de la VM completa. Medir la VM entera exigiría publicar el puerto 9100, lo que va contra la política de puertos. Se dejó como limitación conocida.
5. **Los secretos también se filtran fuera del código.** El repositorio está protegido (`.gitignore`, revisión en la CI y bloqueo de `.env` para los agentes de IA), pero el token del bot y el webhook de Discord llegaron a circular en capturas por mensajería. El canal de Discord se migró a un servidor nuevo, con su propio webhook y bot. La protección tiene que cubrir también cómo se comunica el equipo, no solo el código.
6. **Las horas deben tener una referencia común.** La VM registraba hora de Caracas y el equipo que tomó las capturas estaba en UTC−5. Sin aclararlo, parecería que las alertas llegaron una hora tarde. En un equipo real conviene usar UTC o una sola zona horaria en todos los registros.

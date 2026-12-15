# 6. Demo funcional

## 6.1 Guion de 5 minutos

> **Propuesta del Integrante B para que el Integrante A la ajuste.** Los tiempos de espera de cada alerta salen de la configuración (sección 3.3), no de una medición. Se corrigen con los tiempos reales de la Fase 3 (sección 4.2). [PENDIENTE: validación de A tras el ensayo]

### Reparto de roles

| | Integrante A | Integrante B |
| :--- | :--- | :--- |
| Pantalla | Terminal SSH en la VM de Azure | Navegador con Grafana proyectado, Telegram y Discord abiertos |
| Hace | Lanza las pruebas y reinicia servicios | Narra, señala los paneles y muestra los mensajes que llegan |

### Antes de empezar (preparación, fuera de los 5 minutos)

- **A:** el stack está arriba (`docker compose ps`: todos los servicios *Up*) y no hay alertas activas.
- **A:** tiene dos pestañas de terminal listas:
  - una con `bash scripts/run-stress-test.sh cpu` escrito sin ejecutar;
  - otra con `docker compose stop app-objetivo` escrito sin ejecutar.
- **B:** tiene abierto el dashboard **"Monitoreo Cloud — VM Azure"**, con rango de 15 minutos y refresco cada 10 s.
- **B:** tiene Telegram y Discord visibles en la misma pantalla (ventanas lado a lado).
- **Ambos:** los mensajes de prueba anteriores están borrados o fuera de la vista, para que se note claramente cada mensaje nuevo.

### Guion

| Tiempo | Quién | Qué se hace | Qué se dice (idea) |
| :--- | :--- | :--- | :--- |
| 0:00 – 0:30 | B | Muestra el diagrama de arquitectura (figura 3.1) | «Todo corre en una VM de Azure: seis contenedores con versión fija y límite de memoria. Desde afuera solo se ven Grafana y la app; Prometheus y Alertmanager solo se alcanzan por túnel SSH.» |
| 0:30 – 1:15 | B | Recorre el dashboard en reposo: app ARRIBA, 0 alertas, CPU y memoria bajas, memoria por contenedor | «Prometheus consulta cada 15 s a cuatro fuentes. El dashboard se cargó solo al arrancar Grafana, porque está definido como código en el repositorio.» |
| 1:15 | A | Ejecuta `bash scripts/run-stress-test.sh cpu` (dura 120 s) | «Simulamos una sobrecarga: `stress-ng` ocupa los 2 núcleos.» |
| 1:15 – 1:45 | B | Señala cómo sube la CPU hasta cruzar la línea discontinua del 75 % | «La línea discontinua es el umbral de la alerta. La regla exige 30 s seguidos por encima para no avisar por un pico.» |
| 1:45 | A | Ejecuta `docker compose stop app-objetivo` | «Mientras tanto, se cae la aplicación.» |
| 1:45 – 2:45 | B | Muestra el panel de la app en CAÍDA y espera los mensajes: primero `AppObjetivoCaida` (crítica 🔴), luego `HostUsoAltoCPU` (advertencia 🟠), cada uno en Telegram y en Discord a la vez | «Un solo receptor en Alertmanager envía a los dos canales al mismo tiempo. El mensaje dice qué pasó y trae el enlace al panel.» |
| 2:45 | A | Ejecuta `docker compose start app-objetivo` | «Recuperamos el servicio.» |
| 2:45 – 3:45 | B | Muestra que llegan los mensajes ✅ RESUELTA, primero de la app y luego de la CPU, cuando termina el estrés | «Con `send_resolved` el equipo también sabe cuándo puede dejar de preocuparse.» |
| 3:45 – 4:30 | B | Extensión del proyecto: escribe `/estado` en el grupo y muestra la respuesta; luego `/idioma en` y `/status` | «Además de avisar, el sistema responde. Y los mensajes pueden ir en español o en inglés.» [PENDIENTE: solo si se aprueba el issue #11; si no, mostrar una alerta en inglés (figura de la sección 4)] |
| 4:30 – 5:00 | A | Cierre: resume las pruebas y muestra la memoria por contenedor tras las pruebas | «Tres escenarios detectados y notificados por dos canales, con todo el stack dentro de su presupuesto de memoria.» |

> La prueba de memoria (`HostUsoAltoMemoria`) **no entra en vivo** por tiempo: dura igual que la de CPU y ocuparía otro minuto y medio. Se muestra con la captura de la Fase 3 (figura 4.10) si el profesor la pide.

### Por qué se solapan la CPU y la caída

Cada alerta tarda en llegar porque se suman varias esperas (sección 3.3):

- **Caída de la app:** el scrape, la evaluación de la regla, el `for` de 15 s y el `group_wait` de 10 s. Teóricamente son entre 25 y 55 s.
- **CPU:** a eso se suma el tiempo que el promedio de 1 minuto (`rate[1m]`) tarda en pasar del 75 %, más el `for` de 30 s. Eso es más de un minuto.

Hechas una después de otra no caben en 5 minutos. Si se lanzan casi juntas, las dos esperas ocurren a la vez, y los mensajes llegan en orden de severidad: primero la caída crítica y después la CPU.

### Plan B (si algo falla en vivo)

| Problema | Qué hacer |
| :--- | :--- |
| No carga Grafana o se cae la conexión | Mostrar las capturas de la sección 4 (figuras 4.4 a 4.15) en el informe impreso o en el portátil |
| La alerta tarda más de lo esperado | Seguir con la narración y volver a mirar los canales: la alerta llega sola. A puede mostrar `http://127.0.0.1:9090/alerts` por el túnel SSH para enseñar que está en *Pending* |
| Llega a Telegram pero no a Discord (o al revés) | Mostrar el canal que sí llegó. A revisa `docker compose logs alertmanager` después de la demo |
| La VM está apagada | Encenderla desde Azure Portal al menos 10 minutos antes y verificar con `docker compose ps` |

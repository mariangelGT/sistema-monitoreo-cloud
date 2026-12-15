# 1. Preliminares

## 1.1 Portada

<div align="center">

**Universidad Católica Andrés Bello**

Facultad de Ingeniería
Escuela de Ingeniería Informática

**Computación en la Nube**
Sección 001 · NRC 15660

---

# Instalación, configuración y validación de un sistema de monitoreo y alerta temprana en la nube

*Microsoft Azure · Docker · Prometheus · Grafana · Alertmanager*

---

**Integrantes**
David Crespo
Mariangel Goncalves

**Profesor**
Jhoberth Bravo

Caracas, 15 de diciembre de 2026

</div>

---

## 1.2 Índice

1. Preliminares: portada, índice e introducción
2. Objetivos: general y específicos
3. Diagramas: arquitectura, flujo de métricas y pipeline de alertas
4. Impresiones: capturas comentadas y análisis de resultados
5. Conclusiones: una por objetivo, conclusión general y mejoras futuras
6. Demo funcional: guion de 5 minutos y configuraciones clave

## 1.3 Introducción

Un servicio en la nube puede fallar sin que nadie lo note hasta que un usuario se queja. El **monitoreo** evita eso: mide de forma continua el estado de la infraestructura y de las aplicaciones, lo muestra en paneles y avisa cuando algo cruza un umbral.

En este proyecto montamos esa cadena completa sobre una VM **Ubuntu Server 24.04** en **Microsoft Azure**, con todos los servicios en contenedores Docker de versión fija:

- **Prometheus** recoge las métricas (modelo *pull*) y evalúa las reglas de alerta.
- **Node Exporter** y **cAdvisor** exponen el estado de la VM y de los contenedores.
- **Grafana** muestra todo en un dashboard.
- **Alertmanager** envía cada alerta a **Telegram y Discord** al mismo tiempo, y también el aviso cuando el problema se resuelve.

Como carga a vigilar usamos una pequeña aplicación web (Caddy). Para validar el sistema provocamos tres fallas controladas: la caída de la app, una carga alta de CPU y una carga alta de memoria.

# 2. Objetivos

## 2.1 Objetivo general

Instalar, configurar y validar en Microsoft Azure un sistema de monitoreo y alerta temprana basado en Docker, Prometheus, Grafana y Alertmanager, capaz de detectar fallas y sobrecargas de una VM y de su aplicación web, y de notificarlas por Telegram y Discord.

## 2.2 Objetivos específicos

| # | Objetivo | Cómo se comprueba |
| :- | :--- | :--- |
| **OE1** | **Desplegar la infraestructura** en una VM de Azure con los 7 contenedores del stack. | Los 7 contenedores activos, consumo **≤ 848 MB** y solo los puertos **22, 3000 y 8080** abiertos. |
| **OE2** | **Recolectar métricas** de la VM, los contenedores y la app. | Los **4 targets** de Prometheus en estado `up = 1`, cada **15 s**. |
| **OE3** | **Visualizar el estado** en un dashboard de Grafana. | El dashboard se carga solo al arrancar y se refresca cada **10 s**. |
| **OE4** | **Detectar y notificar** tres fallas en dos canales. | Caída de la app, CPU **> 75 %** y memoria **> 80 %** llegan a **Telegram y Discord**, igual que su recuperación. |

# 3. Diagramas

## 3.1 Arquitectura de la solución en Azure

![Arquitectura de la solución en Azure](diagramas/3-1-arquitectura-azure.png){page=portrait}

- **Superficie mínima:** desde Internet solo se alcanzan Grafana (3000) y la app (8080). Prometheus, Alertmanager y cAdvisor escuchan solo en `127.0.0.1` y se consultan por túnel SSH.
- **Presupuesto de memoria:** la suma de los límites es **848 MB**.
- **Secretos fuera del repositorio:** los tokens viven solo en el `.env` de la VM.

## 3.2 Flujo Pull de métricas

Prometheus **pide** las métricas cada 15 s a cuatro fuentes: él mismo, Node Exporter, cAdvisor y la app. Grafana no habla con los exporters; consulta a Prometheus con PromQL.

![Flujo Pull de métricas](diagramas/3-2-flujo-pull.png){page=portrait}

## 3.3 Pipeline dual de alertas

Cuando una regla se cumple, la alerta queda **pendiente**. Si sigue cumpliéndose durante el tiempo `for`, pasa a **disparada** y Prometheus la envía a Alertmanager, que la reparte a los dos canales.

![Pipeline dual de alertas](diagramas/3-3b-pipeline-dual.png){page=portrait}

| Alerta | Condición | `for` | Cómo se provoca |
| :--- | :--- | :--- | :--- |
| `AppObjetivoCaida` (crítica) | `up{job="app_objetivo"} == 0` | 15 s | Detener la app |
| `HostUsoAltoCPU` | CPU de la VM > 75 % | 30 s | `stress-ng` sobre la CPU |
| `HostUsoAltoMemoria` | Memoria de la VM > 80 % | 30 s | `stress-ng` sobre la memoria |

Además agregamos dos extensiones:

- **Alerta predictiva de disco:** avisa si, al ritmo de la última hora, el disco se llenaría en menos de 6 horas.
- **Asistente de monitoreo:** un séptimo contenedor responde en Telegram y Discord comandos como `/estado`, `/alertas` o `/silenciar`. No abre puertos, solo hace conexiones salientes.

# 4. Impresiones

Las pruebas se hicieron el 14 de diciembre de 2026. Las capturas muestran la hora del equipo que las tomó (UTC−5), y las tablas usan la hora de la VM (Caracas, UTC−4). En todas las figuras la IP pública se reemplazó por `<IP_AZURE>`.

## 4.1 Impresiones de pantalla comentadas

![Figura 4.1 — Reglas de entrada del NSG](figuras/4-2-azure-nsg.png)

**Figura 4.1 — Firewall de la VM en Azure.** Solo están permitidos los puertos 22 (SSH), 3000 (Grafana) y 8080 (app). Todo lo demás lo bloquea la regla por defecto.

![Figura 4.2 — Dashboard de Grafana en reposo](figuras/4-3-grafana-reposo.png)

**Figura 4.2 — Dashboard en reposo.** App ARRIBA, 0 alertas, CPU 1,2 %, memoria 22 %. Las líneas discontinuas son los umbrales de las alertas.

![Figura 4.3 — Targets de Prometheus](figuras/4-4-prometheus-targets.png)

**Figura 4.3 — Targets de Prometheus.** Las 4 fuentes están en UP y sin errores.

![Figura 4.4 — CPU durante el estrés](figuras/4-5-grafana-cpu-estres.png)

**Figura 4.4 — Prueba de CPU.** La CPU llega al 100 % y cruza la línea del 75 %; el contador de alertas pasa a 1.

![Figura 4.5 — Alerta de CPU en Telegram y Discord](figuras/4-6-alerta-cpu-telegram-discord.png)

**Figura 4.5 — Alerta de CPU en Telegram (izquierda) y Discord (derecha).** Llega a los dos canales en el mismo minuto, con un texto claro y el enlace al panel.

![Figura 4.6 — Alerta de memoria en Telegram y Discord](figuras/4-8-alerta-memoria-telegram-discord.png)

**Figura 4.6 — Alerta de memoria.** La VM llegó al 90,7 % de uso de memoria, por encima del umbral del 80 %.

![Figura 4.7 — Caída y recuperación de la app](figuras/4-12-caida-resuelta-telegram-discord.png)

**Figura 4.7 — Caída de la app y su recuperación.** Primero llega la alerta crítica 🔴 y, al levantar la app, el aviso ✅ RESUELTA en ambos canales.

![Figura 4.8 — Asistente en Telegram](figuras/4-15-asistente-telegram.png)

**Figura 4.8 — Asistente respondiendo `/estado`.** Muestra el estado de la app y el uso de CPU, memoria, disco y swap con las mismas consultas del dashboard.

## 4.2 Impresiones técnicas y análisis de resultados

**Consumo de recursos (`docker stats`)**

| | En reposo | Tras las pruebas |
| :--- | :--- | :--- |
| Memoria del stack (límite 848 MiB) | 164,0 MiB (19,3 %) | 230,0 MiB (27,1 %) |
| Contenedor que más consume | Grafana: 55,3 MiB | Grafana: 77,6 MiB |
| Memoria usada por toda la VM | 863 de 3.906 MiB (22 %) | Pico de 88,9–90,7 % en la prueba de memoria |
| Swap | 0 de 2 GiB | 11–12 % durante la prueba de memoria |

**Tiempos de detección (hora de Caracas)**

| Escenario | Se dispara | Aviso en Telegram y Discord | Aviso de recuperación |
| :--- | :--- | :--- | :--- |
| CPU > 75 % | 22:34:17 | 22:34 | 22:35 |
| Memoria > 80 % | 22:38:01 | 22:38 | 22:39 |
| Caída de la app | 23:23:20 | 23:23 | 23:24 |

Alertmanager registró **6 notificaciones enviadas por canal y 0 fallidas**. Desde Internet solo respondieron los puertos 3000 y 8080; los otros cinco quedaron cerrados.

**Análisis**

- **El stack cabe con mucho margen:** usa menos de un tercio de su presupuesto, y ningún contenedor se acercó a su límite.
- **Las alertas cumplen su `for`:** la CPU y la memoria pasaron de pendiente a disparada en 30 s, y la caída en 15 s. El mensaje llegó en el mismo minuto.
- **El `for` evita falsas alarmas:** en la prueba de memoria el uso bajó del umbral unos segundos y la cuenta se reinició, así que no se avisó por un pico.

**Lecciones aprendidas**

1. **Medir antes de alertar y calibrar los umbrales.** Una alerta útil equilibra rapidez con estabilidad: el tiempo de espera (`for`) y la duración de las pruebas deben calibrarse para evitar falsas alarmas ante picos breves.
2. **La seguridad se diseña desde la arquitectura.** Separar credenciales del código (`.env` fuera de Git) y exponer únicamente los puertos estrictamente necesarios en el firewall reduce la superficie de exposición desde el primer día.
3. **Sincronizar referencias entre entornos.** Trabajar con una zona horaria consistente entre el servidor y los equipos locales evita confusiones al correlacionar eventos, registros y capturas.

# 5. Conclusiones

| Objetivo | Resultado |
| :--- | :--- |
| OE1: Desplegar la infraestructura | ✅ Cumplido |
| OE2: Recolectar métricas | ✅ Cumplido |
| OE3: Visualizar el estado | ✅ Cumplido |
| OE4: Detectar y notificar | ✅ Cumplido |

## 5.1 OE1: Despliegue de la infraestructura

Los 7 contenedores corrieron en una VM B2als v2 (2 vCPU, 4 GiB) usando 164 MiB en reposo, el 19 % del presupuesto, y desde Internet solo respondieron Grafana y la app. Un sistema de monitoreo completo puede operar en una VM pequeña si cada servicio tiene versión fija y límite de memoria.

## 5.2 OE2: Recolección de métricas

Los 4 targets estuvieron en UP y sin errores, con lecturas cada 15 s. El modelo *pull* da algo muy útil: si un servicio deja de responder, Prometheus lo nota solo (`up = 0`). En eso se basa la alerta de caída.

## 5.3 OE3: Visualización

El dashboard apareció al iniciar Grafana sin configurarlo a mano, se refrescó cada 10 s y mostró en vivo cada prueba. Al estar definido como código, si se recrea la VM, el panel vuelve igual.

## 5.4 OE4: Detección y notificación dual

Los tres escenarios generaron su alerta y su recuperación en Telegram y en Discord, sin fallas de envío. Tener dos canales independientes hace que el aviso llegue aunque uno de ellos falle.

## 5.5 Conclusión general

Logramos un sistema de monitoreo y alerta temprana que funciona por completo en la nube, detecta fallas en segundos y avisa por dos canales. Para acercar la solución a un entorno de operación real y facilitar su gestión diaria, se incorporaron además un asistente interactivo en Telegram y Discord, mensajes en español e inglés, una alerta predictiva de disco y validaciones automáticas en cada cambio del repositorio. Todo se diseñó buscando que fuera muy amigable y fácil de entender para cualquier usuario que lo utilice, con mensajes en lenguaje claro, indicadores visuales intuitivos en el dashboard y comandos simples como `/estado` o `/ayuda`.

La lección principal es que monitorear no es solo instalar herramientas: hay que decidir cuánto debe durar un problema para avisar, qué se expone a Internet y cómo se protegen los secretos.

En el plano profesional, esta experiencia refleja directamente el trabajo real en áreas como DevOps, SRE e ingeniería *cloud*, donde la observabilidad y la respuesta temprana permiten sostener acuerdos de nivel de servicio (SLA) y tomar decisiones basadas en métricas reales. Como futuros ingenieros informáticos, nos deja el hábito de diseñar sistemas no solo funcionales, sino operables, seguros y mantenibles en producción.

## 5.6 Escalabilidad y mejoras futuras

- **Seguridad:** limitar SSH a IPs conocidas, servir Grafana por HTTPS y guardar los secretos en Azure Key Vault.
- **Más servidores:** descubrir las VMs automáticamente con `azure_sd_configs`. Las reglas ya funcionan por instancia.
- **Disponibilidad:** hoy, si la VM cae, el monitoreo cae con ella. Réplicas de Prometheus y Alertmanager, más una prueba desde otra región, resolverían esa limitación.
- **Automatización:** crear la infraestructura con Terraform o Bicep y desplegar automáticamente al fusionar cambios.

# 6. Demo funcional

## 6.1 Guion de 5 minutos

| Tiempo | Quién | Qué se hace |
| :--- | :--- | :--- |
| 0:00 – 0:30 | B | Presenta la arquitectura (diagrama 3.1). |
| 0:30 – 1:15 | B | Recorre el dashboard en reposo. |
| 1:15 – 1:45 | A | Lanza la prueba de CPU (`run-stress-test.sh cpu`); B muestra cómo sube la CPU hasta cruzar el 75 %. |
| 1:45 – 2:45 | A | Detiene la app (`docker compose stop app-objetivo`); B muestra las alertas de caída y de CPU llegando a Telegram y Discord. |
| 2:45 – 3:45 | A | Levanta la app; B muestra los avisos ✅ RESUELTA. |
| 3:45 – 4:30 | B | Usa el asistente: `/estado` e `/idioma en`. |
| 4:30 – 5:00 | A | Cierre: resultados y memoria por contenedor. |

Si algo falla en vivo, se muestran las capturas de la sección 4.

## 6.2 Configuraciones clave

Todas las configuraciones están en el repositorio del proyecto. Las más importantes son:

| Archivo | Qué define |
| :--- | :--- |
| `docker-compose.yml` | Los 7 servicios, con imagen fija, límite de memoria y puertos. |
| `prometheus/prometheus.yml` | Recolección cada 15 s de los 4 targets. |
| `prometheus/alert_rules.yml` | Las reglas de alerta y sus textos en español e inglés. |
| `alertmanager/alertmanager.yml.tmpl` | Un receptor que envía a Telegram y Discord con `send_resolved: true`. |
| `grafana/provisioning/` y `grafana/dashboards/` | El datasource y el dashboard cargados automáticamente. |

**Regla de alerta de caída (`alert_rules.yml`):**

```yaml
- alert: AppObjetivoCaida
  expr: up{job="app_objetivo"} == 0
  for: 15s
  labels:
    severity: critical
```

**Receptor dual (`alertmanager.yml.tmpl`):**

```yaml
receivers:
  - name: "telegram-y-discord"
    telegram_configs:
      - bot_token: "${TELEGRAM_BOT_TOKEN}"
        chat_id: ${TELEGRAM_CHAT_ID}
        send_resolved: true
    discord_configs:
      - webhook_url: "${DISCORD_WEBHOOK_URL}"
        send_resolved: true
```

Los valores `${...}` se completan en la VM a partir del `.env`, que nunca se sube al repositorio.

# 3. Diagramas

Los diagramas reflejan la configuración del repositorio (`AGENTS.md`, `prometheus/`, `alertmanager/`, `grafana/`) y los datos de la VM visibles en las capturas de `docs/evidencias/`. La IP pública no se incluye porque cambia si la VM se desasigna; se escribe `<IP_AZURE>`.

> Los diagramas se validaron contra la VM desplegada en la Fase 3: los 7 contenedores, los puertos y los flujos coinciden con lo observado en la sección 4.

---

## 3.1 Arquitectura de la solución en Azure

```mermaid page=portrait
flowchart TB
    subgraph Local["Equipos locales (Local-Light): sin Docker ni VMs"]
        A["Integrante A<br/>Dell Inspiron 15 + Antigravity<br/>Terminal SSH"]
        B["Integrante B<br/>HP EliteBook i5 + Claude Code<br/>Navegador web"]
    end

    subgraph Azure["Microsoft Azure · Azure for Students · North Central US · rg-monitoreo-cloud"]
        NSG["NSG vm-monitoreo-cloud-nsg<br/>Entrada permitida: 22 SSH · 3000 Grafana · 8080 App<br/>Resto: DenyAllInBound"]

        subgraph VM["VM vm-monitoreo-cloud · Ubuntu Server 24.04 LTS · Standard B2als v2 (2 vCPU, 4 GiB) · Swap 2 GB"]
            subgraph Net["Red Docker monitoring-net (bridge)"]
                APP["app-objetivo<br/>caddy:2.8-alpine · 32 MB<br/>0.0.0.0:8080 → :80<br/>métricas :2019 (interno)"]
                NE["node-exporter<br/>prom/node-exporter:v1.8.1 · 64 MB<br/>:9100 (interno)"]
                CAD["cadvisor<br/>gcr.io/cadvisor/cadvisor:v0.49.1 · 128 MB<br/>127.0.0.1:8081 → :8080"]
                PROM["prometheus<br/>prom/prometheus:v2.53.0 · 256 MB<br/>127.0.0.1:9090"]
                AM["alertmanager<br/>prom/alertmanager:v0.27.0 · 64 MB<br/>127.0.0.1:9093"]
                GRAF["grafana<br/>grafana/grafana:11.1.0 · 256 MB<br/>0.0.0.0:3000"]
                ASIS["asistente-telegram<br/>python:3.12.8-alpine3.21 · 48 MB<br/>sin puertos"]
            end
        end
    end

    subgraph Canales["Canales de notificación"]
        TG["Telegram Bot"]
        DC["Discord<br/>(webhook + bot)"]
    end

    A -->|"SSH :22 + túneles a :9090 y :9093"| NSG
    B -->|"HTTP :3000 (Grafana) y :8080 (App)"| NSG
    NSG --> GRAF
    NSG --> APP
    PROM -->|"scrape 15 s"| NE
    PROM -->|"scrape 15 s"| CAD
    PROM -->|"scrape 15 s"| APP
    PROM -->|"alertas"| AM
    GRAF -->|"consultas PromQL"| PROM
    AM -->|"firing + resolved"| TG
    AM -->|"firing + resolved"| DC
    ASIS -->|"consultas PromQL"| PROM
    ASIS -->|"crea silencios"| AM
    ASIS -->|"long polling saliente"| TG
    ASIS -->|"API REST saliente"| DC
```

**Lectura del diagrama**

- **Dos niveles de exposición.** Solo Grafana (3000) y la aplicación (8080) quedan publicados en todas las interfaces de la VM y permitidos por el NSG. Prometheus (9090), Alertmanager (9093) y cAdvisor (8081) se publican únicamente en `127.0.0.1`, y Node Exporter (9100) no se publica: el Integrante A los consulta por túnel SSH y el resto del tráfico ocurre dentro de la red Docker.
- **Presupuesto de memoria.** La suma de los límites `mem_limit` es **848 MB**: 800 MB del monitoreo (256 + 256 + 128 + 64 + 64 + 32) más 48 MB del asistente. En reposo el stack usó 164 MiB, el 19 % de ese presupuesto (sección 4.2).
- **Secretos fuera del repositorio.** El token de Telegram, el chat ID y la URL del webhook de Discord viven solo en el archivo `.env` de la VM; la configuración de Alertmanager se genera desde una plantilla con `envsubst` al desplegar.

---

## 3.2 Flujo Pull de métricas

Prometheus no recibe métricas: las **solicita** cada 15 s a cada target por HTTP, dentro de la red `monitoring-net`, y las guarda en su base de datos de series de tiempo (TSDB). Grafana no habla con los exporters: consulta a Prometheus con PromQL.

```mermaid page=portrait
sequenceDiagram
    autonumber
    participant P as Prometheus<br/>(TSDB)
    participant NE as node-exporter:9100
    participant C as cadvisor:8080
    participant APP as app-objetivo:2019
    participant G as Grafana
    actor U as Usuario (navegador)

    loop Cada 15 s (scrape_interval)
        P->>NE: GET /metrics
        NE-->>P: CPU, memoria, swap, disco, red del host
        P->>C: GET /metrics
        C-->>P: CPU y memoria por contenedor
        P->>APP: GET /metrics
        APP-->>P: métricas de Caddy
        Note over P: Por cada target guarda up = 1 si respondió<br/>o up = 0 si falló
    end

    loop Cada 15 s (evaluation_interval)
        Note over P: Evalúa las reglas de alert_rules.yml
    end

    loop Cada 10 s (refresco del dashboard)
        U->>G: Abre http://IP_AZURE:3000
        G->>P: Consultas PromQL (datasource uid prometheus)
        P-->>G: Series de tiempo
        G-->>U: Paneles actualizados
    end
```

| Job (`job_name`) | Target | Qué aporta |
| :--- | :--- | :--- |
| `prometheus` | `prometheus:9090` | Métricas propias de Prometheus |
| `node_exporter` | `node-exporter:9100` | Estado del sistema operativo de la VM |
| `cadvisor` | `cadvisor:8080` | Consumo de recursos de cada contenedor |
| `app_objetivo` | `app-objetivo:2019` | Métricas nativas de Caddy y disponibilidad de la app |

---

## 3.3 Pipeline dual de alertas (Telegram + Discord)

Una alerta pasa por tres estados en Prometheus. Solo cuando llega a **firing** se envía a Alertmanager, que la entrega al mismo tiempo a los dos canales. Cuando la condición desaparece, Alertmanager envía el aviso **resolved** a ambos (`send_resolved: true`).

```mermaid page=portrait
stateDiagram-v2
    direction LR
    [*] --> Inactiva
    Inactiva --> Pendiente: la expresión PromQL se cumple
    Pendiente --> Inactiva: deja de cumplirse antes del for
    Pendiente --> Disparada: se cumple durante todo el for (15 s o 30 s)
    Disparada --> Resuelta: la expresión deja de cumplirse
    Resuelta --> Inactiva
```

```mermaid page=portrait
flowchart LR
    R["Prometheus<br/>regla en estado firing"] --> AM["Alertmanager<br/>agrupa por alertname e instance<br/>espera group_wait 10 s"]
    AM --> RCV{"Receiver único<br/>telegram-y-discord"}
    RCV -->|"telegram_configs<br/>send_resolved: true"| TG["Telegram<br/>mensaje al chat del grupo"]
    RCV -->|"discord_configs<br/>send_resolved: true"| DC["Discord<br/>mensaje en el canal"]
```

### Reglas de alerta y escenarios de prueba

| Alerta | Severidad | Condición (PromQL) | `for` | Cómo se provoca |
| :--- | :--- | :--- | :--- | :--- |
| `AppObjetivoCaida` | critical | `up{job="app_objetivo"} == 0` | 15 s | Detener la app |
| `HostUsoAltoCPU` | warning | `100 - (avg by(instance) (rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100) > 75` | 30 s | Carga de CPU con `stress-ng` |
| `HostUsoAltoMemoria` | warning | `(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100 > 80` | 30 s | Carga de memoria con `stress-ng` |
| `HostDiscoLlenoPronto` *(extensión)* | warning | `predict_linear(node_filesystem_avail_bytes{mountpoint="/"}[1h], 6 * 3600) < 0` | 10 min | No se provoca |

La cuarta alerta es **predictiva**: avisa cuando, al ritmo de la última hora, el disco se llenaría en menos de 6 horas, es decir, antes de que ocurra el problema. Por eso no se prueba en la demo.

**Mensajes que se entienden.** Las notificaciones no muestran las etiquetas internas de Prometheus. Usan una plantilla propia (`alertmanager/templates/notificaciones.tmpl`) que arma un mensaje corto:

- un ícono según la gravedad (🔴 crítica, 🟠 advertencia);
- qué pasa y qué revisar, en lenguaje sencillo;
- un aviso ✅ cuando se resuelve;
- un enlace directo al panel de Grafana.

El mismo mensaje existe en **español e inglés**. El idioma se elige con una sola variable (`ALERT_LANG`) y no hay que cambiar ninguna regla.

> **Nota sobre la prueba de memoria:** la VM tiene 4 GiB de RAM, así que reservar 400 MB (el valor del plan original) no alcanza el 80 %. Por eso `run-stress-test.sh` usa por defecto `STRESS_VM_BYTES=85%`: el 85 % de la memoria disponible en ese momento, sin importar el tamaño de la VM. En la Fase 3, con ese valor la memoria llegó al 88,9–90,7 % y la alerta se disparó (Figuras 4.7 y 4.8).

### Tiempo de detección esperado (teórico)

Para `AppObjetivoCaida`, el tiempo entre la caída y la notificación depende de cuatro esperas configuradas:

| Etapa | Espera máxima |
| :--- | :--- |
| Próximo scrape detecta `up = 0` | 15 s (`scrape_interval`) |
| Próxima evaluación de reglas → *pendiente* | 15 s (`evaluation_interval`) |
| Duración mínima en *pendiente* → *disparada* | 15 s (`for`) |
| Agrupación en Alertmanager antes de enviar | 10 s (`group_wait`) |

Esto da un rango teórico aproximado de **25 a 55 s** desde la caída hasta el mensaje en Telegram y Discord. Es una cota derivada de la configuración, no una medición: en la prueba real, la alerta se disparó 15 s después de detectar la falla y el aviso llegó en el mismo minuto (sección 4.2).

En las alertas de CPU y memoria el tiempo depende además de cuánto tarda la carga en superar el umbral; en CPU, la expresión promedia la tasa del último minuto (`rate(...[1m])`), lo que suaviza los picos y retrasa un poco el cruce.

---

## 3.4 Asistente de monitoreo en Telegram y Discord (ChatOps)

Es la extensión del proyecto. El grupo de Telegram y el canal de Discord, además de **recibir** alertas, pueden **preguntarle** al sistema y **darle órdenes**. El asistente corre como un séptimo contenedor (`asistente-telegram`, 48 MB) dentro de la misma red Docker y atiende los dos canales a la vez.

```mermaid page=portrait
sequenceDiagram
    actor U as Equipo
    participant C as Telegram / Discord
    participant A as asistente-telegram
    participant P as Prometheus
    participant M as Alertmanager

    loop Consulta periódica (sin puertos abiertos)
        A->>C: ¿comandos nuevos? (Telegram: long polling · Discord: API cada 3 s)
        C-->>A: comandos
    end
    U->>C: /estado (o !estado en Discord)
    A->>P: consultas PromQL (red monitoring-net)
    P-->>A: valores actuales
    A->>C: respuesta en el mismo canal
    C-->>U: resumen del sistema
    U->>C: /silenciar cpu 30m
    A->>M: POST /api/v2/silences
    A->>C: confirmación
```

| Comando (es / en) | Qué hace |
| :--- | :--- |
| `/estado` · `/status` | Resumen al instante: app arriba o caída, servicios que responden, alertas disparadas y uso de CPU, memoria, disco y swap con barras, más el enlace al panel |
| `/alertas` · `/alerts` | Alertas disparadas o pendientes, con su gravedad y desde hace cuánto |
| `/silenciar cpu 30m` · `/silence cpu 30m` | Crea un silencio en Alertmanager (máximo 24 h), por ejemplo durante un mantenimiento |
| `/idioma en` · `/language es` | Cambia el idioma de las respuestas |

En Discord también se puede escribir `!` en vez de `/` (por ejemplo `!estado`), porque al escribir `/` Discord abre su propio menú de comandos.

**Decisiones de seguridad**

- **No abre ningún puerto.** Es el asistente quien consulta a Telegram y a Discord, así que el NSG no cambia y nada entra desde Internet.
- **Solo responde donde debe:** al grupo de `TELEGRAM_CHAT_ID` y al canal de `DISCORD_CHANNEL_ID`. En Discord ignora a otros bots y a los webhooks (incluidas las propias alertas) y no menciona a nadie.
- **Permisos mínimos.**
  - Solo **lee** de Prometheus y solo **crea silencios** en Alertmanager.
  - No tiene acceso a Docker, así que no puede reiniciar ni borrar nada.
  - Cada silencio queda firmado con el canal y la persona que lo pidió.
- **Contenedor endurecido:** sistema de archivos de solo lectura, usuario sin privilegios y sin capacidades de Linux.
- **Sin dependencias externas.** Usa solo la biblioteca estándar de Python. Se prueba en la CI con servidores falsos de Prometheus, Alertmanager, Telegram y Discord.

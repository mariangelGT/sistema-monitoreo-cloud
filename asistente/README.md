# Asistente de monitoreo en Telegram (ChatOps)

Además de recibir alertas, el grupo de Telegram del proyecto puede **preguntarle cosas al sistema y darle órdenes**. Es la extensión del proyecto propuesta en el issue #11.

## Comandos

| Español | English | Qué hace |
| :--- | :--- | :--- |
| `/estado` | `/status` | Resumen al instante: app 🟢/🔴, CPU, memoria, disco, swap, servicios que responden y alertas disparadas, con enlace al panel de Grafana |
| `/alertas` | `/alerts` | Alertas disparadas o pendientes y desde hace cuánto |
| `/silenciar <alerta> <tiempo>` | `/silence <alert> <time>` | Pausa los avisos de una alerta (p. ej. durante un mantenimiento). Alertas: `app`, `cpu`, `ram`, `disco`/`disk`. Tiempo: `15m`, `2h`… (máximo 24 h) |
| `/idioma es\|en` | `/language es\|en` | Cambia el idioma de las respuestas |
| `/ayuda` | `/help` | Lista de comandos |

El idioma inicial es el de `ALERT_LANG` (el mismo de los mensajes de alerta). Si no se define, es español.

Ejemplo de `/estado`:

```
📋 Estado del sistema
App objetivo: 🟢 arriba
🖥️ CPU: 12.3%
🧠 Memoria: 35.0%
💾 Disco: 20.5%
🔁 Swap: 0.0%
🎯 Servicios vigilados: 4/4 respondiendo
🚨 Alertas disparadas: 0
📊 Ver panel: http://<IP_AZURE>:3000/d/monitoreo-cloud
```

## Cómo funciona

```mermaid
sequenceDiagram
    actor U as Equipo (grupo de Telegram)
    participant T as Telegram
    participant A as asistente-telegram
    participant P as Prometheus
    participant M as Alertmanager

    loop Long polling (sin puertos abiertos)
        A->>T: getUpdates
        T-->>A: comandos nuevos
    end
    U->>T: /estado
    A->>P: consultas PromQL (red monitoring-net)
    P-->>A: valores actuales
    A->>T: sendMessage (respuesta)
    T-->>U: resumen del sistema
    U->>T: /silenciar cpu 30m
    A->>M: POST /api/v2/silences
    A->>T: confirmación
```

## Seguridad

- **Sin puertos abiertos:** el asistente consulta a Telegram (*long polling*); nada entra desde Internet y el NSG no cambia.
- **Solo responde al grupo del proyecto** (`TELEGRAM_CHAT_ID`); ignora cualquier otro chat.
- **El token nunca aparece en los registros:** los errores de Telegram solo nombran el método.
- **Permisos mínimos:** solo **lee** de Prometheus y solo **crea silencios** en Alertmanager. No usa el socket de Docker ni puede reiniciar nada.
- **Contenedor endurecido:** sistema de archivos de solo lectura, usuario sin privilegios (`nobody`), sin capacidades de Linux.
- **Sin dependencias externas:** solo la biblioteca estándar de Python, así que no hay paquetes de terceros que mantener ni vulnerabilidades heredadas.

## Despliegue (Integrante A)

Bloque para `docker-compose.yml`, dentro de `services:`:

```yaml
  asistente-telegram:
    image: python:3.12.8-alpine3.21
    command: ["python", "-u", "-B", "/app/asistente.py"]
    volumes:
      - ./asistente/asistente.py:/app/asistente.py:ro
    environment:
      TELEGRAM_BOT_TOKEN: ${TELEGRAM_BOT_TOKEN}
      TELEGRAM_CHAT_ID: ${TELEGRAM_CHAT_ID}
      ALERT_LANG: ${ALERT_LANG:-es}
      GRAFANA_URL: ${GRAFANA_URL:-}
      PROMETHEUS_URL: http://prometheus:9090
      ALERTMANAGER_URL: http://alertmanager:9093
    mem_limit: 48m
    read_only: true
    user: "65534:65534"
    cap_drop: ["ALL"]
    security_opt: ["no-new-privileges:true"]
    restart: unless-stopped
    depends_on: [prometheus, alertmanager]
    networks: [monitoring-net]
```

Usa las variables que ya existen en el `.env` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) y las nuevas opcionales `ALERT_LANG` y `GRAFANA_URL`. Se puede usar el mismo bot que envía las alertas: Alertmanager solo **envía** mensajes y el asistente solo **lee** los comandos.

Comprobar después de `docker compose up -d`:

```bash
docker compose logs asistente-telegram   # debe decir "Asistente iniciado"
```

y escribir `/estado` en el grupo de Telegram.

> El bot debe poder leer los comandos del grupo. Con el modo de privacidad por defecto de Telegram los bots reciben los mensajes que empiezan con `/`, así que no hace falta cambiar nada en @BotFather.

## Pruebas (sin Docker)

```bash
python -m unittest discover -s asistente -v
```

Las pruebas levantan servidores falsos de Prometheus, Alertmanager y Telegram en `localhost` y recorren el ciclo completo: comando → consulta → respuesta. También las ejecuta la CI en cada PR.

# Asistente de monitoreo en Telegram y Discord (ChatOps)

Además de recibir alertas, el equipo puede **preguntarle cosas al sistema y darle órdenes** desde el grupo de Telegram y desde el canal de alertas de Discord. Es la extensión del proyecto propuesta en el issue #11.

Los dos canales usan los mismos comandos y reciben las mismas respuestas. Discord es opcional: sin sus variables, el asistente funciona solo con Telegram.

## Comandos

| Español | English | Qué hace |
| :--- | :--- | :--- |
| `/estado` | `/status` | Resumen al instante: estado de la app, servicios que responden, alertas disparadas y uso de CPU, memoria, disco y swap con barras, más un enlace al panel de Grafana |
| `/alertas` | `/alerts` | Alertas disparadas o pendientes, con su gravedad y desde hace cuánto |
| `/silenciar <alerta> <tiempo>` | `/silence <alert> <time>` | Pausa los avisos de una alerta, por ejemplo durante un mantenimiento. Alertas: `app`, `cpu`, `ram`, `disco`/`disk`. Tiempo: `15m`, `2h`… (máximo 24 h) |
| `/idioma es\|en` | `/language es\|en` | Cambia el idioma de las respuestas |
| `/ayuda` | `/help` | Lista de comandos |

En Discord también sirve `!` en vez de `/` (por ejemplo `!estado`). Así se evita el menú de comandos que Discord abre al escribir `/`.

El idioma inicial es el de `ALERT_LANG`, el mismo de los mensajes de alerta. Si no se define, es español. El idioma es uno solo para los dos canales.

Ejemplo de `/estado` en Telegram:

```
📋 Estado del sistema

🌐 Aplicación
App objetivo: 🟢 arriba
🎯 Servicios vigilados: 4 de 4 respondiendo
🚨 Alertas disparadas: 0

🖥️ Recursos de la VM
CPU       0.7%  ░░░░░░░░░░
Memoria  21.4%  ██░░░░░░░░
Disco    21.6%  ██░░░░░░░░
Swap      0.0%  ░░░░░░░░░░

📊 Abrir el panel en Grafana →
```

Los títulos salen en negrita, los recursos en un bloque monoespaciado (las columnas y barras quedan alineadas) y el enlace al panel como texto con hipervínculo. Si la CPU pasa del 75 % o la memoria del 80 %, la fila lo marca: `CPU 92.0%  █████████░  ⚠️ sobre 75%`. Dentro del bloque de recursos no hay emojis antes de las barras, para que las columnas no se descuadren. En Discord el formato es el mismo, convertido a Markdown; el enlace al panel se muestra como URL, que Discord siempre hace clicable.

## Cómo funciona

```mermaid
sequenceDiagram
    actor U as Equipo
    participant T as Telegram
    participant D as Discord
    participant A as asistente-telegram
    participant P as Prometheus
    participant M as Alertmanager

    loop Telegram: long polling
        A->>T: getUpdates
        T-->>A: comandos nuevos
    end
    loop Discord: cada 3 s
        A->>D: GET /channels/{canal}/messages
        D-->>A: mensajes nuevos
    end
    U->>T: /estado (o !estado en Discord)
    A->>P: consultas PromQL (red monitoring-net)
    P-->>A: valores actuales
    A->>T: respuesta (en el mismo canal)
    U->>D: !silenciar cpu 30m
    A->>M: POST /api/v2/silences
    A->>D: confirmación
```

En los dos casos el asistente **pregunta** y nadie le escribe desde fuera: solo hay conexiones salientes.

Al arrancar, Discord exige que el bot se identifique **una vez** en su gateway (WebSocket) antes de poder enviar mensajes. El asistente lo hace al iniciar, espera la confirmación (`READY`) y cierra la conexión. A partir de ahí todo va por la API REST.

## Seguridad

- **Sin puertos abiertos:** el asistente consulta a Telegram y a Discord; nada entra desde Internet y el NSG no cambia.
- **Solo responde donde debe:** al grupo de `TELEGRAM_CHAT_ID` y al canal de `DISCORD_CHANNEL_ID`. Ignora cualquier otro chat o canal.
- **En Discord ignora a los bots y a los webhooks**, incluidas las propias alertas de Alertmanager, y **no menciona a nadie** (`allowed_mentions` vacío): un mensaje con `@everyone` no notifica a todo el servidor.
- **Al arrancar no responde mensajes viejos:** en Discord marca como vistos los mensajes anteriores.
- **Los tokens nunca aparecen en los registros:** los errores solo nombran el método o la ruta.
- **Permisos mínimos:** solo **lee** de Prometheus y solo **crea silencios** en Alertmanager. No usa el socket de Docker ni puede reiniciar nada. Cada silencio queda firmado con el canal y la persona (`asistente-discord (maria)`).
- **Contenedor endurecido:** sistema de archivos de solo lectura, usuario sin privilegios (`nobody`), sin capacidades de Linux.
- **Sin dependencias externas:** solo la biblioteca estándar de Python, incluido el WebSocket mínimo del saludo a Discord.

## Variables de entorno

| Variable | Obligatoria | Para qué |
| :--- | :--- | :--- |
| `TELEGRAM_BOT_TOKEN` | Sí | Token del bot de Telegram (el mismo que usa Alertmanager) |
| `TELEGRAM_CHAT_ID` | Sí | Grupo de alertas de Telegram |
| `ALERT_LANG` | No | `es` o `en`; vacío es español |
| `GRAFANA_URL` | No | `http://<IP_AZURE>:3000`, para el enlace al panel |
| `DISCORD_BOT_TOKEN` | No | Token del **bot** de Discord (no es el webhook de las alertas) |
| `DISCORD_CHANNEL_ID` | No | ID del canal `#alertas-monitoreo`; va junto con el token |

Si solo está una de las dos variables de Discord, el asistente avisa en el registro y sigue solo con Telegram.

## Crear el bot de Discord (una sola vez)

El webhook de las alertas solo sirve para **enviar** al canal; para **leer** los comandos hace falta un bot.

1. En <https://discord.com/developers/applications> → **New Application** (por ejemplo, "Monitoreo Cloud").
2. Menú **Bot**:
   - **Reset Token** y copiar el token. Va solo en el `.env` de la VM como `DISCORD_BOT_TOKEN`.
   - Activar **Message Content Intent** (sin esto el bot lee los mensajes vacíos).
   - Desactivar **Public Bot**, para que nadie más pueda invitarlo.
3. Menú **OAuth2 → URL Generator**: marcar el scope `bot` y los permisos **View Channels**, **Send Messages** y **Read Message History**. Abrir la URL generada e invitar el bot al servidor del proyecto.
4. En Discord: **Ajustes de usuario → Avanzado → Modo desarrollador**. Luego clic derecho sobre `#alertas-monitoreo` → **Copiar ID del canal**. Ese número es `DISCORD_CHANNEL_ID`.

## Despliegue (Integrante A)

El servicio ya está en `docker-compose.yml`. Para activar Discord:

```bash
nano .env                      # agregar DISCORD_BOT_TOKEN y DISCORD_CHANNEL_ID
docker compose up -d asistente-telegram    # recrea el contenedor con las variables nuevas
docker compose logs asistente-telegram     # debe decir "Telegram + Discord"
```

`docker compose restart` no vuelve a leer el `.env`; hay que usar `up -d`.

En el registro debe aparecer `Discord: bot identificado en el gateway.` y `Asistente iniciado (Telegram + Discord, …)`. Después, escribir `!estado` en `#alertas-monitoreo`.

> En Telegram el bot debe poder leer los comandos del grupo. Con el modo de privacidad por defecto, los bots reciben los mensajes que empiezan con `/`, así que no hace falta cambiar nada en @BotFather.

## Pruebas (sin Docker ni Internet)

```bash
python -m unittest discover -s asistente -v
```

Las pruebas levantan servidores falsos de Prometheus, Alertmanager, Telegram y Discord en `localhost`, y un gateway WebSocket falso, y recorren el ciclo completo: comando → consulta → respuesta. También comprueban que el bloque de recursos quede alineado, que no se respondan bots ni mensajes viejos y que los tokens no aparezcan en los errores. La CI las ejecuta en cada PR.

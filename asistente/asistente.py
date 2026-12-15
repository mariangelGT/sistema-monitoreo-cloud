#!/usr/bin/env python3
"""
Asistente de monitoreo para Telegram y Discord (ChatOps) — Integrante B.

Responde comandos en el grupo de alertas de Telegram y, si se configura, en el canal
de alertas de Discord, consultando a Prometheus y Alertmanager por la red interna de
Docker. Solo usa la biblioteca estándar de Python.

Seguridad:
- No abre puertos: consulta a Telegram con long polling (getUpdates) y a Discord
  leyendo el canal cada pocos segundos por su API REST. Solo conexiones salientes.
- Solo responde al chat de TELEGRAM_CHAT_ID y al canal de DISCORD_CHANNEL_ID.
- En Discord ignora a otros bots y webhooks (incluidas las alertas de Alertmanager)
  y no menciona a nadie (allowed_mentions vacío).
- Nunca escribe los tokens en los registros.
- Contra Alertmanager solo crea silencios; no toca Docker ni la VM.

Variables de entorno:
  TELEGRAM_BOT_TOKEN  (obligatoria)  token del bot
  TELEGRAM_CHAT_ID    (obligatoria)  chat del grupo de alertas
  ALERT_LANG          es | en (vacío = es) idioma inicial de las respuestas
  GRAFANA_URL         URL de Grafana para el enlace al panel (opcional)
  PROMETHEUS_URL      por defecto http://prometheus:9090
  ALERTMANAGER_URL    por defecto http://alertmanager:9093
  TELEGRAM_API_URL    por defecto https://api.telegram.org (se cambia en las pruebas)
  DISCORD_BOT_TOKEN   (opcional)     token del bot de Discord; sin él, solo Telegram
  DISCORD_CHANNEL_ID  (opcional)     canal de Discord donde responde (va con el token)
  DISCORD_API_URL     por defecto https://discord.com/api/v10 (se cambia en las pruebas)
"""

import base64
import html
import json
import logging
import os
import re
import socket
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

log = logging.getLogger("asistente")

# ---------------------------------------------------------------------------
# Consultas PromQL (las mismas del dashboard y de las reglas de alerta)
# ---------------------------------------------------------------------------
PROMQL = {
    "app": 'up{job="app_objetivo"}',
    "cpu": '100 - (avg(rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100)',
    "ram": "(1 - (sum(node_memory_MemAvailable_bytes) / sum(node_memory_MemTotal_bytes))) * 100",
    "disco": '100 - (max(node_filesystem_avail_bytes{mountpoint="/"}) / max(node_filesystem_size_bytes{mountpoint="/"}) * 100)',
    "swap": "(1 - (sum(node_memory_SwapFree_bytes) / sum(node_memory_SwapTotal_bytes))) * 100",
    "targets_arriba": "sum(up)",
    "targets_total": "count(up)",
}
UMBRAL = {"cpu": 75, "ram": 80}

# Alertas que se pueden silenciar: alias -> nombre real (alertname)
ALIAS_ALERTAS = {
    "cpu": "HostUsoAltoCPU",
    "ram": "HostUsoAltoMemoria",
    "memoria": "HostUsoAltoMemoria",
    "memory": "HostUsoAltoMemoria",
    "app": "AppObjetivoCaida",
    "caida": "AppObjetivoCaida",
    "caída": "AppObjetivoCaida",
    "down": "AppObjetivoCaida",
    "disco": "HostDiscoLlenoPronto",
    "disk": "HostDiscoLlenoPronto",
}
NOMBRE_ALERTA = {
    "AppObjetivoCaida": {"es": "App objetivo caída", "en": "Target app down"},
    "HostUsoAltoCPU": {"es": "CPU alta en la VM", "en": "High CPU on the VM"},
    "HostUsoAltoMemoria": {"es": "Memoria alta en la VM", "en": "High memory on the VM"},
    "HostDiscoLlenoPronto": {"es": "Disco de la VM lleno pronto", "en": "VM disk filling up"},
}
DURACION_MAXIMA = timedelta(hours=24)

# ---------------------------------------------------------------------------
# Textos en español e inglés
# ---------------------------------------------------------------------------
TEXTOS = {
    "es": {
        "ayuda": (
            "🤖 <b>Asistente de monitoreo</b>\n"
            "\n"
            "📋 <b>Comandos</b>\n"
            "/estado — resumen del sistema ahora\n"
            "/alertas — alertas activas\n"
            "/silenciar &lt;alerta&gt; &lt;tiempo&gt; — pausa avisos\n"
            "/idioma es|en — cambia el idioma\n"
            "/ayuda — esta lista\n"
            "\n"
            "💡 <b>Ejemplos</b>\n"
            "<code>/silenciar cpu 30m</code>\n"
            "<code>/idioma en</code>\n"
            "\n"
            "Alertas: <code>app</code>, <code>cpu</code>, <code>ram</code>, <code>disco</code>\n"
            "Tiempo: <code>15m</code>, <code>1h</code>… (máximo 24h)"
        ),
        "ayuda_discord": "\n\nEn Discord también sirve <code>!</code> en vez de <code>/</code>, por ejemplo <code>!estado</code>.",
        "titulo_estado": "📋 <b>Estado del sistema</b>",
        "seccion_app": "🌐 <b>Aplicación</b>",
        "seccion_recursos": "🖥️ <b>Recursos de la VM</b>",
        "app": "App objetivo",
        "app_arriba": "🟢 <b>arriba</b>",
        "app_caida": "🔴 <b>CAÍDA</b>",
        "sin_datos": "⚪ sin datos",
        "cpu": "CPU",
        "ram": "Memoria",
        "disco": "Disco",
        "swap": "Swap",
        "servicios": "🎯 Servicios vigilados: {arriba} de {total} respondiendo",
        "alertas_resumen": "🚨 Alertas disparadas: {n}",
        "sobre_umbral": "⚠️ sobre {u}%",
        "panel": "📊 Abrir el panel en Grafana →",
        "sin_alertas": "🚨 <b>Alertas activas</b>\n\n✅ No hay alertas activas. Todo en orden.",
        "titulo_alertas": "🚨 <b>Alertas activas</b>",
        "critica": "Crítica",
        "aviso": "Aviso",
        "disparada": "disparada",
        "pendiente": "⏳ pendiente (aún no se envía)",
        "hace": "hace {t}",
        "silencio_ok": "🔕 <b>Alerta silenciada</b>\n\n«{alerta}» no enviará avisos durante {dur}.\nPasado ese tiempo vuelve a avisar sola.",
        "silencio_uso": "<b>Uso</b>\n\n<code>/silenciar &lt;alerta&gt; &lt;tiempo&gt;</code>\nPor ejemplo: <code>/silenciar cpu 30m</code>\n\nAlertas: <code>app</code>, <code>cpu</code>, <code>ram</code>, <code>disco</code>",
        "silencio_alerta_desconocida": "No conozco la alerta «{alerta}».\n\nUsa <code>app</code>, <code>cpu</code>, <code>ram</code> o <code>disco</code>.",
        "silencio_tiempo_invalido": "No entendí el tiempo «{tiempo}».\n\nUsa minutos u horas, por ejemplo <code>30m</code> o <code>2h</code> (máximo 24h).",
        "idioma_ok": "🌐 Listo: ahora respondo en español.",
        "idioma_uso": "<b>Uso</b>\n\n<code>/idioma es</code> o <code>/idioma en</code>",
        "desconocido": "No conozco ese comando.\n\nEscribe /ayuda para ver la lista.",
        "error_prometheus": "⚠️ <b>Sin conexión con Prometheus</b>\n\nNo pude consultar a Prometheus en este momento. Si persiste, revisa que el contenedor <code>prometheus</code> esté arriba.",
        "error_alertmanager": "⚠️ <b>Sin conexión con Alertmanager</b>\n\nNo pude crear el silencio. Si persiste, revisa que el contenedor <code>alertmanager</code> esté arriba.",
        "min": "{n} min",
        "h": "{n} h",
        "seg": "{n} s",
    },
    "en": {
        "ayuda": (
            "🤖 <b>Monitoring assistant</b>\n"
            "\n"
            "📋 <b>Commands</b>\n"
            "/status — system summary right now\n"
            "/alerts — active alerts\n"
            "/silence &lt;alert&gt; &lt;time&gt; — pause notifications\n"
            "/language es|en — change the language\n"
            "/help — this list\n"
            "\n"
            "💡 <b>Examples</b>\n"
            "<code>/silence cpu 30m</code>\n"
            "<code>/language es</code>\n"
            "\n"
            "Alerts: <code>app</code>, <code>cpu</code>, <code>ram</code>, <code>disk</code>\n"
            "Time: <code>15m</code>, <code>1h</code>… (24h max)"
        ),
        "ayuda_discord": "\n\nOn Discord you can also use <code>!</code> instead of <code>/</code>, for example <code>!status</code>.",
        "titulo_estado": "📋 <b>System status</b>",
        "seccion_app": "🌐 <b>Application</b>",
        "seccion_recursos": "🖥️ <b>VM resources</b>",
        "app": "Target app",
        "app_arriba": "🟢 <b>up</b>",
        "app_caida": "🔴 <b>DOWN</b>",
        "sin_datos": "⚪ no data",
        "cpu": "CPU",
        "ram": "Memory",
        "disco": "Disk",
        "swap": "Swap",
        "servicios": "🎯 Monitored services: {arriba} of {total} responding",
        "alertas_resumen": "🚨 Firing alerts: {n}",
        "sobre_umbral": "⚠️ above {u}%",
        "panel": "📊 Open the Grafana dashboard →",
        "sin_alertas": "🚨 <b>Active alerts</b>\n\n✅ No active alerts. All good.",
        "titulo_alertas": "🚨 <b>Active alerts</b>",
        "critica": "Critical",
        "aviso": "Warning",
        "disparada": "firing",
        "pendiente": "⏳ pending (not sent yet)",
        "hace": "{t} ago",
        "silencio_ok": "🔕 <b>Alert silenced</b>\n\n“{alerta}” will not notify for {dur}.\nAfter that it notifies again on its own.",
        "silencio_uso": "<b>Usage</b>\n\n<code>/silence &lt;alert&gt; &lt;time&gt;</code>\nFor example: <code>/silence cpu 30m</code>\n\nAlerts: <code>app</code>, <code>cpu</code>, <code>ram</code>, <code>disk</code>",
        "silencio_alerta_desconocida": "I don't know the alert “{alerta}”.\n\nUse <code>app</code>, <code>cpu</code>, <code>ram</code> or <code>disk</code>.",
        "silencio_tiempo_invalido": "I didn't understand the time “{tiempo}”.\n\nUse minutes or hours, for example <code>30m</code> or <code>2h</code> (24h max).",
        "idioma_ok": "🌐 Done: I will answer in English now.",
        "idioma_uso": "<b>Usage</b>\n\n<code>/language es</code> or <code>/language en</code>",
        "desconocido": "I don't know that command.\n\nType /help to see the list.",
        "error_prometheus": "⚠️ <b>Can't reach Prometheus</b>\n\nI couldn't query Prometheus right now. If it persists, check that the <code>prometheus</code> container is up.",
        "error_alertmanager": "⚠️ <b>Can't reach Alertmanager</b>\n\nI couldn't create the silence. If it persists, check that the <code>alertmanager</code> container is up.",
        "min": "{n} min",
        "h": "{n} h",
        "seg": "{n} s",
    },
}

# Comandos en ambos idiomas -> acción
COMANDOS = {
    "estado": "estado", "status": "estado",
    "alertas": "alertas", "alerts": "alertas",
    "silenciar": "silenciar", "silence": "silenciar",
    "idioma": "idioma", "language": "idioma", "lang": "idioma",
    "ayuda": "ayuda", "help": "ayuda", "start": "ayuda",
}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def normalizar_idioma(valor):
    valor = (valor or "").strip().lower()
    return valor if valor in TEXTOS else "es"


def parsear_duracion(texto):
    """'30m' -> timedelta(minutes=30); '2h' -> 2 horas. None si es inválida o pasa de 24 h."""
    m = re.fullmatch(r"(\d{1,4})\s*(m|min|h|hr)?", (texto or "").strip().lower())
    if not m:
        return None
    n, unidad = int(m.group(1)), m.group(2) or "m"
    dur = timedelta(hours=n) if unidad in ("h", "hr") else timedelta(minutes=n)
    if dur <= timedelta(0) or dur > DURACION_MAXIMA:
        return None
    return dur


def barra(porcentaje, ancho=10):
    """21.6 -> '██░░░░░░░░' (una celda cada 10 %)."""
    llenas = max(0, min(ancho, round(porcentaje / (100 / ancho))))
    return "█" * llenas + "░" * (ancho - llenas)


def formatear_duracion(dur, t):
    seg = int(dur.total_seconds())
    if seg < 60:
        return t["seg"].format(n=seg)
    if seg < 3600:
        return t["min"].format(n=seg // 60)
    horas, resto = divmod(seg, 3600)
    texto = t["h"].format(n=horas)
    return texto + (" " + t["min"].format(n=resto // 60) if resto >= 60 else "")


def parsear_fecha(iso):
    """Fechas RFC 3339 de Prometheus (con nanosegundos y 'Z')."""
    iso = re.sub(r"(\.\d{6})\d+", r"\1", iso.replace("Z", "+00:00"))
    return datetime.fromisoformat(iso)


def parsear_comando(texto, prefijos=("/",)):
    """'/silenciar@MiBot cpu 30m' -> ('silenciar', ['cpu', '30m']). None si no es un comando."""
    texto = (texto or "").strip()
    if not texto[:1] or texto[:1] not in prefijos:
        return None
    partes = texto[1:].split()
    if not partes:
        return None
    nombre = partes[0].split("@", 1)[0].lower()
    return nombre, partes[1:]


def html_a_discord(texto):
    """Las respuestas se escriben en el HTML de Telegram; Discord usa Markdown."""
    texto = re.sub(r"<pre>(.*?)</pre>", lambda m: "```\n" + m.group(1) + "\n```", texto, flags=re.S)
    # Discord no siempre convierte [texto](url) en enlace en los mensajes de bots:
    # se escribe la URL a la vista, que siempre es clicable (la vista previa ya va desactivada).
    texto = re.sub(r'<a href="([^"]*)">(.*?)</a>',
                   lambda m: f"{m.group(2).removesuffix(' →')}: {m.group(1)}", texto)
    for etiqueta, marca in (("b", "**"), ("i", "*"), ("code", "`")):
        texto = re.sub(rf"</?{etiqueta}>", marca, texto)
    return html.unescape(texto)


# ---------------------------------------------------------------------------
# Clientes HTTP
# ---------------------------------------------------------------------------
def http_json(url, datos=None, timeout=10, extra=None, metodo=None):
    cuerpo = None
    cabeceras = {"Accept": "application/json", **(extra or {})}
    if datos is not None:
        cuerpo = json.dumps(datos).encode("utf-8")
        cabeceras["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=cuerpo, headers=cabeceras,
                                 method=metodo or ("POST" if cuerpo else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        e.close()  # libera la conexión antes de propagar el error
        raise


class Prometheus:
    def __init__(self, url):
        self.url = url.rstrip("/")

    def valor(self, expr):
        """Primer valor de una consulta instantánea, o None si no hay datos."""
        q = urllib.parse.urlencode({"query": expr})
        r = http_json(f"{self.url}/api/v1/query?{q}")
        resultado = r.get("data", {}).get("result", [])
        if not resultado:
            return None
        try:
            v = float(resultado[0]["value"][1])
        except (KeyError, IndexError, ValueError):
            return None
        return None if v != v else v  # descarta NaN

    def alertas(self):
        r = http_json(f"{self.url}/api/v1/alerts")
        return r.get("data", {}).get("alerts", [])


class Alertmanager:
    def __init__(self, url):
        self.url = url.rstrip("/")

    def silenciar(self, alertname, duracion, autor, comentario):
        ahora = datetime.now(timezone.utc)
        datos = {
            "matchers": [{"name": "alertname", "value": alertname, "isRegex": False, "isEqual": True}],
            "startsAt": ahora.isoformat(),
            "endsAt": (ahora + duracion).isoformat(),
            "createdBy": autor,
            "comment": comentario,
        }
        return http_json(f"{self.url}/api/v2/silences", datos).get("silenceID")


class Telegram:
    def __init__(self, token, api_url="https://api.telegram.org"):
        self._base = f"{api_url.rstrip('/')}/bot{token}"

    def _llamar(self, metodo, datos, timeout=15):
        # El token va en la URL: nunca se registra; los errores solo nombran el método.
        try:
            r = http_json(f"{self._base}/{metodo}", datos, timeout=timeout)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Telegram {metodo}: HTTP {e.code}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"Telegram {metodo}: {e.reason}") from None
        if not r.get("ok"):
            raise RuntimeError(f"Telegram {metodo}: {r.get('description', 'error')}")
        return r.get("result")

    def actualizaciones(self, offset, espera):
        return self._llamar("getUpdates", {"offset": offset, "timeout": espera,
                                           "allowed_updates": ["message"]}, timeout=espera + 10)

    def enviar(self, chat_id, texto):
        self._llamar("sendMessage", {"chat_id": chat_id, "text": texto, "parse_mode": "HTML",
                                     "disable_web_page_preview": True})


class Discord:
    """API REST de Discord: leer el canal y responder. Sin WebSocket permanente."""

    # Discord rechaza el User-Agent por defecto de urllib; exige este formato.
    AGENTE = "DiscordBot (https://github.com/mariangelGT/sistema-monitoreo-cloud, 1.0)"

    def __init__(self, token, api_url="https://discord.com/api/v10"):
        self._base = api_url.rstrip("/")
        self._cabeceras = {"Authorization": f"Bot {token}", "User-Agent": self.AGENTE}

    def _llamar(self, metodo, ruta, datos=None, timeout=15):
        # El token va en una cabecera: nunca se registra; los errores solo nombran la ruta.
        try:
            return http_json(f"{self._base}{ruta}", datos, timeout=timeout,
                             extra=self._cabeceras, metodo=metodo)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Discord {metodo} {ruta.split('?')[0]}: HTTP {e.code}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"Discord {metodo} {ruta.split('?')[0]}: {e.reason}") from None

    def mensajes(self, canal, despues=None, limite=50):
        q = {"limit": limite}
        if despues:
            q["after"] = despues
        return self._llamar("GET", f"/channels/{canal}/messages?{urllib.parse.urlencode(q)}") or []

    def enviar(self, canal, texto):
        self._llamar("POST", f"/channels/{canal}/messages", {
            "content": texto[:2000],
            "allowed_mentions": {"parse": []},  # nunca menciona a nadie
            "flags": 4,                          # SUPPRESS_EMBEDS: sin vista previa del enlace
        })


def identificar_gateway(token, host="gateway.discord.gg", puerto=443, tls=True, timeout=15):
    """
    Discord exige que un bot se identifique por el gateway (WebSocket) al menos una vez
    antes de poder enviar mensajes. Se hace al arrancar, se espera READY y se cierra:
    no queda ninguna conexión abierta. WebSocket mínimo (RFC 6455) con la biblioteca estándar.
    """
    raw = socket.create_connection((host, puerto), timeout=timeout)
    s = ssl.create_default_context().wrap_socket(raw, server_hostname=host) if tls else raw
    try:
        clave = base64.b64encode(os.urandom(16)).decode()
        s.sendall((f"GET /?v=10&encoding=json HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
                   f"Connection: Upgrade\r\nSec-WebSocket-Key: {clave}\r\n"
                   f"Sec-WebSocket-Version: 13\r\nUser-Agent: {Discord.AGENTE}\r\n\r\n").encode())
        cabecera = b""
        while not cabecera.endswith(b"\r\n\r\n"):
            b = s.recv(1)
            if not b:
                raise RuntimeError("Gateway de Discord: conexión cerrada en el saludo")
            cabecera += b
        if b" 101 " not in cabecera.split(b"\r\n", 1)[0]:
            raise RuntimeError("Gateway de Discord: no aceptó el WebSocket")

        def recibir_exacto(n):
            datos = b""
            while len(datos) < n:
                parte = s.recv(n - len(datos))
                if not parte:
                    raise RuntimeError("Gateway de Discord: conexión cerrada")
                datos += parte
            return datos

        def recibir():
            mensaje = b""
            while True:
                b0, b1 = recibir_exacto(2)
                n = b1 & 0x7F
                if n == 126:
                    n = int.from_bytes(recibir_exacto(2), "big")
                elif n == 127:
                    n = int.from_bytes(recibir_exacto(8), "big")
                datos = recibir_exacto(n)
                opcode = b0 & 0x0F
                if opcode == 8:
                    codigo = int.from_bytes(datos[:2], "big") if len(datos) >= 2 else 0
                    raise RuntimeError(f"Gateway de Discord cerró la conexión (código {codigo})")
                if opcode in (9, 10):  # ping/pong de control: se ignoran
                    continue
                mensaje += datos
                if b0 & 0x80:  # FIN
                    return json.loads(mensaje.decode("utf-8"))

        def enviar(opcode, datos):
            mascara = os.urandom(4)
            n = len(datos)
            cab = bytes([0x80 | opcode])
            if n < 126:
                cab += bytes([0x80 | n])
            elif n < 65536:
                cab += bytes([0x80 | 126]) + n.to_bytes(2, "big")
            else:
                cab += bytes([0x80 | 127]) + n.to_bytes(8, "big")
            s.sendall(cab + mascara + bytes(c ^ mascara[i % 4] for i, c in enumerate(datos)))

        if recibir().get("op") != 10:  # HELLO
            raise RuntimeError("Gateway de Discord: no llegó HELLO")
        enviar(1, json.dumps({"op": 2, "d": {
            "token": token, "intents": 0,
            "properties": {"os": "linux", "browser": "asistente", "device": "asistente"},
        }}).encode())
        while True:
            evento = recibir()
            if evento.get("op") == 9:
                raise RuntimeError("Gateway de Discord: sesión rechazada")
            if evento.get("op") == 0 and evento.get("t") == "READY":
                break
        try:
            enviar(8, (1000).to_bytes(2, "big"))
        except OSError:
            pass
    finally:
        s.close()


# ---------------------------------------------------------------------------
# Asistente
# ---------------------------------------------------------------------------
class Asistente:
    def __init__(self, chat_id, prometheus, alertmanager, telegram, idioma="es", grafana_url="",
                 discord=None, discord_canal=None):
        self.chat_id = int(chat_id)
        self.prom = prometheus
        self.am = alertmanager
        self.tg = telegram
        self.idioma = normalizar_idioma(idioma)
        self.grafana_url = (grafana_url or "").rstrip("/")
        self.offset = 0
        self.dc = discord
        self.dc_canal = str(discord_canal) if discord_canal else None
        self.dc_ultimo = None  # id del último mensaje de Discord ya visto

    @property
    def t(self):
        return TEXTOS[self.idioma]

    # --- ciclo de long polling -------------------------------------------
    def procesar_una_vez(self, espera=30):
        for upd in self.tg.actualizaciones(self.offset, espera) or []:
            self.offset = max(self.offset, upd["update_id"] + 1)
            msg = upd.get("message") or {}
            if (msg.get("chat") or {}).get("id") != self.chat_id:
                continue  # otro chat: se ignora en silencio
            respuesta = self.responder(msg.get("text", ""), msg.get("from") or {})
            if respuesta:
                self.tg.enviar(self.chat_id, respuesta)

    # --- consulta periódica del canal de Discord --------------------------
    def iniciar_discord(self):
        """Marca como vistos los mensajes previos: no se responden comandos viejos."""
        previos = self.dc.mensajes(self.dc_canal, limite=1)
        self.dc_ultimo = previos[0]["id"] if previos else "0"

    def procesar_discord_una_vez(self):
        if self.dc_ultimo is None:
            self.iniciar_discord()
        mensajes = self.dc.mensajes(self.dc_canal, despues=self.dc_ultimo)
        for msg in sorted(mensajes, key=lambda m: int(m["id"])):
            self.dc_ultimo = msg["id"]
            autor = msg.get("author") or {}
            if autor.get("bot") or msg.get("webhook_id"):
                continue  # el propio asistente, otros bots y las alertas de Alertmanager
            usuario = {"username": autor.get("global_name") or autor.get("username"), "canal": "discord"}
            respuesta = self.responder(msg.get("content", ""), usuario, prefijos=("/", "!"))
            if respuesta:
                self.dc.enviar(self.dc_canal, html_a_discord(respuesta))

    # --- comandos ----------------------------------------------------------
    def responder(self, texto, usuario=None, prefijos=("/",)):
        cmd = parsear_comando(texto, prefijos)
        if cmd is None:
            return None  # conversación normal del grupo: no se responde
        nombre, args = cmd
        accion = COMANDOS.get(nombre)
        if accion is None:
            return self.t["desconocido"]
        return getattr(self, "cmd_" + accion)(args, usuario or {})

    def cmd_ayuda(self, args, usuario):
        extra = self.t["ayuda_discord"] if usuario.get("canal") == "discord" else ""
        return self.t["ayuda"] + extra

    def cmd_idioma(self, args, usuario):
        if len(args) != 1 or args[0].lower() not in TEXTOS:
            return self.t["idioma_uso"]
        self.idioma = args[0].lower()
        return self.t["idioma_ok"]

    def cmd_estado(self, args, usuario):
        t = self.t
        try:
            v = {k: self.prom.valor(expr) for k, expr in PROMQL.items()}
        except (urllib.error.URLError, OSError, ValueError) as e:
            log.warning("Prometheus no disponible: %s", e)
            return t["error_prometheus"]
        try:
            n_alertas = sum(1 for a in self.prom.alertas() if a.get("state") == "firing")
        except (urllib.error.URLError, OSError, ValueError):
            n_alertas = None

        if v["app"] is None:
            app = t["sin_datos"]
        else:
            app = t["app_arriba"] if v["app"] >= 1 else t["app_caida"]

        lineas = [t["titulo_estado"], "", t["seccion_app"], f"{t['app']}: {app}"]
        if v["targets_total"]:
            lineas.append(t["servicios"].format(arriba=int(v["targets_arriba"] or 0), total=int(v["targets_total"])))
        if n_alertas is not None:
            lineas.append(t["alertas_resumen"].format(n=n_alertas))

        # Recursos en bloque monoespaciado: columnas alineadas y barras de uso
        filas = []
        for clave in ("cpu", "ram", "disco", "swap"):
            etiqueta = t[clave].ljust(8)
            if v[clave] is None:
                filas.append(f"{etiqueta}{t['sin_datos']}")
                continue
            fila = f"{etiqueta}{v[clave]:5.1f}%  {barra(v[clave])}"
            if clave in UMBRAL and v[clave] > UMBRAL[clave]:
                fila += "  " + t["sobre_umbral"].format(u=UMBRAL[clave])
            filas.append(fila)
        lineas += ["", t["seccion_recursos"], "<pre>" + html.escape("\n".join(filas)) + "</pre>"]

        if self.grafana_url:
            url = html.escape(self._url_panel(), quote=True)
            lineas += ["", f'<a href="{url}">{t["panel"]}</a>']
        return "\n".join(lineas)

    def cmd_alertas(self, args, usuario):
        t = self.t
        try:
            alertas = [a for a in self.prom.alertas() if a.get("state") in ("firing", "pending")]
        except (urllib.error.URLError, OSError, ValueError) as e:
            log.warning("Prometheus no disponible: %s", e)
            return t["error_prometheus"]
        if not alertas:
            return t["sin_alertas"]
        ahora = datetime.now(timezone.utc)
        lineas = [t["titulo_alertas"]]
        # Primero las disparadas y las críticas
        alertas.sort(key=lambda a: (a.get("state") != "firing", a.get("labels", {}).get("severity") != "critical"))
        for a in alertas:
            etiquetas, anot = a.get("labels", {}), a.get("annotations", {})
            critica = etiquetas.get("severity") == "critical"
            disparada = a.get("state") == "firing"
            icono = "🔴" if critica else "🟠"
            gravedad = t["critica"] if critica else t["aviso"]
            resumen = anot.get(f"summary_{self.idioma}") or anot.get("summary") or etiquetas.get("alertname", "?")
            estado = t["disparada"] if disparada else t["pendiente"]
            cuando = ""
            if a.get("activeAt"):
                try:
                    hace = formatear_duracion(ahora - parsear_fecha(a["activeAt"]), t)
                    cuando = " · " + t["hace"].format(t=hace)
                except ValueError:
                    pass
            lineas += ["", f"{icono} <b>{html.escape(resumen)}</b>", f"     {gravedad} · {estado}{cuando}"]
        return "\n".join(lineas)

    def cmd_silenciar(self, args, usuario):
        t = self.t
        if len(args) != 2:
            return t["silencio_uso"]
        clave, tiempo = args[0].lower(), args[1]
        alertname = ALIAS_ALERTAS.get(clave) or next((n for n in NOMBRE_ALERTA if n.lower() == clave), None)
        if alertname is None:
            return t["silencio_alerta_desconocida"].format(alerta=html.escape(args[0]))
        duracion = parsear_duracion(tiempo)
        if duracion is None:
            return t["silencio_tiempo_invalido"].format(tiempo=html.escape(tiempo))
        quien = usuario.get("username") or usuario.get("first_name") or "?"
        canal = "Discord" if usuario.get("canal") == "discord" else "Telegram"
        try:
            self.am.silenciar(alertname, duracion, f"asistente-{canal.lower()} ({quien})",
                              f"Silencio creado desde {canal} por {quien}")
        except (urllib.error.URLError, OSError, ValueError) as e:
            log.warning("Alertmanager no disponible: %s", e)
            return t["error_alertmanager"]
        log.info("Silencio creado: %s durante %s por %s", alertname, duracion, quien)
        return t["silencio_ok"].format(alerta=NOMBRE_ALERTA[alertname][self.idioma],
                                       dur=formatear_duracion(duracion, t))

    def _url_panel(self):
        uid = "monitoreo-cloud-en" if self.idioma == "en" else "monitoreo-cloud"
        return f"{self.grafana_url}/d/{uid}"


# ---------------------------------------------------------------------------
# Arranque
# ---------------------------------------------------------------------------
def desde_entorno(env=os.environ):
    faltan = [k for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID") if not env.get(k)]
    if faltan:
        raise SystemExit(f"Faltan variables de entorno: {', '.join(faltan)}")
    discord, canal = None, None
    if env.get("DISCORD_BOT_TOKEN") and env.get("DISCORD_CHANNEL_ID"):
        discord = Discord(env["DISCORD_BOT_TOKEN"], env.get("DISCORD_API_URL", "https://discord.com/api/v10"))
        canal = env["DISCORD_CHANNEL_ID"]
    elif env.get("DISCORD_BOT_TOKEN") or env.get("DISCORD_CHANNEL_ID"):
        log.warning("Discord desactivado: hacen falta DISCORD_BOT_TOKEN y DISCORD_CHANNEL_ID juntos.")
    return Asistente(
        chat_id=env["TELEGRAM_CHAT_ID"],
        prometheus=Prometheus(env.get("PROMETHEUS_URL", "http://prometheus:9090")),
        alertmanager=Alertmanager(env.get("ALERTMANAGER_URL", "http://alertmanager:9093")),
        telegram=Telegram(env["TELEGRAM_BOT_TOKEN"], env.get("TELEGRAM_API_URL", "https://api.telegram.org")),
        idioma=env.get("ALERT_LANG", "es"),
        grafana_url=env.get("GRAFANA_URL", ""),
        discord=discord,
        discord_canal=canal,
    )


def repetir(nombre, paso, espera_normal=0):
    """Ejecuta un paso para siempre; un fallo de red no mata al asistente."""
    pausa = 5
    while True:
        try:
            paso()
            pausa = 5
            if espera_normal:
                time.sleep(espera_normal)
        except Exception as e:  # noqa: BLE001
            log.warning("Error en %s: %s. Reintento en %s s.", nombre, e, pausa)
            time.sleep(pausa)
            pausa = min(pausa * 2, 60)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
    asistente = desde_entorno()
    if asistente.dc:
        token = os.environ["DISCORD_BOT_TOKEN"]
        try:
            identificar_gateway(token)
            log.info("Discord: bot identificado en el gateway.")
        except Exception as e:  # noqa: BLE001 — si ya se identificó antes, igual puede enviar
            log.warning("Discord: no se pudo identificar en el gateway (%s).", e)
        threading.Thread(target=repetir, name="discord", daemon=True,
                         args=("Discord", asistente.procesar_discord_una_vez, 3)).start()
    canales = "Telegram + Discord" if asistente.dc else "Telegram"
    log.info("Asistente iniciado (%s, idioma=%s). Esperando comandos…", canales, asistente.idioma)
    repetir("Telegram", lambda: asistente.procesar_una_vez(espera=30))


if __name__ == "__main__":
    main()

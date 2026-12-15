#!/usr/bin/env python3
"""
Asistente de monitoreo para Telegram (ChatOps) — Integrante B.

Responde comandos en el grupo de alertas consultando a Prometheus y Alertmanager
por la red interna de Docker. Solo usa la biblioteca estándar de Python.

Seguridad:
- No abre puertos: consulta a Telegram con long polling (getUpdates).
- Solo responde al chat configurado en TELEGRAM_CHAT_ID; ignora cualquier otro.
- Nunca escribe el token en los registros.
- Contra Alertmanager solo crea silencios; no toca Docker ni la VM.

Variables de entorno:
  TELEGRAM_BOT_TOKEN  (obligatoria)  token del bot
  TELEGRAM_CHAT_ID    (obligatoria)  chat del grupo de alertas
  ALERT_LANG          es | en (vacío = es) idioma inicial de las respuestas
  GRAFANA_URL         URL de Grafana para el enlace al panel (opcional)
  PROMETHEUS_URL      por defecto http://prometheus:9090
  ALERTMANAGER_URL    por defecto http://alertmanager:9093
  TELEGRAM_API_URL    por defecto https://api.telegram.org (se cambia en las pruebas)
"""

import html
import json
import logging
import os
import re
import sys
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
            "/estado — resumen del sistema ahora\n"
            "/alertas — alertas activas\n"
            "/silenciar &lt;alerta&gt; &lt;tiempo&gt; — pausa avisos (ej. <code>/silenciar cpu 30m</code>)\n"
            "/idioma es|en — cambia el idioma\n"
            "/ayuda — esta lista\n\n"
            "Alertas: <code>app</code>, <code>cpu</code>, <code>ram</code>, <code>disco</code>. "
            "Tiempo: <code>15m</code>, <code>1h</code>… (máximo 24h)."
        ),
        "titulo_estado": "📋 <b>Estado del sistema</b>",
        "app": "App objetivo",
        "app_arriba": "🟢 arriba",
        "app_caida": "🔴 caída",
        "sin_datos": "⚪ sin datos",
        "cpu": "🖥️ CPU",
        "ram": "🧠 Memoria",
        "disco": "💾 Disco",
        "swap": "🔁 Swap",
        "servicios": "🎯 Servicios vigilados: {arriba}/{total} respondiendo",
        "alertas_resumen": "🚨 Alertas disparadas: {n}",
        "sobre_umbral": "⚠️ sobre el {u}%",
        "panel": "📊 Ver panel: {url}",
        "sin_alertas": "✅ No hay alertas activas.",
        "titulo_alertas": "🚨 <b>Alertas activas</b>",
        "disparada": "disparada",
        "pendiente": "⏳ pendiente",
        "hace": "hace {t}",
        "silencio_ok": "🔕 Silencié «{alerta}» durante {dur}. No llegarán avisos de esa alerta hasta entonces.",
        "silencio_uso": "Uso: <code>/silenciar &lt;alerta&gt; &lt;tiempo&gt;</code>, por ejemplo <code>/silenciar cpu 30m</code>.\nAlertas: <code>app</code>, <code>cpu</code>, <code>ram</code>, <code>disco</code>.",
        "silencio_alerta_desconocida": "No conozco la alerta «{alerta}». Usa <code>app</code>, <code>cpu</code>, <code>ram</code> o <code>disco</code>.",
        "silencio_tiempo_invalido": "No entendí el tiempo «{tiempo}». Usa minutos u horas, por ejemplo <code>30m</code> o <code>2h</code> (máximo 24h).",
        "idioma_ok": "🌐 Listo, ahora respondo en español.",
        "idioma_uso": "Uso: <code>/idioma es</code> o <code>/idioma en</code>.",
        "desconocido": "No conozco ese comando. Escribe /ayuda para ver la lista.",
        "error_prometheus": "⚠️ No pude consultar a Prometheus en este momento. Si persiste, revisa que el contenedor <code>prometheus</code> esté arriba.",
        "error_alertmanager": "⚠️ No pude crear el silencio en Alertmanager. Si persiste, revisa que el contenedor <code>alertmanager</code> esté arriba.",
        "min": "{n} min",
        "h": "{n} h",
        "seg": "{n} s",
    },
    "en": {
        "ayuda": (
            "🤖 <b>Monitoring assistant</b>\n"
            "/status — system summary right now\n"
            "/alerts — active alerts\n"
            "/silence &lt;alert&gt; &lt;time&gt; — pause notifications (e.g. <code>/silence cpu 30m</code>)\n"
            "/language es|en — change the language\n"
            "/help — this list\n\n"
            "Alerts: <code>app</code>, <code>cpu</code>, <code>ram</code>, <code>disk</code>. "
            "Time: <code>15m</code>, <code>1h</code>… (24h max)."
        ),
        "titulo_estado": "📋 <b>System status</b>",
        "app": "Target app",
        "app_arriba": "🟢 up",
        "app_caida": "🔴 down",
        "sin_datos": "⚪ no data",
        "cpu": "🖥️ CPU",
        "ram": "🧠 Memory",
        "disco": "💾 Disk",
        "swap": "🔁 Swap",
        "servicios": "🎯 Monitored services: {arriba}/{total} responding",
        "alertas_resumen": "🚨 Firing alerts: {n}",
        "sobre_umbral": "⚠️ above {u}%",
        "panel": "📊 Open dashboard: {url}",
        "sin_alertas": "✅ No active alerts.",
        "titulo_alertas": "🚨 <b>Active alerts</b>",
        "disparada": "firing",
        "pendiente": "⏳ pending",
        "hace": "{t} ago",
        "silencio_ok": "🔕 Silenced “{alerta}” for {dur}. No notifications for that alert until then.",
        "silencio_uso": "Usage: <code>/silence &lt;alert&gt; &lt;time&gt;</code>, for example <code>/silence cpu 30m</code>.\nAlerts: <code>app</code>, <code>cpu</code>, <code>ram</code>, <code>disk</code>.",
        "silencio_alerta_desconocida": "I don't know the alert “{alerta}”. Use <code>app</code>, <code>cpu</code>, <code>ram</code> or <code>disk</code>.",
        "silencio_tiempo_invalido": "I didn't understand the time “{tiempo}”. Use minutes or hours, for example <code>30m</code> or <code>2h</code> (24h max).",
        "idioma_ok": "🌐 Done, I will answer in English now.",
        "idioma_uso": "Usage: <code>/language es</code> or <code>/language en</code>.",
        "desconocido": "I don't know that command. Type /help to see the list.",
        "error_prometheus": "⚠️ I couldn't reach Prometheus right now. If it persists, check that the <code>prometheus</code> container is up.",
        "error_alertmanager": "⚠️ I couldn't create the silence in Alertmanager. If it persists, check that the <code>alertmanager</code> container is up.",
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


def parsear_comando(texto):
    """'/silenciar@MiBot cpu 30m' -> ('silenciar', ['cpu', '30m']). None si no es un comando."""
    texto = (texto or "").strip()
    if not texto.startswith("/"):
        return None
    partes = texto[1:].split()
    if not partes:
        return None
    nombre = partes[0].split("@", 1)[0].lower()
    return nombre, partes[1:]


# ---------------------------------------------------------------------------
# Clientes HTTP
# ---------------------------------------------------------------------------
def http_json(url, datos=None, timeout=10):
    cuerpo = None
    cabeceras = {"Accept": "application/json"}
    if datos is not None:
        cuerpo = json.dumps(datos).encode("utf-8")
        cabeceras["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=cuerpo, headers=cabeceras, method="POST" if cuerpo else "GET")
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


# ---------------------------------------------------------------------------
# Asistente
# ---------------------------------------------------------------------------
class Asistente:
    def __init__(self, chat_id, prometheus, alertmanager, telegram, idioma="es", grafana_url=""):
        self.chat_id = int(chat_id)
        self.prom = prometheus
        self.am = alertmanager
        self.tg = telegram
        self.idioma = normalizar_idioma(idioma)
        self.grafana_url = (grafana_url or "").rstrip("/")
        self.offset = 0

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

    # --- comandos ----------------------------------------------------------
    def responder(self, texto, usuario=None):
        cmd = parsear_comando(texto)
        if cmd is None:
            return None  # conversación normal del grupo: no se responde
        nombre, args = cmd
        accion = COMANDOS.get(nombre)
        if accion is None:
            return self.t["desconocido"]
        return getattr(self, "cmd_" + accion)(args, usuario or {})

    def cmd_ayuda(self, args, usuario):
        return self.t["ayuda"]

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

        def pct(clave):
            if v[clave] is None:
                return t["sin_datos"]
            texto = f"{v[clave]:.1f}%"
            if clave in UMBRAL and v[clave] > UMBRAL[clave]:
                texto += " " + t["sobre_umbral"].format(u=UMBRAL[clave])
            return texto

        lineas = [
            t["titulo_estado"],
            f"{t['app']}: {app}",
            f"{t['cpu']}: {pct('cpu')}",
            f"{t['ram']}: {pct('ram')}",
            f"{t['disco']}: {pct('disco')}",
            f"{t['swap']}: {pct('swap')}",
        ]
        if v["targets_total"]:
            lineas.append(t["servicios"].format(arriba=int(v["targets_arriba"] or 0), total=int(v["targets_total"])))
        if n_alertas is not None:
            lineas.append(t["alertas_resumen"].format(n=n_alertas))
        if self.grafana_url:
            lineas.append(t["panel"].format(url=html.escape(self._url_panel())))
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
            icono = "🔴" if etiquetas.get("severity") == "critical" else "🟠"
            resumen = anot.get(f"summary_{self.idioma}") or anot.get("summary") or etiquetas.get("alertname", "?")
            estado = t["disparada"] if a.get("state") == "firing" else t["pendiente"]
            cuando = ""
            if a.get("activeAt"):
                try:
                    hace = formatear_duracion(ahora - parsear_fecha(a["activeAt"]), t)
                    cuando = " · " + t["hace"].format(t=hace)
                except ValueError:
                    pass
            lineas.append(f"{icono} <b>{html.escape(resumen)}</b> — {estado}{cuando}")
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
        try:
            self.am.silenciar(alertname, duracion, f"asistente-telegram ({quien})",
                              f"Silencio creado desde Telegram por {quien}")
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
    return Asistente(
        chat_id=env["TELEGRAM_CHAT_ID"],
        prometheus=Prometheus(env.get("PROMETHEUS_URL", "http://prometheus:9090")),
        alertmanager=Alertmanager(env.get("ALERTMANAGER_URL", "http://alertmanager:9093")),
        telegram=Telegram(env["TELEGRAM_BOT_TOKEN"], env.get("TELEGRAM_API_URL", "https://api.telegram.org")),
        idioma=env.get("ALERT_LANG", "es"),
        grafana_url=env.get("GRAFANA_URL", ""),
    )


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
    asistente = desde_entorno()
    log.info("Asistente iniciado (idioma=%s). Esperando comandos…", asistente.idioma)
    pausa = 5
    while True:
        try:
            asistente.procesar_una_vez(espera=30)
            pausa = 5
        except Exception as e:  # noqa: BLE001 — el asistente no debe morir por un fallo de red
            log.warning("Error en el ciclo: %s. Reintento en %s s.", e, pausa)
            time.sleep(pausa)
            pausa = min(pausa * 2, 60)


if __name__ == "__main__":
    main()

"""
Pruebas del asistente sin Docker ni Internet.

Levanta servidores HTTP falsos de Prometheus, Alertmanager, Telegram y Discord en localhost
y recorre el ciclo completo: llega un comando -> el asistente consulta -> responde.

Ejecutar:  python -m unittest discover -s asistente -v
"""

import json
import socket
import threading
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import asistente as a

CHAT = -5000000001
TOKEN = "123456789:TOKEN-DE-PRUEBA"
DTOKEN = "DISCORD-TOKEN-DE-PRUEBA"
CANAL = "1400000000000000001"


class Falso:
    """Estado compartido de los servidores falsos."""

    def __init__(self):
        self.valores = {}            # expr PromQL -> valor (None = sin datos)
        self.alertas = []            # respuesta de /api/v1/alerts
        self.silencios = []          # cuerpos recibidos en /api/v2/silences
        self.updates = []            # actualizaciones pendientes de Telegram
        self.enviados = []           # mensajes enviados con sendMessage
        self.prometheus_caido = False
        self.discord = []            # mensajes del canal de Discord
        self.discord_enviados = []   # mensajes que el asistente publicó en Discord
        self.discord_agentes = set() # User-Agent recibidos por la API de Discord


def servidor(falso):
    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _json(self, codigo, datos):
            cuerpo = json.dumps(datos).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def _cuerpo(self):
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}")

        def _discord_autorizado(self):
            falso.discord_agentes.add(self.headers.get("User-Agent"))
            return self.headers.get("Authorization") == f"Bot {DTOKEN}"

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if u.path == f"/channels/{CANAL}/messages":
                if not self._discord_autorizado():
                    return self._json(401, {"message": "401: Unauthorized"})
                q = urllib.parse.parse_qs(u.query)
                limite = int(q["limit"][0])
                msgs = sorted(falso.discord, key=lambda m: int(m["id"]), reverse=True)  # más nuevo primero
                if "after" in q:
                    msgs = [m for m in msgs if int(m["id"]) > int(q["after"][0])]
                return self._json(200, msgs[:limite])
            if falso.prometheus_caido and u.path.startswith("/api/v1/"):
                return self._json(503, {"status": "error"})
            if u.path == "/api/v1/query":
                expr = urllib.parse.parse_qs(u.query)["query"][0]
                v = falso.valores.get(expr)
                res = [] if v is None else [{"metric": {}, "value": [0, str(v)]}]
                return self._json(200, {"status": "success", "data": {"resultType": "vector", "result": res}})
            if u.path == "/api/v1/alerts":
                return self._json(200, {"status": "success", "data": {"alerts": falso.alertas}})
            self._json(404, {})

        def do_POST(self):
            u = urllib.parse.urlparse(self.path)
            datos = self._cuerpo()
            if u.path == "/api/v2/silences":
                falso.silencios.append(datos)
                return self._json(200, {"silenceID": f"sil-{len(falso.silencios)}"})
            if u.path == f"/bot{TOKEN}/getUpdates":
                pendientes = [x for x in falso.updates if x["update_id"] >= datos.get("offset", 0)]
                return self._json(200, {"ok": True, "result": pendientes})
            if u.path == f"/channels/{CANAL}/messages":
                if not self._discord_autorizado():
                    return self._json(401, {"message": "401: Unauthorized"})
                falso.discord_enviados.append(datos)
                return self._json(200, {"id": "1"})
            if u.path == f"/bot{TOKEN}/sendMessage":
                falso.enviados.append(datos)
                return self._json(200, {"ok": True, "result": {}})
            self._json(404, {"ok": False, "description": "Not Found"})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def mensaje(update_id, texto, chat=CHAT, usuario="dave"):
    return {"update_id": update_id,
            "message": {"chat": {"id": chat}, "from": {"username": usuario}, "text": texto}}


class Base(unittest.TestCase):
    def setUp(self):
        self.falso = Falso()
        self.srv = servidor(self.falso)
        url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        self.bot = a.desde_entorno({
            "TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": str(CHAT),
            "PROMETHEUS_URL": url, "ALERTMANAGER_URL": url, "TELEGRAM_API_URL": url,
            "ALERT_LANG": "", "GRAFANA_URL": "http://IP_AZURE:3000",
        })
        f = self.falso.valores
        f[a.PROMQL["app"]] = 1
        f[a.PROMQL["cpu"]] = 12.34
        f[a.PROMQL["ram"]] = 35.0
        f[a.PROMQL["disco"]] = 20.5
        f[a.PROMQL["swap"]] = 0
        f[a.PROMQL["targets_arriba"]] = 4
        f[a.PROMQL["targets_total"]] = 4

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def comando(self, texto, **kw):
        n = len(self.falso.updates) + 1
        self.falso.updates.append(mensaje(n, texto, **kw))
        antes = len(self.falso.enviados)
        self.bot.procesar_una_vez(espera=0)
        nuevos = self.falso.enviados[antes:]
        return nuevos[-1]["text"] if nuevos else None


class CicloCompleto(Base):
    def test_estado_normal(self):
        r = self.comando("/estado")
        self.assertIn("Estado del sistema", r)
        self.assertIn("App objetivo: 🟢 <b>arriba</b>", r)
        self.assertIn("12.3%  █░░░░░░░░░", r)
        self.assertIn("<pre>", r)
        self.assertIn("4 de 4 respondiendo", r)
        self.assertIn("Alertas disparadas: 0", r)
        self.assertIn('<a href="http://IP_AZURE:3000/d/monitoreo-cloud">', r)
        self.assertEqual(self.falso.enviados[-1]["chat_id"], CHAT)
        self.assertEqual(self.falso.enviados[-1]["parse_mode"], "HTML")

    def test_estado_app_caida_y_cpu_sobre_umbral(self):
        self.falso.valores[a.PROMQL["app"]] = 0
        self.falso.valores[a.PROMQL["cpu"]] = 92.0
        r = self.comando("/estado")
        self.assertIn("🔴 <b>CAÍDA</b>", r)
        self.assertIn("92.0%  █████████░  ⚠️ sobre 75%", r)

    def test_estado_sin_datos(self):
        self.falso.valores[a.PROMQL["app"]] = None
        r = self.comando("/estado")
        self.assertIn("App objetivo: ⚪ sin datos", r)

    def test_prometheus_caido(self):
        self.falso.prometheus_caido = True
        self.assertIn("No pude consultar a Prometheus", self.comando("/estado"))
        self.assertIn("No pude consultar a Prometheus", self.comando("/alertas"))

    def test_otro_chat_se_ignora(self):
        self.assertIsNone(self.comando("/estado", chat=-999))
        self.assertEqual(self.falso.enviados, [])

    def test_texto_normal_no_responde(self):
        self.assertIsNone(self.comando("hola equipo"))

    def test_comando_con_nombre_del_bot(self):
        self.assertIn("Estado del sistema", self.comando("/estado@AlertasMonitoreoBot"))

    def test_comando_desconocido(self):
        self.assertIn("/ayuda", self.comando("/reiniciar"))

    def test_offset_avanza_y_no_repite(self):
        self.comando("/ayuda")
        enviados = len(self.falso.enviados)
        self.bot.procesar_una_vez(espera=0)  # sin mensajes nuevos
        self.assertEqual(len(self.falso.enviados), enviados)

    def test_alertas(self):
        # 3 min 30 s: margen para que "hace 3 min" no dependa de la velocidad del equipo
        hace_3min = (datetime.now(timezone.utc) - timedelta(minutes=3, seconds=30)).strftime("%Y-%m-%dT%H:%M:%S.123456789Z")
        self.falso.alertas = [
            {"labels": {"alertname": "HostUsoAltoCPU", "severity": "warning"},
             "annotations": {"summary_es": "CPU alta en la VM", "summary_en": "High CPU on the VM"},
             "state": "pending", "activeAt": hace_3min},
            {"labels": {"alertname": "AppObjetivoCaida", "severity": "critical"},
             "annotations": {"summary_es": "La app objetivo está caída", "summary_en": "The target app is down"},
             "state": "firing", "activeAt": hace_3min},
        ]
        r = self.comando("/alertas")
        lineas = r.split("\n")
        self.assertEqual(lineas[2], "🔴 <b>La app objetivo está caída</b>")
        self.assertIn("Crítica · disparada · hace 3 min", lineas[3])
        self.assertEqual(lineas[5], "🟠 <b>CPU alta en la VM</b>")
        self.assertIn("Aviso · ⏳ pendiente", lineas[6])

    def test_sin_alertas(self):
        self.assertIn("No hay alertas activas", self.comando("/alertas"))

    def test_silenciar(self):
        r = self.comando("/silenciar cpu 30m")
        self.assertIn("«CPU alta en la VM» no enviará avisos durante 30 min", r)
        s = self.falso.silencios[-1]
        self.assertEqual(s["matchers"][0]["value"], "HostUsoAltoCPU")
        inicio = a.parsear_fecha(s["startsAt"])
        fin = a.parsear_fecha(s["endsAt"])
        self.assertAlmostEqual((fin - inicio).total_seconds(), 1800, delta=1)
        self.assertIn("dave", s["createdBy"])

    def test_silenciar_errores(self):
        self.assertIn("Uso", self.comando("/silenciar"))
        self.assertIn("No conozco la alerta", self.comando("/silenciar red 10m"))
        self.assertIn("No entendí el tiempo", self.comando("/silenciar cpu 3d"))
        self.assertIn("No entendí el tiempo", self.comando("/silenciar cpu 25h"))
        self.assertEqual(self.falso.silencios, [])

    def test_idioma_ingles(self):
        self.assertIn("English", self.comando("/idioma en"))
        r = self.comando("/status")
        self.assertIn("System status", r)
        self.assertIn("🟢 <b>up</b>", r)
        self.assertIn("/d/monitoreo-cloud-en", r)
        self.assertIn("“High CPU on the VM” will not notify for 2 h", self.comando("/silence cpu 2h"))
        self.assertIn("español", self.comando("/language es"))

    def test_idioma_invalido(self):
        self.assertIn("Uso", self.comando("/idioma fr"))
        self.assertEqual(self.bot.idioma, "es")

    def test_escapa_html_en_textos_del_usuario(self):
        r = self.comando("/silenciar <b>x</b> 10m")
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", r)


class Formato(Base):
    def test_recursos_alineados(self):
        # Dentro del bloque monoespaciado no hay emojis antes de las barras: las columnas quedan alineadas
        r = self.comando("/estado")
        bloque = r.split("<pre>")[1].split("</pre>")[0].split("\n")
        self.assertEqual(len(bloque), 4)
        self.assertEqual({fila.index("%") for fila in bloque}, {13})

    def test_secciones_separadas(self):
        r = self.comando("/estado")
        self.assertIn("📋 <b>Estado del sistema</b>\n\n🌐 <b>Aplicación</b>", r)
        self.assertIn("\n\n🖥️ <b>Recursos de la VM</b>\n<pre>", r)


def discord_msg(id_, texto, usuario="dave", bot=False, webhook=False):
    m = {"id": str(id_), "content": texto, "author": {"username": usuario, "bot": bot}}
    if webhook:
        m["webhook_id"] = "9"
    return m


class DiscordCiclo(Base):
    def setUp(self):
        super().setUp()
        url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        self.bot = a.desde_entorno({
            "TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": str(CHAT),
            "PROMETHEUS_URL": url, "ALERTMANAGER_URL": url, "TELEGRAM_API_URL": url,
            "DISCORD_BOT_TOKEN": DTOKEN, "DISCORD_CHANNEL_ID": CANAL, "DISCORD_API_URL": url,
            "ALERT_LANG": "", "GRAFANA_URL": "http://IP_AZURE:3000",
        })

    def discord(self, *mensajes):
        self.falso.discord.extend(mensajes)
        antes = len(self.falso.discord_enviados)
        self.bot.procesar_discord_una_vez()
        return [m["content"] for m in self.falso.discord_enviados[antes:]]

    def test_estado_en_markdown(self):
        self.bot.procesar_discord_una_vez()  # canal vacío: arranca desde cero
        (r,) = self.discord(discord_msg(10, "!estado"))
        self.assertIn("**Estado del sistema**", r)
        self.assertIn("```\nCPU", r)
        self.assertIn("📊 Abrir el panel en Grafana: http://IP_AZURE:3000/d/monitoreo-cloud", r)
        self.assertNotIn("](", r)
        self.assertNotIn("<b>", r)
        enviado = self.falso.discord_enviados[-1]
        self.assertEqual(enviado["allowed_mentions"], {"parse": []})
        self.assertEqual(enviado["flags"], 4)
        self.assertEqual(self.falso.discord_agentes, {a.Discord.AGENTE})

    def test_barra_y_exclamacion(self):
        self.bot.procesar_discord_una_vez()
        r = self.discord(discord_msg(10, "/alertas"), discord_msg(11, "!ayuda"))
        self.assertEqual(len(r), 2)
        self.assertIn("No hay alertas activas", r[0])
        self.assertIn("`!estado`", r[1])

    def test_no_responde_mensajes_viejos(self):
        self.falso.discord.append(discord_msg(5, "!estado"))  # escrito antes de arrancar
        self.assertEqual(self.discord(), [])
        self.assertEqual(len(self.discord(discord_msg(6, "!estado"))), 1)

    def test_ignora_bots_webhooks_y_charla(self):
        self.bot.procesar_discord_una_vez()
        r = self.discord(discord_msg(10, "!estado", bot=True),
                         discord_msg(11, "/estado", webhook=True),
                         discord_msg(12, "hola equipo"))
        self.assertEqual(r, [])

    def test_no_repite_y_respeta_orden(self):
        self.bot.procesar_discord_una_vez()
        r = self.discord(discord_msg(21, "!idioma en"), discord_msg(20, "!idioma es"))
        self.assertIn("español", r[0])  # el 20 se procesa antes que el 21
        self.assertIn("English", r[1])
        self.assertEqual(self.discord(), [])

    def test_silencio_desde_discord(self):
        self.bot.procesar_discord_una_vez()
        (r,) = self.discord(discord_msg(10, "!silenciar disco 15m", usuario="maria"))
        self.assertIn("«Disco de la VM lleno pronto» no enviará avisos durante 15 min", r)
        s = self.falso.silencios[-1]
        self.assertEqual(s["createdBy"], "asistente-discord (maria)")
        self.assertIn("Discord", s["comment"])

    def test_token_no_aparece_en_errores(self):
        dc = a.Discord(DTOKEN, "http://127.0.0.1:9")  # puerto cerrado
        with self.assertRaises(RuntimeError) as ctx:
            dc.enviar(CANAL, "x")
        self.assertNotIn(DTOKEN, str(ctx.exception))

    def test_token_incorrecto(self):
        dc = a.Discord("otro", f"http://127.0.0.1:{self.srv.server_address[1]}")
        with self.assertRaises(RuntimeError) as ctx:
            dc.mensajes(CANAL)
        self.assertIn("HTTP 401", str(ctx.exception))
        self.assertNotIn("otro", str(ctx.exception))

    def test_discord_es_opcional(self):
        self.assertIsNone(a.desde_entorno({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "1"}).dc)
        with self.assertLogs("asistente", "WARNING"):
            solo_token = a.desde_entorno({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "1",
                                          "DISCORD_BOT_TOKEN": DTOKEN})
        self.assertIsNone(solo_token.dc)


def frame(datos, opcode=1):
    """Trama WebSocket del servidor (sin máscara)."""
    n = len(datos)
    if n < 126:
        cab = bytes([0x80 | opcode, n])
    elif n < 65536:
        cab = bytes([0x80 | opcode, 126]) + n.to_bytes(2, "big")
    else:
        cab = bytes([0x80 | opcode, 127]) + n.to_bytes(8, "big")
    return cab + datos


def leer_frame_cliente(conn):
    b0, b1 = conn.recv(1)[0], conn.recv(1)[0]
    assert b1 & 0x80, "el cliente debe enmascarar"
    n = b1 & 0x7F
    if n == 126:
        n = int.from_bytes(conn.recv(2), "big")
    mascara = conn.recv(4)
    datos = b""
    while len(datos) < n:
        datos += conn.recv(n - len(datos))
    return b0 & 0x0F, bytes(c ^ mascara[i % 4] for i, c in enumerate(datos))


class GatewayDiscord(unittest.TestCase):
    def gateway_falso(self, respuesta):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        recibido = {}

        def atender():
            conn, _ = srv.accept()
            with conn:
                pedido = b""
                while not pedido.endswith(b"\r\n\r\n"):
                    pedido += conn.recv(1)
                recibido["pedido"] = pedido.decode()
                conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n\r\n")
                conn.sendall(frame(json.dumps({"op": 10, "d": {"heartbeat_interval": 41250}}).encode()))
                recibido["identify"] = json.loads(leer_frame_cliente(conn)[1])
                conn.sendall(respuesta)
                try:
                    recibido["cierre"] = leer_frame_cliente(conn)[0]
                except (OSError, IndexError):
                    pass
            srv.close()

        hilo = threading.Thread(target=atender, daemon=True)
        hilo.start()
        return srv.getsockname()[1], recibido, hilo

    def test_identifica_y_cierra(self):
        # READY grande (> 125 bytes) para probar la longitud extendida
        ready = json.dumps({"op": 0, "t": "READY", "d": {"relleno": "x" * 500}}).encode()
        puerto, recibido, hilo = self.gateway_falso(frame(ready))
        a.identificar_gateway(DTOKEN, host="127.0.0.1", puerto=puerto, tls=False, timeout=5)
        hilo.join(5)
        self.assertIn("Upgrade: websocket", recibido["pedido"])
        self.assertEqual(recibido["identify"]["op"], 2)
        self.assertEqual(recibido["identify"]["d"]["token"], DTOKEN)
        self.assertEqual(recibido["identify"]["d"]["intents"], 0)
        self.assertEqual(recibido["cierre"], 8)

    def test_token_rechazado(self):
        puerto, _, hilo = self.gateway_falso(frame((4004).to_bytes(2, "big") + b"Authentication failed", opcode=8))
        with self.assertRaises(RuntimeError) as ctx:
            a.identificar_gateway(DTOKEN, host="127.0.0.1", puerto=puerto, tls=False, timeout=5)
        hilo.join(5)
        self.assertIn("4004", str(ctx.exception))
        self.assertNotIn(DTOKEN, str(ctx.exception))


class Utilidades(unittest.TestCase):
    def test_duraciones(self):
        self.assertEqual(a.parsear_duracion("30m"), timedelta(minutes=30))
        self.assertEqual(a.parsear_duracion("45"), timedelta(minutes=45))
        self.assertEqual(a.parsear_duracion("2h"), timedelta(hours=2))
        self.assertEqual(a.parsear_duracion("24h"), timedelta(hours=24))
        for malo in ("0m", "25h", "1d", "abc", "", "-5m"):
            self.assertIsNone(a.parsear_duracion(malo), malo)

    def test_formato_duracion(self):
        t = a.TEXTOS["es"]
        self.assertEqual(a.formatear_duracion(timedelta(seconds=40), t), "40 s")
        self.assertEqual(a.formatear_duracion(timedelta(minutes=90), t), "1 h 30 min")

    def test_html_a_discord(self):
        self.assertEqual(a.html_a_discord("<b>x</b> <code>y</code> &lt;z&gt;"), "**x** `y` <z>")
        self.assertEqual(a.html_a_discord('<a href="http://h/d">Abrir →</a>'), "Abrir: http://h/d")
        self.assertEqual(a.html_a_discord("<pre>a\nb</pre>"), "```\na\nb\n```")

    def test_barra(self):
        self.assertEqual(a.barra(0), "░" * 10)
        self.assertEqual(a.barra(21.6), "██" + "░" * 8)
        self.assertEqual(a.barra(100), "█" * 10)
        self.assertEqual(a.barra(130), "█" * 10)

    def test_prefijos(self):
        self.assertIsNone(a.parsear_comando("!estado"))
        self.assertEqual(a.parsear_comando("!estado", ("/", "!")), ("estado", []))
        self.assertIsNone(a.parsear_comando(""))

    def test_idioma_por_defecto(self):
        self.assertEqual(a.normalizar_idioma(""), "es")
        self.assertEqual(a.normalizar_idioma("EN"), "en")
        self.assertEqual(a.normalizar_idioma("fr"), "es")

    def test_faltan_variables(self):
        with self.assertRaises(SystemExit):
            a.desde_entorno({"TELEGRAM_CHAT_ID": "1"})

    def test_token_no_aparece_en_errores(self):
        tg = a.Telegram(TOKEN, "http://127.0.0.1:9")  # puerto cerrado
        with self.assertRaises(RuntimeError) as ctx:
            tg.enviar(1, "x")
        self.assertNotIn("TOKEN-DE-PRUEBA", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

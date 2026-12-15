"""
Pruebas del asistente sin Docker ni Internet.

Levanta servidores HTTP falsos de Prometheus, Alertmanager y Telegram en localhost
y recorre el ciclo completo: llega un comando -> el asistente consulta -> responde.

Ejecutar:  python -m unittest discover -s asistente -v
"""

import json
import threading
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import asistente as a

CHAT = -5000000001
TOKEN = "123456789:TOKEN-DE-PRUEBA"


class Falso:
    """Estado compartido de los servidores falsos."""

    def __init__(self):
        self.valores = {}            # expr PromQL -> valor (None = sin datos)
        self.alertas = []            # respuesta de /api/v1/alerts
        self.silencios = []          # cuerpos recibidos en /api/v2/silences
        self.updates = []            # actualizaciones pendientes de Telegram
        self.enviados = []           # mensajes enviados con sendMessage
        self.prometheus_caido = False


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

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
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
        self.assertIn("🟢 arriba", r)
        self.assertIn("12.3%", r)
        self.assertIn("4/4", r)
        self.assertIn("Alertas disparadas: 0", r)
        self.assertIn("http://IP_AZURE:3000/d/monitoreo-cloud", r)
        self.assertEqual(self.falso.enviados[-1]["chat_id"], CHAT)
        self.assertEqual(self.falso.enviados[-1]["parse_mode"], "HTML")

    def test_estado_app_caida_y_cpu_sobre_umbral(self):
        self.falso.valores[a.PROMQL["app"]] = 0
        self.falso.valores[a.PROMQL["cpu"]] = 92.0
        r = self.comando("/estado")
        self.assertIn("🔴 caída", r)
        self.assertIn("92.0% ⚠️ sobre el 75%", r)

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
        self.assertIn("🔴 <b>La app objetivo está caída</b> — disparada · hace 3 min", lineas[1])
        self.assertIn("🟠 <b>CPU alta en la VM</b> — ⏳ pendiente", lineas[2])

    def test_sin_alertas(self):
        self.assertIn("No hay alertas activas", self.comando("/alertas"))

    def test_silenciar(self):
        r = self.comando("/silenciar cpu 30m")
        self.assertIn("Silencié «CPU alta en la VM» durante 30 min", r)
        s = self.falso.silencios[-1]
        self.assertEqual(s["matchers"][0]["value"], "HostUsoAltoCPU")
        inicio = a.parsear_fecha(s["startsAt"])
        fin = a.parsear_fecha(s["endsAt"])
        self.assertAlmostEqual((fin - inicio).total_seconds(), 1800, delta=1)
        self.assertIn("dave", s["createdBy"])

    def test_silenciar_errores(self):
        self.assertIn("Uso:", self.comando("/silenciar"))
        self.assertIn("No conozco la alerta", self.comando("/silenciar red 10m"))
        self.assertIn("No entendí el tiempo", self.comando("/silenciar cpu 3d"))
        self.assertIn("No entendí el tiempo", self.comando("/silenciar cpu 25h"))
        self.assertEqual(self.falso.silencios, [])

    def test_idioma_ingles(self):
        self.assertIn("English", self.comando("/idioma en"))
        r = self.comando("/status")
        self.assertIn("System status", r)
        self.assertIn("🟢 up", r)
        self.assertIn("/d/monitoreo-cloud-en", r)
        self.assertIn("Silenced “High CPU on the VM” for 2 h", self.comando("/silence cpu 2h"))
        self.assertIn("español", self.comando("/language es"))

    def test_idioma_invalido(self):
        self.assertIn("Uso:", self.comando("/idioma fr"))
        self.assertEqual(self.bot.idioma, "es")

    def test_escapa_html_en_textos_del_usuario(self):
        r = self.comando("/silenciar <b>x</b> 10m")
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", r)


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

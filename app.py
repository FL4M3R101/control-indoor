from flask import Flask, render_template, jsonify, request, Response
import paho.mqtt.client as mqtt
import json
import tempfile

app = Flask(__name__)

# --- CONFIGURACIÓN ---
MQTT_BROKER = "obe16bf3.aka.us-east-1.emqxsl.com"
MQTT_PORT = 8883
MQTT_USER = "Indoor"
MQTT_PASS = "plantas2026"
CLAVE_WEB = "plantas2026"
# ---------------------

CA_CERT = """-----BEGIN CERTIFICATE-----
MIIDjjCCAnagAwIBAgIQAzrx5qcRqaC7KGSxHQn65TANBgkqhkiG9w0BAQsFADBh
MQswCQYDVQQGEwJVUzEVMBMGA1UEChMMRGlnaUNlcnQgSW5jMRkwFwYDVQQLExB3
d3cuZGlnaWNlcnQuY29tMSAwHgYDVQQDExdEaWdpQ2VydCBHbG9iYWwgUm9vdCBH
MjAeFw0xMzA4MDExMjAwMDBaFw0zODAxMTUxMjAwMDBaMGExCzAJBgNVBAYTAlVT
MRUwEwYDVQQKEwxEaWdpQ2VydCBJbmMxGTAXBgNVBAsTEHd3dy5kaWdpY2VydC5j
b20xIDAeBgNVBAMTF0RpZ2lDZXJ0IEdsb2JhbCBSb290IEcyMIIBIjANBgkqhkiG
9w0BAQEFAAOCAQ8AMIIBCgKCAQEAuzfNNNx7a8myaJCtSnX/RrohCgiN9RlUyfuI
2/Ou8jqJkTx65qsGGmvPrC3oXgkkRLpimn7Wo6h+4FR1IAWsULecYxpsMNzaHxmx
1x7e/dfgy5SDN67sH0NO3Xss0r0upS/kqbitOtSZpLYl6ZtrAGCSYP9PIUkY92eQ
q2EGnI/yuum06ZIya7XzV+hdG82MHauVBJVJ8zUtluNJbd134/tJS7SsVQepj5Wz
tCO7TG1F8PapspUwtP1MVYwnSlcUfIKdzXOS0xZKBgyMUNGPHgm+F6HmIcr9g+UQ
vIOlCsRnKPZzFBQ9RnbDhxSJITRNrw9FDKZJobq7nMWxM4MphQIDAQABo0IwQDAP
BgNVHRMBAf8EBTADAQH/MA4GA1UdDwEB/wQEAwIBhjAdBgNVHQ4EFgQUTiJUIBiV
5uNu5g/6+rkS7QYXjzkwDQYJKoZIhvcNAQELBQADggEBAGBnKJRvDkhj6zHd6mcY
1Yl9PMWLSn/pvtsrF9+wX3N3KjITOYFnQoQj8kVnNeyIv/iPsGEMNKSuIEyExtv4
NeF22d+mQrvHRAiGfzZ0JFrabA0UWTW98kndth/Jsw1HKj2ZL7tcu7XUIOGZX1NG
Fdtom/DzMNU+MeKNhJ7jitralj41E6Vf8PlwUHBHQRFXGU7Aj64GxJUTFy8bJZ91
8rGOmaFvE7FBcf6IKshPECBV1/MUReXgRPTqh5Uykw7+U0b6LJ3/iyK5S9kJRaTe
pLiaWN0bfVKfjllDiIGknibVb63dDcY3fe0Dkhvld1927jyNxF1WW6LZZm6zNTfl
MrY=
-----END CERTIFICATE-----"""

ca_file = tempfile.NamedTemporaryFile(delete=False, suffix=".crt")
ca_file.write(CA_CERT.encode("utf-8"))
ca_file.close()

datos_indoor = {
    "sensores": {"s1": 0, "s2": 0, "s3": 0, "temp": 0.0, "hum": 0.0},
    "estado": {"bomba_activa": False, "clima_activo": False}
}

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="Web_Render_Indoor")
client.username_pw_set(MQTT_USER, MQTT_PASS)
client.tls_set(ca_certs=ca_file.name)

def on_connect(client, userdata, flags, reason_code, properties):
    print("Conectado a EMQX con codigo:", reason_code, flush=True)
    client.subscribe("indoor/sensores")

def on_message(client, userdata, msg):
    global datos_indoor
    try:
        recibido = json.loads(msg.payload.decode())
        datos_indoor["sensores"]["s1"] = recibido.get("s1", 0)
        datos_indoor["sensores"]["s2"] = recibido.get("s2", 0)
        datos_indoor["sensores"]["s3"] = recibido.get("s3", 0)
        datos_indoor["sensores"]["temp"] = recibido.get("temp", 0.0)
        datos_indoor["sensores"]["hum"] = recibido.get("hum", 0.0)
        datos_indoor["estado"]["bomba_activa"] = recibido.get("bomba_activa", False)
    except Exception as e:
        print("Error leyendo JSON:", e, flush=True)

client.on_connect = on_connect
client.on_message = on_message
client.connect_async(MQTT_BROKER, MQTT_PORT, 60)
client.loop_start()

@app.before_request
def proteger_pagina():
    auth = request.authorization
    if not auth or auth.password != CLAVE_WEB:
        return Response(
            'Acceso restringido. Ingresá cualquier usuario y la contraseña del Indoor.', 401,
            {'WWW-Authenticate': 'Basic realm="Control Indoor"'}
        )

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/datos')
def obtener_datos():
    return jsonify(datos_indoor)

@app.route('/bomba/<accion>')
def control_bomba(accion):
    if accion in ['on', 'off']:
        client.publish("indoor/bomba", accion)
        datos_indoor["estado"]["bomba_activa"] = (accion == 'on')
    return jsonify(datos_indoor["estado"])

@app.route('/config', methods=['GET', 'POST'])
def actualizar_config():
    if request.method == 'POST':
        body = request.get_json(silent=True) or {}
        auto = 1 if body.get('modo_auto') else 0
        hum = float(body.get('min_humedad', 35))
        temp = float(body.get('max_temp', 28))
    else:
        auto = int(request.args.get('auto', '0'))
        hum = float(request.args.get('hum', '35'))
        temp = float(request.args.get('temp', '28'))

    payload = json.dumps({"auto": auto, "hum": hum, "temp": temp})
    client.publish("indoor/config", payload)
    return "OK"

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)

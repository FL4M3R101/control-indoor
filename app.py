from flask import Flask, render_template, jsonify, request, Response
import paho.mqtt.client as mqtt
import json
import ssl

app = Flask(__name__)

# --- CONFIGURACIÓN (COMPLETÁ TUS DATOS ACÁ) ---
MQTT_BROKER = "https://obe16bf3.aka.us-east-1.emqxsl.com" # Tu dirección exacta de EMQX
MQTT_PORT = 8883
MQTT_USER = "indoor"          # Poné el usuario que creaste recién en EMQX
MQTT_PASS = "TU_CLAVE_EMQX"   # Poné la contraseña que creaste recién en EMQX
CLAVE_WEB = "plantas2026"     # Contraseña que le pedirá la página a quienes entren
# ----------------------------------------------

datos_indoor = {
    "s1": 0, "s2": 0, "s3": 0,
    "temp": 0.0, "hum": 0.0,
    "bomba_activa": False
}

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.username_pw_set(MQTT_USER, MQTT_PASS)
client.tls_set(cert_reqs=ssl.CERT_NONE)

def on_connect(client, userdata, flags, reason_code, properties):
    client.subscribe("indoor/sensores")

def on_message(client, userdata, msg):
    global datos_indoor
    try:
        datos_indoor = json.loads(msg.payload.decode())
    except Exception:
        pass

client.on_connect = on_connect
client.on_message = on_message
client.connect_async(MQTT_BROKER, MQTT_PORT, 60)
client.loop_start()

# Pide contraseña al entrar al link para que solo entren personas autorizadas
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

@app.route('/bomba')
def control_bomba():
    estado = request.args.get('estado')
    if estado in ['on', 'off']:
        client.publish("indoor/bomba", estado)
        datos_indoor["bomba_activa"] = (estado == 'on')
    return jsonify(bomba_activa=datos_indoor["bomba_activa"])

@app.route('/config')
def actualizar_config():
    auto = request.args.get('auto', '0')
    hum = request.args.get('hum', '35')
    payload = json.dumps({"auto": int(auto), "hum": float(hum)})
    client.publish("indoor/config", payload)
    return "OK"

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)

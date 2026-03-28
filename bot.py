import os
from flask import Flask, request, Response
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime
import logging

# Configurar logs
logging.basicConfig(level=logging.INFO)

# ========== CONFIGURACIÓN ==========
# Variables de entorno (para Render)
ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID")
AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_NUMBER = os.environ.get("TWILIO_WHATSAPP_NUMBER")
MY_NUMBER = os.environ.get("MY_WHATSAPP_NUMBER")

# ========== LISTA BLANCA ==========
# Números autorizados (formato internacional sin +)
# Ejemplo: "584168939261"
AUTHORIZED_NUMBERS = [
    "584168939261",  # Tu número principal
    # Agrega más números aquí si quieres, por ejemplo:
    # "584168939262",  # Otro número autorizado
]

# ========== VALORES PARA PRUEBA LOCAL ==========
# Si estás probando localmente y no tienes variables de entorno
if not all([ACCOUNT_SID, AUTH_TOKEN, TWILIO_WHATSAPP_NUMBER]):
    logging.warning("⚠️ Usando valores de prueba locales. No subas esto a GitHub!")
    ACCOUNT_SID = "AC123"  # Reemplaza con tu Account SID para pruebas
    AUTH_TOKEN = "auth123"  # Reemplaza con tu Auth Token
    TWILIO_WHATSAPP_NUMBER = "+14155238886"
    if not MY_NUMBER:
        MY_NUMBER = "584168939261"

# Cliente de Twilio
client = Client(ACCOUNT_SID, AUTH_TOKEN)

# App Flask
app = Flask(__name__)

# Estado del relé (luego lo conectaremos al ESP32)
rele_estado = "apagado"

# ========== FUNCIÓN PARA VERIFICAR AUTORIZACIÓN ==========
def esta_autorizado(numero):
    """Verifica si un número está en la lista blanca"""
    # Limpiar el número (quitar + si lo tiene)
    numero_limpio = numero.replace("+", "")
    return numero_limpio in AUTHORIZED_NUMBERS

# ========== FUNCIÓN PARA ENVIAR MENSAJES ==========
def enviar_mensaje(numero, mensaje):
    """Envía un mensaje usando Twilio WhatsApp API"""
    try:
        message = client.messages.create(
            from_=f'whatsapp:{TWILIO_WHATSAPP_NUMBER}',
            body=mensaje,
            to=f'whatsapp:{numero}'
        )
        logging.info(f"✅ Mensaje enviado a {numero}")
        return True
    except Exception as e:
        logging.error(f"❌ Error al enviar mensaje: {e}")
        return False

# ========== FUNCIONES PROGRAMADAS ==========
def enviar_buenos_dias():
    """Envía buenos días a los números autorizados"""
    hora_actual = datetime.now().strftime("%H:%M")
    mensaje = f"🌞 ¡Buenos días! 🌞\nQue tengas un excelente día. Son las {hora_actual}\n\nRelé: {rele_estado}"
    
    # Enviar a todos los números autorizados
    for numero in AUTHORIZED_NUMBERS:
        enviar_mensaje(f"+{numero}", mensaje)

def enviar_buenas_noches():
    """Envía buenas noches a los números autorizados"""
    hora_actual = datetime.now().strftime("%H:%M")
    mensaje = f"🌙 ¡Buenas noches! 🌙\nQue descanses. Son las {hora_actual}\n\nRelé: {rele_estado}"
    
    for numero in AUTHORIZED_NUMBERS:
        enviar_mensaje(f"+{numero}", mensaje)

# ========== CONFIGURAR PROGRAMADOR ==========
scheduler = BackgroundScheduler()
# Activa los horarios (descomenta cuando quieras que funcionen)
# scheduler.add_job(enviar_buenos_dias, 'cron', hour=8, minute=0)
# scheduler.add_job(enviar_buenas_noches, 'cron', hour=21, minute=0)
scheduler.start()

# ========== WEBHOOK PARA RECIBIR MENSAJES ==========
@app.route("/whatsapp", methods=["POST"])
def whatsapp_webhook():
    """Endpoint que Twilio llama cuando llega un mensaje"""
    global rele_estado
    
    # Obtener datos del mensaje
    incoming_msg = request.values.get("Body", "").lower().strip()
    sender = request.values.get("From", "").replace("whatsapp:", "")
    
    logging.info(f"📨 Mensaje de {sender}: {incoming_msg}")
    
    # Crear respuesta
    resp = MessagingResponse()
    msg = resp.message()
    
    # ========== VERIFICAR AUTORIZACIÓN ==========
    if not esta_autorizado(sender):
        msg.body("🔒 *No autorizado*\n\nEste bot es privado. No tienes permisos para usarlo.")
        logging.warning(f"🚫 Intento no autorizado de {sender}")
        return Response(str(resp), mimetype="application/xml")
    
    # ========== COMANDOS DE CONTROL ==========
    if incoming_msg == "encender" or incoming_msg == "enciende":
        rele_estado = "encendido"
        msg.body(f"🔌 *Relé ENCENDIDO*\n\nEstado actual: {rele_estado}")
        logging.info(f"⚡ Relé encendido por {sender}")
        
    elif incoming_msg == "apagar" or incoming_msg == "apaga":
        rele_estado = "apagado"
        msg.body(f"🔌 *Relé APAGADO*\n\nEstado actual: {rele_estado}")
        logging.info(f"⚡ Relé apagado por {sender}")
        
    elif incoming_msg == "estado":
        msg.body(f"📊 *Estado del relé:* {rele_estado}")
    
    # ========== COMANDOS DE INFORMACIÓN ==========
    elif incoming_msg == "hola":
        msg.body("👋 ¡Hola! Bot de control IoT activo.\n\n📋 *Comandos:*\n- encender\n- apagar\n- estado\n- ayuda")
        
    elif incoming_msg == "ayuda" or incoming_msg == "comandos":
        msg.body("📋 *Comandos disponibles:*\n\n🔌 *Control:*\n• encender\n• apagar\n• estado\n\n💬 *Info:*\n• hola\n• ayuda\n\n📞 *Autorizado:* Tu número está en la lista blanca.")
    
    elif "gracias" in incoming_msg:
        msg.body("😊 ¡De nada! Estoy para ayudarte.")
    
    elif "buenos dias" in incoming_msg:
        msg.body(f"🌞 ¡Buenos días! El relé está {rele_estado}.")
    
    elif "buenas noches" in incoming_msg:
        msg.body(f"🌙 Buenas noches. El relé está {rele_estado}.")
    
    else:
        msg.body("🤖 No entendí tu mensaje.\n\nEnvía *ayuda* para ver los comandos disponibles.")
    
    return Response(str(resp), mimetype="application/xml")

# ========== RUTAS ADICIONALES ==========
@app.route("/")
def home():
    return "🤖 Bot de WhatsApp IoT funcionando! | Autorizados: " + ", ".join(AUTHORIZED_NUMBERS)

@app.route("/status")
def status():
    return f"Relé: {rele_estado} | Bot activo ✅ | Autorizados: {len(AUTHORIZED_NUMBERS)}"

# ========== INICIO ==========
if __name__ == "__main__":
    print("🤖 ¡Bot de WhatsApp IoT iniciado!")
    print(f"📱 Número de Twilio: {TWILIO_WHATSAPP_NUMBER}")
    print(f"👥 Números autorizados: {AUTHORIZED_NUMBERS}")
    print("📋 Comandos: encender, apagar, estado, ayuda, hola")
    print("🌐 Servidor en http://0.0.0.0:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def generar_certificado_tv(ficha_texto, plataforma, codigo_ingresado):
    nombre_display = plataforma.upper()
    mensaje = (
        f"⚡ <b>THE KING STREAM AM • CONEXÃO REALIZADA</b>\n"
        f"✦ <b>CERTIFICADO DE ATIVAÇÃO ({nombre_display})</b>\n"
        f"│ • <b>Dispositivo:</b> Smart TV\n"
        f"│ • <b>Código de Sessão:</b> {codigo_ingresado}\n"
        f"│ • <b>Status Operacional:</b> ONLINE 🟢"
    )
    teclado = InlineKeyboardMarkup([[InlineKeyboardButton("🏠 Menu Principal", callback_data="actualizar_menu")]])
    return mensaje, teclado

def generar_pantalla_tv(plataforma):
    texto = (
        f"📺 <b>VINCULACIÓN SMART TV — {plataforma.upper()}</b>\n\n"
        "Escribe y envíame en este chat el código que aparece en tu televisor:"
    )
    teclado = InlineKeyboardMarkup([[InlineKeyboardButton("❌ Cancelar", callback_data="cancelar_codigo")]])
    return texto, teclado


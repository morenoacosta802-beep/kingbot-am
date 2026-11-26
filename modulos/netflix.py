
import re
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def generar_certificado_tv(ficha_texto, codigo_ingresado):
    plan_match = re.search(r"(?:Plano|Plan|Subscription):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)
    pais_match = re.search(r"(?:País|Pais|Country):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)

    plan_val = plan_match.group(1).strip() if plan_match else "Premium Ultra HD"
    pais_val = pais_match.group(1).strip() if pais_match else "Brasil"

    mensaje = (
        "⚡ <b>THE KING STREAM AM • CONEXÃO REALIZADA</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "<blockquote>"
        "✦ <b>CERTIFICADO DE ATIVAÇÃO (NETFLIX)</b>\n"
        "│ • <b>Dispositivo:</b> Smart TV\n"
        f"│ • <b>Código de Sessão:</b> {codigo_ingresado}\n"
        f"│ • <b>Região do Servidor:</b> {pais_val} 🟢\n"
        f"│ • <b>Plano Vinculado:</b> {plan_val}\n"
        "│ • <b>Status Operacional:</b> ONLINE 🟢\n"
        "</blockquote>\n\n"
        "🍿 <b>Sua TV já está pronta para assistir à NETFLIX!</b>\n"
        "Se a tela demorar a sincronizar, saia e abra o app da Smart TV novamente."
    )

    teclado = InlineKeyboardMarkup([
        [InlineKeyboardButton("📺 Nova Ativação (NETFLIX)", callback_data="btn_netflix")],
        [InlineKeyboardButton("🏠 Menu Principal", callback_data="actualizar_menu")]
    ])
    return mensaje, teclado

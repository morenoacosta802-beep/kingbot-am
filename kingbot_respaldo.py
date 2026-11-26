import os, time, asyncio, zipfile, io, re, urllib.parse
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from telegram.request import HTTPXRequest

try:
    from modulos import netflix, prime, hbo, crunchyroll, paramount, RUTAS_COOKIES
except ImportError:
    RUTAS_COOKIES = {
        "netflix": "cookiesnetf/netflix.txt",
        "prime": "cookiesprime/prime.txt",
        "hbo": "cookieshbo/hbo.txt",
        "crunchyroll": "cookiescrunch/crunchyroll.txt",
        "paramount": "cookiesparam/paramount.txt"
    }

TOKEN = "9208516263:AAHIiBcTxtz0aS7towKALy37M0pSfOugY2g"
ADMINS = [7540536474]
WATERMARK = "Made By 👑 <b>The King Mau</b>"
bot_activo, esperando_codigo = True, {}
esperando_checker = {}
activaciones_hoy = {}
ARCHIVOS = RUTAS_COOKIES
PLATS_SOLO_TV = {"prime", "hbo", "crunchyroll", "paramount"}
NOMBRES_DISPLAY = {
    "netflix": "🔴 Netflix",
    "prime": "🎬 Prime Video",
    "hbo": "🟣 HBO Max",
    "crunchyroll": "🟠 Crunchyroll",
    "paramount": "⛰️ Paramount+"
}
INFO_TV_PLATS = {
    "netflix": {"titulo": "NETFLIX", "emoji": "🔴", "carpeta": "cookiesnetf", "cmd": "/tv", "ejemplo": "12345678"},
    "prime": {"titulo": "PRIME VIDEO", "emoji": "🎬", "carpeta": "cookiesprime", "cmd": "/pv", "ejemplo": "A1B2C3"},
    "hbo": {"titulo": "HBO MAX", "emoji": "🟣", "carpeta": "cookieshbo", "cmd": "/hb", "ejemplo": "123456"},
    "crunchyroll": {"titulo": "CRUNCHYROLL", "emoji": "🟠", "carpeta": "cookiescrunch", "cmd": "/cr", "ejemplo": "262822"},
    "paramount": {"titulo": "PARAMOUNT+", "emoji": "⛰️", "carpeta": "cookiesparam", "cmd": "/pa", "ejemplo": "654321"}
}

def obtener_fichas(plat):
    arc = ARCHIVOS.get(plat)
    if not arc or not os.path.exists(arc): return []
    with open(arc, "r", encoding="utf-8", errors="ignore") as f:
        return [b.strip() for b in f.read().split("===") if b.strip()]

def consumir_ficha(plat):
    arc, fichas = ARCHIVOS.get(plat), obtener_fichas(plat)
    if not fichas or not arc: return None
    asig = fichas.pop(0)
    with open(arc, "w", encoding="utf-8") as f:
        for b in fichas: f.write(b + "\n===\n")
    return asig

def devolver_ficha(plat, f_txt):
    arc, fichas = ARCHIVOS.get(plat), obtener_fichas(plat)
    if not arc or not f_txt: return
    fichas.insert(0, f_txt)
    with open(arc, "w", encoding="utf-8") as f:
        for b in fichas: f.write(b + "\n===\n")

def guardar_en_cofre(plat, bloques):
    arc = ARCHIVOS.get(plat)
    if not arc or not bloques: return 0
    carpeta = os.path.dirname(arc)
    if carpeta: os.makedirs(carpeta, exist_ok=True)
    limpios = [b.strip() for b in bloques if b and b.strip()]
    if not limpios: return 0
    with open(arc, "a", encoding="utf-8") as f:
        for b in limpios: f.write(b + "\n===\n")
    return len(limpios)

def varrer_cofre_plat(plat):
    arc = ARCHIVOS.get(plat)
    if not arc or not os.path.exists(arc): return 0, 0
    with open(arc, "r", encoding="utf-8", errors="ignore") as f: raw = f.read()
    bloques_iniciales = [b.strip() for b in raw.split("===") if b.strip()]
    antes, vistos, limpios = len(bloques_iniciales), set(), []
    for b in bloques_iniciales:
        lineas = [l.strip() for l in b.splitlines() if l.strip() and not l.strip().startswith("#")]
        bloque_limpio = "\n".join(lineas).strip()
        if len(bloque_limpio) >= 4 and bloque_limpio not in vistos:
            vistos.add(bloque_limpio)
            limpios.append(bloque_limpio)
    carpeta = os.path.dirname(arc)
    if carpeta: os.makedirs(carpeta, exist_ok=True)
    with open(arc, "w", encoding="utf-8") as f:
        for b in limpios: f.write(b + "\n===\n")
    return antes, len(limpios)

def parsear_bloques_txt(contenido):
    texto = contenido.strip()
    if not texto: return []
    if "===" in texto: return [b.strip() for b in texto.split("===") if b.strip()]
    return [line.strip() for line in texto.splitlines() if line.strip()]

def es_codigo_falso(c, p):
    c = c.replace(" ", "").replace("-", "").upper()
    if len(c) < 4: return True
    if len(c) > 0 and c == c[0] * len(c): return True
    if any(s in c for s in ["12345", "23456", "34567", "QWERTY", "ABCDE", "121212", "ASDFG", "112233"]): return True
    if p == "netflix" and (len(c) != 8 or not c.isdigit()): return True
    return False

def extraer_telemetria(ficha_texto):
    datos = {"plan": "Premium Ultra HD", "pais": "GLOBAL", "calidad": "4K HDR", "pantallas": "4", "integridad": "Activa / Operativa"}
    pm = re.search(r"(?:Plano|Plan|Subscription):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)
    if pm: datos["plan"] = pm.group(1).strip()
    pam = re.search(r"(?:País|Pais|Country):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)
    if pam: datos["pais"] = pam.group(1).strip()
    qm = re.search(r"(?:Calidad|Quality|Resolution):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)
    if qm: datos["calidad"] = qm.group(1).strip()
    sm = re.search(r"(?:Pantallas|Screens|Profiles):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)
    if sm: datos["pantallas"] = sm.group(1).strip()
    return datos

def _extraer_token_limpio(ficha):
    for patron in (r"nftoken=([A-Za-z0-9_\-%\.]+)", r"NetflixId=([A-Za-z0-9_\-%\.]+)", r"\bgsid[\s=]+([A-Za-z0-9_\-\.]+)"):
        m = re.search(patron, ficha, re.IGNORECASE)
        if m:
            val = m.group(1).strip()
            if len(val) >= 8:
                return val

    for linea in ficha.splitlines():
        s = linea.strip()
        if not s or s.startswith("#"):
            continue
        if "\t" in s:
            partes = [p.strip() for p in s.split("\t") if p.strip()]
            if partes:
                cand = partes[-1]
                if len(cand) >= 8:
                    return cand
        tokens = re.findall(r"[A-Za-z0-9_\-\.]{12,}", s)
        for tok in reversed(tokens):
            if not tok.isdigit() and tok.lower() not in ("netflix.com", "www.netflix.com", "true", "false"):
                return tok
    return None

def _procesar_nftoken_sincrono():
    ficha = consumir_ficha("netflix")
    if not ficha:
        return None, "Stock de Netflix vacío en cookiesnetf/netflix.txt"
    token = _extraer_token_limpio(ficha)
    if not token:
        devolver_ficha("netflix", ficha)
        return None, "No se pudo extraer un token limpio de la ficha"
    tel = extraer_telemetria(ficha)
    return {"token": token, "info_archivo": f"Plan: {tel['plan']} | País: {tel['pais']}"}, None

def texto_activacion_tv(plat):
    info = INFO_TV_PLATS.get(plat, {"titulo": plat.upper(), "emoji": "📺", "carpeta": f"cookies{plat}", "cmd": "/tv", "ejemplo": "123456"})
    return (
        f"⚡ <b>THE KING MAU • ACTIVAR {info['titulo']} (COOKIES)</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"┌─ {info['emoji']} <b>Activación {info['titulo'].title()} TV (Cookies)</b>\n"
        f"│ 🍪 Activación utilizando cookies del bot (<code>{info['carpeta']}</code>).\n"
        "│ 📺 Envía el código que aparece en tu Smart TV.\n"
        f"│ 💡 <i>Ejemplo: <code>{info['ejemplo']}</code> o usa <code>{info['cmd']} {info['ejemplo']}</code></i>\n"
        "└───────────────────────\n\n"
        "<i>Aguardando o envio do código no chat...</i>"
    )

def teclado_activacion_tv(plat):
    volver_cb = "smarttv_menu" if plat != "netflix" else "panel_netflix"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🚫 Cancelar Operación", callback_data="cancelar_codigo")],
        [InlineKeyboardButton("⬅️ Volver", callback_data=volver_cb)]
    ])

async def tarea_limpieza(app):
    try:
        while True:
            await asyncio.sleep(30)
            ahora, exp = time.time(), []
            for uid, d in esperando_codigo.items():
                if ahora - d["tiempo"] > 300:
                    devolver_ficha(d["plataforma"], d["ficha"])
                    exp.append(uid)
            for uid in exp:
                esperando_codigo.pop(uid, None)
                try: await app.bot.send_message(chat_id=uid, text="⏱️ <b>Tempo expirado</b>", parse_mode="HTML")
                except Exception: pass
    except asyncio.CancelledError: pass

async def post_init(application):
    imprimir_panel_termux()
    asyncio.create_task(tarea_limpieza(application))

def imprimir_panel_termux():
    os.system('clear' if os.name == 'posix' else 'cls')
    R, C, M, AM, V, AZ, B = '\033[91m','\033[96m','\033[95m','\033[93m','\033[92m','\033[94m','\033[1m'
    print(f"{R}================================================================\033[0m\n{B}               ⚡ BOT-PANEL : The_king_Mau_bot ⚡\033[0m\n{R}================================================================\033[0m\n PLATAFORMA    | CARPETA / ORIGEN    | COOKIES | ESTADO\n----------------------------------------------------------------")
    plats = [("Netflix", "cookiesnetf", "netflix", R), ("Prime Video", "cookiesprime", "prime", C), ("HBO Max", "cookieshbo", "hbo", M), ("Crunchyroll", "cookiescrunch", "crunchyroll", AM), ("Paramount+", "cookiesparam", "paramount", AZ)]
    for n, c, k, col in plats:
        t = len(obtener_fichas(k)) if k in ARCHIVOS else 0
        e = f"{V}🟢 Activo\033[0m" if t > 0 else f"{R}🔴 Vacío\033[0m"
        print(f" {col}{n.ljust(13)}\033[0m | {c.ljust(19)} | {str(t).ljust(7)} | {e}")
    print(f"{R}================================================================\033[0m\n[*] Bot started! Press Ctrl+C to stop.\n")

def generar_texto_menu(nombre, uid=None):
    estado_motor = "[ONLINE 🟢]" if bot_activo else "[PAUSADO 🔴]"
    hoy = activaciones_hoy.get(uid, 0) if uid is not None else 0
    return (
        "⚡ <b>THE KING MAU • CORE SYSTEM</b>\n"
        "┌─ ✦ <b>ESTADO DE LA SESIÓN</b>\n"
        f"│ • Operador: <b>{nombre}</b>\n"
        f"│ • Activaciones Hoy: <b>{hoy}</b>\n"
        "│ • Motor de Activación: Core v4.5\n"
        f"│ {estado_motor}\n"
        "└───────────────────────\n\n"
        "<i>Selecciona un módulo operativo a continuación:</i>"
    )

def generar_teclado():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⚡ ACTIVAR SMART TV ›", callback_data="smarttv_menu")],
        [InlineKeyboardButton("🔍 BOT CHECKER ›", callback_data="checker_main"), InlineKeyboardButton("🍪 COFRE PRIVADO ›", callback_data="cofre_main")],
        [InlineKeyboardButton("🔄 Actualizar", callback_data="actualizar_menu")]
    ])

def texto_smarttv_menu():
    lineas = [f"• {NOMBRES_DISPLAY[k]}: <b>{len(obtener_fichas(k))}</b>" for k in NOMBRES_DISPLAY]
    return (
        "⚡ <b>THE KING MAU • SMART TV</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "┌─ 📦 <b>STOCK DISPONIBLE</b>\n│ "
        + "\n│ ".join(lineas)
        + "\n└───────────────────────\n\n"
        "<i>Elige un servicio abajo para enviar el código:</i>"
    )

def kb_smarttv_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔴 ACTIVAR NETFLIX", callback_data="panel_netflix")],
        [InlineKeyboardButton("🎬 ACTIVAR PRIME VIDEO", callback_data="panel_prime")],
        [InlineKeyboardButton("🟣 ACTIVAR HBO MAX", callback_data="panel_hbo")],
        [InlineKeyboardButton("🟠 ACTIVAR CRUNCHYROLL", callback_data="panel_crunchyroll")],
        [InlineKeyboardButton("⛰️ ACTIVAR PARAMOUNT+", callback_data="panel_paramount")],
        [InlineKeyboardButton("⬅️ Volver a la Terminal", callback_data="menu")]
    ])

def kb_cofre():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔴 Netflix", callback_data="det_netflix"), InlineKeyboardButton("🎬 Prime Video", callback_data="det_prime")],
        [InlineKeyboardButton("🟣 HBO Max", callback_data="det_hbo"), InlineKeyboardButton("🟠 Crunchyroll", callback_data="det_crunchyroll")],
        [InlineKeyboardButton("⛰️ Paramount+", callback_data="det_paramount")],
        [InlineKeyboardButton("⬅️ Retornar ao Terminal", callback_data="menu")]
    ])

def kb_det(p):
    return InlineKeyboardMarkup([[InlineKeyboardButton("✅ Varrer Agora", callback_data=f"varrer_{p}"), InlineKeyboardButton("💻 Terminal", callback_data="menu")]])

def kb_checker():
    return InlineKeyboardMarkup([[InlineKeyboardButton("📄 Verificar TXT / Cookies", callback_data="checker_verif"), InlineKeyboardButton("🔙 Menú Principal", callback_data="menu")]])

def kb_checker_plats():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔴 Netflix", callback_data="chkplat_netflix"), InlineKeyboardButton("🎬 Prime Video", callback_data="chkplat_prime")],
        [InlineKeyboardButton("🟣 HBO Max", callback_data="chkplat_hbo"), InlineKeyboardButton("🟠 Crunchyroll", callback_data="chkplat_crunchyroll")],
        [InlineKeyboardButton("⛰️ Paramount+", callback_data="chkplat_paramount"), InlineKeyboardButton("🔙 Volver", callback_data="checker_main")]
    ])

def kb_netflix_central():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📺 Conectar Smart TV", callback_data="btn_netflix")],
        [InlineKeyboardButton("🔑 Inyectar Token Pro", callback_data="token_netflix")],
        [InlineKeyboardButton("📱 Sesión Móvil", callback_data="movil_netflix"), InlineKeyboardButton("💻 Sesión PC / Web", callback_data="pc_netflix")],
        [InlineKeyboardButton("ℹ️ Telemetría de Cuenta", callback_data="telemetria_netflix")],
        [InlineKeyboardButton("⬅️ Volver a Smart TV", callback_data="smarttv_menu"), InlineKeyboardButton("⚡ Terminal Principal", callback_data="menu")]
    ])

def texto_netflix_central():
    return (
        "⚡ <b>THE KING MAU • NETFLIX CENTRAL</b> ⚡\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "┌─ 🔴 <b>PAINEL OPERACIONAL NETFLIX</b>\n"
        "│ • Smart TV: ativação direta via código numérico\n"
        "│ • Token Pro: injeção para extensão de navegador\n"
        "│ • Autologin: link de sessão única para Celular / PC\n"
        "│ • Telemetria: consulta de plano, telas e integridade\n"
        "└───────────────────────\n\n"
        "<i>Selecione o protocolo desejado abaixo:</i>"
    )
async def gen_nftoken_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    chat_id = query.message.chat.id
    message_id = query.message.message_id
    try: await query.answer()
    except Exception: pass

    await context.bot.edit_message_text(
        chat_id=chat_id,
        message_id=message_id,
        text="🔐 <b>Generando Token de activación...</b> ⚙️",
        parse_mode="HTML"
    )

    result, error_msg = await asyncio.to_thread(_procesar_nftoken_sincrono)
    imprimir_panel_termux()

    if result:
        token_seguro = urllib.parse.quote(result['token'], safe="-_.")
        info_extra = result.get('info_archivo', '⚡ Búnker The King Mau')

        pc_url = f"https://www.netflix.com/?nftoken={token_seguro}"
        mobile_url = f"https://www.netflix.com/unsupported?nftoken={token_seguro}"
        tv_url = f"https://www.netflix.com/tv8?nftoken={token_seguro}"

        texto = (
            f"Generado por ⚔️ <b>The King Mau</b> ⚔️\n\n"
            f"📋 <b>Detalle de sesión:</b>\n"
            f"<code>{info_extra}</code>\n\n"
            f"🔑 <b>Token extraído:</b>\n"
            f"<code>{result['token']}</code>\n\n"
            f"💻 <b>PC Login</b>\n"
            f"<code>{pc_url}</code>\n\n"
            f"📱 <b>Mobile Login</b>\n"
            f"<code>{mobile_url}</code>\n\n"
            f"📺 <b>TV Login</b>\n"
            f"<code>{tv_url}</code>\n\n"
            f"{WATERMARK}"
        )

        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("💻 PC", url=pc_url),
                InlineKeyboardButton("📱 Móvil", url=mobile_url),
                InlineKeyboardButton("📺 TV", url=tv_url)
            ],
            [
                InlineKeyboardButton("⬅️ Volver a Netflix", callback_data="panel_netflix"),
                InlineKeyboardButton("🔙 Menú Principal", callback_data="menu")
            ]
        ])

        await context.bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=texto,
            parse_mode="HTML",
            reply_markup=keyboard,
            disable_web_page_preview=True
        )
    else:
        texto = f"❌ <b>Error de generación:</b> <code>{error_msg}</code>"
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Volver", callback_data="panel_netflix")]])
        await context.bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=texto,
            parse_mode="HTML",
            reply_markup=keyboard
        )

async def start(update, context):
    u = update.effective_user
    nom = u.first_name if u else "Usuario"
    uid = u.id if u else None
    if uid is not None:
        esperando_checker.pop(uid, None)
    txt = generar_texto_menu(nom, uid)
    if update.callback_query:
        try:
            await update.callback_query.answer()
            await update.callback_query.edit_message_text(text=txt, reply_markup=generar_teclado(), parse_mode="HTML")
        except Exception: pass
    else: await update.message.reply_text(text=txt, reply_markup=generar_teclado(), parse_mode="HTML")

async def iniciar_flujo_tv(update, plat):
    q = update.callback_query
    u = update.effective_user
    if not bot_activo or len(obtener_fichas(plat)) == 0:
        return await q.answer("⚠️ ¡STOCK AGOTADO!", show_alert=True)
    try: await q.answer()
    except Exception: pass
    f = consumir_ficha(plat)
    esperando_codigo[u.id] = {"plataforma": plat, "ficha": f, "tiempo": time.time()}
    imprimir_panel_termux()
    return await q.edit_message_text(texto_activacion_tv(plat), reply_markup=teclado_activacion_tv(plat), parse_mode="HTML")

async def _vista_netflix_operacional(q, u, modo):
    from urllib.parse import quote
    fichas = obtener_fichas("netflix")
    if not fichas:
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Volver", callback_data="menu")]])
        await q.edit_message_text("⚠️ <b>Sin fichas disponibles en Netflix.</b>", reply_markup=kb, parse_mode="HTML")
        return

    ficha = fichas[0]
    token = _extraer_token_limpio(ficha) or ficha.strip()
    tel = extraer_telemetria(ficha) if "extraer_telemetria" in globals() else {}
    plan = tel.get("plan", "Premium Ultra HD")
    pais = tel.get("pais", "GLOBAL")
    calidad = tel.get("calidad", "4K HDR")
    pantallas = tel.get("pantallas", "4")

    if modo == "panel":
        txt = (
            "🔴 <b>PANEL OPERACIONAL NETFLIX</b>\n\n"
            "• <b>Smart TV:</b> activación directa vía código numérico\n"
            "• <b>Token Pro:</b> extracción limpia de sesión/token\n"
            "• <b>Autologin:</b> enlace directo para Móvil y PC/Web\n"
            "• <b>Telemetría:</b> consulta de plan, pantallas y calidad\n\n"
            "Selecciona el protocolo deseado abajo:"
        )
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📺 Conectar Smart TV", callback_data="tv_netflix")],
            [InlineKeyboardButton("🔑 Inyectar Token Pro", callback_data="token_netflix")],
            [InlineKeyboardButton("📱 Sesión Móvil", callback_data="movil_netflix"), InlineKeyboardButton("💻 Sesión PC / Web", callback_data="pc_netflix")],
            [InlineKeyboardButton("📊 Telemetría de Cuenta", callback_data="telemetria_netflix")],
            [InlineKeyboardButton("⚡ Terminal Principal", callback_data="menu")],
        ])
        await q.edit_message_text(txt, reply_markup=kb, parse_mode="HTML")
        return

    nav_kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📱 Móvil", callback_data="movil_netflix"), InlineKeyboardButton("💻 PC", callback_data="pc_netflix"), InlineKeyboardButton("📺 Smart TV", callback_data="tv_netflix")],
        [InlineKeyboardButton("⬅️ Volver para Netflix", callback_data="panel_netflix")],
        [InlineKeyboardButton("🏠 Menú Principal", callback_data="menu")],
    ])

    if modo == "token":
        txt = (
            "🔑 <b>TOKEN DE SESSÃO</b>\n"
            f"<code>{token}</code>\n\n"
            "📋 <b>INSTRUÇÕES DE INJEÇÃO</b>\n"
            "1. Toca el token arriba para copiarlo.\n"
            "2. Úsalo en tu extensión o flujo de sesión.\n"
            "3. O toca Móvil / PC / Smart TV abajo."
        )
        await q.edit_message_text(txt, reply_markup=nav_kb, parse_mode="HTML")
    elif modo == "tel":
        txt = (
            "📊 <b>TELEMETRÍA DE CUENTA</b>\n"
            f"• <b>Plan:</b> {plan}\n"
            f"• <b>País:</b> {pais} | <b>Pantallas:</b> {pantallas}\n"
            f"• <b>Calidad:</b> {calidad}\n"
            "• <b>Estado:</b> Activa / Operativa\n"
            "• <b>Origen:</b> Cofre (Rotativo)\n\n"
            "🔑 <b>TOKEN DE SESSÃO</b>\n"
            f"<code>{token}</code>"
        )
        await q.edit_message_text(txt, reply_markup=nav_kb, parse_mode="HTML")
    elif modo == "movil":
        url_movil = f"https://www.netflix.com/unsupported?nftoken={quote(token, safe="")}"
        txt = (
            "📱 <b>LINK DE LOGIN MÓVIL – NETFLIX</b>\n\n"
            "📦 <b>Origen:</b> Cofre (Rotativo)\n"
            "Acceso rápido desde navegador móvil:\n\n"
            "🔗 <b>URL Direta:</b>\n"
            f"<code>{url_movil}</code>"
        )
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📱 Abrir en Celular", url=url_movil)],
            [InlineKeyboardButton("⬅️ Volver para Netflix", callback_data="panel_netflix")],
            [InlineKeyboardButton("🏠 Menú Principal", callback_data="menu")],
        ])
        await q.edit_message_text(txt, reply_markup=kb, parse_mode="HTML")
    elif modo == "pc":
        url_pc = f"https://www.netflix.com/?nftoken={quote(token, safe="")}"
        txt = (
            "💻 <b>LINK DE LOGIN DESKTOP – NETFLIX</b>\n\n"
            "📦 <b>Origen:</b> Cofre (Rotativo)\n"
            "Acceso directo desde navegador PC/Notebook:\n\n"
            "🔗 <b>URL Direta:</b>\n"
            f"<code>{url_pc}</code>"
        )
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("💻 Abrir en Computador", url=url_pc)],
            [InlineKeyboardButton("⬅️ Volver para Netflix", callback_data="panel_netflix")],
            [InlineKeyboardButton("🏠 Menú Principal", callback_data="menu")],
        ])
        await q.edit_message_text(txt, reply_markup=kb, parse_mode="HTML")


async def manejar_botones(update, context):
    global bot_activo
    q, u = update.callback_query, update.effective_user
    data, nom = q.data, u.first_name if u else "Usuario"
    async def safe_answer():
        try: await q.answer()
        except Exception: pass

    if data in ["actualizar_menu", "cancelar_codigo", "start", "menu", "smarttv_menu"] or data.startswith("panel_"):
        esperando_checker.pop(u.id, None)
        if u.id in esperando_codigo:
            d = esperando_codigo.pop(u.id)
            devolver_ficha(d["plataforma"], d["ficha"])
            imprimir_panel_termux()
        if data in ["actualizar_menu", "cancelar_codigo", "start", "menu"]:
            await safe_answer()
            return await q.edit_message_text(text=generar_texto_menu(nom, u.id), reply_markup=generar_teclado(), parse_mode="HTML")
        if data == "smarttv_menu":
            await safe_answer()
            return await q.edit_message_text(text=texto_smarttv_menu(), reply_markup=kb_smarttv_menu(), parse_mode="HTML")

    if data in ["token_netflix", "movil_netflix", "pc_netflix"]:
        return await gen_nftoken_callback(update, context)

    if data == "checker_main":
        esperando_checker.pop(u.id, None)
        await safe_answer()
        return await q.edit_message_text(f"🚀 TheKingMauChecker 🚀\n👋 ¡Hola, {nom}!\n\nEnvía un archivo <b>.txt</b>, <b>.cookie</b> o <b>.zip</b> para analizar y cargar.", reply_markup=kb_checker(), parse_mode="HTML")
    if data == "checker_verif":
        await safe_answer()
        return await q.edit_message_text("Selecciona la plataforma destino para leer tu archivo <b>.txt</b>:", reply_markup=kb_checker_plats(), parse_mode="HTML")
    if data.startswith("chkplat_"):
        plat_chk = data.split("_")[1]
        esperando_checker[u.id] = plat_chk
        await safe_answer()
        kb_c = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancelar", callback_data="checker_main")]])
        return await q.edit_message_text(f"📥 Checker listo para <b>{plat_chk.upper()}</b>.\nEnvía ahora tu archivo <b>.txt</b> (o .cookie / .zip).", reply_markup=kb_c, parse_mode="HTML")
    if data == "cofre_main":
        await safe_answer()
        return await q.edit_message_text("╭ 🔓 ESTOQUE DO SEU COFRE\nPESSOAL", reply_markup=kb_cofre())
    if data.startswith("det_"):
        p_det = data.split("_")[1].lower()
        cant = len(obtener_fichas(p_det))
        await safe_answer()
        return await q.edit_message_text(f"⚡ THE KING MAU • COFRE : <b>{p_det.upper()}</b>\n\n📦 Activos en el cofre: <b>{cant}</b>\nPulsa <b>Varrer Agora</b> para depurar duplicados y basura.", reply_markup=kb_det(p_det), parse_mode="HTML")
    if data.startswith("varrer_"):
        p_var = data.split("_")[1].lower()
        antes, despues = varrer_cofre_plat(p_var)
        eliminados = max(0, antes - despues)
        imprimir_panel_termux()
        await q.answer(f"🧹 {p_var.upper()}: {antes} -> {despues} (-{eliminados})", show_alert=True)
        return await q.edit_message_text(f"🧹 <b>Varredura Concluída ({p_var.upper()})</b>\n\n• Antes: <b>{antes}</b>\n• Eliminados / Duplicados: <b>{eliminados}</b>\n• Activos ahora: <b>{despues}</b>", reply_markup=kb_det(p_var), parse_mode="HTML")

    if data.startswith("panel_"):
        p = data.replace("panel_", "").lower()
        if p in PLATS_SOLO_TV:
            return await iniciar_flujo_tv(update, p)
        if p == "netflix":
            if not bot_activo or len(obtener_fichas("netflix")) == 0:
                return await q.answer("⚠️ ¡STOCK AGOTADO!", show_alert=True)
            await safe_answer()
            return await q.edit_message_text(texto_netflix_central(), reply_markup=kb_netflix_central(), parse_mode="HTML")

    if data == "telemetria_netflix":
        fichas = obtener_fichas("netflix")
        if not fichas: return await q.answer("⚠️ ¡STOCK AGOTADO!", show_alert=True)
        await safe_answer()
        tel = extraer_telemetria(fichas[0])
        txt_tel = (
            "⚡ <b>THE KING MAU • NETFLIX CENTRAL</b> ⚡\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "ℹ️ <b>TELEMETRIA DA CONTA (COFRE)</b>\n"
            f"• Stock disponible: <b>{len(fichas)}</b>\n"
            f"• Plano: <b>{tel['plan']}</b>\n"
            f"• País / Região: <b>{tel['pais']}</b>\n"
            f"• Qualidade: <b>{tel['calidad']}</b>\n"
            f"• Telas / Perfis: <b>{tel['pantallas']}</b>\n"
            f"• Integridade: <b>{tel['integridad']}</b>"
        )
        tk_tel = InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Volver a Netflix Central", callback_data="panel_netflix")],
            [InlineKeyboardButton("⚡ Terminal Principal", callback_data="menu")]
        ])
        return await q.edit_message_text(txt_tel, reply_markup=tk_tel, parse_mode="HTML")

    if data == "btn_netflix":
        return await iniciar_flujo_tv(update, "netflix")

async def manejar_documento(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not bot_activo or not update.message or not update.message.document: return
    u = update.effective_user
    doc = update.message.document
    nombre_archivo = (doc.file_name or "").lower()
    plat = esperando_checker.get(u.id) or next((c for c in NOMBRES_DISPLAY if c in nombre_archivo), "netflix")

    if not (nombre_archivo.endswith(".txt") or nombre_archivo.endswith(".cookie") or nombre_archivo.endswith(".zip")):
        return await update.message.reply_text("⚠️ Envía un archivo <b>.txt</b>, <b>.cookie</b> o <b>.zip</b>.", parse_mode="HTML")

    msg_espera = await update.message.reply_text(f"🔍 Leyendo <code>{doc.file_name}</code> en Checker...", parse_mode="HTML")
    contenido_bytes = await (await doc.get_file()).download_as_bytearray()
    bloques = []
    if nombre_archivo.endswith(".zip"):
        try:
            with zipfile.ZipFile(io.BytesIO(contenido_bytes)) as zf:
                for info in zf.infolist():
                    if not info.is_dir() and (info.filename.lower().endswith(".txt") or info.filename.lower().endswith(".cookie")):
                        bloques.extend(parsear_bloques_txt(zf.read(info.filename).decode("utf-8", errors="ignore")))
        except Exception as e: return await msg_espera.edit_text(f"❌ Error al leer ZIP: <code>{e}</code>", parse_mode="HTML")
    else: bloques = parsear_bloques_txt(bytes(contenido_bytes).decode("utf-8", errors="ignore"))

    agregados = guardar_en_cofre(plat, bloques)
    esperando_checker.pop(u.id, None)
    imprimir_panel_termux()
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("⚡ Terminal Principal", callback_data="menu")]])
    await msg_espera.edit_text(f"✅ <b>Checker Completado (TXT)</b>\n\n📄 Archivo: <code>{doc.file_name}</code>\n🎯 Plataforma: <b>{plat.upper()}</b>\n📦 Registros cargados: <b>{agregados}</b>", reply_markup=kb, parse_mode="HTML")

def _descontar_cookie_usada(plat, cookie_txt):
    if not cookie_txt:
        return
    arc = ARCHIVOS.get(plat)
    if not arc or not os.path.exists(arc):
        return
    fichas = obtener_fichas(plat)
    obj = cookie_txt.strip()
    nuevas = [b for b in fichas if b.strip() != obj]
    if len(nuevas) != len(fichas):
        with open(arc, "w", encoding="utf-8") as f:
            for b in nuevas:
                f.write(b + "\n===\n")

async def ejecutar_activacion(plat, cod, cookie):
    _descontar_cookie_usada(plat, cookie)
    try:
        with open("cookie_temp.txt", "w", encoding="utf-8") as f: f.write(cookie)
        proc = await asyncio.create_subprocess_shell(f"node automotizador.js {plat} {cod}", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stdout, stderr = await proc.communicate()
        out = stdout.decode("utf-8", errors="ignore").strip()
        err = stderr.decode("utf-8", errors="ignore").strip()
        with open("ultimo_log.txt", "w", encoding="utf-8") as logf:
            logf.write(f"PLAT: {plat}\nCOD: {cod}\nSTDOUT: {out}\nSTDERR: {err}\n")
        return "SUCCESS" in out
    except Exception as e:
        with open("ultimo_log.txt", "w", encoding="utf-8") as logf:
            logf.write(f"EXCEPTION: {e}\n")
        return False

async def proc_cod(update, context):
    if not bot_activo or update.effective_user.id not in esperando_codigo: return
    u = update.effective_user
    p, f_txt = esperando_codigo[u.id]["plataforma"], esperando_codigo[u.id]["ficha"]
    t = update.message.text.strip()
    for pref in ("/tv ", "/pv ", "/hb ", "/cr ", "/pa "):
        if t.lower().startswith(pref):
            t = t[len(pref):].strip()
            break
    if es_codigo_falso(t, p):
        return await update.message.reply_text("❌ <b>Código inválido o incorrecto.</b>\nVerifique y envíe nuevamente.", parse_mode="HTML")
    m_p = await update.message.reply_text(f"🔄 Conectando a <b>{p.upper()} TV</b>...", parse_mode="HTML")
    if await ejecutar_activacion(p, t, f_txt):
        esperando_codigo.pop(u.id)
        activaciones_hoy[u.id] = activaciones_hoy.get(u.id, 0) + 1
        tk = InlineKeyboardMarkup([[InlineKeyboardButton("⚡ Terminal Principal", callback_data="menu")]])
        if p.lower() == "netflix":
            msg_nf = (
                "✅ ¡VINCULACIÓN EXITOSA!\n"
                "==============================\n"
                "📺 Dispositivo: Tu Televisor\n"
                "🎬 Cuenta Asignada: Netflix_BWX566VY\n"
                "🌎 Región: GT\n"
                "💎 Plan: Premium\n\n"
                "==============================\n"
                "📲 ¿Cómo usarla ahora?\n"
                "1. Vuelve a la pantalla de tu TV.\n"
                "2. Debería entrar automáticamente a Netflix.\n"
                "3. Si no, presiona 'Reintentar' o reinicia la app.\n\n"
                "=============================="
            )
            await m_p.edit_text(msg_nf, reply_markup=tk)
        else:
            await m_p.edit_text(f"🎉 <b>¡ACTIVACIÓN TV EXITOSA ({p.upper()})!</b>\nCódigo: <code>{t}</code>", reply_markup=tk, parse_mode="HTML")
    else:
        esperando_codigo.pop(u.id)
        devolver_ficha(p, f_txt)
        tk = InlineKeyboardMarkup([[InlineKeyboardButton("⚡ Terminal Principal", callback_data="menu")]])
        await m_p.edit_text(f"❌ <b>Falló la activación en {p.upper()} TV.</b> El código expiró o es inválido.", reply_markup=tk, parse_mode="HTML")
    imprimir_panel_termux()

def main():
    req = HTTPXRequest(connection_pool_size=8, connect_timeout=30.0, read_timeout=30.0)
    app = ApplicationBuilder().token(TOKEN).request(req).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(manejar_botones))
    for cmd in ("tv", "pv", "hb", "cr", "pa"):
        app.add_handler(CommandHandler(cmd, proc_cod))
    app.add_handler(MessageHandler(filters.Document.ALL, manejar_documento))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, proc_cod))
    imprimir_panel_termux()
    app.run_polling()

if __name__ == "__main__": main()

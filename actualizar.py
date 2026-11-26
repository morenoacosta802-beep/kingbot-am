import re, py_compile

with open("kingbot.py", "r", encoding="utf-8") as f:
    code = f.read()

nuevo_info = r'''INFO_TV_PLATS = {
    "netflix": {"nombre": "Netflix", "titulo_login": "N E T F L I X   T V   L O G I N", "titulo_activado": "N E T F L I X   A C T I V A T E D", "emoji": "🔴", "emoji_login": "📺", "digitos": "8-digit", "carpeta": "cookiesnetf", "cmd": "/tv", "ejemplo": "12345678"},
    "prime": {"nombre": "Prime Video", "titulo_login": "P R I M E   V I D E O   T V   L O G I N", "titulo_activado": "P R I M E   V I D E O   A C T I V A T E D", "emoji": "🎬", "emoji_login": "🎬", "digitos": "6-character", "carpeta": "cookiesprime", "cmd": "/pv", "ejemplo": "A1B2C3"},
    "hbo": {"nombre": "HBO Max / Max", "titulo_login": "H B O   T V   L O G I N", "titulo_activado": "H B O   A C T I V A T E D", "emoji": "🟣", "emoji_login": "🟣", "digitos": "6-digit", "carpeta": "cookieshbo", "cmd": "/hb", "ejemplo": "123456"},
    "crunchyroll": {"nombre": "Crunchyroll", "titulo_login": "C R U N C H Y R O L L   T V   L O G I N", "titulo_activado": "C R U N C H Y R O L L   A C T I V A T E D", "emoji": "🟠", "emoji_login": "🟠", "digitos": "6-character", "carpeta": "cookiescrunch", "cmd": "/cr", "ejemplo": "262822"},
    "paramount": {"nombre": "Paramount+", "titulo_login": "P A R A M O U N T +   T V   L O G I N", "titulo_activado": "P A R A M O U N T +   A C T I V A T E D", "emoji": "⛰️", "emoji_login": "⛰️", "digitos": "6-character", "carpeta": "cookiesparam", "cmd": "/pa", "ejemplo": "654321"}
}
'''

nueva_tel = r'''def extraer_telemetria(ficha_texto):
    datos = {"plan": "Premium Ultra HD", "pais": "ar", "region": "LATAM", "cuenta": "Privada", "calidad": "4K HDR", "pantallas": "4", "integridad": "Activa / Operativa"}
    pm = re.search(r"(?:Plano|Plan|Subscription):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)
    if pm: datos["plan"] = pm.group(1).strip()
    pam = re.search(r"(?:País|Pais|Country):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)
    if pam: datos["pais"] = pam.group(1).strip().lower()
    rm = re.search(r"(?:Región|Region):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)
    if rm: datos["region"] = rm.group(1).strip().upper()
    em = re.search(r"([a-zA-Z0-9_.+-]+)@([a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", ficha_texto)
    if em:
        u_mail, dom = em.group(1), em.group(2)
        pref = u_mail[:2] if len(u_mail) >= 2 else u_mail[:1]
        datos["cuenta"] = f"{pref}***@{dom}"
    qm = re.search(r"(?:Calidad|Quality|Resolution):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)
    if qm: datos["calidad"] = qm.group(1).strip()
    sm = re.search(r"(?:Pantallas|Screens|Profiles):\s*([^\n\r]+)", ficha_texto, re.IGNORECASE)
    if sm: datos["pantallas"] = sm.group(1).strip()
    return datos
'''

nuevo_txt_tv = r'''def texto_activacion_tv(plat):
    info = INFO_TV_PLATS.get(plat, {"nombre": plat.title(), "titulo_login": f"{plat.upper()}   T V   L O G I N", "emoji_login": "📺", "digitos": "6-digit", "cmd": "/tv", "ejemplo": "123456"})
    return (
        "╔═══════\n"
        "║╔═════\n"
        f"║║ {info['emoji_login']} <b>{info['titulo_login']}</b>\n"
        "║╚══════════════\n"
        "╚═══════\n\n"
        f"1. Open {info['nombre']} on your TV\n"
        f"2. Grab the {info['digitos']} code\n"
        "3. Send it here\n\n"
        f"Send <code>{info['cmd']} {info['ejemplo']}</code> or just the number."
    )
'''

nuevo_proc = r'''async def proc_cod(update, context):
    if not bot_activo or update.effective_user.id not in esperando_codigo: return
    u = update.effective_user
    p, f_txt = esperando_codigo[u.id]["plataforma"], esperando_codigo[u.id]["ficha"]
    t = update.message.text.strip()
    for pref in ("/tv ", "/pv ", "/hb ", "/cr ", "/pa "):
        if t.lower().startswith(pref):
            t = t[len(pref):].strip()
            break
    if es_codigo_falso(t, p):
        return await update.message.reply_text("❌ <b>Invalid / expired TV code. Grab a fresh one.</b>", parse_mode="HTML")
    m_p = await update.message.reply_text(f"🔄 Conectando a <b>{p.upper()} TV</b>...", parse_mode="HTML")
    if await ejecutar_activacion(p, t, f_txt):
        esperando_codigo.pop(u.id)
        activaciones_hoy[u.id] = activaciones_hoy.get(u.id, 0) + 1
        info = INFO_TV_PLATS.get(p.lower(), {"titulo_activado": f"{p.upper()}   A C T I V A T E D", "emoji": "✅"})
        tel = extraer_telemetria(f_txt)
        tk = InlineKeyboardMarkup([[InlineKeyboardButton("⚡ Terminal Principal", callback_data="menu")]])
        msg_ok = (
            "╔═══════\n"
            "║╔═════\n"
            f"║║ ✅ <b>{info['titulo_activado']}</b>\n"
            "║╚══════════════\n"
            "╚═══════\n\n"
            f"{info['emoji']} Code   : <code>{t}</code>\n"
            f"👤 Account : {tel['cuenta']}\n"
            f"🌎 Country : {tel['pais']}\n"
            f"📍 Region : {tel['region']}\n\n"
            "<i>Your TV is ready. Enjoy</i> 🍿"
        )
        await m_p.edit_text(msg_ok, reply_markup=tk, parse_mode="HTML")
    else:
        esperando_codigo.pop(u.id)
        devolver_ficha(p, f_txt)
        tk = InlineKeyboardMarkup([[InlineKeyboardButton("⚡ Terminal Principal", callback_data="menu")]])
        await m_p.edit_text("❌ <b>Invalid / expired TV code. Grab a fresh one.</b>", reply_markup=tk, parse_mode="HTML")
    imprimir_panel_termux()
'''

code = re.sub(r"INFO_TV_PLATS\s*=\s*\{.*?(?=\ndef obtener_fichas)", lambda m: nuevo_info, code, flags=re.DOTALL)
code = re.sub(r"def extraer_telemetria\(ficha_texto\):.*?(?=\ndef _extraer_token_limpio)", lambda m: nueva_tel, code, flags=re.DOTALL)
code = re.sub(r"def texto_activacion_tv\(plat\):.*?(?=\ndef teclado_activacion_tv)", lambda m: nuevo_txt_tv, code, flags=re.DOTALL)
code = re.sub(r"async def proc_cod\(update, context\):.*?(?=\ndef main\(\):)", lambda m: nuevo_proc, code, flags=re.DOTALL)

with open("kingbot.py", "w", encoding="utf-8") as f:
    f.write(code)

py_compile.compile("kingbot.py", doraise=True)
print("✅ kingbot.py actualizado y verificado sin errores")

#!/usr/bin/env python3
import asyncio
import concurrent.futures
import glob
import html
import logging
import os
import random
import sys
from typing import Dict, List

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes

logger = logging.getLogger(__name__)

COOKIES_FOLDER = "/storage/emulated/0/BOT/cookiesparamount"
SESSION_MARKERS = ("cbs_media", "paramount", "cbsi", "access_token", "auth_token")


def get_admin_ids() -> List[int]:
    main_mod = sys.modules.get("__main__")
    for name in ("ADMIN_IDS", "ADMINS", "ADMIN_ID", "OWNER_ID"):
        val = getattr(main_mod, name, None)
        if isinstance(val, (list, tuple, set)):
            return [int(x) for x in val if str(x).isdigit()]
        if isinstance(val, int):
            return [val]
    return []


def get_cookie_files() -> List[str]:
    if not os.path.exists(COOKIES_FOLDER):
        os.makedirs(COOKIES_FOLDER, exist_ok=True)
        return []
    return (
        glob.glob(os.path.join(COOKIES_FOLDER, "*.txt"))
        + glob.glob(os.path.join(COOKIES_FOLDER, "*.json"))
        + glob.glob(os.path.join(COOKIES_FOLDER, "*.lce"))
    )


def inspect_paramount_cookie_file(filepath: str) -> Dict[str, object]:
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        lowered = content.lower()
        if any(m in lowered for m in SESSION_MARKERS) and len(content.strip()) >= 20:
            return {"valid_format": True, "cookie": os.path.basename(filepath)}
    except Exception as exc:
        logger.debug("Error leyendo %s: %s", filepath, exc)
    return {"valid_format": False}


def process_paramount_activation(tv_code: str) -> Dict[str, object]:
    files = get_cookie_files()
    if not files:
        return {"success": False, "error": f"No hay archivos de sesión en {COOKIES_FOLDER}."}

    random.shuffle(files)
    valid_cookies: List[str] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        futures = [executor.submit(inspect_paramount_cookie_file, fp) for fp in files[:15]]
        for future in concurrent.futures.as_completed(futures):
            res = future.result()
            if res.get("valid_format") and isinstance(res.get("cookie"), str):
                valid_cookies.append(res["cookie"])

    if not valid_cookies:
        return {
            "success": False,
            "error": "No se encontraron sesiones válidas de Paramount+ en cookiesparamount.",
        }

    return {
        "success": False,
        "error": (
            f"Se detectaron {len(valid_cookies)} sesión(es) con formato de Paramount+ para el código "
            f"{tv_code}, pero la vinculación remota automática no está configurada."
        ),
    }


async def paramount_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    user = update.effective_user
    admins = get_admin_ids()

    if not msg or not user or (admins and user.id not in admins):
        if msg:
            await msg.reply_text("⛔ No tenés autorización.")
        return

    if not context.args:
        await msg.reply_text(
            "⚠️ <b>Uso incorrecto:</b>\nEjemplo: <code>/paramount ABCD1234</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    tv_code = context.args[0].strip().upper()
    if len(tv_code) < 4:
        await msg.reply_text("❌ El código de TV es demasiado corto.", parse_mode=ParseMode.HTML)
        return

    tv_code_html = html.escape(tv_code)
    status_msg = await msg.reply_text(
        f"🔄 <b>Escaneando baúl cookiesparamount...</b>\n"
        f"🏔️ Código TV: <code>{tv_code_html}</code>",
        parse_mode=ParseMode.HTML,
    )

    result = await asyncio.to_thread(process_paramount_activation, tv_code)

    if result.get("success"):
        cookie_html = html.escape(str(result.get("cookie", "desconocida")))
        await status_msg.edit_text(
            f"✅ <b>¡PARAMOUNT+ VINCULADO CON ÉXITO!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"🏔️ Código: <b>{tv_code_html}</b>\n"
            f"🍪 Sesión usada: <code>{cookie_html}</code>\n\n"
            "🛡️ <i>Panel de: Tyzon_X</i>",
            parse_mode=ParseMode.HTML,
        )
    else:
        err_html = html.escape(str(result.get("error", "Error desconocido")))
        await status_msg.edit_text(
            f"❌ <b>No se pudo vincular Paramount+</b>\n\n"
            f"Motivo: <code>{err_html}</code>\n"
            f"Código: <code>{tv_code_html}</code>",
            parse_mode=ParseMode.HTML,
        )


def registrar_modulo_paramount(app: Application) -> None:
    app.add_handler(CommandHandler("paramount", paramount_command))
    logger.info("Módulo Paramount+ (cookiesparamount) registrado correctamente.")

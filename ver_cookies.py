import os
import json
import time
import requests
from datetime import datetime

VERDE = "\033[92m"
ROJO = "\033[91m"
AMARILLO = "\033[93m"
CYAN = "\033[96m"
RESET = "\033[0m"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/129.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}

PLATAFORMAS = {
    "netflix": {
        "dominios": ("netflix.com",),
        "claves": ("NetflixId", "SecureNetflixId"),
        "url": "https://www.netflix.com/browse",
        "login_tokens": ("/login", "/signup", "clearcookies"),
    },
    "prime": {
        "dominios": ("primevideo.com", "amazon."),
        "claves": ("session-id", "at-main", "x-main", "at-acbes", "at-acbmx"),
        "url": "https://www.primevideo.com/settings/your-account",
        "login_tokens": ("signin", "ap/signin", "/login"),
    },
    "hbo": {
        "dominios": ("max.com", "hbomax.com"),
        "claves": ("st", "session", "token"),
        "url": "https://play.max.com/",
        "login_tokens": ("/sign-in", "/login"),
    },
    "crunchyroll": {
        "dominios": ("crunchyroll.com",),
        "claves": ("etp_rt", "session_id", "c_userid"),
        "url": "https://www.crunchyroll.com/account/preferences",
        "login_tokens": ("/login", "/welcome"),
    },
    "paramount": {
        "dominios": ("paramountplus.com",),
        "claves": ("CBS_COM", "at", "rt"),
        "url": "https://www.paramountplus.com/account/",
        "login_tokens": ("/account/signin", "/login", "/intl"),
    },
}

CLAVES_SEPARADORAS = {"NetflixId", "session-id", "etp_rt", "st", "CBS_COM"}
IGNORAR = {"requirements.txt"}


def normalizar_cookie_json(item):
    if not isinstance(item, dict):
        return None
    nombre = item.get("name")
    valor = item.get("value")
    if not nombre or valor is None:
        return None
    exp = item.get("expirationDate", item.get("expires", item.get("expiry", 0)))
    try:
        exp = float(exp) if exp else 0.0
    except (ValueError, TypeError):
        exp = 0.0
    return {
        "domain": str(item.get("domain", "")),
        "path": str(item.get("path", "/")),
        "name": str(nombre),
        "value": str(valor),
        "expires": exp,
    }


def extraer_bloques(ruta):
    with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
        contenido = f.read().strip()

    if not contenido:
        return []

    bloques = []

    # 1. Intentar leer uno o varios bloques JSON en el archivo
    decoder = json.JSONDecoder()
    idx = 0
    while idx < len(contenido):
        inicio = contenido.find("[", idx)
        if inicio == -1:
            break
        try:
            obj, fin = decoder.raw_decode(contenido, inicio)
            if isinstance(obj, list):
                parsed = [normalizar_cookie_json(c) for c in obj]
                parsed = [c for c in parsed if c]
                if parsed:
                    bloques.append(parsed)
            idx = fin
        except json.JSONDecodeError:
            idx = inicio + 1

    if bloques:
        return bloques

    # 2. Parseo formato Netscape (con soporte para varios bloques en un .txt)
    actual = []
    vistos = set()

    for linea in contenido.splitlines():
        texto = linea.strip()
        if not texto:
            continue

        es_separador = (
            texto.startswith(("---", "===", "***"))
            or texto.lower().startswith("# netscape")
        )
        if es_separador:
            if actual:
                bloques.append(actual)
                actual = []
                vistos = set()
            continue

        if texto.startswith("#") and not texto.startswith("#HttpOnly_"):
            continue

        if texto.startswith("#HttpOnly_"):
            texto = texto[len("#HttpOnly_"):]

        partes = texto.split("\t")
        if len(partes) >= 7:
            dominio, _, path, _, exp_str, nombre, valor = partes[:7]
            if nombre in CLAVES_SEPARADORAS and nombre in vistos and actual:
                bloques.append(actual)
                actual = []
                vistos = set()
            try:
                exp = float(exp_str)
            except ValueError:
                exp = 0.0
            actual.append({
                "domain": dominio,
                "path": path,
                "name": nombre,
                "value": valor,
                "expires": exp,
            })
            vistos.add(nombre)

    if actual:
        bloques.append(actual)

    return bloques


def detectar_plataforma(ruta, cookies):
    dominios = " ".join(c["domain"].lower() for c in cookies)
    ruta_low = ruta.lower()
    for nombre, cfg in PLATAFORMAS.items():
        if any(d in dominios for d in cfg["dominios"]):
            return nombre
    for nombre in PLATAFORMAS:
        if nombre in ruta_low:
            return nombre
    return "desconocida"


def revisar_expiracion_local(cookies, claves):
    ahora = time.time()
    vencidas = []
    vigentes = []

    objetivo = [c for c in cookies if c["name"] in claves] or cookies
    for c in objetivo:
        exp = c["expires"]
        if 1e11 < exp < 1e14:
            exp /= 1000.0
        if exp > 0:
            if exp < ahora:
                vencidas.append((c["name"], exp))
            else:
                vigentes.append((c["name"], exp))

    return vencidas, vigentes


def formato_fecha(ts):
    if 1e11 < ts < 1e14:
        ts /= 1000.0
    try:
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
    except (ValueError, OSError, OverflowError):
        return "fecha inválida"


def probar_bloque(plataforma, cookies):
    cfg = PLATAFORMAS.get(plataforma)
    if not cfg:
        vencidas, vigentes = revisar_expiracion_local(cookies, ())
        if vencidas and not vigentes:
            return "EXPIRADA", f"Cookies vencidas por fecha ({formato_fecha(vencidas[0][1])})"
        return "REVISAR", "Plataforma no reconocida automáticamente"

    # 1. Revisión local por fecha de expiración de cookies clave
    vencidas, vigentes = revisar_expiracion_local(cookies, cfg["claves"])
    if vencidas and not vigentes:
        nombre_c, ts = vencidas[0]
        return "EXPIRADA", f"Cookie '{nombre_c}' venció el {formato_fecha(ts)}"

    # 2. Prueba en vivo por HTTP
    sesion = requests.Session()
    for c in cookies:
        sesion.cookies.set(
            c["name"],
            c["value"],
            domain=c["domain"] or None,
            path=c["path"] or "/",
        )

    try:
        r = sesion.get(cfg["url"], headers=HEADERS, timeout=12, allow_redirects=True)
    except requests.RequestException as e:
        return "REVISAR", f"Error de conexión: {type(e).__name__}"

    url_final = r.url.lower()
    if any(tok in url_final for tok in cfg["login_tokens"]):
        return "EXPIRADA", f"Redirige a login ({r.url[:65]})"

    if r.status_code == 401:
        return "EXPIRADA", "HTTP 401 No autorizado"

    if r.status_code == 403:
        return "REVISAR", "HTTP 403 (posible bloqueo Cloudflare/WAF)"

    if r.status_code == 200:
        # Verificación extra para evitar falsos HTTP 200 en SPA
        if plataforma == "netflix":
            if "authurl" in r.text.lower() or "membershipstatus" in r.text.lower() or "/browse" in url_final:
                extra = f" | vence {formato_fecha(vigentes[0][1])}" if vigentes else ""
                return "ACTIVA", f"HTTP 200{extra}"
            return "REVISAR", "HTTP 200 sin señal clara de sesión"

        if plataforma in ("hbo", "crunchyroll"):
            claves_presentes = [c["name"] for c in cookies if c["name"] in cfg["claves"]]
            if not claves_presentes:
                return "EXPIRADA", f"Falta cookie de sesión ({'/'.join(cfg['claves'])})"
            if vigentes:
                return "ACTIVA", f"HTTP 200 | cookie '{vigentes[0][0]}' vigente hasta {formato_fecha(vigentes[0][1])}"
            return "REVISAR", "HTTP 200 (web SPA sin fecha de expiración en cookie; validar con navegador)"

        extra = f" | vence {formato_fecha(vigentes[0][1])}" if vigentes else ""
        return "ACTIVA", f"HTTP 200{extra}"

    return "REVISAR", f"HTTP {r.status_code} -> {r.url[:60]}"


def main():
    archivos = []
    for raiz, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", "venv")]
        for f in sorted(files):
            if f.lower().endswith((".txt", ".json")) and f.lower() not in IGNORAR:
                archivos.append(os.path.join(raiz, f))

    resumen = {"ACTIVA": [], "EXPIRADA": [], "REVISAR": []}

    for ruta in archivos:
        bloques = extraer_bloques(ruta)
        if not bloques:
            continue

        for i, bloque in enumerate(bloques, start=1):
            plataforma = detectar_plataforma(ruta, bloque)
            estado, detalle = probar_bloque(plataforma, bloque)
            etiqueta = f"{ruta} [bloque {i}/{len(bloques)}]" if len(bloques) > 1 else ruta
            resumen[estado].append((plataforma, etiqueta, detalle))

            color = VERDE if estado == "ACTIVA" else (ROJO if estado == "EXPIRADA" else AMARILLO)
            print(f"{color}[{estado:<8}]{RESET} {CYAN}{plataforma:<12}{RESET} {etiqueta} -> {detalle}")

    print("\n" + "=" * 55)
    print(f"{VERDE}ACTIVAS  : {len(resumen['ACTIVA'])}{RESET}")
    print(f"{ROJO}EXPIRADAS: {len(resumen['EXPIRADA'])}{RESET}")
    print(f"{AMARILLO}REVISAR  : {len(resumen['REVISAR'])}{RESET}")
    print("=" * 55)


if __name__ == "__main__":
    main()

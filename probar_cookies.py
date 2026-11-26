import os
import json
import requests

CARPETAS = {
    "Netflix": ("cookiesnetf", "https://www.netflix.com/browse", ["login", "signin"]),
    "Prime Video": ("cookiesprime", "https://www.primevideo.com/settings/your-account", ["signin", "ap/signin"]),
    "HBO Max": ("cookieshbo", "https://play.max.com/", ["signin", "login"]),
    "Crunchyroll": ("cookiescrunch", "https://www.crunchyroll.com/account", ["login", "signin"]),
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

def cargar_cookies(ruta):
    jar = requests.cookies.RequestsCookieJar()
    with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
        contenido = f.read().strip()

    # Intento 1: Formato JSON
    if contenido.startswith("[") or contenido.startswith("{"):
        datos = json.loads(contenido)
        if isinstance(datos, dict):
            datos = datos.get("cookies", [])
        for c in datos:
            if "name" in c and "value" in c:
                jar.set(c["name"], c["value"], domain=c.get("domain", ""), path=c.get("path", "/"))
        return jar

    # Intento 2: Formato Netscape (.txt)
    for linea in contenido.splitlines():
        if not linea or linea.startswith("#"):
            continue
        partes = linea.split("\t")
        if len(partes) >= 7:
            jar.set(partes[5], partes[6], domain=partes[0], path=partes[2])
    return jar

def probar_plataforma(nombre, limite=5):
    carpeta, url, palabras_login = CARPETAS[nombre]
    if not os.path.isdir(carpeta):
        print(f"[!] No existe la carpeta {carpeta}")
        return

    archivos = [a for a in os.listdir(carpeta) if os.path.isfile(os.path.join(carpeta, a))]
    print(f"\n=== Probando {nombre} ({min(limite, len(archivos))} de {len(archivos)}) ===")

    for archivo in archivos[:limite]:
        ruta = os.path.join(carpeta, archivo)
        try:
            jar = cargar_cookies(ruta)
            if len(jar) == 0:
                print(f"  [VACÍA/FORMATO] {archivo}")
                continue
            r = requests.get(url, cookies=jar, headers=HEADERS, timeout=12, allow_redirects=True)
            url_final = r.url.lower()
            if any(p in url_final for p in palabras_login) or r.status_code in (401, 403):
                print(f"  [EXPIRADA] {archivo} -> {r.url}")
            else:
                print(f"  [ACTIVA]   {archivo} (HTTP {r.status_code})")
        except Exception as e:
            print(f"  [ERROR]    {archivo}: {e}")

if __name__ == "__main__":
    for plat in CARPETAS:
        probar_plataforma(plat, limite=5)


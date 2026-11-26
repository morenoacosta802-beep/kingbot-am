import os, re, py_compile

rutas = {
    "Netflix": "cookiesnetf/netflix.txt",
    "Prime Video": "cookiesprime/prime.txt",
    "HBO Max": "cookieshbo/hbo.txt",
    "Crunchyroll": "cookiescrunch/crunchyroll.txt",
    "Paramount+": "cookiesparam/paramount.txt",
}

def separar_cuentas(texto):
    lineas = [l.rstrip("\r") for l in texto.splitlines() if not re.fullmatch(r"\s*=+\s*", l)]
    limpio = "\n".join(lineas).strip()
    if not limpio:
        return []

    if "PRIME VIDEO COOKIES CHECKER" in limpio:
        partes = re.split(r"(?m)^(?=PRIME VIDEO COOKIES CHECKER)", limpio)
    elif "# Netscape HTTP Cookie File" in limpio:
        partes = re.split(r"(?m)^(?=# Netscape HTTP Cookie File)", limpio)
    elif "-Admin:" in limpio:
        partes = re.split(r"(?m)^(?=-Admin:)", limpio)
    else:
        partes, actual, vio_netflix_id = [], [], False
        for l in lineas:
            s = l.strip()
            if not s:
                continue
            es_gsid = "\tgsid\t" in s or s.endswith("\tgsid")
            es_nfid = "\tNetflixId\t" in s
            if vio_netflix_id and (es_gsid or es_nfid):
                partes.append("\n".join(actual))
                actual, vio_netflix_id = [l], es_nfid
            else:
                if es_nfid:
                    vio_netflix_id = True
                actual.append(l)
        if actual:
            partes.append("\n".join(actual))

    validas = []
    for p in partes:
        p = p.strip()
        tiene_cookie = any(
            ("\t" in ln or "=" in ln) and not ln.strip().startswith(("#", "-Admin:", "-Email:", "SOFTWARE:", "VERSION:"))
            for ln in p.splitlines()
        )
        if tiene_cookie:
            validas.append(p)
    return validas

for nombre, ruta in rutas.items():
    if not os.path.exists(ruta):
        continue
    with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
        cuentas = separar_cuentas(f.read())
    with open(ruta, "w", encoding="utf-8") as f:
        for c in cuentas:
            f.write(c + "\n===\n")
    print(f"✅ {nombre}: {len(cuentas)} cuentas organizadas")

with open("kingbot.py", "r", encoding="utf-8") as f:
    code = f.read()

nuevo_parsear = r'''def parsear_bloques_txt(contenido):
    texto = contenido.strip()
    if not texto:
        return []
    if "===" in texto:
        return [b.strip() for b in texto.split("===") if b.strip()]
    if "PRIME VIDEO COOKIES CHECKER" in texto:
        return [p.strip() for p in re.split(r"(?m)^(?=PRIME VIDEO COOKIES CHECKER)", texto) if p.strip()]
    if "# Netscape HTTP Cookie File" in texto:
        return [p.strip() for p in re.split(r"(?m)^(?=# Netscape HTTP Cookie File)", texto) if p.strip()]
    if "-Admin:" in texto:
        return [p.strip() for p in re.split(r"(?m)^(?=-Admin:)", texto) if p.strip()]
    return [texto]
'''

code = re.sub(r"def parsear_bloques_txt\(contenido\):.*?(?=\ndef es_codigo_falso)", lambda m: nuevo_parsear, code, flags=re.DOTALL)

with open("kingbot.py", "w", encoding="utf-8") as f:
    f.write(code)

py_compile.compile("kingbot.py", doraise=True)
print("✅ kingbot.py listo")

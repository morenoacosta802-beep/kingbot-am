import re, py_compile

with open("kingbot.py", "r", encoding="utf-8") as f:
    code = f.read()

bloque_nuevo = r'''def organizar_bloques_cookies(contenido):
    texto = contenido.strip()
    if not texto:
        return []
    if "===" in texto:
        candidatos = texto.split("===")
    elif "PRIME VIDEO COOKIES CHECKER" in texto:
        candidatos = re.split(r"(?m)^(?=PRIME VIDEO COOKIES CHECKER)", texto)
    elif "# Netscape HTTP Cookie File" in texto:
        candidatos = re.split(r"(?m)^(?=# Netscape HTTP Cookie File)", texto)
    elif "-Admin:" in texto:
        candidatos = re.split(r"(?m)^(?=-Admin:)", texto)
    else:
        candidatos = [texto]

    vistos, organizados = set(), []
    for bloque in candidatos:
        lineas = [
            l.rstrip() for l in bloque.splitlines()
            if l.strip() and not re.fullmatch(r"\s*=+\s*", l)
        ]
        if not lineas:
            continue
        tiene_cookie = any(
            (len(l.split("\t")) >= 7 or "=" in l)
            and not l.strip().startswith(("#", "-Admin:", "-Email:", "SOFTWARE:", "VERSION:"))
            for l in lineas
        )
        if not tiene_cookie:
            continue
        bloque_limpio = "\n".join(lineas).strip()
        if bloque_limpio not in vistos:
            vistos.add(bloque_limpio)
            organizados.append(bloque_limpio)
    return organizados

def varrer_cofre_plat(plat):
    arc = ARCHIVOS.get(plat)
    if not arc or not os.path.exists(arc): return 0, 0
    with open(arc, "r", encoding="utf-8", errors="ignore") as f: raw = f.read()
    antes = len([b for b in raw.split("===") if b.strip()])
    limpios = organizar_bloques_cookies(raw)
    carpeta = os.path.dirname(arc)
    if carpeta: os.makedirs(carpeta, exist_ok=True)
    with open(arc, "w", encoding="utf-8") as f:
        for b in limpios: f.write(b + "\n===\n")
    return antes, len(limpios)

def parsear_bloques_txt(contenido):
    return organizar_bloques_cookies(contenido)
'''

code = re.sub(
    r"def varrer_cofre_plat\(plat\):.*?(?=\ndef es_codigo_falso)",
    lambda m: bloque_nuevo,
    code,
    flags=re.DOTALL,
)

with open("kingbot.py", "w", encoding="utf-8") as f:
    f.write(code)

py_compile.compile("kingbot.py", doraise=True)
print("✅ Función organizar_bloques_cookies integrada en kingbot.py")

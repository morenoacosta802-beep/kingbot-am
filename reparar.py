import os, re, py_compile

# 1. Reagrupar cuentas partidas línea por línea en los archivos de cookies
rutas = {
    "Netflix": "cookiesnetf/netflix.txt",
    "Prime Video": "cookiesprime/prime.txt",
    "HBO Max": "cookieshbo/hbo.txt",
    "Crunchyroll": "cookiescrunch/crunchyroll.txt",
    "Paramount+": "cookiesparam/paramount.txt",
}

for nombre, ruta in rutas.items():
    if not os.path.exists(ruta):
        continue
    with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
        raw = f.read()
    bloques = [b.strip() for b in raw.split("===") if b.strip()]
    if not bloques:
        continue

    una_linea = sum(1 for b in bloques if "\n" not in b)
    if una_linea > len(bloques) * 0.6:
        cuentas, actual = [], []
        for linea in bloques:
            if (linea.startswith("-Admin:") or linea.startswith("Admin:")) and actual:
                cuentas.append("\n".join(actual))
                actual = [linea]
            else:
                actual.append(linea)
        if actual:
            cuentas.append("\n".join(actual))
    else:
        cuentas = bloques

    validas = []
    for c in cuentas:
        utiles = [
            ln for ln in c.splitlines()
            if ln.strip() and not ln.strip().startswith(("-Admin:", "Admin:", "-Email:", "Email:", "#"))
        ]
        if utiles:
            validas.append(c.strip())

    with open(ruta, "w", encoding="utf-8") as f:
        for v in validas:
            f.write(v + "\n===\n")
    print(f"📦 {nombre}: {len(bloques)} líneas sueltas -> {len(validas)} cuentas completas")

# 2. Actualizar parsear_bloques_txt y ajustar ancho de títulos en kingbot.py
with open("kingbot.py", "r", encoding="utf-8") as f:
    code = f.read()

nuevo_parsear = r'''def parsear_bloques_txt(contenido):
    texto = contenido.strip()
    if not texto:
        return []
    if "===" in texto:
        return [b.strip() for b in texto.split("===") if b.strip()]
    if "-Admin:" in texto:
        partes = re.split(r"(?m)^(?=-Admin:)", texto)
        return [p.strip() for p in partes if p.strip()]
    return [texto]
'''

code = re.sub(r"def parsear_bloques_txt\(contenido\):.*?(?=\ndef es_codigo_falso)", lambda m: nuevo_parsear, code, flags=re.DOTALL)

reemplazos = {
    "P R I M E   V I D E O   T V   L O G I N": "PRIME VIDEO TV LOGIN",
    "P R I M E   V I D E O   A C T I V A T E D": "PRIME VIDEO ACTIVATED",
    "C R U N C H Y R O L L   T V   L O G I N": "CRUNCHYROLL TV LOGIN",
    "C R U N C H Y R O L L   A C T I V A T E D": "CRUNCHYROLL ACTIVATED",
    "P A R A M O U N T +   T V   L O G I N": "PARAMOUNT+ TV LOGIN",
    "P A R A M O U N T +   A C T I V A T E D": "PARAMOUNT+ ACTIVATED",
}
for viejo, nuevo in reemplazos.items():
    code = code.replace(viejo, nuevo)

with open("kingbot.py", "w", encoding="utf-8") as f:
    f.write(code)

py_compile.compile("kingbot.py", doraise=True)
print("✅ kingbot.py actualizado y verificado sin errores")

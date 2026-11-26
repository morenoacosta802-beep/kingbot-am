import os
import sys
import json
import time
import ver_cookies as vc

CARPETA_REVISAR = "por_revisar"
CARPETAS_EXCLUIDAS = {
    ".git", "node_modules", "__pycache__", "venv",
    "backup_cookies", CARPETA_REVISAR
}

BASURA_EXACTA = {
    "_ga", "_gid", "_gat", "_fbp", "_fbc",
    "__cf_bm", "cf_clearance", "__cflb", "__cfduid",
    "OptanonConsent", "OptanonAlertBoxClosed"
}
BASURA_PREFIJOS = (
    "_ga_", "_gat_", "_gcl_", "_hj",
    "ab.storage.", "ajs_", "amplitude_", "Optanon", "AMCV_", "AMCVS_"
)

def es_cookie_basura(nombre):
    return nombre in BASURA_EXACTA or nombre.startswith(BASURA_PREFIJOS)

def filtrar_cookies(bloque):
    limpias = [c for c in bloque if not es_cookie_basura(c.get("name", ""))]
    return limpias if limpias else bloque

def normalizar_lista_json(lista):
    res = []
    for c in lista:
        if isinstance(c, dict) and "name" in c and "value" in c:
            exp_raw = c.get("expirationDate", c.get("expires", c.get("expiry", 0)))
            try:
                exp = float(exp_raw) if exp_raw is not None else 0.0
            except (ValueError, TypeError):
                exp = 0.0
            res.append({
                "domain": c.get("domain", ""),
                "path": c.get("path", "/"),
                "name": str(c["name"]),
                "value": str(c["value"]),
                "expires": exp,
            })
    return res

def extraer_bloques_con_texto(ruta):
    try:
        with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
            contenido = f.read()
    except OSError:
        return [], "netscape", ("", "")

    texto_strip = contenido.strip()
    if not texto_strip:
        return [], "netscape", ("", "")

    # 1. JSON unico o lista de listas
    if texto_strip.startswith(("[", "{")):
        try:
            datos = json.loads(texto_strip)
            if isinstance(datos, dict) and isinstance(datos.get("cookies"), list):
                norm = normalizar_lista_json(datos["cookies"])
                if norm:
                    return [(norm, texto_strip)], "json_unico", ("", "")
            elif isinstance(datos, list) and datos:
                if all(isinstance(x, dict) for x in datos):
                    norm = normalizar_lista_json(datos)
                    if norm:
                        return [(norm, texto_strip)], "json_unico", ("", "")
                elif all(isinstance(x, list) for x in datos):
                    bloques = []
                    for sub in datos:
                        norm = normalizar_lista_json(sub)
                        if norm:
                            bloques.append((norm, json.dumps(sub, ensure_ascii=False)))
                    if bloques:
                        return bloques, "json_lista", ("", "")
        except json.JSONDecodeError:
            # Multi-JSON en un mismo .txt
            decoder = json.JSONDecoder()
            bloques = []
            idx = 0
            n = len(contenido)
            while idx < n:
                while idx < n and contenido[idx] in " \t\r\n-=*":
                    idx += 1
                if idx >= n or contenido[idx] not in "[{":
                    break
                try:
                    obj, fin = decoder.raw_decode(contenido, idx)
                    crudo = contenido[idx:fin].strip()
                    lista = obj.get("cookies", []) if isinstance(obj, dict) else obj
                    if isinstance(lista, list):
                        norm = normalizar_lista_json(lista)
                        if norm:
                            bloques.append((norm, crudo))
                    idx = fin
                except json.JSONDecodeError:
                    break
            if bloques:
                return bloques, "json_multi", ("", "")

    # 2. Formato Netscape (misma logica de ver_cookies.py conservando lineas originales)
    bloques = []
    actual = []
    raw_actual = []
    vistos = set()
    sep_linea = ""
    header_netscape = ""
    claves_sep = getattr(vc, "CLAVES_SEPARADORAS", set())

    for linea in contenido.splitlines():
        texto = linea.strip()
        if not texto:
            continue

        es_sep_guion = texto.startswith(("---", "===", "***"))
        es_sep_netscape = texto.lower().startswith("# netscape")

        if es_sep_guion or es_sep_netscape:
            if es_sep_guion and not sep_linea:
                sep_linea = texto
            if es_sep_netscape and not header_netscape:
                header_netscape = linea
            if actual:
                bloques.append((actual, "\n".join(raw_actual)))
                actual = []
                raw_actual = []
                vistos = set()
            continue

        if texto.startswith("#") and not texto.startswith("#HttpOnly_"):
            continue

        limpio = texto[len("#HttpOnly_"):] if texto.startswith("#HttpOnly_") else texto
        partes = limpio.split("\t")
        if len(partes) >= 7:
            dominio, _, path, _, exp_str, nombre, valor = partes[:7]
            if nombre in claves_sep and nombre in vistos and actual:
                bloques.append((actual, "\n".join(raw_actual)))
                actual = []
                raw_actual = []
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
            raw_actual.append(linea)
            vistos.add(nombre)

    if actual:
        bloques.append((actual, "\n".join(raw_actual)))

    return bloques, "netscape", (sep_linea, header_netscape)

def unir_bloques(textos, formato, sep_info):
    if not textos:
        return ""
    if formato == "json_unico":
        return textos[0]
    if formato == "json_lista":
        return "[\n" + ",\n".join(textos) + "\n]\n"
    if formato == "json_multi":
        return "\n\n".join(textos) + "\n"
    sep_linea, header_netscape = sep_info
    if sep_linea:
        return f"\n{sep_linea}\n".join(textos) + "\n"
    if header_netscape:
        return header_netscape + "\n" + f"\n\n{header_netscape}\n".join(textos) + "\n"
    return "\n\n".join(textos) + "\n"

def agregar_a_original(ruta_orig, nuevos_textos, formato, sep_info):
    os.makedirs(os.path.dirname(ruta_orig) or ".", exist_ok=True)
    if not os.path.exists(ruta_orig) or os.path.getsize(ruta_orig) == 0:
        with open(ruta_orig, "w", encoding="utf-8") as f:
            f.write(unir_bloques(nuevos_textos, formato, sep_info))
        return

    if formato == "json_lista":
        with open(ruta_orig, "r", encoding="utf-8", errors="ignore") as f:
            try:
                existentes = json.load(f)
            except json.JSONDecodeError:
                existentes = []
        for t in nuevos_textos:
            existentes.append(json.loads(t))
        with open(ruta_orig, "w", encoding="utf-8") as f:
            json.dump(existentes, f, ensure_ascii=False)
        return

    if formato == "json_unico":
        with open(ruta_orig, "w", encoding="utf-8") as f:
            f.write(nuevos_textos[0])
        return

    with open(ruta_orig, "r", encoding="utf-8", errors="ignore") as f:
        existente = f.read().rstrip()

    if formato == "json_multi":
        extra = "\n\n" + "\n\n".join(nuevos_textos) + "\n"
    else:
        sep_linea, header_netscape = sep_info
        if sep_linea:
            extra = f"\n{sep_linea}\n" + f"\n{sep_linea}\n".join(nuevos_textos) + "\n"
        elif header_netscape:
            extra = f"\n\n{header_netscape}\n" + f"\n\n{header_netscape}\n".join(nuevos_textos) + "\n"
        else:
            extra = "\n\n" + "\n\n".join(nuevos_textos) + "\n"

    with open(ruta_orig, "w", encoding="utf-8") as f:
        f.write(existente + extra)

def probar_con_reintento(plataforma, bloque, intentos=3, pausa_base=2.0):
    bloque_limpio = filtrar_cookies(bloque)
    estado, detalle = "REVISAR", ""
    for intento in range(intentos):
        estado, detalle = vc.probar_bloque(plataforma, bloque_limpio)
        es_red = (
            estado == "REVISAR"
            and any(k in detalle.lower() for k in ("connection", "conexión", "timeout", "remote", "ssl"))
        )
        if es_red and intento < intentos - 1:
            time.sleep(pausa_base * (intento + 1))
            continue
        break
    return estado, detalle

def procesar(modo_revisar=False):
    base = CARPETA_REVISAR if modo_revisar else "."
    if not os.path.isdir(base):
        print(f"No existe la carpeta '{base}'. No hay nada pendiente por revisar.")
        return

    ignorar = getattr(vc, "IGNORAR", set())
    archivos = []
    for raiz, dirs, files in os.walk(base):
        if not modo_revisar:
            dirs[:] = [d for d in dirs if d not in CARPETAS_EXCLUIDAS]
        for f in sorted(files):
            if f.lower().endswith((".txt", ".json")) and f.lower() not in ignorar:
                archivos.append(os.path.join(raiz, f))

    conteo = {"ACTIVA": 0, "EXPIRADA": 0, "REVISAR": 0}
    pausa = 1.2 if modo_revisar else 0.4
    intentos = 4 if modo_revisar else 3

    for ruta in archivos:
        bloques, formato, sep_info = extraer_bloques_con_texto(ruta)
        if not bloques:
            continue

        activas_txt = []
        revisar_txt = []

        for i, (bloque, texto_crudo) in enumerate(bloques, start=1):
            plataforma = vc.detectar_plataforma(ruta, bloque)
            estado, detalle = probar_con_reintento(plataforma, bloque, intentos=intentos)
            conteo[estado] += 1

            etiqueta = f"{ruta} [bloque {i}/{len(bloques)}]" if len(bloques) > 1 else ruta
            color = vc.VERDE if estado == "ACTIVA" else (vc.ROJO if estado == "EXPIRADA" else vc.AMARILLO)
            print(f"{color}[{estado:<8}]{vc.RESET} {vc.CYAN}{plataforma:<12}{vc.RESET} {etiqueta} -> {detalle}")

            if estado == "ACTIVA":
                activas_txt.append(texto_crudo)
            elif estado == "REVISAR":
                revisar_txt.append(texto_crudo)
            # EXPIRADA no se guarda -> queda eliminada

            time.sleep(pausa)

        rel = os.path.relpath(ruta, base)

        if modo_revisar:
            # Devolver las recuperadas a su archivo original
            if activas_txt:
                ruta_orig = os.path.join(".", rel)
                agregar_a_original(ruta_orig, activas_txt, formato, sep_info)
            # Actualizar o borrar archivo en por_revisar
            if revisar_txt:
                with open(ruta, "w", encoding="utf-8") as f:
                    f.write(unir_bloques(revisar_txt, formato, sep_info))
            else:
                os.remove(ruta)
        else:
            # Sobrescribir original solo con ACTIVAS
            if activas_txt:
                with open(ruta, "w", encoding="utf-8") as f:
                    f.write(unir_bloques(activas_txt, formato, sep_info))
            else:
                if len(bloques) == 1:
                    os.remove(ruta)
                else:
                    with open(ruta, "w", encoding="utf-8") as f:
                        f.write("")

            # Guardar REVISAR en ./por_revisar/
            if revisar_txt:
                ruta_rev = os.path.join(CARPETA_REVISAR, rel)
                os.makedirs(os.path.dirname(ruta_rev), exist_ok=True)
                with open(ruta_rev, "w", encoding="utf-8") as f:
                    f.write(unir_bloques(revisar_txt, formato, sep_info))

    print("\n" + "=" * 55)
    print(f"{vc.VERDE}ACTIVAS  (guardadas) : {conteo['ACTIVA']}{vc.RESET}")
    print(f"{vc.ROJO}EXPIRADAS (eliminadas): {conteo['EXPIRADA']}{vc.RESET}")
    print(f"{vc.AMARILLO}REVISAR  (en /{CARPETA_REVISAR}): {conteo['REVISAR']}{vc.RESET}")
    print("=" * 55)

if __name__ == "__main__":
    procesar(modo_revisar="--revisar" in sys.argv)

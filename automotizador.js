const puppeteer = require('puppeteer');
const fs = require('fs');

const plataforma = process.argv[2];
const codigo = process.argv[3];
const cookieFile = process.argv[4] || cookieFile;

if (!plataforma || !codigo) {
  console.log("ERROR_ARGUMENTOS");
  process.exit(1);
}

function parsearCookies(cookieTexto, dominioPorDefecto) {
  const cookiesAInyectar = [];
  const trimCook = cookieTexto.trim();
  if (trimCook.startsWith("[")) {
    const cookiesJson = JSON.parse(trimCook);
    if (Array.isArray(cookiesJson)) {
      for (const c of cookiesJson) {
        if (c && c.name && c.value) {
          cookiesAInyectar.push({
            name: c.name,
            value: c.value,
            domain: c.domain || dominioPorDefecto,
            path: c.path || "/",
            secure: Boolean(c.secure),
            httpOnly: Boolean(c.httpOnly)
          });
        }
      }
    }
  } else {
    for (const rawLine of trimCook.split(/\r?\n/)) {
      let line = rawLine.trim();
            if (line.startsWith("#HttpOnly_")) {
                line = line.replace(/^#HttpOnly_/, "");
            }
      if (!line || line.startsWith("#")) continue;
      const parts = line.split(/\t+/).map(p => p.trim()).filter(Boolean);
      if (parts.length >= 7) {
        const [domain, , path, secureStr, , name, ...restVal] = parts;
        const value = restVal.join("\t");
        if (name && value) {
          cookiesAInyectar.push({
            name,
            value,
            domain: domain.startsWith(".") ? domain : "." + domain.replace(/^https?:\/\//, "").split("/")[0],
            path: path || "/",
            secure: secureStr.toUpperCase() === "TRUE"
          });
        }
        continue;
      }
      const kvMatches = [...line.matchAll(/([A-Za-z0-9_\-]+)\s*=\s*([^\s;]+)/g)];
      if (kvMatches.length > 0) {
        for (const m of kvMatches) {
          cookiesAInyectar.push({
            name: m[1],
            value: m[2],
            domain: dominioPorDefecto,
            path: "/",
            secure: m[1].toLowerCase().includes("secure")
          });
        }
        continue;
      }
      const spParts = line.split(/\s+/).filter(Boolean);
      if (spParts.length >= 2) {
        const lastTok = spParts[spParts.length - 1];
        const prevTok = spParts[spParts.length - 2];
        if (/^[A-Za-z0-9_\-]{2,40}$/.test(prevTok) && lastTok.length >= 6) {
          cookiesAInyectar.push({
            name: prevTok,
            value: lastTok,
            domain: dominioPorDefecto,
            path: "/",
            secure: prevTok.toLowerCase().includes("secure")
          });
        }
      }
    }
  }
  return cookiesAInyectar;
}

async function prepararSesion(dominioPorDefecto) {
  if (!fs.existsSync(cookieFile)) {
    console.log("ERROR_NO_HAY_COOKIE_TEMPORAL");
    return null;
  }
  const cookieTexto = fs.readFileSync(cookieFile, 'utf8');
  let cookiesAInyectar;
  try {
    cookiesAInyectar = parsearCookies(cookieTexto, dominioPorDefecto);
    if (cookiesAInyectar.length === 0) {
      console.log("ERROR_FORMATO_COOKIE_NO_RECONOCIDO");
      return null;
    }
  } catch (e) {
    console.log("ERROR_AL_INYECTAR_COOKIE");
    return null;
  }
  const navegador = await puppeteer.launch({
    executablePath: (process.env.PUPPETEER_EXECUTABLE_PATH || (require("fs").existsSync("/usr/bin/chromium") ? "/usr/bin/chromium" : "/data/data/com.termux/files/usr/bin/chromium-browser")),
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage", "--disable-blink-features=AutomationControlled", "--window-size=1280,800"],
    defaultViewport: { width: 1280, height: 800 },
    headless: true
  });
  try {
    const pagina = await navegador.newPage();
    await pagina.setUserAgent("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36");
    await pagina.evaluateOnNewDocument(() => { Object.defineProperty(navigator, "webdriver", { get: () => undefined }); });
    pagina._crAuthErr = false; pagina.on("response", r => { if (r.url().includes("/auth/v1/token") && r.status() >= 400) pagina._crAuthErr = true; });
    await pagina.setCookie(...cookiesAInyectar);
    return { navegador, pagina, cookiesAInyectar };
  } catch (e) {
    await navegador.close();
    console.log("ERROR_AL_INYECTAR_COOKIE");
    return null;
  }
}

async function ingresarCodigoYEnviar(pagina, selectoresInput, selectoresBoton, codigoTv) {
  const codigoLimpio = String(codigoTv).trim().replace(/[\s-]+/g, '').toUpperCase();
  try {
    const btnCookie = await pagina.$('#onetrust-accept-btn-handler');
    if (btnCookie) { await btnCookie.click(); await new Promise(r => setTimeout(r, 600)); }
  } catch (_) {}
  try {
    const clicModal = await pagina.evaluate(() => {
      const botones = [...document.querySelectorAll('button, [role="button"]')];
      const objetivo = botones.find(b => {
        const txt = (b.innerText || "").trim().toUpperCase();
        return ["CONTINUAR","CONTINUE","ACEPTAR","ACCEPT","ACCEPT ALL","ACEPTAR TODO","ACEPTAR TODAS","ALLOW ALL"].includes(txt);
      });
      if (objetivo) { objetivo.click(); return true; }
      return false;
    });
    if (clicModal) await new Promise(r => setTimeout(r, 1200));
  } catch (_) {}
  let inputsVisibles = [];
  for (const sel of selectoresInput) {
    try {
      await pagina.waitForSelector(sel, { visible: true, timeout: 2500 });
      const candidatos = await pagina.$$(sel);
      for (const el of candidatos) {
        const box = await el.boundingBox();
        if (box && box.width > 0 && box.height > 0) inputsVisibles.push(el);
      }
      if (inputsVisibles.length > 0) break;
    } catch (_) {}
  }
  if (inputsVisibles.length === 0) return false;

  if (inputsVisibles.length >= 4 && inputsVisibles.length <= 8) {
    for (let i = 0; i < Math.min(codigoLimpio.length, inputsVisibles.length); i++) {
      await inputsVisibles[i].evaluate(e => { e.scrollIntoView(); e.focus(); });
      try { await inputsVisibles[i].click(); } catch (_) {}
      await inputsVisibles[i].type(codigoLimpio[i], { delay: 80 });
    }
  } else {
    const objetivo = inputsVisibles[0];
    await objetivo.evaluate(e => { e.scrollIntoView(); e.focus(); });
    try { await objetivo.click({ clickCount: 3 }); } catch (_) {}
    await pagina.keyboard.press('Backspace');
    await objetivo.type(codigoLimpio, { delay: 90 });
  }

  await new Promise(r => setTimeout(r, 800));

  let botonClicado = false;
  for (const btn of selectoresBoton) {
    try {
      const botones = await pagina.$$(btn);
      for (const el of botones) {
        const box = await el.boundingBox();
        if (box && box.width > 0 && box.height > 0) {
          try { await el.click(); } catch (_) { await el.evaluate(b => b.click()); }
          botonClicado = true;
          break;
        }
      }
      if (botonClicado) break;
    } catch (_) {}
  }
  if (!botonClicado) await pagina.keyboard.press('Enter');
  await new Promise(r => setTimeout(r, 1500));
  return true;
}

function evaluarResultadoGenerico(textoPagina) {
  const z = (textoPagina || "").toLowerCase().split("how do i activate")[0].split("cómo activo")[0].split("como activo")[0];
  const err = ["inválido","invalido","no válido","no valido","invalid","incorrect","incorrecto","no coincide","doesn't match","didn't work","no funcionó","expired","expirado","caducado","caducó","no encontrado","not found","não encontrado","try again","inténtalo de nuevo","intentalo de nuevo","vuelve a intentarlo","tente novamente","check the code","check your code","verifica el código","revisa el código","unable to register","no se pudo registrar","failed","error al activar","something went wrong","algo salió mal"];
  const login = ["iniciar sesión","iniciar sesion","sign in","log in","contraseña","password","create account","crear cuenta"];
  const form = ["enter the activation code","enter the code","enter code","ingresa el código","ingresa el codigo","introduce el código","introduce el codigo","insira o código","register your tv","registra tu tv","activate your device","activa tu dispositivo","connect your tv","conecta tu tv","link your tv","vincula tu tv"];
  const ok = ["device is registered","device registered","dispositivo está registrado","dispositivo esta registrado","dispositivo registrado","registró tu dispositivo","registration complete","registro completado","you're all set","you are all set","todo listo","tv is connected","tv está conectada","tv esta conectada","device connected","dispositivo conectado","device linked","dispositivo vinculado","device has been linked","dispositivo ha sido vinculado","activation complete","activación completa","activacion completa","device activated","successfully activated","dispositivo activado","tv is activated","tv está activada","tv esta activada","ready to watch","ready to stream","ya puedes empezar a ver","pronta para assistir"];
  if (err.some(m => z.includes(m))) console.log("ERROR_CODIGO_FALSO");
  else if (login.some(m => z.includes(m))) console.log("ERROR_COOKIE_EXPIRADA");
  else if (form.some(m => z.includes(m))) console.log("ERROR_CODIGO_FALSO_FORM");
  else if (ok.some(m => z.includes(m))) console.log("SUCCESS");
  else console.log("ERROR_NO_CONFIRMADO |", JSON.stringify(z.slice(0, 200)));
}

async function activarNetflix(codigoTv) {
  const sesion = await prepararSesion(".netflix.com");
  if (!sesion) return;
  const { navegador, pagina } = sesion;
  try {
    const codigoLimpio = String(codigoTv).replace(/\D/g, '');
    await pagina.goto('https://www.netflix.com/tv8', {
      waitUntil: 'domcontentloaded',
      timeout: 45000
    });
    await new Promise(r => setTimeout(r, 2000));
    if (pagina.url().toLowerCase().includes("/login") || pagina.url().toLowerCase().includes("/signup")) {
      console.log("ERROR_COOKIE_EXPIRADA");
      return;
    }
    await pagina.waitForSelector('input[name="rendezvousCode"]', { timeout: 15000 });
    await new Promise(r => setTimeout(r, 1000));

    const inputs = await pagina.$$('input[name="rendezvousCode"]');

    await inputs[0].click({ clickCount: 3 });
    await pagina.keyboard.press('Backspace');
    await pagina.keyboard.type(codigoLimpio, { delay: 140 });

    const leerInputs = () => pagina.evaluate(() =>
      Array.from(document.querySelectorAll('input[name="rendezvousCode"]'))
        .map(el => el.value || '')
        .join('')
    );

    let escrito = await leerInputs();

    if (escrito !== codigoLimpio && inputs.length >= 8) {
      for (let i = 0; i < 8; i++) {
        await inputs[i].click({ clickCount: 3 });
        await pagina.keyboard.press('Backspace');
        await pagina.keyboard.type(codigoLimpio[i], { delay: 100 });
      }
      escrito = await leerInputs();
    }

    console.log(`DEBUG_INPUTS: total=${inputs.length} escrito=${escrito} esperado=${codigoLimpio}`);

    await new Promise(r => setTimeout(r, 800));
    await pagina.evaluate(() => {
      const cookieBtn = document.querySelector("#onetrust-accept-btn-handler, button[id*=accept]");
      if (cookieBtn) cookieBtn.click();
      const botones = Array.from(document.querySelectorAll("button, input[type=submit]"));
      const target = botones.find(b => {
        const t = (b.innerText || b.value || "").trim().toUpperCase();
        const uia = (b.getAttribute("data-uia") || "").toLowerCase();
        return uia.includes("continue") || b.type === "submit" || ["CONTINUE", "CONTINUAR", "NEXT", "SIGUIENTE"].includes(t);
      });
      if (target) { target.click(); return true; }
      return false;
    }).then(async (clicado) => {
      if (!clicado) await pagina.keyboard.press('Enter');
    });

    await new Promise(r => setTimeout(r, 5000));

    const urlActual = pagina.url().toLowerCase();
    const estadoDom = await pagina.evaluate(() => {
      const texto = document.body.innerText || "";
      const inputsRestantes = document.querySelectorAll('input[name="rendezvousCode"]').length;
      const alertaError = document.querySelector('[data-uia*="error"], .ui-message-error');
      return {
        texto,
        inputsRestantes,
        hayAlertaError: Boolean(alertaError && alertaError.innerText.trim().length > 0)
      };
    });

    const texto = estadoDom.texto.toLowerCase();
    const textoSinEspacios = estadoDom.texto.replace(/\s+/g, "");

    const esError =
      estadoDom.hayAlertaError ||
      texto.includes("código inválido") ||
      texto.includes("no es válido") ||
      texto.includes("incorrecto") ||
      texto.includes("expirado") ||
      texto.includes("vuelve a intentarlo") ||
      texto.includes("não encontrado") ||
      texto.includes("invalid") ||
      texto.includes("erro no código") ||
      textoSinEspacios.includes("正しくありません") ||
      textoSinEspacios.includes("もう一度お試しください") ||
      textoSinEspacios.includes("無効");

    const sinSesion =
    urlActual.includes("/login") ||
    urlActual.includes("/signup") ||
    texto.includes("iniciar sesión") ||
    texto.includes("sign in") ||
    texto.includes("suscríbete ahora") ||
    texto.includes("join now") ||
    texto.includes("esta ubicación") ||
    texto.includes("this location") ||
    texto.includes("hogar con netflix") ||
    texto.includes("netflix household");

  const esExito =
    estadoDom.inputsRestantes === 0 &&
    !sinSesion &&
    (
      urlActual.includes("/tv2/success") ||
      urlActual.includes("/tv8/success") ||
      texto.includes("ya puedes ver") ||
      texto.includes("tu tv está lista") ||
      texto.includes("dispositivo conectado") ||
      texto.includes("pronta para assistir") ||
      texto.includes("ready to watch") ||
      textoSinEspacios.includes("準備完了") ||
      textoSinEspacios.includes("接続されました")
    );

  if (sinSesion) {
    console.log("ERROR_COOKIE_EXPIRADA");
  } else if (esError) {
    console.log("ERROR_CODIGO_FALSO | TEXTO:", JSON.stringify(estadoDom.texto.slice(0, 250)));
  } else if (esExito) {
    console.log("SUCCESS");
  } else {
      console.log("ERROR_DESCONOCIDO | URL:", urlActual, "| TEXTO:", JSON.stringify(estadoDom.texto.slice(0, 300)));
    }
  } catch (error) {
    try{if(typeof pagina!=="undefined"){console.log("URL_ACTUAL:",pagina.url());await pagina.screenshot({path:"/storage/emulated/0/BOT/debug_cr.png"});}}catch(e){}
    console.log("ERROR_CRITICO_NAVEGADOR: " + (error && error.message ? error.message : error));
  } finally {
    await navegador.close();
  }
}

async function activarGenerico(dominio, url, selectoresInput, selectoresBoton, codigoTv) {
  const sesion = await prepararSesion(dominio);
  if (!sesion) return;
  const { navegador, pagina, cookiesAInyectar } = sesion;
  try {
    let urlFinal = url;
    if (dominio === ".amazon.com" && cookiesAInyectar.some(c => (c.domain || "").includes("primevideo.com"))) {
      urlFinal = 'https://www.primevideo.com/mytv';
    } else if (dominio === ".max.com" && cookiesAInyectar.some(c => (c.domain || "").includes("hbomax.com"))) {
      urlFinal = 'https://www.hbomax.com/tv';
    }
    await pagina.goto(urlFinal, { waitUntil: 'domcontentloaded', timeout: 75000 });
        await new Promise(r => setTimeout(r, 1500));
        await pagina.evaluate(() => {
            const btn = document.querySelector("#onetrust-accept-btn-handler") ||
                Array.from(document.querySelectorAll("button")).find(b => /accept all|aceptar tod/i.test(b.innerText || ""));
            if (btn) btn.click();
        });
        await new Promise(r => setTimeout(r, 1000));
        await new Promise(r => setTimeout(r, 2000));
        await pagina.evaluate(() => {
            const btn = document.querySelector("#onetrust-accept-btn-handler") ||
                Array.from(document.querySelectorAll("button")).find(b => /accept all|aceptar tod/i.test(b.innerText || ""));
            if (btn) btn.click();
        });
        await new Promise(r => setTimeout(r, 1500));
    try { await pagina.waitForSelector(selectoresInput.join(","), { visible: true, timeout: 12000 }); } catch (_) {}
    const enviado = await ingresarCodigoYEnviar(pagina, selectoresInput, selectoresBoton, codigoTv);
        if (!enviado) {
            const txtRapido = await pagina.evaluate(() => (document.body && document.body.innerText) || "").catch(() => "");
            console.log("ERROR_SESION_O_SELECTOR | TEXTO:", JSON.stringify(txtRapido.slice(0, 300)));
            return;
        }
    await new Promise(r => setTimeout(r, 4000));
    try { await pagina.waitForNavigation({ waitUntil: "domcontentloaded", timeout: 4000 }); } catch (_) {}
    let textoPagina = "";
    for (let k = 0; k < 5; k++) {
      try {
        textoPagina = await pagina.evaluate(() => (document.body && document.body.innerText) || "");
        if (textoPagina.trim().length > 0) break;
      } catch (_) {}
      await new Promise(r => setTimeout(r, 1000));
    }
    if (pagina.url().includes("sso.crunchyroll.com") && !pagina._crAuthErr) {
      await new Promise(r => setTimeout(r, 2500));
      try { textoPagina = await pagina.evaluate(() => (document.body && document.body.innerText) || ""); } catch (_) {}
    }
    if (!enviado) {
      console.log("ERROR_SESION_O_SELECTOR | TEXTO:", JSON.stringify((textoPagina || "").slice(0, 300)));
      return;
    }
    if (pagina._crAuthErr) { console.log("ERROR_COOKIE_EXPIRADA"); return; }
    evaluarResultadoGenerico(textoPagina);
  } catch (error) {
    try{if(typeof pagina!=="undefined"){console.log("URL_ACTUAL:",pagina.url());await pagina.screenshot({path:"/storage/emulated/0/BOT/debug_cr.png"});}}catch(e){}
    console.log("ERROR_CRITICO_NAVEGADOR: " + (error && error.message ? error.message : error));
  } finally {
    await navegador.close();
  }
}

switch (plataforma.toLowerCase()) {
  case 'netflix':
    activarNetflix(codigo);
    break;
  case 'prime':
  case 'primevideo':
  case 'amazon':
    activarGenerico(".amazon.com", "https://www.amazon.com/mytv", ['input[name="code"]', 'input#code', 'input[type="text"]'], ['input[type="submit"]', 'button[type="submit"]', '#a-autoid-0-announce'], codigo);
    break;
  case 'hbo':
  case 'hbomax':
  case 'max':
    activarGenerico(".max.com", "https://www.max.com/tv", ['input[name="code"]', 'input[data-testid*="code"]', 'input[type="text"]'], ['button[type="submit"]', 'button[data-testid*="submit"]'], codigo);
    break;
  case 'crunchy':
  case 'crunchyroll':
    activarGenerico(".crunchyroll.com", "https://www.crunchyroll.com/activate", ['input[id^="Code-input-"]', 'input[name="code"]', 'input[id*="code" i]', 'input[type="text"]'], ['button[data-t="activate-device-submit-button"]', 'button[type="submit"]'], codigo);
    break;
  case 'paramount':
  case 'paramountplus':
    activarGenerico(".paramountplus.com", "https://www.paramountplus.com/tv", ['input[name="code"]', 'input[id*="code"]', 'input[type="text"]'], ['button[type="submit"]'], codigo);
    break;
  default:
    console.log("PLATAFORMA_NO_SOPORTADA");
}

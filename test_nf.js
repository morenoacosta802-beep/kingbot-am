const fs = require("fs");
let puppeteer;
try { puppeteer = require("puppeteer"); } catch { puppeteer = require("puppeteer-core"); }

const archivo = process.argv[2];
if (!archivo) {
  console.log("Uso: node test_nf.js <archivo_de_cookies>");
  process.exit(1);
}

(async () => {
  const lineas = fs.readFileSync(archivo, "utf8").split(/\r?\n/);
  const cookies = [];

  for (const linea of lineas) {
    const l = linea.trim();
    if (!l || l.startsWith("#")) continue;
    const p = l.split(/\s+/);
    if (p.length >= 7) {
      const name = p[5].trim();
      cookies.push({
        name,
        value: p.slice(6).join(" ").trim(),
        domain: p[0].startsWith(".") ? p[0].trim() : "." + p[0].trim(),
        path: (p[2] || "/").trim(),
        secure: p[3].toUpperCase() === "TRUE",
        httpOnly: name === "NetflixId" || name === "SecureNetflixId",
        sameSite: "Lax"
      });
    }
  }

  console.log("COOKIES_LEIDAS:", cookies.map(c => c.name));

  const browser = await puppeteer.launch({
    executablePath: (process.env.PUPPETEER_EXECUTABLE_PATH || (require("fs").existsSync("/usr/bin/chromium") ? "/usr/bin/chromium" : "/data/data/com.termux/files/usr/bin/chromium-browser")),
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],
    headless: true
  });

  try {
    const page = await browser.newPage();
    await page.setUserAgent("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36");
    await page.setCookie(...cookies);

    const cargadas = await page.cookies("https://www.netflix.com");
    console.log("EN_NAVEGADOR:", cargadas.map(c => `${c.name}=${c.value.slice(0, 12)}...`));

    await page.goto("https://www.netflix.com/browse", { waitUntil: "networkidle2", timeout: 30000 });
    console.log("URL_FINAL:", page.url());
  } catch (e) {
    console.log("ERROR:", e.message);
  } finally {
    await browser.close();
  }
})();

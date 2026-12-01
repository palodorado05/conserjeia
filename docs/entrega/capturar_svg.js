// Guarda cada <svg> de un HTML como PNG (a 2x) para poder meterlos en Word/PowerPoint.
// Uso: node capturar_svg.js entrada.html carpeta_salida prefijo
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const [entrada, carpeta, prefijo] = process.argv.slice(2);
  const navegador = await chromium.launch();
  const pagina = await navegador.newPage({ viewport: { width: 900, height: 1200 }, deviceScaleFactor: 2 });
  await pagina.goto('file://' + path.resolve(entrada), { waitUntil: 'networkidle' });
  await pagina.evaluate(() => document.fonts.ready);
  // un poco de margen blanco alrededor de cada figura
  await pagina.addStyleTag({ content: 'svg { background: #fff; padding: 6px; }' });
  const svgs = await pagina.$$('body svg');
  for (let i = 0; i < svgs.length; i++) {
    await svgs[i].screenshot({ path: path.join(carpeta, `${prefijo}_${i + 1}.png`) });
  }
  console.log(svgs.length);
  await navegador.close();
})();

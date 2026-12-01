// Imprime las slides (1280x720 por página) a PDF. Uso: node imprimir_slides.js entrada.html salida.pdf [carpeta_capturas]
const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const [entrada, salida, capturas] = process.argv.slice(2);
  const navegador = await chromium.launch();
  const pagina = await navegador.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 2 });
  await pagina.goto('file://' + path.resolve(entrada), { waitUntil: 'networkidle' });
  await pagina.evaluate(() => document.fonts.ready);
  await pagina.pdf({ path: salida, width: '1280px', height: '720px', printBackground: true, preferCSSPageSize: true });
  const secciones = await pagina.$$('section.s');
  if (capturas) {
    for (let i = 0; i < secciones.length; i++) {
      await secciones[i].screenshot({ path: path.join(capturas, `slide_${i + 1}.png`) });
    }
  }
  console.log('slides:', secciones.length);
  await navegador.close();
})();

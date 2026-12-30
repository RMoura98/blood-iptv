// Draws the pretend channels' logos and footage. Usage: node render.js <output folder>
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path'), { spawnSync } = require('child_process');
const out = path.resolve(process.argv[2]), site = path.resolve(__dirname, '..');
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch(process.env.CHROME_CHANNEL ? { channel: process.env.CHROME_CHANNEL } : {});
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  const font = fs.readFileSync(site + '/fonts/inter.woff2').toString('base64');
  await page.setContent(`<style>@font-face{font-family:Inter;src:url(data:font/woff2;base64,${font});font-weight:100 900}body{margin:0;background:transparent}</style><b style="font-family:Inter">.</b><canvas id="c" width="1280" height="720"></canvas><div id="l" style="position:fixed;top:0;left:0;width:360px;height:216px"></div>`);
  await page.addScriptTag({ path: site + '/scenes.js' }); await page.addScriptTag({ path: site + '/channels.js' });
  await page.evaluate(() => document.fonts.ready);
  const pretend = await page.evaluate(() => Pretend);
  fs.writeFileSync(out + '/channels.json', JSON.stringify(pretend));
  for (const [i, ch] of pretend.channels.entries()) {
    await page.evaluate((s) => { document.getElementById('c').style.display = 'none'; document.getElementById('l').innerHTML = s; }, ch.logo);
    await page.screenshot({ path: `${out}/logo${i}.png`, omitBackground: true, clip: { x: 0, y: 0, width: 360, height: 216 } });
  }
  for (const scene of ['match', 'sea', 'hills', 'road']) {
    const dir = `${out}/${scene}`; fs.mkdirSync(dir, { recursive: true });
    for (let f = 0; f < 300; f += 10) {
      const jpgs = await page.evaluate(([s, from]) => { const el = document.getElementById('c'), c = el.getContext('2d'); return Array.from({ length: 10 }, (_, k) => { c.save(); Scenes[s](c, 1280, 720, (from + k) / 25); c.restore(); return el.toDataURL('image/jpeg', 0.95).split(',')[1]; }); }, [scene, f]);
      jpgs.forEach((j, k) => fs.writeFileSync(`${dir}/${String(f + k).padStart(3, '0')}.jpg`, Buffer.from(j, 'base64')));
    }
    const r = spawnSync('ffmpeg', ['-v', 'error', '-y', '-framerate', '25', '-i', `${dir}/%03d.jpg`, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-g', '50', '-bf', '0', '-b:v', '4M', `${out}/${scene}.mp4`], { stdio: 'inherit' });
    if (r.status) process.exit(1);
  }
  await browser.close();
})();

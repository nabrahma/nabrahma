// Run with Playwright and Chromium available. Set PWLIB for a custom playwright-core path.
// Add --frames to save a 10 fps cycle under build/pixel-loop.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PWLIB || 'playwright');

const tiles = ['portfolio', 'linkedin', 'itch', 'email'];
const output = path.resolve(__dirname, '../build/pixel-loop');
const capture = process.argv.includes('--frames');

async function run() {
  const browser = await chromium.launch({headless:true});
  try {
    const page = await browser.newPage({viewport:{width:876, height:253}});
    // Each image on GitHub gets its own document, including its own CSS and IDs.
    await page.setContent('<style>body{background:#0d1117;margin:18px;display:flex}iframe{border:0;width:210px;height:217px}</style>' +
      tiles.map(() => '<iframe></iframe>').join(''));
    const frames = page.frames().slice(1);
    assert.equal(frames.length, tiles.length);
    await Promise.all(frames.map(async (frame, i) => {
      const svg = fs.readFileSync(path.join(__dirname, '../assets/btn-' + tiles[i] + '.svg'), 'utf8');
      await frame.setContent('<style>body{margin:0;background:#0d1117}svg{display:block;width:100%;height:auto}</style>' + svg);
      const count = await frame.evaluate(() => {
        const animations = document.getAnimations();
        for (const a of animations) a.pause();
        return animations.length;
      });
      assert.ok(count, tiles[i] + ' has no animations');
    }));
    async function seek(t) {
      await Promise.all(frames.map(f => f.evaluate(ms => {
        for (const a of document.getAnimations()) a.currentTime = ms;
      }, t)));
    }
    if (capture) fs.mkdirSync(output, {recursive:true});
    let first;
    for (const n of capture ? Array.from({length:121}, (_,i) => i) : [0, 120]) {
      await seek(n*100 + 24);
      const png = await page.screenshot();
      if (capture) fs.writeFileSync(path.join(output, String(n).padStart(3,'0') + '.png'), png);
      if (n === 0) first = png;
      if (n === 120) assert.ok(png.equals(first), 'Loop boundary changed');
    }
    const snapshots = async () => Promise.all((await page.locator('iframe').all()).map(f => f.screenshot()));
    const start = await snapshots();
    await seek(2524);
    (await snapshots()).forEach((im,i) => assert.ok(!im.equals(start[i]), tiles[i] + ' is static'));
    await page.emulateMedia({reducedMotion:'reduce'});
    for (const [i, frame] of frames.entries()) {
      const paused = await frame.evaluate(() => {
        // Clear the manual pause by rebuilding the SVG before checking the media query.
        const el = document.querySelector('svg');
        el.replaceWith(el.cloneNode(true));
        return document.getAnimations().every(a => a.playState === 'paused');
      });
      assert.ok(paused, 'Reduced motion failed for ' + tiles[i]);
    }
    console.log('All four links move, pause with reduced motion, and match at 0 and 12 seconds.');
  } finally {
    await browser.close();
  }
}
run().catch(err => { console.error(err); process.exitCode = 1; });

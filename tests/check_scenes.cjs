// Inspect project SVGs in isolated documents. Use --frames to save the review frames.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PWLIB || 'playwright');
const output = path.resolve(__dirname, '../build/rooms');
const capture = process.argv.includes('--frames');
const durations = {realindex:8, ps2cc:10, shortcircuit:14, realworn:9, realdust:10, swayfield:6};

async function run() {
  const browser = await chromium.launch({headless:true});
  try {
    if (capture) fs.mkdirSync(output,{recursive:true});
    for (const [name, duration] of Object.entries(durations)) {
      const page = await browser.newPage();
      const svg = fs.readFileSync(path.join(__dirname, '../assets/card-' + name + '.svg'), 'utf8');
      await page.setContent('<style>body{margin:0;background:#0d1117}</style>' + svg);
      const size = await page.locator('svg').boundingBox();
      await page.setViewportSize({width:size.width, height:size.height});
      await page.evaluate(async () => {
        for (const a of document.getAnimations()) a.pause();
        await Promise.all(document.getAnimations().map(a => a.ready));
      });
      const seek = ms => page.evaluate(t => {
        // Card CSS starts three seconds into the demo. Keep weather staggered.
        for (const a of document.getAnimations()) {
          const {delay, duration, direction} = a.effect.getTiming();
          const period = duration * (direction.startsWith('alternate') ? 2 : 1);
          a.currentTime = (delay === -3000 ? delay + Math.ceil(3000 / period)*period : 0) + t;
        }
      }, ms);
      const still = async (ms, label) => {
        await seek(ms);
        return page.screenshot(capture ? {path:path.join(output, name + '-' + label + '.png')} : {});
      };
      const first = await still(20, 0);
      for (const i of [1,2,3]) {
        const frame = await still(20+duration*i*250, i);
        assert.ok(!first.equals(frame), name + ' stayed frozen');
      }
      // Check the main timeline separately from independently looping weather.
      await seek(20);
      await page.evaluate(d => {
        for (const a of document.getAnimations()) {
          const { duration, direction } = a.effect.getTiming();
          if (duration * (direction.startsWith('alternate') ? 2 : 1) === d) a.currentTime += d;
        }
      }, duration*1000);
      const end = await page.screenshot();
      if (!first.equals(end)) {
        // GPU compositing can round filter edges differently on a paused frame.
        const changed = await page.evaluate(async urls => {
          const canvas = document.createElement('canvas');
          canvas.width = innerWidth;
          canvas.height = innerHeight;
          const ctx = canvas.getContext('2d', {willReadFrequently:true});
          const frames = [];
          for (const url of urls) {
            const im = new Image();
            im.src = url;
            await im.decode();
            ctx.drawImage(im, 0, 0);
            frames.push(ctx.getImageData(0, 0, innerWidth, innerHeight).data);
          }
          let count = 0;
          for (let i=0; i<frames[0].length; i+=4) {
            if ([0,1,2].some(k => Math.abs(frames[0][i+k]-frames[1][i+k])>4)) count++;
          }
          return count/(innerWidth*innerHeight);
        }, [first,end].map(buf => 'data:image/png;base64,' + buf.toString('base64')));
        assert.ok(changed < .001, name + ' discontinuity at the loop boundary: ' + changed);
      }
      if (name === 'realindex') {
        const sample = async t => {
          await seek(t);
          return page.evaluate(() => {
            const box = document.querySelector('.dl');
            const b = box.getBoundingClientRect();
            const hit = document.elementFromPoint(b.x+b.width/2,b.y+b.height/2);
            return { x:b.x, y:b.bottom, width:b.width, visible:box.contains(hit),
              opacity:Number(getComputedStyle(box).opacity),
              ball:document.querySelector('.nb').getBoundingClientRect().width };
          });
        };
        let prev = await sample(600);
        for (let t=625; t<=1175; t+=25) {
          const f = await sample(t);
          assert.ok(f.visible && f.x === prev.x && f.width === prev.width && f.y > prev.y,
                    'Occluded or unstable parcel at ' + t + 'ms ' + JSON.stringify(f));
          prev = f;
        }
        const impact = await sample(1190.4);
        const bounce = await sample(1329.6);
        const rest = await sample(1470.4);
        assert.ok(Math.abs(impact.y-rest.y)<.05 && Math.abs(rest.y-bounce.y-3)<.1);
        assert.ok(rest.visible && rest.opacity===1 && rest.ball===0);
        const complete = await sample(5200);
        assert.ok(complete.opacity===0 && complete.ball>8);
        if (capture && process.argv.includes('--fall')) {
          for (let i=0;i<160;i++) await still(i*50,'fall-'+String(i).padStart(3,'0'));
        }
      }
      console.log(name + ' motion OK');
      await page.close();
    }
  } finally {
    await browser.close();
  }
}
run().catch(err => { console.error(err); process.exitCode = 1; });

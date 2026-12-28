// Puts an app on a screen away from home, closes it the way Android does (in the background), opens it again and
// checks that the screen is still there. Then swipes it away (force-stop) and checks that it starts fresh.
import { execSync } from 'node:child_process';
const APP = process.env.APP, sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const adb = (c) => { try { return execSync('adb ' + c, { encoding: 'utf8', timeout: 60000, maxBuffer: 64e6 }).trim(); } catch (e) { return ''; } };
const PKG = { 'market-replay': 'in.morcket.app', 'ride-tracker': 'in.cruixo.app', 'label-reader': 'in.ingresense.app', 'mantra-helper': 'in.swarashuddhi.app' }[APP];
let pass = 0, fail = 0; const ok = (c, m) => { c ? pass++ : fail++; console.log((c ? 'PASS ' : 'FAIL ') + m); };

async function page() {
  for (let i = 0; i < 60; i++) {
    const pid = adb(`shell pidof ${PKG}`).split(' ')[0];
    if (pid) {
      adb(`forward tcp:9222 localabstract:webview_devtools_remote_${pid}`);
      try {
        const list = await (await fetch('http://127.0.0.1:9222/json')).json();
        const t = list.find((x) => x.type === 'page' && x.webSocketDebuggerUrl);
        if (t) {
          const ws = new WebSocket(t.webSocketDebuggerUrl);
          await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
          let id = 0; const waits = new Map();
          ws.onclose = () => console.log('devtools connection closed');
          ws.onmessage = (m) => { const d = JSON.parse(m.data); waits.get(d.id)?.(d); };
          return (expr) => new Promise((r) => {
            const n = ++id, timer = setTimeout(() => r(undefined), 20000);
            waits.set(n, (d) => { clearTimeout(timer); if (d.result?.exceptionDetails) console.log('page error: ' + (d.result.exceptionDetails.exception?.description || d.result.exceptionDetails.text)); r(d.result?.result?.value); });
            ws.send(JSON.stringify({ id: n, method: 'Runtime.evaluate', params: { expression: expr, returnByValue: true, awaitPromise: true } }));
          });
        }
      } catch { }
    }
    await sleep(1000);
  }
  throw new Error('the app page was not reachable');
}
const front = () => adb(`shell "dumpsys activity activities | grep -i topResumedActivity"`);
const open = async () => {
  for (let i = 0; i < 4; i++) {
    // what a tap on the icon sends (monkey was used before, and its random events could send the app away again)
    const out = adb(`shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -f 0x10200000 -n ${PKG}/${PKG}.MainActivity`);
    await sleep(9000);
    if (front().includes(PKG)) return page();
    console.log(`not in front after launch ${i + 1}: ${out.slice(-200)} | ${front()} | pid ${adb(`shell pidof ${PKG}`)}`);
    console.log(adb(`logcat -d -t 800`).split('\n').filter((l) => /ActivityTaskManager|ActivityManager|morcket|Capacitor/i.test(l)).slice(-20).map((l) => 'log: ' + l).join('\n'));
  }
  return page();
};
const killInBackground = async () => {
  // the web view writes what the page saved to disk a few seconds later, and Android does not close an app sooner than that
  adb('shell input keyevent KEYCODE_HOME'); await sleep(12000);
  for (let i = 0; i < 10 && adb(`shell pidof ${PKG}`); i++) { adb(`shell am kill ${PKG}`); await sleep(1500); }
  ok(!adb(`shell pidof ${PKG}`), 'closed in the background');
};

// Each screen: "go" leaves home and returns nothing; "see" describes what is on the screen.
const SCREENS = {
  'market-replay': [{
    name: 'Learn tab', go: `document.getElementById('splash')?.remove(); document.querySelector('nav button[data-tab="learn"]').click()`,
    see: `document.querySelector('.tab.on')?.id || 'home'`,
  }, {
    name: 'calculator with a typed value', go: `document.querySelector('nav button[data-tab="calc"]')?.click(); (()=>{const e=document.querySelector('#cbody input'); e.value='4321'; e.dispatchEvent(new Event('input',{bubbles:true}))})()`,
    see: `(document.querySelector('.tab.on')?.id || 'home') + ' ' + document.querySelector('#cbody input')?.value`,
  }],
  'mantra-helper': [{
    name: 'Songs tab', first: `(()=>{const b=document.querySelector('#ask [data-s="iast"]'); if(b)b.click()})()`,
    go: `[...document.querySelectorAll('nav a, nav button')].find(e=>/songs/i.test(e.textContent)).click()`,
    see: `location.hash + ' ' + (document.querySelector('#app h1,#app h2')?.textContent || '')`,
  }],
  'label-reader': [{
    name: 'a checked list', look: `document.body.innerText.replace(/\\s+/g,' ').slice(0,900)`, go: `document.getElementById('splash')?.remove(); document.getElementById('cta-type').click(); document.getElementById('paste').value='INGREDIENTS: Sugar, Peanut oil, Preservative (INS 211)'; document.getElementById('paste').dispatchEvent(new Event('input',{bubbles:true})); document.getElementById('check').click()`,
    see: `[!document.getElementById('cta-type'), /peanut/i.test(document.body.innerText)].join()`,
  }, {
    name: 'Guides tab', go: `location.hash='#guides'`, see: `location.hash`,
  }],
  'ride-tracker': [{
    name: 'a past trip journal', go: `localStorage.setItem('crx-trips', JSON.stringify([{c:'OLD123',token:'t',name:'Asha',role:'Captain',label:'Coorg',t:Date.now()-9e7}])); Days.home(); Days.journal('OLD123')`,
    see: `[!document.getElementById('sheet').hidden, document.querySelector('#sheet h3')?.dataset.at].join()`,
  }, {
    name: 'planner with two places', go: `Trip.close(); Plan.resume({mode:'ab',look:0,s:{lat:12.9,lng:77.5,name:'Home gate'},e:{lat:12.97,lng:77.59,name:'Lalbagh gate'},w:[]})`,
    see: `JSON.stringify(Plan.state()?.e?.name || null)`,
  }],
}[APP];

// Stress: many closes and reopenings, to catch the app going back to the phone's home screen. LOOPS = how many per app.
const why = () => adb(`logcat -d -b main,system,crash,events -t 6000`).split('\n').filter((l) => (l.includes(PKG) || /am_proc_died|am_kill|wm_finish|am_crash|am_anr|lmkd|lowmemory|AndroidRuntime|FATAL|SIGSEGV|Renderer|chromium.*(crash|kill)/i.test(l)) && !/am_pss|am_uid|wm_on_paused/.test(l)).slice(-60).map((l) => 'log: ' + l.slice(0, 260)).join('\n');
async function stress(loops) {
  let p = await open(); await sleep(4000);
  let drops = 0, lost = 0, done = 0;
  const each = Math.ceil(loops / SCREENS.length);
  for (const s of SCREENS) {
    p = await page();
    if (s.first) { await p(s.first); await sleep(2000); }
    await p(s.go); await sleep(2000); await p(`window.dispatchEvent(new Event('scroll'))`); await sleep(4000);
    let before = await p(s.see);
    for (let i = 1; i <= each; i++) {
      const wait = i % 2 ? 12000 : 6000; // a longer and a shorter time away
      adb('shell input keyevent KEYCODE_HOME'); await sleep(wait);
      for (let k = 0; k < 10 && adb(`shell pidof ${PKG}`); k++) { adb(`shell am kill ${PKG}`); await sleep(1500); }
      adb('logcat -b all -c');
      const out = adb(`shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -f 0x10200000 -n ${PKG}/${PKG}.MainActivity`);
      const seen = [];
      for (const t of [3000, 6000, 8000, 8000]) { await sleep(t); seen.push(front().includes(PKG) && !!adb(`shell pidof ${PKG}`)); }
      done++;
      let after;
      if (seen.every(Boolean)) { try { p = await page(); after = await p(s.see); } catch (e) { console.log(e.message); } }
      if (!seen.every(Boolean) || after === undefined) {
        drops++;
        console.log(`DROP ${s.name} #${i}: in front at 3/9/17/25s = ${seen.join()} | pid ${adb(`shell pidof ${PKG}`)} | ${front()}\nstart: ${out.replace(/\s+/g, ' ')}`);
        console.log(why());
        p = await open(); await sleep(8000);
        await p(s.go); await sleep(2000); await p(`window.dispatchEvent(new Event('scroll'))`); await sleep(4000); before = await p(s.see);
      } else if (after !== before) {
        lost++; console.log(`LOST ${s.name} #${i} after ${wait / 1000}s away: ${after} instead of ${before}`);
        await p(s.go); await sleep(2000); await p(`window.dispatchEvent(new Event('scroll'))`); await sleep(4000); before = await p(s.see);
      } else console.log(`ok ${s.name} #${i} (${wait / 1000}s away)`);
    }
    adb(`shell am force-stop ${PKG}`); p = await open(); await sleep(6000);
  }
  console.log(`${APP}: STRESS ${done} reopenings, ${drops} drops, ${lost} screens lost`); process.exit(drops || lost ? 1 : 0);
}
if (+process.env.LOOPS) await stress(+process.env.LOOPS);

let p = await open(); await sleep(4000);
for (const s of SCREENS) {
  p = await page();
  if (s.first) { await p(s.first); await sleep(2000); }
  const home = await p(s.see);
  await p(s.go); await sleep(2000); await p(`window.dispatchEvent(new Event('scroll'))`); await sleep(4000); // as a person's own taps and scrolls would, so it is saved while open
  const before = await p(s.see);
  ok(before !== undefined && before !== home, `${s.name}: left home (${before})`);
  if (s.look) console.log('screen: ' + await p(s.look));
  await killInBackground();
  p = await open(); await sleep(8000);
  // if the page does not answer, say what the phone was doing and ask again on a new connection
  const look = async () => {
    let v = await p(s.see);
    if (v !== undefined) return v;
    console.log('no answer: ' + adb(`shell "dumpsys activity activities | grep -i ResumedActivity"`) + ' | pid ' + adb(`shell pidof ${PKG}`));
    console.log('log: ' + adb(`logcat -d -b main,system,crash -t 3000`).split('\n').filter((l) => (l.includes(PKG) || /lowmemory|lmkd|AndroidRuntime|FATAL|Renderer|ANR in/i.test(l))).slice(-30).join('\nlog: '));
    await sleep(5000);
    try { p = await page(); v = await p(s.see); } catch (e) { console.log(e.message); p = await open(); await sleep(8000); v = undefined; }
    console.log('asked again: ' + v); return v;
  };
  const after = await look();
  ok(after === before, `${s.name}: back after closing in the background (${after})`);
  // and once more, without touching anything in between
  await killInBackground(); p = await open(); await sleep(8000);
  const again = await look();
  ok(again === before, `${s.name}: back a second time (${again})`);
  adb(`shell am force-stop ${PKG}`); p = await open(); await sleep(6000);
  const fresh = await p(s.see);
  ok(fresh !== before, `${s.name}: fresh start after swiping away (${fresh})`);
}
const crash = adb(`logcat -d -b crash`); ok(!crash.includes(PKG), 'no crash' + (crash.includes(PKG) ? '\n' + crash.slice(-3000) : ''));
console.log(`${APP}: ${pass} passed, ${fail} failed`); process.exit(fail ? 1 : 0);

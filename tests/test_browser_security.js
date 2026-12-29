/* What a real browser does with the dashboard's rules: nothing of its own is blocked, other websites are.
   Needs Playwright and Python; no internet.  Run from the repo folder:  node tests/test_browser_security.js [folder for screenshots] */
"use strict";
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const assert = require('assert'), fs = require('fs'), http = require('http'), os = require('os'), path = require('path'), net = require('net');
const REPO = path.dirname(__dirname), SHOTS = process.argv[2];
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');
const PLANE = { hex: 'abc123', callsign: 'TST1', airline: 'Test Air', from: 'AUS', to: 'DFW', from_city: 'Austin', to_city: 'Dallas', from_lat: 30.19, from_lon: -97.67, to_lat: 32.9, to_lon: -97.04,
  type: 'A321', reg: 'N1', alt: 9000, rate: 0, trend: 'level', speed: 250, lat: 30.05, lon: -97.02, track: 20, dist: 4, dir: 'N', squawk: '1200' };

const freePort = () => new Promise(r => { const s = net.createServer().listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });

(async () => {
  const browser = await chromium.launch(), running = [], folders = [];
  let failed = 0;
  async function dashboard(change) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'fd-test-')), port = await freePort(); folders.push(dir);
    for (const f of ['server.py', 'index.html', 'setup.html', 'js', 'css']) fs.cpSync(path.join(REPO, f), path.join(dir, f), { recursive: true });
    fs.mkdirSync(path.join(dir, 'Downloads'));
    fs.writeFileSync(path.join(dir, 'config.json'), JSON.stringify(Object.assign(JSON.parse(fs.readFileSync(path.join(REPO, 'config.json'))), {
      setup_complete: true, open_browser: false, port, location: { name: 'My Home', lat: 30, lon: -97 }, people: [{ name: 'Sam', color: '#4f8cff', emails: [] }],
      calendars: [{ name: 'Family', color: '#2bb673', source: 'dashboard' }], email_inbox: { enabled: false }
    }, change)));
    fs.writeFileSync(path.join(dir, 'whatsnew.json'), JSON.stringify({ seen: fs.readFileSync(path.join(REPO, 'server.py'), 'utf8').match(/APP_VERSION = "([^"]+)"/)[1] }));
    running.push(spawn('python3', ['server.py', '--no-browser'], { cwd: dir, stdio: 'ignore', env: Object.assign({}, process.env, { HOME: dir }) }));
    const home = `http://localhost:${port}`;
    for (let i = 0; i < 100; i++) { try { await fetch(home + '/api/config'); break; } catch (_) { await new Promise(r => setTimeout(r, 100)); } }
    return { dir, home, port, saved: () => JSON.parse(fs.readFileSync(path.join(dir, 'config.json'), 'utf8')) };
  }
  const own = await dashboard({}), HOME = own.home;
  const forecast = await (async () => {  // the sample forecast, for the real page
    const p = await browser.newPage(); await p.goto('file://' + path.join(REPO, 'index.html')); await p.waitForSelector('.demo-tag');
    const w = await p.evaluate(() => demoWeather()); await p.close(); return w;
  })();
  /* a page that notes everything the browser blocks, and gets made-up answers from the outside */
  async function open(options) {
    const c = await browser.newContext(Object.assign({ viewport: { width: 1340, height: 800 } }, options)), p = await c.newPage();
    p.errors = []; p.blocked = []; p.outside = [];
    p.on('pageerror', e => p.errors.push(e.message));
    p.on('console', m => { if (/Content Security Policy|Refused to/i.test(m.text())) p.blocked.push(m.text()); });
    p.on('response', r => { if (r.url().startsWith('http://localhost') && r.status() >= 400 && !/favicon|api\/(flights|alerts|hue)/.test(r.url())) p.errors.push(r.status() + ' ' + r.url()); });
    await p.route(u => !/^(localhost|127\.0\.0\.1|\[::1\])$/.test(u.hostname) && u.protocol !== 'file:', async r => {
      const q = r.request(), u = new URL(q.url()); p.outside.push({ host: u.hostname, referer: (await q.allHeaders()).referer });
      if (u.hostname === 'api.open-meteo.com') return r.fulfill({ json: forecast, headers: { 'Access-Control-Allow-Origin': '*' } });
      if (/openstreetmap|airport-data/.test(u.hostname)) return r.fulfill({ contentType: 'image/png', body: PNG });
      return r.abort();
    });
    p.fine = () => { assert.deepStrictEqual(p.blocked, []); assert.deepStrictEqual(p.errors, []); };
    return p;
  }
  async function test(name, fn) {
    const began = Date.now(); try { await fn(); console.log('ok    ' + name + (process.env.TIMES ? ' ' + (Date.now() - began) + ' ms' : '')); } catch (e) { failed++; console.log('FAIL  ' + name + '\n      ' + e.stack.split('\n').slice(0, 4).join('\n      ')); }
  }
  const shot = async (p, name) => { if (SHOTS) await p.screenshot({ path: path.join(SHOTS, name + '.png'), fullPage: true }); };

  /* opens every sheet, drawer and card there is */
  async function everySheet(p) {
    const sheet = async (what, code, sel) => {
      await p.evaluate(code); await p.waitForSelector(sel || '#modal:not([hidden]) #sheet h2', { timeout: 5000 }).catch(() => { throw new Error('nothing opened for ' + what); });
      await p.waitForTimeout(60);
    };
    await sheet('an event', () => showEvent(events[0]));
    await p.click('#evCustom'); await p.waitForSelector('#evWheel canvas');
    await sheet('add', () => showAdd()); await sheet('jump', () => showJump()); await sheet('search', () => showSearch());
    await sheet('weather', () => showWeather()); await sheet('note', () => editNote()); await sheet('meal', () => editMeal(ymd(new Date())));
    for (const w of ['clock', 'weather', 'flights', 'upnext', 'countdown', 'note', 'meals', 'hue', 'world', 'calendar']) await p.evaluate(n => showCardColor(n), w);
    await p.click('#tintCustom'); await p.waitForSelector('#tintWheel canvas');
    await sheet('health', () => showHealthSheet());
    await p.evaluate(() => { document.getElementById('modal').hidden = true; });
    for (const tab of ['look', 'people', 'hidden']) { await p.evaluate(t => openDrawer(t), tab); await p.waitForTimeout(100); }
    await p.evaluate(() => closeDrawer());
    for (const v of ['#vDay', '#vMonth']) await p.click(v);
    await p.click('[data-card=clock]', { position: { x: 5, y: 5 } }); await p.click('.full-x');
  }

  await test('nothing on the dashboard is blocked, with every sheet open', async () => {
    const p = await open();
    await p.route(HOME + '/api/flights', r => r.fulfill({ json: { source: 'x', updated: '', total: 1, home: { lat: 30, lon: -97 }, flights: [PLANE] } }));
    await p.route(HOME + '/api/aircraft/*', r => r.fulfill({ json: { aircraft: { manufacturer: 'Airbus', type: 'A321', registered_owner: 'Test Air', url_photo_thumbnail: 'http://airport-data.com/images/aircraft/thumbnails/1.jpg' } } }));
    await p.goto(HOME); await p.waitForFunction(() => lastWx && flights.length === 1);
    await p.click('#addBtn'); await p.fill('#fTitle', 'Practice'); await p.click('#saveEv'); await p.waitForFunction(() => events.some(e => e.title === 'Practice'));
    assert.strictEqual(p.outside.some(o => /cdnjs/.test(o.host)), false);
    assert.strictEqual(await p.evaluate(() => !!window.L), false, 'the map library is only loaded for a plane');
    await everySheet(p);
    // a plane, with its map and photo
    await p.evaluate(() => showFlight(flights[0])); await p.waitForSelector('#flMap .leaflet-tile-loaded'); await p.waitForSelector('#flPhoto img');
    await p.waitForFunction(() => { const i = document.querySelector('#flPhoto img'); return i.complete && i.naturalWidth; });
    assert.strictEqual(await p.locator('.leaflet-tooltip').count(), 2); assert.match(await p.innerText('.leaflet-control-attribution'), /OpenStreetMap/);
    await shot(p, 'plane');
    const asked = host => p.outside.filter(o => o.host === host);
    assert.ok(asked('tile.openstreetmap.org').length > 2);
    assert.deepStrictEqual([...new Set(asked('tile.openstreetmap.org').map(o => o.referer))], [HOME + '/'], 'OpenStreetMap wants to know');
    for (const host of ['api.open-meteo.com', 'airport-data.com']) assert.deepStrictEqual([...new Set(asked(host).map(o => o.referer))], [undefined], host);
    // a problem report, with its QR code
    await p.evaluate(() => showBugReport()); await p.focus('#bugDetails'); await p.keyboard.press('Enter');  // sends the form, which goes nowhere
    await p.fill('#bugText', 'The clock is wrong'); await p.click('#bugMake'); await p.waitForSelector('.bug-qr svg');
    p.fine();
  });

  await test('the sample page too, from the server and opened as a file', async () => {
    for (const url of [HOME + '/?demo=1', 'file://' + path.join(own.dir, 'index.html')]) {
      const p = await open(); await p.goto(url); await p.waitForSelector('.demo-tag'); await p.waitForFunction(() => events.length > 20);
      await everySheet(p);
      await p.evaluate(() => saveBoard({ layout: ['clock', 'hue', 'flights'] }).then(() => loadHue(true)));
      await p.evaluate(() => showHueControl('room', '1')); await p.click('#hcCustom'); await p.waitForSelector('#hcWheel canvas'); await p.evaluate(() => showSensor('21'));
      await p.evaluate(() => showFlight(flights[0])); await p.waitForSelector('#flMap .leaflet-tile-loaded');
      p.fine();
    }
  });

  await test('Settings: every section, saving, the setup wizard and the sample one', async () => {
    const p = await open();
    await p.route(HOME + '/api/update', r => r.fulfill({ json: { current: '1.4.2', available: null, error: '', checked: "Checked 9:41 PM, you're up to date" } }));
    for (const s of ['location', 'people', 'calendars', 'filters', 'widgets', 'lights', 'email', 'screen', 'system']) {
      await p.goto(HOME + '/setup?settings&section=' + s); await p.waitForSelector('#step h2'); await p.waitForTimeout(150);
    }
    await p.goto(HOME + '/setup?settings&section=people'); await p.click('[data-custom]'); await p.waitForSelector('.cw-host canvas'); await p.click('#next'); await p.waitForSelector('.saved');
    p.fine();
    for (const url of [HOME + '/setup?demo=1', 'file://' + path.join(own.dir, 'setup.html')]) {
      const q = await open(); await q.goto(url); await q.waitForSelector('#step h2');
      for (let i = 0; i < 7; i++) await q.click('#next');
      await q.waitForSelector('.sum'); q.fine();
    }
  });

  await test('without internet a plane still opens, and says why there is no map', async () => {
    const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag');
    await p.route(/openstreetmap/, r => r.abort());
    await p.evaluate(() => showFlight(flights[0]));
    await p.waitForFunction(() => /needs an internet connection/.test(document.getElementById('flMap').textContent), null, { timeout: 15000 });
    await p.evaluate(() => { updateFlightSheet(); showFlight(flights[1]); });  // the next one tries again
    await p.waitForSelector('#flMap.leaflet-container'); p.fine();
  });

  await test('text from the flight and weather services stays text', async () => {
    const p = await open(), bad = '<img src=x class=bad>';
    await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag');
    await p.evaluate(b => { showFlight(Object.assign({}, flights[0], { from: b, to: b })); }, bad); await p.waitForSelector('.leaflet-tooltip');
    assert.strictEqual(await p.locator('.bad').count(), 0); assert.match(await p.locator('.leaflet-tooltip').first().innerText(), /<img/);
    await p.evaluate(b => { lastWx.daily.precipitation_probability_max[0] = b; showWeather(); }, bad);
    assert.strictEqual(await p.locator('.bad').count(), 0); assert.match(await p.innerText('#sheet'), /Rain today\s*0%/i);
    const q = await open(); await q.route(HOME + '/api/setup', async r => { const j = await (await r.fetch()).json(), b = '#1">' + bad; j.setup_complete = false; j.people[0].color = b; j.flights.radius_miles = b; return r.fulfill({ json: j }); });
    await q.goto(HOME + '/setup'); await q.waitForSelector('#step h2');
    for (let i = 0; i < 7; i++) { await q.click('#next'); assert.strictEqual(await q.locator('.bad').count(), 0, 'step ' + i); }
    await q.waitForSelector('.sum');
  });

  await test('a page from another website gets nothing, and its link still opens the dashboard', async () => {
    const evil = http.createServer((q, r) => { r.setHeader('Content-Type', 'text/html'); r.end(`<!DOCTYPE html><a id="go" href="${HOME}/">family dashboard</a>`); }).listen(0, '127.0.0.1');
    await new Promise(r => evil.once('listening', r));
    try {
      const c = await browser.newContext(), p = await c.newPage(), seen = {};
      p.on('response', r => { if (r.url().startsWith(HOME)) seen[r.request().method() + ' ' + new URL(r.url()).pathname] = r.status(); });
      await p.goto(`http://127.0.0.1:${evil.address().port}/`);
      const got = await p.evaluate(async home => {
        const out = {}, tried = async (name, what) => { try { const r = await what(); out[name] = r && r.type ? r.type : r; } catch (e) { out[name] = 'failed'; } };
        await tried('read', () => fetch(home + '/api/config'));
        await tried('silent', () => fetch(home + '/api/events?start=2026-07-06&end=2026-07-07&refresh=1', { mode: 'no-cors' }));
        await tried('ics', () => fetch(home + '/family.ics', { mode: 'no-cors' }));
        await tried('write', () => fetch(home + '/api/board', { method: 'POST', mode: 'no-cors', body: '{"note":{"text":"hacked"}}' }));
        for (const tag of ['script', 'img', 'iframe']) await tried(tag, () => new Promise(done => {
          const el = document.createElement(tag); el.onload = () => done('loaded'); el.onerror = () => done('failed'); el.src = home + (tag === 'script' ? '/js/app.js' : tag === 'img' ? '/api/setup' : '/'); document.body.appendChild(el); setTimeout(() => done('nothing'), 3000);
        }));
        const f = document.createElement('form'); f.method = 'POST'; f.action = home + '/api/restart'; f.target = 'x'; document.body.appendChild(f); f.submit();
        return out;
      }, HOME);
      await p.waitForTimeout(800);
      assert.deepStrictEqual([got.read, got.write, got.script, got.img], ['failed', got.write, 'failed', 'failed'], JSON.stringify(got));
      for (const [what, status] of Object.entries(seen)) if (what !== 'GET /') assert.strictEqual(status, 403, what);
      assert.ok(['GET /api/events', 'GET /family.ics', 'POST /api/board'].every(x => x in seen), JSON.stringify(seen));
      const frames = p.frames().filter(f => f !== p.mainFrame());
      for (const f of frames) assert.strictEqual(await f.evaluate(() => document.querySelectorAll('.app').length).catch(() => 0), 0, 'shown in a frame');
      assert.strictEqual((await (await fetch(HOME + '/api/board')).json()).board.note.text, '');
      await p.click('#go'); await p.waitForFunction(() => document.getElementById('place') && document.getElementById('place').textContent === 'My Home');
    } finally { evil.close(); }
  });

  await test('Settings, Calendars: phones and other devices, only when "host" is open', async () => {
    const p = await open(); await p.goto(HOME + '/setup?settings&section=calendars'); await p.waitForSelector('#addCal');
    assert.strictEqual(await p.locator('#wifiOn,#oldLinkOn,.phone-link').count(), 0);
    await p.click('#next'); await p.waitForSelector('.saved'); assert.ok(!('wifi_dashboard' in own.saved()));
    const wide = await dashboard({ host: '0.0.0.0', language: 'en' }), key = wide.saved().feed_key;
    const q = await open(); await q.goto(wide.home + '/setup?settings&section=calendars'); await q.waitForSelector('#wifiOn');
    assert.match(await q.innerText('.phone-link'), new RegExp(`^http://[^/]+:${wide.port}/family\\.ics\\?key=${key}$`));
    assert.deepStrictEqual([await q.isChecked('#wifiOn'), await q.isChecked('#oldLinkOn')], [false, true]);
    await shot(q, 'phones');
    await q.uncheck('#oldLinkOn'); await q.click('#addCal'); assert.strictEqual(await q.isChecked('#oldLinkOn'), false, 'kept while the page is drawn again');
    await q.check('#wifiOn'); await q.click('#next'); await q.waitForSelector('.saved');
    assert.deepStrictEqual([wide.saved().wifi_dashboard, wide.saved().feed_old_link, wide.saved().feed_key], [true, false, key]);
    await q.reload(); await q.waitForSelector('#wifiOn'); assert.strictEqual(await q.locator('#oldLinkOn').count(), 0);
    await q.click('[data-sec=people]'); await q.click('#next'); await q.waitForSelector('.saved'); assert.strictEqual(wide.saved().wifi_dashboard, true, 'saved from another page');
    // everything there and in Updates has a Spanish version
    await q.click('[data-sec=calendars]');
    const text = () => q.evaluate(() => [...document.querySelectorAll('#step .item')][0].innerText.split('\n').filter(l => /[a-z]{3}/.test(l) && !/family\.ics/.test(l)));
    const english = await text(); await q.evaluate(() => { I18N.apply('es'); }); const spanish = await text();
    assert.strictEqual(spanish.length, english.length); assert.deepStrictEqual(english.filter((l, i) => l === spanish[i]), []);
    await shot(q, 'phones-es');
    p.fine(); q.fine();
  });

  await test('a zip in Downloads says where it comes from', async () => {
    const answers = { null: /wasn't checked against GitHub/, true: /the same as the one on GitHub/, false: /isn't the same as that version/ };
    for (const verified of [null, true, false]) {
      const p = await open(); await p.route(HOME + '/api/update', r => r.fulfill({ json: { current: '1.4.2', available: '1.4.9', source: 'downloads', error: '', verified, checked: 'Checked 9:41 PM, 1.4.9 is ready in Downloads' } }));
      await p.goto(HOME + '/setup?settings&section=system'); await p.waitForSelector('#updFrom');
      assert.match(await p.innerText('#updFrom'), answers[verified]); assert.strictEqual(await p.locator('#updApply').count(), verified === false ? 0 : 1);
      if (verified === null) await shot(p, 'from-downloads');
      const was = await p.innerText('#updFrom'); await p.evaluate(() => I18N.apply('es')); assert.notStrictEqual(await p.innerText('#updFrom'), was); p.fine();
    }
  });

  await test('another device sees why the dashboard does not open, in its language', async () => {
    const away = { extraHTTPHeaders: { 'X-Forwarded-For': '192.168.1.30' } };
    for (const [language, words] of [['en', /only opens on its own device/], ['es', /solo se abre en su propio dispositivo/]]) {
      const d = await dashboard({ language }), p = await open(away); await p.goto(d.home); assert.match(await p.innerText('h1'), words); assert.deepStrictEqual(p.blocked, []);
      assert.strictEqual(await p.evaluate(() => getComputedStyle(document.querySelector('main')).maxWidth), '480px'); await shot(p, 'only-here-' + language);
    }
    // Settings from another computer, when config.json allows it: the export is downloaded there
    const d = await dashboard({ allow_remote_setup: true }), p = await open(away); await p.goto(d.home + '/setup?settings&section=system'); await p.waitForSelector('#expBtn');
    const [file] = await Promise.all([p.waitForEvent('download'), p.click('#expBtn')]);
    assert.match(file.suggestedFilename(), /^Family Dashboard settings .*\.json$/); assert.strictEqual(JSON.parse(fs.readFileSync(await file.path(), 'utf8')).app, 'Family Dashboard');
    assert.deepStrictEqual(fs.readdirSync(path.join(d.dir, 'Downloads')), []);
  });

  await test('every new error has a Spanish version', async () => {
    const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag');
    const code = fs.readFileSync(path.join(REPO, 'server.py'), 'utf8'), block = (a, b) => code.slice(code.indexOf(a), code.indexOf(b, code.indexOf(a)));
    const texts = [block('def check_size', 'def build_files'), block('def check_export', 'def import_settings'), block('def apply_update', 'def repair_missing_files'), block('MAX_DOWNLOAD = ', 'class LocalZone')]
      .flatMap(b => [...b.matchAll(/ValueError\("((?:[^"\\]|\\.)+)"/g)].map(m => m[1].replace(/\\"/g, '"').replace('%s', 'X.js'))).concat('Bad request.', "The dashboard couldn't save that. Try again.", 'This only works on the dashboard device itself.');
    assert.ok(texts.length > 15, texts.length);
    assert.deepStrictEqual(await p.evaluate(ts => { I18N.apply('es'); return ts.filter(t => I18N.tr(t) === t); }, texts), []);
  });

  await browser.close(); running.forEach(s => s.kill()); await new Promise(r => setTimeout(r, 300)); folders.forEach(d => fs.rmSync(d, { recursive: true, force: true }));
  process.exit(failed ? 1 : 0);
})();

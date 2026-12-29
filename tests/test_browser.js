/* Opens the dashboard and Settings in a real browser. Needs Playwright and Python; no internet.
   Run from the repo folder:  node tests/test_browser.js [folder for screenshots]
   ONLY="month view" node tests/test_browser.js   runs just the tests with that in their name */
"use strict";
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const assert = require('assert'), fs = require('fs'), os = require('os'), path = require('path'), net = require('net');
const REPO = path.dirname(__dirname), SHOTS = process.argv[2];

(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'fd-test-'));
  for (const f of ['server.py', 'index.html', 'setup.html', 'js', 'css']) fs.cpSync(path.join(REPO, f), path.join(dir, f), { recursive: true });
  const port = await new Promise(r => { const s = net.createServer().listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
  const cfg = Object.assign(JSON.parse(fs.readFileSync(path.join(REPO, 'config.json'))), {
    setup_complete: true, open_browser: false, port, location: { name: 'My Home', lat: 30, lon: -97 }, people: [{ name: 'Robin', color: '#4f8cff', emails: [] }],
    calendars: [{ name: 'Family', color: '#2bb673', source: 'dashboard' }], email_inbox: { enabled: false }
  });
  const save = () => fs.writeFileSync(path.join(dir, 'config.json'), JSON.stringify(cfg));
  save();
  fs.writeFileSync(path.join(dir, 'board.json'), '{"layout": ["clo'); // damaged
  fs.mkdirSync(path.join(dir, 'Downloads'));
  const server = spawn('python3', ['server.py', '--no-browser'], { cwd: dir, stdio: 'ignore', env: Object.assign({}, process.env, { HOME: dir }) });
  const browser = await chromium.launch();
  const HOME = `http://localhost:${port}`;
  let failed = 0;
  async function open(route) {
    const c = await browser.newContext({ viewport: { width: 1340, height: 800 } }), p = await c.newPage();
    p.errors = []; p.on('pageerror', e => p.errors.push(e.message));
    p.asked = []; p.on('request', r => p.asked.push(new URL(r.url()).pathname));
    await p.route(u => u.origin !== HOME && u.protocol !== 'file:', r => r.abort());
    if (route) await route(p);
    return p;
  }
  let running = 0; const waiting = [];  // a few at a time: all at once is too much for a small computer, and then the timing goes off
  async function test(name, fn) {
    if (process.env.ONLY && !name.includes(process.env.ONLY)) return;
    if (running >= 6) await new Promise(r => waiting.push(r)); else running++;
    try { await fn(); console.log('ok    ' + name); } catch (e) { failed++; console.log('FAIL  ' + name + '\n      ' + e.message); }
    if (waiting.length) waiting.shift()(); else running--;
  }
  // the first few requests for this address fail, like right after an update
  const failFirst = (url, n, how) => p => p.route(HOME + url, r => n-- > 0 ? how(r) : r.continue());
  const down = r => r.abort(), broken = r => r.fulfill({ status: 500, contentType: 'application/json', body: '{"error":"x"}' });
  for (let i = 0; i < 100; i++) { try { await fetch(HOME + '/api/config'); break; } catch (_) { await new Promise(r => setTimeout(r, 100)); } }

  await Promise.all([
    test('dashboard opens with the family\'s own data', async () => {
      const p = await open(); await p.goto(HOME);
      await p.waitForFunction(() => document.getElementById('place').textContent === 'My Home');
      await p.waitForTimeout(1500);
      assert.deepStrictEqual(p.errors, []);
      assert.strictEqual(await p.locator('.demo-tag').count(), 0);
      assert.deepStrictEqual(p.asked.filter(u => /demo|qrcode/.test(u)), [], 'loaded at startup');
      if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'dashboard.png') });
    }),
    ...[['no answer', down], ['an error', broken]].map(([what, how]) => test('dashboard waits when the program gives ' + what + ' at first', async () => {
      const p = await open(failFirst('/api/config', 2, how)); await p.goto(HOME);
      await p.waitForSelector('#reconnect:not([hidden])');
      assert.strictEqual(await p.evaluate(() => DEMO), false);
      await p.waitForFunction(() => document.getElementById('place').textContent === 'My Home', null, { timeout: 15000 });
      assert.strictEqual(await p.isVisible('#reconnect'), false);
      assert.strictEqual(await p.locator('.demo-tag').count(), 0);
      assert.deepStrictEqual(p.errors, []);
    })),
    test('Settings waits too, and never shows the sample family', async () => {
      const p = await open(failFirst('/api/setup', 2, down)); await p.goto(HOME + '/setup?settings&section=people');
      await p.waitForSelector('text=Trying again');
      assert.strictEqual(await p.isDisabled('#next'), true);
      if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'settings-waiting.png') });
      await p.waitForSelector('[data-person-name="0"]', { timeout: 15000 });
      assert.strictEqual(await p.inputValue('[data-person-name="0"]'), 'Robin');
      assert.strictEqual(await p.isDisabled('#next'), false);
      assert.deepStrictEqual(p.errors, []);
    }),
    test('Settings saves what was typed on every screen', async () => {
      const at = await new Promise(r => { const s = net.createServer().listen(0, '127.0.0.1', () => { const n = s.address().port; s.close(() => r(n)); }); });
      const own = path.join(dir, 'own'); fs.mkdirSync(own);  // a dashboard of its own, because this changes its settings
      for (const f of ['server.py', 'index.html', 'setup.html', 'js', 'css']) fs.cpSync(path.join(REPO, f), path.join(own, f), { recursive: true });
      fs.writeFileSync(path.join(own, 'config.json'), JSON.stringify(Object.assign({}, cfg, { port: at, calendars: cfg.calendars.concat({ name: 'Work', color: '#4f8cff', ics: 'http://127.0.0.1:1/work.ics', person: 'Robin' }) })));
      const app = spawn('python3', ['server.py', '--no-browser'], { cwd: own, stdio: 'ignore' }), url = `http://localhost:${at}`;
      try {
        for (let i = 0; i < 100; i++) { try { await fetch(url + '/api/config'); break; } catch (_) { await new Promise(r => setTimeout(r, 100)); } }
        const p = await open(p => p.route(u => u.origin === url, r => r.continue()));
        const on = async (section, fill) => {
          await p.goto(url + '/setup?settings&section=' + section); await p.waitForSelector('#step h2');
          await fill(); await p.click('#next'); await p.waitForSelector('.saved');
          return JSON.parse(fs.readFileSync(path.join(own, 'config.json'), 'utf8'));
        };
        let c = await on('location', () => p.fill('#locName', 'Lake house'));
        assert.strictEqual(c.location.name, 'Lake house');
        c = await on('people', async () => {
          await p.fill('[data-person-name="0"]', 'Chris'); await p.fill('[data-person-emails="0"]', 'chris@example.com');
          await p.click('#addPerson'); await p.click('#addPerson'); await p.fill('[data-person-name="2"]', 'Sam');  // one left empty
        });
        assert.deepStrictEqual(c.people.map(x => [x.name, x.emails]), [['Chris', ['chris@example.com']], ['Sam', []]]);
        assert.strictEqual(c.calendars[1].person, 'Chris', 'the calendar follows the new name');
        await p.fill('[data-person-emails="1"]', 'sam@example.com');  // the same page again, without the empty row
        await p.click('#next'); await p.waitForFunction(() => !document.getElementById('next').disabled && document.querySelector('.saved'));
        c = JSON.parse(fs.readFileSync(path.join(own, 'config.json'), 'utf8'));
        assert.deepStrictEqual(c.people.map(x => [x.name, x.emails]), [['Chris', ['chris@example.com']], ['Sam', ['sam@example.com']]]);
        c = await on('calendars', async () => {
          await p.click('#addCal'); await p.fill('[data-cal-name="2"]', 'School'); await p.fill('[data-cal-ics="2"]', 'https://example.com/s.ics');
          await p.selectOption('[data-cal-person="2"]', 'Sam'); await p.check('[data-cal-quiet="1"]');
        });
        assert.deepStrictEqual(c.calendars.map(x => [x.name, x.person, !!x.quiet]), [['Family', undefined, false], ['Work', 'Chris', true], ['School', 'Sam', false]]);
        c = await on('filters', async () => { await p.click('#addFilter'); await p.locator('[data-filter-name]').last().fill('Practice'); });
        assert.deepStrictEqual(c.filters.map(x => x.name), ['Practice']);
        c = await on('email', async () => { await p.check('#emOn'); await p.fill('#emUser', 'dash@example.com'); await p.fill('#emPass', 'not-a-real-one'); });
        assert.deepStrictEqual([c.email_inbox.enabled, c.email_inbox.username, c.email_inbox.app_password], [true, 'dash@example.com', 'not-a-real-one']);
        const overlaps = async () => (await (await fetch(url + '/api/config')).json()).overlap_warnings;
        assert.strictEqual(await overlaps(), true, 'on until someone turns it off');
        c = await on('screen', async () => { await p.uncheck('#mergeOn'); await p.uncheck('#alertsOn'); await p.uncheck('#overlapOn'); await p.fill('#nStart', '21:15'); await p.selectOption('#idleMin', '10'); });
        assert.deepStrictEqual([c.merge_duplicates, c.weather_alerts, c.night_dim.start, c.idle_minutes], [false, false, '21:15', 10]);
        assert.strictEqual(await overlaps(), false);
        // typed on one tab, saved from another
        await p.goto(url + '/setup?settings&section=location'); await p.waitForSelector('#locName'); await p.fill('#locName', 'Cabin');
        await p.click('[data-sec=people]'); await p.click('#next'); await p.waitForSelector('.saved');
        c = JSON.parse(fs.readFileSync(path.join(own, 'config.json'), 'utf8'));
        assert.deepStrictEqual([c.location.name, c.people.length, c.calendars.length], ['Cabin', 2, 3]);
        assert.deepStrictEqual(p.errors, []);
      } finally { app.kill(); }
    }),
    test('new names in Settings: two people trade names, and this screen keeps its choices', async () => {
      const own = path.join(dir, 'names'); fs.mkdirSync(own);
      for (const f of ['server.py', 'index.html', 'setup.html', 'js', 'css']) fs.cpSync(path.join(REPO, f), path.join(own, f), { recursive: true });
      const at = await new Promise(r => { const s = net.createServer().listen(0, '127.0.0.1', () => { const n = s.address().port; s.close(() => r(n)); }); });
      const link = n => `http://127.0.0.1:1/${n}.ics`, person = (name, color) => ({ name, color, emails: [] });
      fs.writeFileSync(path.join(own, 'config.json'), JSON.stringify(Object.assign({}, cfg, { port: at, people: [person('Alex', '#4f8cff'), person('Sam', '#e0569b')], filters: [{ name: 'Trips', color: '', emoji: '' }],
        calendars: cfg.calendars.concat({ name: 'Work', color: '#4f8cff', ics: link('work'), person: 'Alex' }, { name: 'School', color: '#e0569b', ics: link('school'), person: 'Sam' }) })));
      const app = spawn('python3', ['server.py', '--no-browser'], { cwd: own, stdio: 'ignore' }), url = `http://localhost:${at}`;
      try {
        for (let i = 0; i < 100; i++) { try { await fetch(url + '/api/config'); break; } catch (_) { await new Promise(r => setTimeout(r, 100)); } }
        const p = await open(p => p.route(u => u.origin === url, r => r.continue()));
        const saved = () => JSON.parse(fs.readFileSync(path.join(own, 'config.json'), 'utf8')), ids = saved().people.map(x => x.id);
        const save = async () => { await p.click('#next'); await p.waitForFunction(() => !document.getElementById('next').disabled && document.querySelector('.saved')); return saved(); };
        await p.goto(url + '/setup?settings&section=people'); await p.waitForSelector('[data-person-name="1"]');
        await p.evaluate(() => { localStorage.setItem('fd_hidden', '["School","Gone"]'); localStorage.setItem('fd_filters', '["Trips"]'); });
        await p.fill('[data-person-name="0"]', 'Sam'); await p.click('[data-person-color="0"][data-color="#2bb673"]');  // reads the page while both are called Sam
        await p.fill('[data-person-name="1"]', 'Alex');
        let c = await save();
        assert.deepStrictEqual([c.people.map(x => x.name), c.people.map(x => x.id), c.calendars.map(x => x.person)], [['Sam', 'Alex'], ids, [undefined, 'Sam', 'Alex']]);
        await p.click('#addPerson'); await p.fill('[data-person-name="2"]', 'Pat'); c = await save();
        const pat = c.people[2].id; assert.match(pat, /^[0-9a-f]{8}$/);
        await p.fill('[data-person-name="2"]', 'Chris'); c = await save();  // renamed on the page that added them
        assert.deepStrictEqual([c.people[2].name, c.people[2].id], ['Chris', pat]);
        await p.click('[data-sec=calendars]'); assert.strictEqual(await p.$eval('[data-cal-person="1"]', e => e.selectedOptions[0].text), 'Sam');
        await p.fill('[data-cal-name="2"]', 'Lincoln'); await p.click('[data-sec=filters]'); await p.fill('[data-filter-name="0"]', 'Travel');
        await p.click('[data-sec=screen]'); await p.uncheck('#privateOn'); c = await save();
        assert.deepStrictEqual([c.calendars.map(x => x.name), c.filters.map(x => x.name), c.private_busy, 'owner' in c.calendars[1]], [['Family', 'Work', 'Lincoln'], ['Travel'], false, false]);
        assert.deepStrictEqual(await p.evaluate(() => [localStorage.getItem('fd_hidden'), localStorage.getItem('fd_filters')]), ['["Lincoln","Gone"]', '["Travel"]']);
        assert.deepStrictEqual(p.errors, []);
      } finally { app.kill(); }
    }),
    test('an email that may not be from who it says waits in the Inbox', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag');
      await p.evaluate(() => { api.inbox = () => Promise.resolve({ log: [{ id: 'aaaaaa', time: new Date().toISOString(), from: 'alex@example.com', subject: 'Dentist <b>January 12</b>', status: 'unverified', person: 'Alex', added: [], preview: '' }] }); return loadInbox(); });
      assert.strictEqual(await p.innerText('#inboxCount'), '1');
      await p.click('#inboxBtn');
      assert.match(await p.innerText('#drBody'), /Sender not confirmed[^]*Dentist <b>January 12<\/b>[^]*From alex@example\.com[^]*couldn't confirm that, so nothing was added\.[^]*Add it myself[^]*Dismiss/i);
      if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'unconfirmed.png') });
      await p.click('[data-addit]'); assert.strictEqual(await p.inputValue('#fTitle'), 'Dentist <b>January 12</b>');
      // private events all have the same title, so only their number says which ones are the same
      const merged = await p.evaluate(() => buildEvents([['a', 'Work'], ['b', 'School'], ['a', 'School']].map(([uid, calendar]) => ({ uid, calendar, title: 'Busy', private: true, allDay: false, start: '2027-01-05T09:00:00', end: '2027-01-05T10:00:00', color: '#111111' }))).map(e => e.cals.length));
      assert.deepStrictEqual(merged, [2, 1]);
      assert.deepStrictEqual(p.errors, []);
    }),
    ...['/', '/setup?settings'].map(url => test('without internet it opens right away, in its own font ' + url, async () => {
      const outside = [], p = await open(p => p.route(u => u.origin !== HOME, r => { outside.push(r.request().url()); })); // never answers
      const began = Date.now(); await p.goto(HOME + url, { waitUntil: 'commit' });
      await p.waitForFunction(() => performance.getEntriesByType('paint').length && /My Home/.test(document.body.innerText + [...document.querySelectorAll('input')].map(i => i.value)), null, { timeout: 8000 });
      assert.ok(Date.now() - began < 5000, 'took ' + (Date.now() - began) + ' ms');
      const seen = await p.evaluate(async () => {
        await document.fonts.ready;
        const wide = (font, text) => { const c = document.createElement('canvas').getContext('2d'); c.font = '500 40px ' + font; return c.measureText(text).width; };
        return { others: [...document.querySelectorAll('body *')].filter(e => !/^Figtree/.test(getComputedStyle(e).fontFamily) && !e.closest('.log,svg,option')).map(e => e.tagName + '.' + e.className),
          drawn: wide('Figtree, monospace', '12:05 mañana Łódź') !== wide('monospace', '12:05 mañana Łódź'), spanish: document.fonts.check('300 40px Figtree', 'ñáéíóúü¿¡') };
      });
      assert.deepStrictEqual(seen, { others: [], drawn: true, spanish: true });
      assert.deepStrictEqual(outside.filter(u => /font/.test(u)), []);
    })),
    test('the Settings gear matches the buttons next to it, day and night', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag');
      await p.addStyleTag({ content: '*{transition:none!important}' });  // or the colors are read halfway through changing
      const seen = [];
      for (const mode of ['light', 'dark']) {
        const [gear, next] = await p.evaluate(m => { themeMode = m; applyTheme(); return ['setBtn', 'bugBtn'].map(id => getComputedStyle(document.getElementById(id)).color); }, mode);
        assert.strictEqual(gear, next, mode); seen.push(gear);
        if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'gear-' + mode + '.png'), clip: { x: 360, y: 0, width: 980, height: 200 } });
      }
      assert.notStrictEqual(seen[0], seen[1]);
    }),
    test('sample page still works, also opened as a file, and never asks the server', async () => {
      for (const url of [HOME + '/?demo=1', 'file://' + path.join(dir, 'index.html')]) {
        const p = await open(); await p.goto(url); await p.waitForSelector('.demo-tag'); await p.waitForTimeout(500);
        assert.ok(await p.evaluate(() => events.length > 20 && flights.length > 5 && cfg.people[0].name === 'Alex'), url);
        assert.deepStrictEqual(p.asked.filter(u => u.startsWith('/api/')), []);
        assert.deepStrictEqual(p.errors, []);
      }
      const src = f => fs.readFileSync(path.join(REPO, 'js', f), 'utf8');
      const calls = [...src('data.js').matchAll(/^  (\w+):function/gm)].map(m => m[1]).filter(n => n !== 'config' && n !== 'whatsNewSeen');
      const sample = src('demo.js'), answers = sample.slice(sample.indexOf('Object.assign(api,{'));
      assert.ok(calls.length > 20);
      assert.deepStrictEqual(calls.filter(n => !new RegExp('\\b' + n + ':').test(answers)), [], 'no sample answer in js/demo.js');
      const q = await open(); await q.goto(HOME + '/setup.html?demo=1&settings&section=people'); await q.waitForSelector('[data-person-name="0"]');
      assert.deepStrictEqual(q.errors, []);
    }),
    test('overlap warnings: one person, two timed events at once', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag'); await p.waitForFunction(() => events.length > 20);
      const at = (h, m) => `2027-03-10T${String(h).padStart(2, '0')}:${String(m || 0).padStart(2, '0')}:00`;
      // who has which events, and what should be marked
      const show = (list, change) => p.evaluate(async ([list, change]) => {
        Object.assign(cfg, { overlap_warnings: true, merge_duplicates: true }, change.cfg); hidden = change.hidden || [];
        api.events = () => Promise.resolve({ events: list.map((e, i) => Object.assign({ uid: 'u' + i, location: '', description: '', allDay: false, color: '#4f8cff', calendar: e.person || 'Shared' }, e)), errors: [] });
        const marks = {};
        for (view of ['day', 'month']) {
          anchor = new Date(2027, 2, 10); await loadEvents();
          marks[view] = [...document.querySelectorAll(view === 'day' ? '.dv-ev' : '.mcell')].filter(x => x.querySelector('.clash')).map(x => view === 'day' ? x.querySelector('.dv-title').textContent : x.dataset.day);
        }
        return marks;
      }, [list, change || {}]);
      const day = ['2027-03-10'], none = { day: [], month: [] };
      const soccer = { title: 'Soccer', person: 'Sam', start: at(16), end: at(17) }, dentist = { title: 'Dentist', person: 'Sam', start: at(16, 30), end: at(17, 30) };
      assert.deepStrictEqual(await show([soccer, dentist]), { day: ['Soccer', 'Dentist'], month: day });
      if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'overlap-month.png') });
      assert.deepStrictEqual(await show([soccer, Object.assign({}, dentist, { person: 'Alex' })]), none, 'two people');
      assert.deepStrictEqual(await show([soccer, Object.assign({}, dentist, { person: null })]), none, 'nobody in particular');
      assert.deepStrictEqual(await show([soccer, Object.assign({}, dentist, { start: at(17), end: at(18) })]), none, 'one right after the other');
      assert.deepStrictEqual(await show([soccer, Object.assign({}, dentist, { allDay: true, start: '2027-03-10', end: '2027-03-11' })]), none, 'all day');
      assert.deepStrictEqual(await show([soccer, Object.assign({}, dentist, { calendar: 'US Holidays' })]), none, 'quiet calendar');
      assert.deepStrictEqual(await show([soccer, dentist].map(e => Object.assign({}, e, { person: 'Everyone' }))), none, 'Everyone');
      const both = [soccer, Object.assign({}, soccer, { calendar: 'Shared' })];
      assert.deepStrictEqual(await show(both), none, 'on two calendars, shown once');
      assert.deepStrictEqual(await show(both, { cfg: { merge_duplicates: false } }), none, 'on two calendars, shown twice');
      assert.deepStrictEqual(await show([soccer, dentist], { cfg: { overlap_warnings: false } }), none, 'turned off');
      assert.deepStrictEqual(await show([soccer, Object.assign({}, dentist, { calendar: 'Alex Work' })], { hidden: ['Alex Work'] }), none, 'hidden calendar');
      // a trip over several days only marks the day something else is on
      const trip = { title: 'Trip', person: 'Sam', start: '2027-03-08T09:00:00', end: '2027-03-12T18:00:00' };
      assert.deepStrictEqual(await show([trip, soccer]), { day: ['Trip', 'Soccer'], month: day });
      await p.evaluate(() => showEvent(events.find(e => e.title === 'Trip')));
      assert.match(await p.innerText('.clash-row'), /^Overlaps with Soccer Wed 3\/10, 4 PM to 5 PM$/);
      await show([soccer, dentist]); await p.evaluate(() => showEvent(events.find(e => e.title === 'Dentist')));
      assert.match(await p.innerText('.clash-row'), /^Overlaps with Soccer 4 PM to 5 PM$/);
      assert.deepStrictEqual(p.errors, []);
    }),
    test('month view: every label whole, one row of buttons, only the weeks it needs', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag'); await p.waitForFunction(() => events.length > 20);
      // day n of the month has n events, up to 13, two of them overlapping; two trips cross the weeks
      await p.evaluate(() => {
        api.events = s => {
          const m = anchor.getMonth(), y = anchor.getFullYear(), at = (d, h) => localIso(new Date(y, m, d, h)), list = [];
          for (let d = 1; d <= 14; d++) for (let i = 0; i < Math.min(13, d - 1); i++) list.push({ title: 'Event ' + i + ' with a rather long name', start: at(d, 7 + i), end: at(d, 8 + i + (i ? 0 : 1)), person: 'Sam' });
          for (const [a, b] of [[3, 12], [6, 9], [20, 27]]) list.push({ title: 'Trip ' + a, allDay: true, start: ymd(new Date(y, m, a)), end: ymd(new Date(y, m, b)), person: 'Alex' });
          return Promise.resolve({ events: list.map((e, i) => Object.assign({ uid: 'm' + i, allDay: false, color: '#4f8cff', calendar: e.person }, e)), errors: [] });
        };
        window.look = () => {
          const box = e => e.getBoundingClientRect(), cells = [...document.querySelectorAll('.mcell')], bad = [], head = [...document.querySelectorAll('.cal-head>*')].filter(e => e.offsetWidth);
          cells.forEach(c => {
            const q = box(c), n = eventsOn(parseDay(c.dataset.day)).length, more = c.querySelector('.more'), shown = c.querySelectorAll('.mev').length;
            const bars = [...document.querySelectorAll('.mbar')].map(box).filter(r => r.top > q.top && r.top < q.bottom && r.left < q.right - 9 && r.right > q.left + 9);
            c.querySelectorAll('.mev,.more').forEach(e => { const r = box(e); if (r.bottom > q.bottom - 1 || r.right > q.right || bars.some(b => b.bottom > r.top + 1 && b.top < r.bottom - 1)) bad.push(c.dataset.day + ' ' + e.textContent); });
            if (bars.some(b => b.bottom > q.bottom - 1)) bad.push(c.dataset.day + ' bar');
            if (shown + bars.length + (more ? +more.textContent.slice(1) : 0) !== n) bad.push(c.dataset.day + ' counts ' + shown + '+' + bars.length + ' of ' + n);
          });
          document.querySelectorAll('.cal-head .btn,.seg button,.legend-row>.btn').forEach(e => { if (e.offsetWidth && (e.offsetWidth < 48 || e.offsetHeight < 48)) bad.push('small ' + e.id); });
          document.querySelectorAll('.cal-head>*,.legend-row>*').forEach(e => { if (box(e).right > box(document.getElementById('view')).right + 1) bad.push('off the edge ' + (e.id || e.className)); });
          if (new Set(head.map(e => Math.round((box(e).top + box(e).bottom) / 2 / 4))).size > 1) bad.push('more than one row');
          const t = document.getElementById('calTitle'); if (t.scrollWidth > t.clientWidth || t.scrollHeight > 48) bad.push('title cut off: ' + t.textContent);
          return { bad, weeks: cells.length / 7, lines: document.querySelectorAll('.mev').length, buttons: head.map(e => e.id || e.className) };
        };
      });
      let shots = 0;
      for (const [w, h] of [[1280, 800], [1340, 800], [1097, 686]]) {
        await p.setViewportSize({ width: w, height: h });
        for (const lang of ['en', 'es']) for (const all of [false, true]) for (const [y, m, weeks] of [[2026, 1, 4], [2026, 8, 5], [2026, 7, 6]]) {
          await p.evaluate(async ([lang, all, y, m]) => {
            document.getElementById('addBtn').querySelector('.bl').textContent = 'Add'; document.getElementById('todayBtn').textContent = 'Today'; document.getElementById('vMonth').textContent = 'Month'; document.getElementById('vDay').textContent = 'Day';
            I18N.apply('en'); I18N.apply(lang);
            alerts = all ? [{ id: 'a', event: 'Winter Storm Warning', severity: 'Severe', description: '' }] : []; renderAlerts();
            for (const id of ['healthBtn', 'bugBtn', 'inboxCount']) document.getElementById(id).hidden = !all;
            document.getElementById('inboxCount').textContent = '12';
            view = 'month'; anchor = new Date(y, m, 1); await loadEvents(); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
          }, [lang, all, y, m]);
          const name = [w + 'x' + h, lang, all ? 'everything on' : 'plain', y + '-' + (m + 1)].join(', '), seen = await p.evaluate(() => look());
          assert.deepStrictEqual(seen.bad, [], name); assert.strictEqual(seen.weeks, weeks, name);
          assert.ok(seen.lines >= (weeks < 6 ? 15 : 4), name + ': ' + seen.lines);
          if (all) for (const id of ['inboxBtn', 'healthBtn', 'bugBtn', 'setBtn', 'searchBtn']) assert.ok(seen.buttons.includes(id), name + ' ' + id);
          if (SHOTS && all && weeks === 5) await p.screenshot({ path: path.join(SHOTS, 'month-' + ++shots + '.png') });
        }
      }
      // an alert that arrives later makes room for itself at once, and tapping the +N opens the day
      await p.setViewportSize({ width: 1280, height: 640 });
      await p.evaluate(async () => { I18N.apply('en'); alerts = []; renderAlerts(); view = 'month'; anchor = new Date(2026, 8, 1); await loadEvents(); });
      await p.waitForTimeout(100); await p.evaluate(() => { alerts = [{ id: 'a', event: 'Wind Advisory', severity: 'Moderate', description: '' }]; renderAlerts(); });
      await p.waitForTimeout(100); assert.deepStrictEqual((await p.evaluate(() => look())).bad, []);
      await p.click('[data-day="2026-09-13"] .more'); await p.waitForSelector('.dayview');
      assert.strictEqual(await p.locator('.dv-ev').count(), 12);
      assert.deepStrictEqual(p.errors, []);
    }),
    test('narrow and upright screens: nothing off the right edge, and the calendar in reach', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag'); await p.waitForFunction(() => events.length > 20);
      for (const layout of [['clock', 'weather', 'flights'], ['upnext', 'hue', 'meals'], ['countdown', 'note', 'world']]) {
        await p.evaluate(l => saveBoard({ layout: l }).then(() => loadHue(true)), layout);
        for (const [w, h] of [[1097, 686], [960, 600], [800, 1280], [600, 960]]) {
          await p.setViewportSize({ width: w, height: h });
          await p.waitForFunction(w => innerWidth === w && document.documentElement.scrollWidth <= w && document.getElementById('setBtn').getBoundingClientRect().right <= w, w, { timeout: 5000 }).catch(() => {});
          const seen = await p.evaluate(() => ({ wide: document.documentElement.scrollWidth - innerWidth, off: [...document.querySelectorAll('.card,.cal .btn,.mcell,.chip,.side .card>*')].filter(e => e.offsetWidth && e.getBoundingClientRect().right > innerWidth).map(e => e.id || e.className),
            day: document.querySelector('.mcell').getBoundingClientRect(), last: [...document.querySelectorAll('.mcell')].pop().getBoundingClientRect().bottom, tall: innerHeight }));
          assert.deepStrictEqual([seen.wide <= 0, seen.off], [true, []], w + 'x' + h + ' ' + layout);
          assert.ok(seen.last < seen.tall && seen.day.width > 60 && seen.day.height > 40, w + 'x' + h + ' ' + JSON.stringify(seen));
          if (SHOTS && layout[0] === 'clock') await p.screenshot({ path: path.join(SHOTS, `narrow-${w}x${h}.png`) });
        }
      }
      await p.locator('.mcell').nth(10).click(); await p.waitForSelector('.dayview');
      assert.deepStrictEqual(p.errors, []);
    }),
    test('things opened from a full screen card come up in front of it, and closing goes back to it', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag'); await p.waitForFunction(() => events.length > 20);
      const front = sel => p.evaluate(sel => { const r = document.querySelector(sel).getBoundingClientRect(); return !!document.elementFromPoint(r.left + r.width / 2, r.top + Math.min(r.height / 2, 30)).closest(sel); }, sel);
      const full = async card => {  // tap the card's own background
        await p.evaluate(c => saveBoard({ layout: ['clock', c, c === 'weather' ? 'flights' : 'weather'] }).then(() => { loadUpNext(); return loadHue(true); }), card);
        await p.waitForTimeout(100); await p.locator(`[data-card=${card}]`).click({ position: { x: 5, y: 60 } });
        assert.strictEqual(await p.locator(`[data-card=${card}].card-full`).count(), 1, card);
      };
      const inFront = async (card, open, inside) => {
        await full(card); await open(); await p.waitForSelector('#modal:not([hidden]) ' + inside); assert.ok(await front('#sheet'), card + ' sheet');
        if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'full-' + card + '.png') });
        await p.click('#closeSheet'); assert.strictEqual(await p.isVisible('#modal'), false);
        assert.ok(await front(`[data-card=${card}].card-full`), card + ' is back');
      };
      await inFront('meals', () => p.locator('.ml-row').nth(3).click(), '#mealIn');
      await p.locator('.ml-row').nth(3).click(); await p.fill('#mealIn', 'Lentil soup'); await p.click('#mealSave'); await p.waitForSelector('#toast .undo');
      assert.ok(await front('#toast'), 'the message is in front too'); await p.click('#toast .undo');
      await p.waitForFunction(() => !/Lentil soup/.test(document.getElementById('mlList').textContent)); assert.strictEqual(await p.locator('.card-full').count(), 1);
      await p.keyboard.press('Escape'); assert.strictEqual(await p.locator('.card-full').count(), 0);
      await inFront('note', () => p.click('#noteEdit'), '#noteIn'); await p.click('.full-x');
      await inFront('flights', () => p.locator('.fl').first().click(), '#flFacts'); await p.click('.full-x');
      await inFront('upnext', () => p.locator('.un-row').first().click(), '#evTitle'); await p.click('.full-x');
      await inFront('hue', async () => { await p.locator('.htile').first().hover({ position: { x: 20, y: 20 } }); await p.mouse.down(); await p.waitForSelector('#hcBri'); await p.mouse.up(); await p.waitForTimeout(50); }, '#hcBri');
      // swapped for another card from its own sheet: the dark backdrop doesn't stay behind
      await p.evaluate(() => showCardColor('hue')); await p.click('#wPick [data-widget=world]'); await p.waitForSelector('[data-card=world]:not([hidden])');
      assert.strictEqual(await p.evaluate(() => document.body.classList.contains('has-full')), false);
      await p.click('#closeSheet'); await p.evaluate(() => { document.getElementById('toast').hidden = true; });
      // weather opens its forecast straight away
      await p.click('#wxCard'); assert.ok(await front('#sheet')); await p.click('#closeSheet');
      // the 2 minute timer waits for an open sheet; at night, dimming leaves the card in front of its backdrop
      await p.evaluate(() => { window.later = []; const was = setTimeout; window.setTimeout = (f, ms) => ms === 120000 ? later.push(f) : was(f, ms); });
      await full('note'); await p.click('#noteEdit'); await p.evaluate(() => later.pop()()); assert.strictEqual(await p.locator('.card-full').count(), 1);
      await p.click('#closeSheet'); await p.evaluate(() => document.body.classList.add('dim')); assert.ok(await front('.card-full'));
      await p.evaluate(() => later.pop()()); assert.strictEqual(await p.locator('.card-full').count(), 0);
      assert.deepStrictEqual(p.errors, []);
    }),
    test('the Lights card says it is checking, or that the bridge is out of reach, not to connect a paired one', async () => {
      let answer; const waiting = new Promise(r => { answer = r; }), lights = async r => r.fulfill(await waiting);
      const p = await open(p => p.route(HOME + '/api/hue', lights));
      await p.route(HOME + '/api/board', r => r.fulfill({ json: { board: { layout: ['clock', 'hue', 'note'], note: { text: '' } } } }));
      await p.goto(HOME); await p.waitForSelector('[data-card=hue]:not([hidden])'); await p.waitForTimeout(300);
      const says = () => p.innerText('#hueList');
      assert.strictEqual(await says(), 'Checking your lights...'); assert.strictEqual(await p.evaluate(() => I18N.lang()), 'en');
      await p.evaluate(() => { document.getElementById('whatsNew').hidden = true; showCardColor('hue'); }); assert.doesNotMatch(await p.innerText('#hueBox'), /Connect/);
      answer({ json: { paired: true, error: "Can't reach the Hue Bridge at 192.168.1.20. Is the tablet on the same Wi-Fi? (timed out)", rooms: [] } });
      await p.waitForFunction(() => /reach/.test(document.getElementById('hueList').textContent + document.getElementById('hueBox').textContent));
      assert.strictEqual(await says(), "Can't reach your Hue Bridge. Check that it's plugged in and on the same Wi-Fi.");
      await p.waitForFunction(() => /reach/.test(document.getElementById('hueBox').textContent)); assert.strictEqual(await p.locator('#hueSaveRooms').count(), 0);  // would save an empty list
      const next = async how => { await p.unroute(HOME + '/api/hue'); await p.route(HOME + '/api/hue', how); await p.evaluate(() => loadHue(true)); return says(); };
      assert.strictEqual(await next(r => r.fulfill({ json: { paired: false } })), 'Connect your Philips Hue Bridge to control your lights here.\nConnect Hue');
      const q = await open(async p => { await p.route(HOME + '/api/hue', down); await p.route(HOME + '/api/board', r => r.fulfill({ json: { board: { layout: ['clock', 'hue', 'note'] } } })); });
      await q.goto(HOME); await q.waitForFunction(() => /unavailable/.test(document.getElementById('hueList').textContent), null, { timeout: 4000 });  // asked at once, not after 10 seconds
      assert.deepStrictEqual(p.errors.concat(q.errors), []);
    }),
    test('a save that fails says so, puts the old choice back and keeps what was typed', async () => {
      const mail = { id: 'q1', status: 'review', subject: 'Game moved', person: 'Robin', reason: 'sender', from: 'robin@example.com', time: '2026-01-01T00:00:00-06:00', result: 'Added' }, tried = [];
      const soon = new Date(Date.now() + 36e5).toISOString(), later = new Date(Date.now() + 72e5).toISOString();
      const p = await open(async p => {
        await p.route(HOME + '/api/**', async r => {
          const at = new URL(r.request().url()).pathname;
          if (r.request().method() !== 'GET') { tried.push(at); return tried.length % 2 ? r.abort() : r.fulfill({ status: 500, contentType: 'text/plain', body: 'oops' }); }
          if (at === '/api/inbox') return r.fulfill({ json: { log: [mail] } });
          if (at === '/api/overrides') return r.fulfill({ json: { overrides: { 'Family|gone': { hidden: true, title: 'Old thing' } } } });
          if (at === '/api/board') return r.fulfill({ json: { board: { layout: ['clock', 'note', 'meals'], note: { text: 'Old note' }, meals: {}, meal_recent: [], countdown: {}, world: [] } } });
          if (at === '/api/events') return r.fulfill({ json: { events: [{ uid: 'e1', id: 'e1', title: 'Recital', start: soon, end: later, allDay: false, calendar: 'Family', color: '#2bb673', person: 'Robin', editable: true }], errors: [] } });
          if (at === '/api/config') { const c = await (await r.fetch()).json(); return r.fulfill({ json: Object.assign(c, { whats_new: false, language: 'en', filters: [{ name: 'Trips', color: '#4f8cff', emoji: '' }] }) }); }
          return r.continue();
        });
      });
      await p.goto(HOME); await p.waitForFunction(() => events.length === 1 && document.getElementById('place').textContent === 'My Home');
      const fails = async (name, act, still, words) => {
        await p.evaluate(() => { document.getElementById('toast').hidden = true; }); const n = tried.length;
        await act(); await p.waitForFunction(w => !document.getElementById('toast').hidden && document.getElementById('toast').textContent === w, words || "Couldn't save that. Try again.", { timeout: 4000 }).catch(() => { throw new Error(name + ' said nothing'); });
        assert.ok(tried.length > n, name); if (!still) return;
        for (let i = 0; i < 20 && !await still(); i++) await p.waitForTimeout(50);  // the button comes back just after the message
        assert.ok(await still(), name + ' changed anyway');
      };
      const value = (sel, v) => async () => await p.isVisible('#modal') && await p.inputValue(sel) === v, on = sel => p.getAttribute(sel, 'aria-pressed').then(v => v === 'true');
      const event = () => p.evaluate(() => showEvent(events[0])), card = name => p.evaluate(n => showCardColor(n), name);
      await p.locator('.ml-row').first().click(); await p.fill('#mealIn', 'Lentil soup');
      await fails('dinner', () => p.click('#mealSave'), value('#mealIn', 'Lentil soup'));
      await fails('dinner, with Enter', () => p.press('#mealIn', 'Enter'), value('#mealIn', 'Lentil soup')); await p.click('#closeSheet');
      await p.click('#noteEdit'); await p.fill('#noteIn', 'A new note'); await fails('note', () => p.click('#noteSave'), value('#noteIn', 'A new note')); await p.click('#closeSheet');
      assert.strictEqual(await p.innerText('#noteText'), 'Old note');
      await card('countdown'); await p.fill('#cdLabel', 'The beach'); await p.fill('#cdDateIn', '2030-01-02'); await fails('countdown', () => p.click('#cdSave'), value('#cdLabel', 'The beach'));
      await card('world'); await p.selectOption('[data-wz="0"]', 'Europe/London'); await fails('cities', () => p.click('#wcSave'), value('[data-wz="0"]', 'Europe/London'));
      await card('note'); await fails('layout', () => p.click('#wPick [data-widget=weather]'), () => p.isVisible('[data-card=note]'));
      await fails('card color', () => p.click('#tintPick [data-tint="#c2412d"]'), () => on('#tintPick [data-tint=""]'));
      await fails('strength', () => p.click('[data-strength=strong]'), () => p.evaluate(() => document.querySelector('[data-strength=soft]').classList.contains('on')));
      await event(); await fails('for whom', () => p.click('[data-who=Everyone]'), () => on('[data-who=Robin]'));
      await fails('event color', () => p.click('[data-evcolor="#c2412d"]'), () => on('[data-evcolor=""]'));
      await fails('emoji', () => p.click('[data-evemoji]:not(.none)'), () => on('[data-evemoji=""]'));
      await fails('filters', () => p.click('[data-evfilter]'), async () => !await on('[data-evfilter]'));
      await fails('count down to this', () => p.click('#cdThis'));
      await fails('hide', async () => { await p.click('#hideEv'); await p.click('#hideEv'); }, async () => await p.innerText('#hideEv') === 'Hide this entry');
      await fails('delete', async () => { await p.click('#delEv'); await p.click('#delEv'); }, async () => await p.innerText('#delEv') === 'Delete', "Couldn't delete that. Try again."); await p.click('#closeSheet');
      await p.click('#addBtn'); await p.fill('#fTitle', 'Swim meet'); await p.fill('#fLoc', 'North pool');
      await fails('add', () => p.click('#saveEv'), async () => await value('#fTitle', 'Swim meet')() && await p.inputValue('#fLoc') === 'North pool' && await p.isEnabled('#saveEv')); await p.click('#closeSheet');
      await p.click('#inboxBtn'); await fails('assign', () => p.click('[data-who-assign=Everyone]'), () => on('[data-who-assign=Robin]')); await fails('keep', () => p.click('[data-keep]'));
      await p.click('#tabHidden'); await fails('show again', () => p.click('[data-unhide]'), () => p.isVisible('[data-unhide]'));
      await p.click('#tabPeople'); await p.waitForSelector('#addPersonForm'); await p.fill('#addPersonForm input', 'Chris');
      await fails('add a person', () => p.click('#addPersonForm button'), async () => await p.inputValue('#addPersonForm input') === 'Chris' && await p.locator('.pp').count() === 1);
      await fails('person color', () => p.click('[data-pcolor="0"][data-color="#c2412d"]'), () => on('[data-pcolor="0"][data-color="#4f8cff"]'));
      assert.deepStrictEqual(p.errors, []);
    }),
    test('an event that was added is not added twice when only its filters fail', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag'); await p.waitForFunction(() => events.length > 20);
      await p.evaluate(() => { window.added = 0; const was = api.addFamily; api.addFamily = b => { added++; return was(b); }; api.saveOverride = () => Promise.reject(new Error('x')); });
      await p.click('#addBtn'); await p.fill('#fTitle', 'Swim meet'); await p.locator('[data-addfilter]').first().click(); await p.click('#saveEv');
      await p.waitForFunction(() => /^Added, but its filters weren't saved/.test(document.getElementById('toast').textContent));
      assert.strictEqual(await p.isVisible('#modal'), false); assert.strictEqual(await p.evaluate(() => added), 1);
      assert.deepStrictEqual(p.errors, []);
    }),
    test('a slow answer for another month never replaces the month on screen', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag'); await p.waitForFunction(() => events.length > 20);
      await p.evaluate(() => {
        window.held = [];
        api.events = (s, e, force) => new Promise((ok, no) => held.push({ force, month: s.getMonth(), ok: title => ok({ events: [{ uid: title, title, start: ymd(addDays(s, 9)), end: ymd(addDays(s, 10)), allDay: true, calendar: 'Family', color: '#2bb673' }], errors: [] }), no: () => no(new Error('x')) }));
        view = 'month'; anchor = new Date(2027, 2, 1); render(); loadEvents(); go(1); window.asks = held.slice(); held.length = 0;
      });
      const titles = () => p.evaluate(() => new Promise(r => setTimeout(() => r(events.map(e => e.title).join()), 30)));
      await p.evaluate(() => asks.filter(a => a.month === 1 || a.month === 2)[1].ok('April')); assert.strictEqual(await titles(), 'April');  // both grids start in the month before
      await p.evaluate(() => asks[0].ok('March')); assert.strictEqual(await titles(), 'April');
      // the same month asked for twice: the later question wins, whichever answer comes first
      await p.evaluate(() => { held.length = 0; loadEvents(); loadEvents(); held[1].ok('new'); }); assert.strictEqual(await titles(), 'new');
      await p.evaluate(() => held[0].ok('old')); assert.strictEqual(await titles(), 'new');
      // a failed old question doesn't call this month offline, and a slow Refresh still brings its fresh events
      await p.evaluate(() => { held.length = 0; loadEvents(); go(1); held[0].no(); held[1].ok('May'); }); assert.strictEqual(await titles(), 'May');
      await p.evaluate(() => { held.length = 0; loadEvents(); loadEvents(); held[1].ok('May'); }); await titles(); await p.evaluate(() => held[0].no()); assert.strictEqual(await titles(), 'May');
      assert.doesNotMatch(await p.innerText('#status'), /offline/);
      await p.evaluate(() => { held.length = 0; loadEvents(true); loadEvents(); held[1].ok('cached'); }); assert.strictEqual(await titles(), 'cached');
      await p.evaluate(() => held[0].ok('fresh')); assert.strictEqual(await titles(), 'fresh');
      await p.evaluate(() => { held.length = 0; loadEvents(true); go(-1); held[1].ok('cached'); held[0].ok('May again'); }); await titles();
      await p.evaluate(() => held.pop().ok('April, fresh')); assert.strictEqual(await titles(), 'April, fresh', 'moving on during a Refresh gets this month fresh too');
      assert.deepStrictEqual(p.errors, []);
    }),
    test('planes and lights are only asked for while someone can see them, and the forecast gets a rounded place', async () => {
      const asked = [], sent = []; let layout = ['clock', 'weather', 'note'], hour = '2027-03-10T12:00:00';
      const p = await open(async p => {
        await p.clock.install({ time: new Date(hour) });
        await p.route(HOME + '/api/flights', r => { asked.push('planes'); return r.fulfill({ json: { total: 1, home: { lat: 30, lon: -97 }, flights: [{ hex: 'abc123', callsign: 'TEST1', dist: 2, dir: 'N', alt: 5000 }] } }); });
        await p.route(HOME + '/api/hue', r => { asked.push('lights'); return r.fulfill({ json: { paired: false } }); });
        await p.route(HOME + '/api/board', r => r.request().method() === 'GET' ? r.fulfill({ json: { board: { layout, note: { text: '' } } } }) : r.fulfill({ json: { board: Object.assign({ note: {} }, r.request().postDataJSON()) } }));
        await p.route(HOME + '/api/config', async r => r.fulfill({ json: Object.assign(await (await r.fetch()).json(), { whats_new: false, language: 'en', location: { name: 'Austin, TX', lat: 30.26715, lon: -97.74306 }, night_dim: { enabled: true, start: '22:00', end: '06:00', blackout: true } }) }));
        await p.route(u => /open-meteo/.test(u.host), r => { sent.push(new URL(r.request().url()).searchParams); return r.abort(); });
      });
      const during = async secs => {  // counted in the page, so a request that is still on its way doesn't land in the next count
        const n = await p.evaluate(() => { if (!window.asks) { window.asks = []; for (const [k, name] of [['flights', 'planes'], ['hue', 'lights']]) { const was = api[k]; api[k] = () => { asks.push(name); return was(); }; } } return asks.length; });
        for (let i = 0; i < secs; i += 5) { await p.clock.runFor(5000); await p.waitForTimeout(20); }
        return p.evaluate(n => asks.slice(n), n);
      };
      const atOnce = async act => { const n = await p.evaluate(() => asks.length); await act(); await p.waitForTimeout(100); return (await p.evaluate(n => asks.slice(n), n)).sort(); };
      await p.goto(HOME); await p.waitForFunction(() => document.getElementById('place').textContent === 'Austin, TX');
      assert.deepStrictEqual(await during(60), [], 'neither card is on the board'); assert.deepStrictEqual(asked, [], 'not at the start either');
      assert.deepStrictEqual([sent[0].get('latitude'), sent[0].get('longitude')], ['30.27', '-97.74']);
      layout = ['clock', 'flights', 'hue']; assert.deepStrictEqual(await atOnce(() => p.evaluate(() => loadBoard())), ['lights', 'planes'], 'as soon as the cards are there'); const seen = await during(60); assert.ok(seen.filter(x => x === 'planes').length >= 3 && seen.includes('lights'));
      // the page in the background
      await p.evaluate(() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => window.away }); away = true; });
      assert.deepStrictEqual(await during(60), []);
      assert.deepStrictEqual(await atOnce(() => p.evaluate(() => { away = false; document.dispatchEvent(new Event('visibilitychange')); })), ['lights', 'planes']);
      // the plane details keep following the plane
      await p.locator('.fl').first().click(); await p.waitForSelector('#flFacts'); assert.match(await p.innerText('.credit'), /^Flight data: adsb\.fi, adsb\.lol, airplanes\.live$/);
      assert.ok((await during(30)).includes('planes')); await p.click('#closeSheet');
      // night: the black screen comes up after a minute untouched
      await p.clock.setSystemTime(new Date('2027-03-10T23:00:00')); await p.evaluate(() => { lastTouch = Date.now(); applyTheme(); });
      assert.ok((await during(30)).includes('planes'), 'someone is still here'); await during(60); assert.strictEqual(await p.isVisible('#blackout'), true);
      assert.deepStrictEqual(await during(60), []);
      assert.deepStrictEqual(await atOnce(() => p.mouse.click(600, 600)), ['lights', 'planes'], 'at once after the tap that wakes it');
      assert.deepStrictEqual(p.errors, []);
    }),
    test('the health light pulses a few times, then stays still', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag');
      const light = () => p.evaluate(() => { document.getElementById('healthBtn').hidden = true; void document.body.offsetWidth; showHealth([{ key: 'hue', title: 'x', since: '2026-01-01T00:00:00-06:00' }]); const a = document.querySelector('.hdot').getAnimations(); return a.map(x => x.effect.getComputedTiming().endTime); });
      const [ends] = await light(); assert.ok(ends > 2000 && ends < 15000, String(ends));
      await p.emulateMedia({ reducedMotion: 'reduce' }); assert.deepStrictEqual(await light(), []);
      // a problem with the planes goes away with their card
      await p.evaluate(() => saveBoard({ layout: ['clock', 'weather', 'note'] })); await p.evaluate(() => showHealth([{ key: 'flights', title: 'x', since: '2026-01-01T00:00:00-06:00' }]));
      assert.strictEqual(await p.isVisible('#healthBtn'), false);
    }),
    test('an event over several days says when it ends, and the end follows the start in the add form', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag'); await p.waitForFunction(() => events.length > 20);
      const when = async (a, b) => { await p.evaluate(([a, b]) => showEvent(Object.assign({}, events.filter(e => !e.allDay)[0], { s: new Date(a), e: new Date(b) })), [a, b]); return p.locator('#sheet .row span').nth(1).innerText(); };
      assert.strictEqual(await when('2026-12-11T17:00:00', '2026-12-13T15:00:00'), 'Friday, December 11, 5 PM to Sunday, December 13, 3 PM');
      if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'over-days.png') });
      assert.strictEqual(await when('2026-12-11T17:00:00', '2026-12-11T18:30:00'), 'Friday, December 11, 5 PM to 6:30 PM');
      assert.strictEqual(await when('2026-12-11T17:00:00', '2026-12-12T00:00:00'), 'Friday, December 11, 5 PM to 12 AM');
      assert.strictEqual(await when('2026-12-11T17:00:00', '2026-12-11T17:00:00'), 'Friday, December 11, 5 PM');
      assert.strictEqual(await p.evaluate(() => { I18N.apply('es'); const t = I18N.tr('Friday, December 11, 5 PM to Sunday, December 13, 3 PM'); I18N.apply('en'); return t; }), 'Viernes, 11 de diciembre, 5 p. m. al domingo, 13 de diciembre, 3 p. m.');
      await p.evaluate(() => { window.sent = []; api.addFamily = b => { sent.push([b.start.slice(0, 16), b.end.slice(0, 16)]); return Promise.reject(new Error('x')); }; });
      const saved = async () => { await p.click('#saveEv'); await p.waitForFunction(() => sent.length); return p.evaluate(() => sent.pop()); }, end = () => p.inputValue('#fEnd');
      await p.evaluate(() => showAdd({ day: new Date(2027, 0, 5), title: 'Practice' }));
      await p.fill('#fStart', '15:30'); assert.strictEqual(await end(), '16:30');
      await p.fill('#fEnd', '17:45'); await p.fill('#fStart', '09:00'); assert.strictEqual(await end(), '11:15'); assert.deepStrictEqual(await saved(), ['2027-01-05T09:00', '2027-01-05T11:15']);
      await p.fill('#fStart', '23:00'); assert.strictEqual(await end(), '01:15'); assert.deepStrictEqual(await saved(), ['2027-01-05T23:00', '2027-01-06T01:15'], 'past midnight');
      await p.fill('#fStart', '18:00'); await p.fill('#fEnd', '17:00'); assert.deepStrictEqual(await saved(), ['2027-01-05T18:00', '2027-01-05T19:00'], 'a slip still becomes one hour');
      await p.fill('#fStart', '08:00'); await p.fill('#fEnd', '21:30'); assert.deepStrictEqual(await saved(), ['2027-01-05T08:00', '2027-01-05T21:30'], 'a long day stays long');
      await p.click('#closeSheet'); await p.click('#wxCard'); assert.strictEqual(await p.innerText('.credit'), 'Weather data by Open-Meteo.com');
      assert.deepStrictEqual(p.errors, []);
    }),
    test('new people never get the Family calendar\'s green, and colors people have stay', async () => {
      for (const has of [['#4f8cff'], ['#2bb673']]) {  // the second one already has the green, and keeps it
        const p = await open(p => p.route(HOME + '/api/setup', async r => { const s = await (await r.fetch()).json(); s.people = has.map(color => ({ name: 'Alex', color, emails: [] })); return r.fulfill({ json: s }); }));
        await p.goto(HOME + '/setup?settings&section=people'); await p.waitForSelector('#addPerson');
        for (let i = 0; i < 5; i++) await p.click('#addPerson');
        const colors = await p.evaluate(() => [...document.querySelectorAll('[data-person-color][aria-pressed=true]')].map(b => b.dataset.color));
        assert.strictEqual(colors[0], has[0], 'not changed'); assert.ok(!colors.slice(1).includes('#2bb673'), colors.join()); assert.strictEqual(new Set(colors).size, 6);
        if (has[0] === '#4f8cff') assert.deepStrictEqual(colors.slice(0, 3), ['#4f8cff', '#e0569b', '#e0913a']);
        assert.deepStrictEqual(p.errors, []);
      }
    }),
    test('Updates and backups says when it last checked and what it found', async () => {
      const p = await open(); let n = 0;
      await p.route(HOME + '/api/update', r => r.fulfill({ json: { current: '1.4.2', available: n ? '1.4.3' : null, source: n ? 'online' : null, notes: '', error: '', downgrade: false, checked: n++ ? 'Checked 9:42 PM, 1.4.3 is ready' : "Checked 9:41 PM, you're up to date" } }));
      await p.goto(HOME + '/setup?settings&section=system'); await p.waitForSelector('#updNote'); await p.waitForFunction(() => /9:41 PM, you're up to date/.test(document.getElementById('updNote').textContent));
      assert.strictEqual(await p.locator('#updApply').count(), 0);
      await p.click('#updCheck'); await p.waitForFunction(() => /9:42 PM, 1.4.3 is ready/.test(document.getElementById('updNote').textContent));
      assert.strictEqual(await p.locator('#updApply').count(), 1);
      assert.deepStrictEqual(p.errors, []);
    }),
    test('holding the clock shows the version, channel, install time and last check', async () => {
      const p = await open(); let build = { whats_new: false, version: '1.4.2', dev_build: true, update_channel: 'dev', installed: '2026-12-20T03:05-06:00', checked: '' };
      await p.route(HOME + '/api/config', async r => r.fulfill({ json: Object.assign(await (await r.fetch()).json(), build) }));
      await p.goto(HOME); await p.waitForFunction(() => document.getElementById('place').textContent === 'My Home');
      const hold = async () => {
        const at = await p.locator('[data-card=clock]').boundingBox();
        await p.mouse.move(at.x + 40, at.y + 40); await p.mouse.down(); await p.waitForSelector('#aboutBox'); await p.mouse.up();
        await p.waitForTimeout(300); return p.innerText('#aboutBox');
      };
      const day = await p.evaluate(() => fmtTime(new Date('2026-12-20T03:05-06:00')));
      assert.strictEqual(await hold(), `Version 1.4.2 Dev channel\nInstalled Dec 20, ${day}\nNot checked for updates yet`);
      if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'clock.png') });
      await p.click('#closeSheet');
      build = { whats_new: false, version: '1.4.3', dev_build: false, update_channel: 'live', installed: '2026-12-21T03:05-06:00', checked: "Checked 9:41 PM, you're up to date" };  // the page has been open since before
      assert.strictEqual(await hold(), `Version 1.4.3 Live channel\nInstalled Dec 21, ${day}\nChecked 9:41 PM, you're up to date`);
      await p.evaluate(() => showCardColor('weather')); assert.strictEqual(await p.locator('#aboutBox').count(), 0);
      assert.deepStrictEqual(p.errors, []);
    }),
    test('settings can be exported, and imported on a new tablet', async () => {
      const p = await open(); await p.goto(HOME + '/setup?settings&section=system'); await p.waitForSelector('#expBtn');
      assert.match(await p.innerText('#step'), /Keep the file private\. It holds your private calendar links and the email app password\./);
      await p.click('#expBtn'); await p.waitForFunction(() => /^Saved in Downloads: /.test(document.getElementById('expMsg').textContent));
      await p.waitForFunction(() => /^Checked /.test(document.getElementById('updNote').textContent), null, { timeout: 60000 });
      assert.match(await p.innerText('#expMsg'), /^Saved in Downloads: /, 'still there once the update check is done');
      const [name] = fs.readdirSync(path.join(dir, 'Downloads')), file = path.join(dir, 'Downloads', name);
      assert.strictEqual(JSON.parse(fs.readFileSync(file, 'utf8')).files['config.json'].location.name, 'My Home');
      if (SHOTS) { await p.locator('#expBtn').scrollIntoViewIfNeeded(); await p.screenshot({ path: path.join(SHOTS, 'export.png') }); }
      // a new tablet: the setup wizard offers the import
      const q = await open(), sent = [];
      await q.route(HOME + '/api/setup', async r => r.fulfill({ json: Object.assign(await (await r.fetch()).json(), { setup_complete: false }) }));
      await q.route(HOME + '/api/backups/import', r => { sent.push(r.request().postDataJSON()); return r.fulfill(sent.length === 1 ? { status: 400, json: { ok: false, error: 'That settings file is damaged, so nothing was changed.' } } : { json: { ok: true } }); });
      await q.goto(HOME + '/setup'); await q.click('#moving summary'); await q.waitForSelector(`[data-import="${name}"]`);
      const bad = path.join(dir, 'Downloads', 'photo.json'); fs.writeFileSync(bad, 'not a settings file');
      await q.setInputFiles('#impFile', bad); await q.waitForFunction(() => /isn't a settings file/.test(document.getElementById('impMsg').textContent));
      await q.setInputFiles('#impFile', file); await q.waitForSelector('[data-import=""]');
      if (SHOTS) await q.screenshot({ path: path.join(SHOTS, 'import-wizard.png'), fullPage: true });
      const twice = async sel => { await q.click(sel); assert.strictEqual(await q.innerText(sel), 'Tap again to replace everything'); await q.click(sel); };
      await twice('[data-import=""]'); await q.waitForFunction(() => /is damaged/.test(document.getElementById('impMsg').textContent));
      await q.waitForTimeout(4200);  // the button asks again
      await twice(`[data-import="${name}"]`); await q.waitForURL(HOME + '/', { timeout: 15000 });
      assert.strictEqual(sent[0].data.files['config.json'].location.name, 'My Home'); assert.deepStrictEqual(sent[1], { name });
      assert.deepStrictEqual(p.errors.concat(q.errors), []);
    }),
    test('Settings shows the log, the newest line last', async () => {
      const p = await open(); await p.goto(HOME + '/setup?settings&section=system'); await p.waitForSelector('#logBtn');
      await p.waitForFunction(() => /Version \S+ started/.test(document.getElementById('log').textContent) && /^Checked /.test(document.getElementById('updNote').textContent), null, { timeout: 60000 });
      const lines = Array.from({ length: 200 }, (_, i) => `2026-12-22 09:41:00 Line ${i} <b>as it is</b>`);
      await p.route(HOME + '/api/log', r => r.fulfill({ json: { lines } }));
      await p.click('#logBtn'); await p.waitForFunction(() => /Line 199/.test(document.getElementById('log').textContent));
      const at = await p.$eval('#log', e => ({ last: e.textContent.split('\n').pop(), left: e.scrollHeight - e.scrollTop - e.clientHeight, tall: e.clientHeight, page: document.documentElement.scrollWidth <= innerWidth }));
      assert.strictEqual(at.last, lines[199]); assert.ok(at.left < 2 && at.tall < 400 && at.page, JSON.stringify(at));
      if (SHOTS) { await p.locator('#log').scrollIntoViewIfNeeded(); await p.evaluate(() => scrollBy(0, 200)); await p.screenshot({ path: path.join(SHOTS, 'log.png') }); }
      await p.unroute(HOME + '/api/log'); await p.route(HOME + '/api/log', r => r.abort());
      await p.click('#logBtn'); await p.waitForFunction(() => /^Couldn't get the log/.test(document.getElementById('logMsg').textContent));
      assert.deepStrictEqual(p.errors, []);
    }),
    test('All off can be undone', async () => {
      const p = await open(); await p.goto(HOME + '/?demo=1'); await p.waitForSelector('.demo-tag');
      await p.evaluate(() => { window.told = []; for (const n of ['hueAll', 'hueUndoOff']) { const was = api[n]; api[n] = x => { told.push([n, x]); return was(x); }; } return saveBoard({ layout: ['clock', 'hue', 'flights'] }).then(() => loadHue(true)); });
      const lit = () => p.evaluate(() => hue.bulbs.filter(b => b.on).map(b => b.id)), before = await lit();
      assert.ok(before.length > 3 && before.length < 11);
      await p.click('#hueAllOff'); await p.waitForSelector('#toast .undo');
      assert.deepStrictEqual(await lit(), []);
      assert.match(await p.innerText('#toast'), /All lights are off/);
      if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'all-off.png') });
      await p.click('#toast .undo'); await p.waitForFunction(() => told.length === 2);
      assert.deepStrictEqual(await lit(), before);
      assert.strictEqual(await p.innerText('#hueAllOff'), 'All off');
      assert.deepStrictEqual(await p.evaluate(() => told.map(t => t[0])), ['hueAll', 'hueUndoOff']);
      assert.deepStrictEqual(p.errors, []);
    }),
  ]);
  await test('a problem report draws its QR code, and can be tried again', async () => {
    let fail = true;
    const p = await open(p => p.route(HOME + '/js/qrcode.js', r => fail ? r.abort() : r.continue()));
    await p.goto(HOME); await p.waitForFunction(() => document.getElementById('place').textContent === 'My Home');
    await p.evaluate(() => { document.getElementById('whatsNew').hidden = true; showBugReport(); });
    await p.fill('#bugText', 'The clock is wrong'); await p.click('#bugMake');
    await p.waitForFunction(() => /Couldn't make the report/.test(document.getElementById('bugErr').textContent));
    fail = false; await p.click('#bugMake'); await p.waitForSelector('.bug-qr svg');
    assert.ok(await p.evaluate(() => document.querySelector('.bug-qr svg path').getAttribute('d').length > 1000));
    assert.deepStrictEqual(p.errors, []);
    if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'report.png') });
  });
  await test("What's new shows after an update until someone taps Got it, on every screen", async () => {
    const version = fs.readFileSync(path.join(REPO, 'server.py'), 'utf8').match(/APP_VERSION = "([^"]+)"/)[1];
    for (const again of [1, 2]) {
      const p = await open(); await p.goto(HOME); await p.waitForSelector('#whatsNew:not([hidden])');
      assert.strictEqual(await p.innerText('#wnTitle'), 'Updated to version ' + version);
      assert.ok(await p.locator('#wnList li').count() > 0);
      if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'whatsnew.png') });
      if (again === 2) await Promise.all([p.waitForResponse(/whatsnew\/seen/), p.click('#wnOk')]);
    }
    const p = await open(); await p.goto(HOME); await p.waitForTimeout(1500);
    assert.strictEqual(await p.isVisible('#whatsNew'), false);
  });
  await test('a restored or damaged file shows in the health light, in both languages', async () => {
    for (const [lang, title, hint] of [['en', 'Widgets file was damaged', 'There was no backup'], ['es', 'El archivo de widgets estaba dañado', 'No había un respaldo']]) {
      cfg.language = lang; save();
      const p = await open(p => p.route(HOME + '/api/health', async r => { const j = await (await r.fetch()).json(); j.problems.forEach(x => { x.since = '2026-01-01T00:00:00-06:00'; }); return r.fulfill({ json: j }); }));
      await p.goto(HOME); await p.waitForFunction(() => healthProblems.length > 0, null, { timeout: 10000 });
      await p.evaluate(() => showHealthSheet());
      const text = await p.innerText('#sheet');
      assert.ok(text.includes(title) && text.includes(hint), text);
      await p.evaluate(() => { document.getElementById('whatsNew').hidden = true; });
      if (SHOTS) await p.screenshot({ path: path.join(SHOTS, 'health-' + lang + '.png') });
    }
  });
  await test('every new message has a Spanish version', async () => {
    cfg.language = 'es'; save();
    const p = await open(); await p.goto(HOME); await p.waitForFunction(() => I18N.lang() === 'es');
    const code = fs.readFileSync(path.join(REPO, 'server.py'), 'utf8');
    const block = (a, b) => code.slice(code.indexOf(a), code.indexOf(b, code.indexOf(a)));
    const texts = [...block('HEALTH_HINTS = {', '\n}').matchAll(/": "([^"]+)"/g)].map(m => m[1]);
    for (const m of block('DATA_LABELS = {', '}').matchAll(/": "([^"]+)"/g)) texts.push(m[1] + ' restored from a backup', m[1] + ' file was damaged');
    texts.push(...[...block('def check_export', '\n_update_state = ').matchAll(/ValueError\("([^"]+)"\)/g)].map(m => m[1]), "That file isn't in Downloads any more.", 'Tap again to replace everything', 'Checking the file...',
      'Importing the settings', 'Exporting...', 'Saved in Downloads: Family Dashboard settings 2026-12-22-0941.json', 'Sat, Dec 20, 3:05 AM (before an import)', 'Sat, Dec 20, 3:05 AM (before an update)', 'Downloading the file.', 'Nothing in the log yet.', "Couldn't get the log. Try again.");
    texts.push('Garage sensor battery is low (12%)', 'Live channel', 'Dev channel', 'Dev build, Live channel', 'Not checked for updates yet', 'Installed Dec 20, 3:05 AM');
    texts.push('Checked 9:41 PM, you\'re up to date', 'Checked Dec 21, 9:41 PM, 1.4.3 is ready', 'Checked 9:41 PM, Live 1.4.1 is ready', 'Checked 9:41 PM, couldn\'t reach GitHub',
      'Checked 9:41 PM, 1.4.3 is ready in Downloads', 'Checked 9:41 PM, no release has been published yet', 'All lights are off', 'Overlaps with', 'Overlaps with another event', 'Overlapping events');
    // everything on these Settings screens
    for (const s of ['screen', 'system']) {
      await p.goto(HOME + '/setup.html?demo=1&settings&section=' + s); await p.waitForSelector('#step h2');
      texts.push(...await p.evaluate(async () => {
        I18N.apply('en'); drawSettings(); await new Promise(r => setTimeout(r, 200));
        const out = [], w = document.createTreeWalker(document.getElementById('step'), NodeFilter.SHOW_TEXT);
        while (w.nextNode()) { const t = w.currentNode.nodeValue.trim(); if (/[a-z]{3}/.test(t) && !w.currentNode.parentElement.closest('[data-notr],#langSel,#langSel option,code')) out.push(t); }
        I18N.apply('es'); return out;
      }));
    }
    texts.push("Version 1.4.3 didn't start, so version 1.4.2 was put back", 'Backup from 2026-12-20 03:10', "The dashboard isn't answering yet. Trying again...",
      "The update didn't work in a test run, so it wasn't installed. Your current version is untouched.");
    assert.ok(texts.length > 18);
    assert.deepStrictEqual(await p.evaluate(ts => ts.filter(t => I18N.tr(t) === t), texts), []);
  });
  await browser.close(); server.kill(); fs.rmSync(dir, { recursive: true, force: true });
  process.exit(failed ? 1 : 0);
})();

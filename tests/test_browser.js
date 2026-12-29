/* Opens the dashboard and Settings in a real browser. Needs Playwright and Python; no internet.
   Run from the repo folder:  node tests/test_browser.js [folder for screenshots] */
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
  async function test(name, fn) {
    try { await fn(); console.log('ok    ' + name); } catch (e) { failed++; console.log('FAIL  ' + name + '\n      ' + e.message); }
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

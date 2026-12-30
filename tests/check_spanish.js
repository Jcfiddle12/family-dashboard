/* Finds the English text in js/, index.html and setup.html that has no Spanish version in js/i18n.js.
   Run from the repo folder:  node tests/check_spanish.js
   It reads the text out of the code, puts sample values where the code puts names and numbers, and asks the
   dashboard's own translator. Text that is fine as it is goes in OK_AS_IS below, with the reason. */
"use strict";
const fs = require('fs'), path = require('path'), vm = require('vm');
const REPO = path.dirname(__dirname), read = f => fs.readFileSync(path.join(REPO, f), 'utf8');

const OK_AS_IS = new Set([
  // parts of longer text that is translated as a whole on the screen
  'Today,', 'Tomorrow,', 'Climbing', 'Descending', 'Dark', 'Bright', 'Updated', 'Dev', 'Live', 'Dev build,', '* channel', 'because they forwarded it.', '* Tap who it is for:',
  'January', 'February', 'March', 'April', 'June', 'July', 'August', 'September', 'October', 'November', 'December',
  // the same in Spanish
  'Anchorage', 'Los Angeles', 'Denver', 'Phoenix', 'Chicago', 'San Juan', 'Madrid', 'Austin, TX', 'Google Calendar', 'Outlook', 'iCloud', 'ICS', 'English', 'Español', 'HTTP *',
  // examples of what to type
  'someone@example.com', 'name@gmail.com', 'yourlastname.dashboard@gmail.com', 'shared@family.com', 'https://calendar.google.com/calendar/ical/...',
  // names of the starting calendars and of the sample family's things
  'Family', 'US Holidays', 'Alex', 'Sam', 'Alex Work', 'Sample calendar', 'Living room', 'Kitchen', 'Bedroom', 'Downstairs', 'Room', 'Zone',
  'Austin, Texas, US', 'Austin, Texas', 'Round Rock, Texas, US', 'Round Rock, Texas', 'Austin, Minnesota, US', 'Austin, Minnesota',
]);
const SKIP_FILES = ['i18n.js', 'qrcode.js', 'leaflet.js', 'notes.js', 'demo.js'];  // the translations, two libraries, patch notes and sample data

/* the real translator, set to Spanish */
const box = vm.createContext({ document: { documentElement: {}, title: '', body: null }, window: {}, NodeFilter: {} });
vm.runInContext(read('js/i18n.js').replace('return { apply: apply,', 'return { ES: ES, RULES: RULES, apply: apply,') + '\nI18N.apply("es");this.I18N=I18N;', box);
const { ES, RULES, tr } = box.I18N;

const HOLE = '\u0001', FILL = ['5', 'Alex', 'Monday', 'N', '3 PM', 'low', 'December', 'Dec 5', '2.5', 'Today', 'Clear', 'just now', 'combined', '#4f8cff', ''];
const words = t => (t.match(/[A-Za-z']{3,}/g) || []).map(w => w.toLowerCase());
function translated(text) {
  const key = text.trim();
  if (Object.prototype.hasOwnProperty.call(ES, key) || RULES.some(r => r[0].test(key))) return true;
  const out = tr(key); if (out === key) return false;
  const left = new Set(words(out));  // only dates and times were swapped: is any English left around them?
  return !words(key).some(w => left.has(w) && !FILL.some(f => f.toLowerCase() === w));
}
function covered(text) {
  const n = text.split(HOLE).length - 1; if (!n) return translated(text);
  const total = Math.min(FILL.length ** n, 20000), step = Math.max(1, Math.floor(FILL.length ** n / total));
  for (let i = 0; i < total; i++) { let k = i * step; if (translated(text.replace(/\u0001/g, () => { const f = FILL[k % FILL.length]; k = Math.floor(k / FILL.length); return f; }))) return true; }
  return false;
}

/* every piece of text a script builds: strings joined with +, with a hole where a value goes */
function strings(src) {
  const found = [];
  function scan(i, end) {  // reads code up to the closing bracket, and gives back where it stopped
    let parts = [], compared = false, last = '';
    const flush = () => { if (parts.some(p => p !== HOLE)) found.push({ text: parts.join(''), compared }); parts = []; compared = false; };
    const hole = () => { if (parts[parts.length - 1] !== HOLE) parts.push(HOLE); };
    while (i < src.length) {
      const c = src[i], two = src.substr(i, 2);
      if (two === '//') { i = src.indexOf('\n', i); if (i < 0) i = src.length; continue; }
      if (two === '/*') { i = src.indexOf('*/', i) + 2; continue; }
      if (c === '/' && /[(,=:[!&|?{};+]|^$|return$/.test(last)) { let cls = false; for (i++; src[i] !== '/' || cls; i++) { if (src[i] === '\\') i++; else if (src[i] === '[') cls = true; else if (src[i] === ']') cls = false; } i++; while (/[a-z]/.test(src[i])) i++; hole(); last = 'x'; continue; }
      if (c === '"' || c === "'") { let t = ''; for (i++; src[i] !== c; i++) { if (src[i] === '\\') { i++; if (src[i] === 'u') { t += String.fromCharCode(parseInt(src.substr(i + 1, 4), 16)); i += 4; } else t += src[i] === 'n' ? '\n' : src[i]; } else t += src[i]; } i++; parts.push(t); last = 'x'; continue; }
      if (c === '`') { let t = ''; for (i++; src[i] !== '`';) { if (src[i] === '\\') { t += src[i + 1]; i += 2; } else if (src.substr(i, 2) === '${') { i = scan(i + 2, '}'); t += HOLE; } else t += src[i++]; } i++; parts.push(t); last = 'x'; continue; }
      if (c === end) { flush(); return i + 1; }
      if ('([{'.includes(c)) { if (c === '{') flush(); i = scan(i + 1, { '(': ')', '[': ']', '{': '}' }[c]); if (c === '{') { parts = []; last = ';'; } else { hole(); last = 'x'; } continue; }
      if (c === '+' && src[i + 1] !== '+' && src[i + 1] !== '=') { i++; last = '+'; continue; }
      if (/[\w$.]/.test(c)) { let w = ''; while (i < src.length && /[\w$.]/.test(src[i])) w += src[i++]; if (/^(return|case|typeof|var|const|let|in|of|else)$/.test(w)) flush(); else hole(); last = w; continue; }
      if (/\s/.test(c)) { i++; continue; }
      if ('*/%-'.includes(c)) { hole(); last = c; i++; continue; }
      flush(); last = c === '=' && /^[=!]/.test(last) ? '==' : c; compared = last === '=='; i++;  // after == and !==
    }
    flush(); return i;
  }
  scan(0, null); return found;
}
const plain = t => t.replace(/&nbsp;/g, ' ').replace(/&middot;/g, '·').replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').replace(/&#?\w+;/g, '');
/* the text in a piece of HTML, split the way the browser splits it, and the labels people hear or see */
function pieces(html) {
  const out = []; html = html.replace(/<(script|style|code)\b[\s\S]*?<\/\1>/g, '<x>').replace(/<!--[\s\S]*?-->/g, '').replace(/<(\w+)[^<>]*\bdata-notr\b[^<>]*>[^<]*/g, '<x>');
  for (const m of html.matchAll(/\s(?:placeholder|aria-label|title)="([^"]*)"/g)) out.push(m[1]);
  return out.concat(html.replace(/^[^<>]*"\s*>/, '').split(/<[^<>]*>/)).map(plain);
}
const isHtml = t => /<\/?[a-z]/i.test(t);
function texts(file) {
  const src = read(file), scripts = file.endsWith('.js') ? [src] : [...src.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]), out = file.endsWith('.js') ? [] : pieces(src);
  for (const s of scripts) for (const { text, compared } of strings(s)) {
    if (isHtml(text)) out.push(...pieces(text));
    // outside HTML, only what reads like something for people: starts with a capital, or a sentence
    else if (!compared && (/^\W*[A-Z]/.test(text.replace(/\u0001/g, '')) || /^\u0001?[a-z' ]+ [a-z']+ [a-z']+[.:]?\u0001?$/.test(text)) && !/^[A-Z][a-z]+(-[A-Z]\w+)+$|^[A-Z]+$|^\w+\/\w+$|[;={}<>]/.test(text)) out.push(text);
  }
  return out;
}
/* the same text listed twice: the second one silently wins, so a correction to the first would do nothing */
const keys = [...read('js/i18n.js').matchAll(/(?:^\s*|[{,]\s*)"((?:[^"\\]|\\.)*)"\s*:\s*"/gm)].map(m => m[1]), twice = keys.filter((k, i) => keys.indexOf(k) !== i);
const missing = [], seen = new Set();
for (const f of fs.readdirSync(path.join(REPO, 'js')).filter(f => f.endsWith('.js') && !SKIP_FILES.includes(f)).map(f => 'js/' + f).concat('index.html', 'setup.html')) for (const raw of texts(f)) {
  const text = raw.replace(/\s+/g, ' ').trim(), bare = text.replace(/\u0001/g, ' ');
  if (seen.has(text) || !/[A-Za-z]{2}/.test(bare)) continue;
  seen.add(text); if (!OK_AS_IS.has(text.replace(/\u0001/g, '*')) && !covered(text)) missing.push(f + ': ' + text.replace(/\u0001/g, '*'));
}
if (missing.length) console.log('No Spanish version in js/i18n.js (add one, or list it in OK_AS_IS in tests/check_spanish.js):\n  ' + missing.join('\n  '));
else console.log('ok    ' + seen.size + ' pieces of text on the screens have a Spanish version');
if (twice.length) console.log('Listed more than once in js/i18n.js:\n  ' + twice.join('\n  '));
process.exit(missing.length || twice.length ? 1 : 0);

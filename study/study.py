import json
import os
import re
import threading
import time
from datetime import date, datetime, timedelta
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DATA = Path('/data')
BURST = 120
START = 5
GOAL = 30
TIMER = 30
KINDS = ('notes', 'timer', 'hand')
DID = ('cards', 'words', 'strokes', 'notes', 'summaries', 'rnote', 'read', 'claude')
LOG_DAYS = 28
lock = threading.Lock()
PAGE = '''<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>study</title>
<style>
* { box-sizing: border-box; border-radius: 0; font: inherit; color: inherit; }
body { max-width: 24em; margin: 0 auto; padding: 2em 1em; background: #2e3440; color: #d8dee9; font: 16px/1.6 'Geist Mono', 'SF Mono', Consolas, monospace; }
form { display: flex; gap: 0.5em; align-items: center; margin-bottom: 2em; }
input, button { padding: 0.5em; background: transparent; border: 1px solid #4c566a; }
input, form span { flex: 1; min-width: 0; }
input::placeholder { color: #7b88a1; }
button { color: #88c0d0; cursor: pointer; }
table { width: 100%; border-collapse: collapse; }
td { padding: 0; text-align: right; }
td:first-child { text-align: left; }
tr:first-child, td:nth-child(2), td:nth-child(3), small { color: #a3abb9; }
tr:nth-child(2) td:last-child { color: #88c0d0; }
</style>
'''


def num(v, top=1440):
    try:
        return max(0, min(top, round(float(v))))
    except (TypeError, ValueError, OverflowError):
        return 0


def sessions(log):
    out = []
    for s in log[:60] if isinstance(log, list) else []:
        if not isinstance(s, dict):
            continue
        subjects, did = s.get('subjects'), s.get('did')
        at, to = (v if re.fullmatch(r'\d\d:\d\d', v := str(s.get(n))) else '' for n in ('at', 'to'))
        out.append({
            'at': at, 'to': to, 'min': num(s.get('min')),
            'subjects': [str(x)[:40] for x in subjects[:10]] if isinstance(subjects, list) else [],
            'how': s['how'] if s.get('how') in KINDS else 'hand',
            'did': {n: num(did[n], 99999) for n in DID if did.get(n)} if isinstance(did, dict) else {},
        })
    return out


def clean(days):
    out = {}
    for k, v in days.items():
        if not re.fullmatch(r'\d{4}-\d\d-\d\d', k) or not isinstance(v, dict):
            continue
        subjects = v.get('subjects')
        subjects = list(subjects.items())[:30] if isinstance(subjects, dict) else []
        out[k] = {n: num(v.get(n)) for n in KINDS} | {'subjects': {s[:40]: num(m) for s, m in subjects}}
        out[k] |= {'min': sum(out[k][n] for n in KINDS), 'cards': num(v.get('cards')), 'log': sessions(v.get('log'))}
    return out


def update(me, days, now):
    today, yesterday = (str(date.fromtimestamp(now) - timedelta(n)) for n in (0, 1))
    me.pop('page', None)
    me.pop('timer', None)
    if not me.get('joined'):
        base = {n: days.get(today, {}).get(n, 0) for n in KINDS}
        old = {k: {'min': v['min'], 'subjects': v['subjects']} for k, v in days.items() if k <= today}
        return {'joined': today, 'at': now, 'budget': START, 'base': base, 'days': old}, 0
    me['budget'] = min(BURST, me['budget'] + max(0, now - me['at']) / 60)
    me['at'] = now
    held = 0
    for k in (yesterday, today):
        if k < me['joined'] or k not in days:
            continue
        v = days[k]
        for n in KINDS:
            v[n] = max(0, v[n] - (me['base'][n] if k == me['joined'] else 0))
        had = me['days'].get(k, {}).get('count', 0)
        want = max(0, v['notes'] + v['timer'] - had)
        add = min(want, int(me['budget']))
        me['budget'] -= add
        held += want - add
        me['days'][k] = v | {'count': had + add}
    return me, held


def start(me, subject, now):
    if not me.get('joined'):
        me |= {'joined': str(date.fromtimestamp(now)), 'at': now, 'budget': START, 'base': dict.fromkeys(KINDS, 0), 'days': {}, 'page': True}
    if me.get('page') and not me.get('timer'):
        me['timer'] = {'start': now, 'subject': ' '.join(subject.lower().split())[:40]}


def stop(me, now):
    timer = me.pop('timer')
    mins = min(TIMER, int((now - timer['start']) / 60))
    if mins < 1:
        return
    empty = {'min': 0, 'subjects': {}, 'timer': 0, 'count': 0}
    at, to = (datetime.fromtimestamp(t).strftime('%H:%M') for t in (timer['start'], timer['start'] + mins * 60))
    v = me['days'].setdefault(str(date.fromtimestamp(timer['start'])), empty)
    for n in ('min', 'timer', 'count'):
        v[n] += mins
    v.setdefault('log', []).append({'at': at, 'to': to, 'min': mins, 'subjects': [timer['subject']] if timer['subject'] else [], 'how': 'timer', 'did': {}})
    if timer['subject']:
        v['subjects'][timer['subject']] = v['subjects'].get(timer['subject'], 0) + mins


def dur(m):
    return f'{m // 60}h{m % 60:02}m' if m >= 60 else f'{m}m' if m else '-'


def streak(days, today):
    done = lambda n: sum(days.get(str(today - timedelta(n)), {}).get(k, 0) * w for k, w in (('min', 1), ('hand', -1))) >= GOAL
    n = 1
    while done(n):
        n += 1
    return n - 1 + done(0)


def page(everyone, name, now):
    me, today = everyone.get(name, {}), date.fromtimestamp(now)
    monday, timer, out = str(today - timedelta(today.weekday())), me.get('timer'), PAGE
    if timer:
        left = max(1, TIMER - int((now - timer['start']) / 60))
        out += f'<meta http-equiv="refresh" content="60"><form method="post"><span>{escape(timer["subject"] or "studying")}</span><small>{left} min left</small><button name="stop">stop</button></form>'
    elif me.get('page') or not me.get('joined'):
        subjects = sorted({s for v in me.get('days', {}).values() for s in v['subjects']})
        out += f'<form method="post"><input name="subject" list="subjects" placeholder="subject" maxlength="40" autocomplete="off" required><datalist id="subjects">{"".join(f"<option>{escape(s)}" for s in subjects)}</datalist><button>start {TIMER} min</button></form>'
    rows = []
    for n, f in everyone.items():
        if f.get('joined'):
            days = f['days']
            rows.append((sum(v.get('count', 0) for k, v in days.items() if k >= monday), n, streak(days, today), days.get(str(today), {}).get('count', 0)))
    out += '<table><tr><td>friends<td>streak<td>today<td>week'
    for week, n, run, now_ in sorted(rows, key=lambda r: (-r[0], r[1])):
        out += f'<tr><td>{n}<td>{f"{run}d" if run else "-"}<td>{dur(now_)}<td>{dur(week)}'
    return out + '</table>'


def load(path):
    try:
        return json.loads(path.read_text('utf8'))
    except (OSError, ValueError):
        return {}


def save(name, me):
    old = str(date.today() - timedelta(LOG_DAYS))
    for k, v in me.get('days', {}).items():
        if k < old:
            v.pop('log', None)
    new = DATA / f'{name}.new'
    new.write_text(json.dumps(me), 'utf8')
    os.replace(new, DATA / f'{name}.json')


class Study(BaseHTTPRequestHandler):
    timeout = 30

    def reply(self, code, data, **headers):
        html = isinstance(data, str)
        body = (data if html else json.dumps(data)).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'text/html; charset=utf-8' if html else 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        for k, v in headers.items():
            self.send_header(k.replace('_', '-'), v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url, now = urlsplit(self.path), time.time()
        if url.path != '/':
            return self.reply(404, {})
        key = re.fullmatch('key=([A-Za-z0-9+/=]+)', url.query)
        if key:
            return self.reply(303, '', Location='/', Set_Cookie=f'key={key[1]}; Max-Age=31536000; Path=/; HttpOnly; Secure; SameSite=Lax')
        with lock:
            all = {f.stem: load(f) for f in sorted(DATA.glob('*.json'))}
            for n, me in all.items():
                if me.get('timer') and now >= me['timer']['start'] + TIMER * 60:
                    stop(me, now)
                    save(n, me)
        for me in all.values():
            for v in me.get('days', {}).values():
                if 'count' in v:
                    v['count'] = min(v['count'], sum(v.get(n, 0) for n in KINDS))
        if 'text/html' in self.headers.get('Accept', ''):
            return self.reply(200, page(all, self.headers.get('X-User'), now))
        self.reply(200, {n: {'joined': me.get('joined'), 'days': me.get('days', {})} for n, me in all.items()})

    def do_POST(self):
        name, now = self.headers.get('X-User', ''), time.time()
        if self.path != '/' or not re.fullmatch('[a-z0-9]+', name):
            return self.reply(400, {})
        form = parse_qs(self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode('utf8', 'replace'), keep_blank_values=True)
        with lock:
            me = load(DATA / f'{name}.json')
            if 'stop' not in form:
                start(me, form.get('subject', [''])[0], now)
            elif me.get('timer'):
                stop(me, now)
            if me:
                save(name, me)
        self.reply(303, '', Location='/')

    def do_PUT(self):
        name = self.headers.get('X-User', '')
        try:
            days = clean(json.loads(self.rfile.read(int(self.headers['Content-Length'])))['days'])
        except (TypeError, ValueError, KeyError, AttributeError, RecursionError):
            days = None
        if days is None or not re.fullmatch('[a-z0-9]+', name) or self.path != f'/{name}.json':
            return self.reply(400, {})
        with lock:
            me, held = update(load(DATA / f'{name}.json'), days, time.time())
            save(name, me)
        self.reply(200, {'held': held})

    def log_message(self, *_):
        pass


if __name__ == '__main__':
    ThreadingHTTPServer(('', 8083), Study).serve_forever()

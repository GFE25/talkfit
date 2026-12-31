"""build 47：初めての人が迷わないか。初回→招待コード→記録、消した記録を戻す、設定の並び、小さい画面。"""
import http.server, threading, functools, os, json, sys
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = 8843
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()
passed = failed = 0
def check(name, cond, extra=''):
    global passed, failed
    if cond: passed += 1; print('  ✓', name)
    else: failed += 1; print('  ✗', name, extra)
H = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*'}
state = {'member': None}; hits = []
def api(r):
    u = r.request.url; hits.append(u)
    if r.request.method == 'OPTIONS': return r.fulfill(status=204, headers=H)
    if u.endswith('/v1/join'):
        ok = json.loads(r.request.post_data)['code'].upper() == 'GOOD-CODE'
        if ok: state['member'] = {'group': 'HUNDRED', 'name': 'テスト'}
        return r.fulfill(status=200 if ok else 404, json={'member': state['member']} if ok else {'error': 'x'}, headers=H)
    r.fulfill(json={'plan': 'beta', 'voiceAllowed': True, 'inviteOnly': True, 'member': state['member']}, headers=H)
errors = []
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
    def page(w=390, h=844):
        cx = b.new_context(viewport={'width': w, 'height': h}, permissions=['microphone']); pg = cx.new_page()
        pg.on('pageerror', lambda e: errors.append(str(e))); pg.route('**/*workers.dev/**', api)
        pg.goto(f'http://127.0.0.1:{PORT}/index.html', wait_until='domcontentloaded'); pg.wait_for_timeout(900); return pg
    print('初めて開いた人')
    pg = page(); check('最初の画面に「はじめる」が見えている', pg.query_selector('#onboardStartBtn').bounding_box()['y'] + 50 < 844)
    pg.click('#onboardStartBtn'); check('招待制の間は、次にコードを聞く', pg.is_visible('#obCode'))
    pg.fill('#obCode', 'BAD0-CODE'); pg.click('#obJoin'); pg.wait_for_timeout(200)
    check('違うコードは、その場で理由を出す', 'コードが見つかりません' in pg.inner_text('#obErr'), pg.inner_text('#obErr'))
    pg.click('#onboardSkip'); pg.wait_for_timeout(600); check('あとで入れるを選べる', not pg.is_visible('#onboardOverlay'))
    pg.click('#micBtn'); pg.wait_for_timeout(500)
    check('コードが無いまま押すと、話す前に招待コードの画面', pg.is_visible('#ivCode') and pg.evaluate("recState") == 'idle')
    check('音声は送られていない', not any('transcribe' in u for u in hits))
    pg.click('#ivClose'); pg.wait_for_timeout(450)
    pg.click('#manualBtn2'); pg.wait_for_timeout(450); check('手入力はコードなしで使える', pg.is_visible('#mSave')); pg.evaluate('closeSheets()'); pg.wait_for_timeout(450)
    pg.click('#micBtn'); pg.wait_for_timeout(450); pg.fill('#ivCode', 'good-code'); pg.click('#ivGo'); pg.wait_for_timeout(700)
    check('コードを入れると参加できる', pg.evaluate('!inviteMissing()') and not pg.is_visible('#ivCode'))
    pg.click('#micBtn'); pg.wait_for_timeout(800); check('そのまま声の記録が始まる', pg.evaluate('recState') == 'live'); pg.evaluate('stopCapture()')
    print('記録画面')
    for i, w in enumerate((60, 60, 60)): pg.evaluate(f"processTranscript('ベンチプレス{60+i*5}キロ{10-i}回',{{}})"); pg.wait_for_timeout(80)
    y0 = pg.query_selector('#micBtn').bounding_box()['y']; pg.evaluate("document.getElementById('screen-record').scrollTop=9999"); y1 = pg.query_selector('#micBtn').bounding_box()['y']
    check('マイクのボタンは、下まで見ても同じ場所', abs(y0-y1) < 1 and y0 > 600, (y0, y1))
    pg.evaluate("document.querySelectorAll('.set-delete')[1].click()"); n = pg.evaluate('state.sets.length'); pg.click('#toast button'); pg.wait_for_timeout(100)
    check('消した記録を「元に戻す」で戻せる', n == 2 and pg.evaluate("state.sets.map(s=>s.weight).join()") == '60,65,70', pg.evaluate("state.sets.map(s=>s.weight).join()"))
    check('前回・今回の青は1つだけ', pg.evaluate("[topSet([{weight:60,reps:8},{weight:60,reps:8}]), topSet([{weight:60,reps:8},{weight:70,reps:6},{weight:70,reps:8}]).reps]") == [None, 8])
    print('設定')
    pg.click('#settingsBtn'); pg.wait_for_timeout(450); t = pg.inner_text('#sheetSettings')
    check('開発者向けの調整は表に出ない', 'ミリ秒' not in t and 'API' not in t and not pg.is_visible('#silenceMs'))
    pg.click('#advSet > summary'); check('必要な人は開ける', pg.is_visible('#silenceMs'))
    pg.evaluate('closeSheets()'); pg.wait_for_timeout(450)
    print('小さいiPhone（375×667）'); state['member'] = None
    s = page(375, 667); bb = s.query_selector('#onboardStartBtn').bounding_box(); check('初回：ボタンが画面に収まる', bb['y'] + bb['height'] <= 667, bb)
    s.click('#onboardStartBtn'); bb = s.query_selector('#onboardSkip').bounding_box(); check('コード入力も収まる', bb['y'] + bb['height'] <= 667, bb)
    s.click('#onboardSkip'); s.wait_for_timeout(600); check('横にはみ出さない', s.evaluate('document.documentElement.scrollWidth<=innerWidth'))
    check('JSエラーなし', not errors, errors[:3]); b.close()
print(f'\n{passed} passed, {failed} failed'); sys.exit(1 if failed else 0)

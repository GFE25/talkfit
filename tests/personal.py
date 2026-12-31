"""build 49：人ごとの調整。運営から届く調整（Aさん・Bさんで別）、声の大きさと回数の学習、忘れさせる、管理画面の編集。"""
import http.server, threading, functools, os, json, sys, re
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = 8845
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()
SHOT = os.environ.get('SHOT'); passed = failed = 0
def check(name, cond, extra=''):
    global passed, failed
    if cond: passed += 1; print('  ✓', name)
    else: failed += 1; print('  ✗', name, extra)
H = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*'}
errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    def person(tune):
        box = {'tune': tune}; cx = b.new_context(viewport={'width': 390, 'height': 844}); pg = cx.new_page(); pg.on('pageerror', lambda e: errors.append(str(e)))
        def api(r):
            if r.request.method == 'OPTIONS': return r.fulfill(status=204, headers=H)
            r.fulfill(json={'plan': 'beta', 'voiceAllowed': True, 'inviteOnly': True, 'member': {'group': 'HUNDRED', 'name': 'x'}, 'tune': box['tune']}, headers=H)
        pg.route('**/*workers.dev/**', api)
        pg.add_init_script("localStorage.setItem('talkfit_onboarded_v1','1')")
        pg.goto(f'http://127.0.0.1:{PORT}/index.html', wait_until='domcontentloaded'); pg.wait_for_timeout(700); return pg, box
    def say(pg, t, meta='{}'): pg.evaluate(f"t=>processTranscript(t,{meta})", t); pg.wait_for_timeout(60)
    last = lambda pg: pg.evaluate("(()=>{const x=state.sets[state.sets.length-1];return x?[x.exercise,x.weight,x.reps]:null})()")
    hist = lambda pg, w, r, n: pg.evaluate("([w,r,n])=>{for(let i=0;i<n;i++)state.sets.push({id:'h'+i,ts:Date.now()-(3+i%3)*864e5+i*2e5,exercise:'ベンチプレス',weight:w,reps:r+(i%3),seconds:null,transcript:'ベンチプレス',raw:{}});_stats=null}", [w, r, n])

    print('AさんとBさんで別の調整')
    A, abox = person({'rev': 1, 'alias': {'ぺっく': 'ペックデックフライ'}, 'tail': 900, 'sens': 'low', 'note': 'フライの件、直しました'})
    B, _ = person({'rev': 1, 'alias': {'ぺっく': 'チェストプレス'}, 'sens': 'high'})
    say(A, 'ペック40キロ10回'); say(B, 'ペック40キロ10回')
    check('同じ「ペック」が、人によって違う種目になる', (last(A)[0], last(B)[0]) == ('ペックデックフライ', 'チェストプレス'), (last(A), last(B)))
    check('話し終わりを待つ長さも人ごと', A.evaluate('paceTail()') == 900 and B.evaluate('paceTail()') == 650, (A.evaluate('paceTail()'), B.evaluate('paceTail()')))
    check('声の拾い方も人ごと', (A.evaluate('volGate()'), B.evaluate('volGate()')) == (8, 18))
    check('iPhoneの録音にも同じ調整を渡す', A.evaluate('nativeMargin()') == 9 and B.evaluate('nativeMargin()') == 16)
    check('届いたことを本人に知らせる', A.is_visible('#tuneHint')); 
    A.click('#tuneOpen'); A.wait_for_timeout(700); t = A.inner_text('#tuneGroup')
    check('何が変わったか見られる', 'ペックデックフライ' in t and '0.9秒' in t and 'フライの件' in t, t)
    if SHOT: A.screenshot(path=SHOT + '/tune_app.png')
    A.click('#tuneOff'); check('本人が元に戻せる', A.evaluate('volGate()') == 12 and A.evaluate('paceTail()') == 650)
    A.reload(wait_until='domcontentloaded'); A.wait_for_timeout(700); check('戻したら、開き直しても戻ったまま', A.evaluate('tuneOn()') is None and not A.is_visible('#tuneHint'))
    abox['tune'] = {'rev': 2, 'alias': {'ぺっく': 'ケーブルフライ'}}; A.reload(wait_until='domcontentloaded'); A.wait_for_timeout(700)
    say(A, 'ペック30キロ12回'); check('新しい調整が来たら取り込む', last(A)[0] == 'ケーブルフライ', last(A))
    A.evaluate("learnStore().alias[foldKana('ぺっく')]={ex:'ダンベルフライ',n:1,at:1}"); say(A, 'ペック20キロ12回'); check('本人が直して覚えたことが最優先', last(A)[0] == 'ダンベルフライ', last(A))
    abox['tune'] = None; A.reload(wait_until='domcontentloaded'); A.wait_for_timeout(700); check('運営が取り消したら消える', A.evaluate('state.tune') is None)

    print('声の大きさの学習')
    C, _ = person(None)
    C.evaluate('for(let i=0;i<19;i++)voiceLearn(80+i%5)'); check('20回たまるまでは何も見送らない', C.evaluate('voiceFloor()') == 0 and not C.evaluate('tooQuiet(5)'))
    say(C, 'ベンチプレス60キロ10回', '{level:82}'); check('記録できた声だけを覚える', C.evaluate('learnStore().voice.web.length') == 20 and C.evaluate('voiceFloor()') > 40, C.evaluate('voiceFloor()'))
    check('いつもの声は通す', not C.evaluate('tooQuiet(70)')); check('明らかに小さい声は見送る', C.evaluate('tooQuiet(20)'))
    check('すぐ言い直せば必ず通る', not C.evaluate('tooQuiet(20)'))
    C.evaluate("lastQuietAt=0; pendingPartial={text:'60キロ',at:Date.now()}"); check('回数を待っている間は小さくても通す', not C.evaluate('tooQuiet(20)')); C.evaluate('pendingPartial=null')
    C.evaluate("state.tune={rev:9,alias:{},sens:'low'}"); check('「小さい声も拾う」の人は見送らない', C.evaluate('voiceFloor()') == 0); C.evaluate('state.tune=null')

    print('回数の学習')
    D, _ = person(None); hist(D, 70, 7, 9)
    say(D, 'ベンチプレス70キロ18回'); check('いつも7〜9回の人の「18回」は8回', last(D) == ['ベンチプレス', 70, 8], last(D)); check('直したことを画面に出す', '18→8回' in D.inner_text('#transcriptPill'), D.inner_text('#transcriptPill'))
    D.evaluate("lastAddAt=0"); say(D, '違う、18回'); check('本当に18回なら言い直せる', last(D)[2] == 18, last(D))
    D.evaluate("lastAddAt=0"); say(D, 'ベンチプレス70キロ18回'); check('次からは18回のまま', last(D)[2] == 18, last(D))
    E, _ = person(None); hist(E, 70, 7, 9); say(E, 'ベンチプレス30キロ18回'); check('軽い重さで回数が多い日は直さない', last(E)[2] == 18, last(E))
    F, _ = person(None); hist(F, 70, 7, 5); say(F, 'ベンチプレス70キロ18回'); check('履歴が少ないうちは直さない', last(F)[2] == 18, last(F))

    print('忘れさせる')
    F.evaluate("for(let i=0;i<3;i++)state.sets.push({id:'q'+i,ts:Date.now()-864e5*i,exercise:'ダンベルフライ',weight:14,reps:12,transcript:'むねひらき14キロ12回',raw:{}}); _heardN=-1")
    say(F, 'むねひらき14キロ12回'); ok = last(F)[0] == 'ダンベルフライ'
    F.evaluate('openSettings()'); F.wait_for_timeout(450); F.click('#learnList .auto button'); F.evaluate('closeSheets()'); F.wait_for_timeout(400)
    check('自動で覚えた呼び方も消せる', ok and F.evaluate("heardProfile().length") == 0, (ok, F.evaluate("heardProfile()")))

    print('管理画面')
    html = open(ROOT + '/worker/src/admin.html.js', encoding='utf-8').read(); html = html[html.index('String.raw`')+11:html.rindex('`')]
    cx = b.new_context(viewport={'width': 390, 'height': 844}); g = cx.new_page(); g.on('pageerror', lambda e: errors.append('admin: '+str(e))); posts = []
    P = {'key': 'm:AAAA-AAAA', 'name': '<img src=x onerror=window.X=1>', 'code': 'AAAA-AAAA', 'devices': 1, 'maxDevices': 3, 'days7': 1, 'days28': 1, 'sets28': 3, 'voice28': 3, 'minutes28': 1, 'week2': None, 'feedback': 1, 'open': 1, 'build': 49, 'platform': 'app', 'tune': {'alias': {'フライ': 'ダンベルフライ'}, 'sens': 'low'}}
    def adm(r):
        u = r.request.url
        if u.endswith('/admin/x'): return r.fulfill(body=html, content_type='text/html; charset=utf-8')
        if u.endswith('/stats'): return r.fulfill(json={'today': {'minutes': 0, 'limitMinutes': 600, 'usd': 0}, 'events': [], 'dau': [], 'newDevices': [], 'voiceDays': []})
        if u.endswith('/feedback'): return r.fulfill(json={'items': [{'id': '1', 'device_id': 'abcdef', 'created_at': 1, 'kind': 'misheard', 'text': 'フライが違う', 'status': 'new', 'reply': '', 'member': 'Aさん', 'code': 'AAAA-AAAA', 'platform': 'app', 'build': 49}], 'ratings': []})
        if u.endswith('/tune'): posts.append(json.loads(r.request.post_data)); return r.fulfill(json={'status': 200, 'tune': posts[-1]['tune']})
        return r.fulfill(json={'people': [P], 'idleDevices': 0})
    g.route('http://admin.test/**', adm); g.goto('http://admin.test/admin/x'); g.fill('#kk', 'k'); g.click('button.p'); g.wait_for_timeout(300)
    g.click('[data-t=feedback]'); g.click('[data-tune]'); check('報告から、その人の調整を開ける', g.input_value('#ta') == 'フライ=ダンベルフライ' and g.input_value('#ts') == 'low')
    g.fill('#ta', 'フライ'); g.click('#tf button.p'); check('形が違う行は、送る前に教える', not posts and '言い方=種目名' in g.inner_text('#tm'), g.inner_text('#tm'))
    g.fill('#ta', 'フライ＝ペックデックフライ\nむね=ベンチプレス'); g.select_option('#tl', '800'); g.fill('#tn', '直しました'); g.click('#tf button.p'); g.wait_for_timeout(200)
    check('保存すると、その人だけに送る', posts and posts[0] == {'code': 'AAAA-AAAA', 'tune': {'alias': {'フライ': 'ペックデックフライ', 'むね': 'ベンチプレス'}, 'tail': '800', 'sens': 'low', 'note': '直しました'}}, posts)
    if SHOT: g.screenshot(path=SHOT + '/tune_admin.png')
    check('名前に細工があっても安全', g.evaluate('window.X') is None); check('スマホで横にはみ出さない', g.evaluate('document.documentElement.scrollWidth<=innerWidth'))
    check('JSエラーなし', not errors, errors[:3]); b.close()
print(f'\n{passed} passed, {failed} failed'); sys.exit(1 if failed else 0)

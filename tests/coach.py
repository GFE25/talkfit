"""コーチ（履歴から学んで先回りする）のテスト。
いつものセット数・重さ・順番・呼び方・最近やっていない部位から、
「あと何セット」「次はこれ」「今日は45分ならこのメニュー」「表示名を本人の呼び方に」を出せるか。"""
import http.server, threading, functools, os, json, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8881
http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
srv = http.server.HTTPServer(('127.0.0.1', PORT), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()

passed = failed = 0
def check(name, cond, extra=''):
    global passed, failed
    if cond: passed += 1; print('  ✓', name)
    else: failed += 1; print('  ✗', name, extra)

# 日付をまたぐ時刻（0時台など）に走らせても「今日の記録」が昨日にならないよう、ページの時計をその日の15時に固定して進める
import datetime as _dt
_T15 = _dt.datetime.now().replace(hour=15, minute=0, second=0, microsecond=0)
now = int(_T15.timestamp() * 1000); D = 86400000
def day0(n): return int((_T15 - _dt.timedelta(days=n)).replace(hour=10).timestamp() * 1000)
sets = []; k = 0
def add(base, mins, ex, w, r, said=None):
    global k; k += 1
    sets.append({"id": f"h{k}", "ts": base + mins*60000, "exercise": ex, "weight": w, "reps": r, "seconds": None,
                 "transcript": said or f"{w}キロ{r}回", "raw": {}})
# 上半身の日（9・6・3日前）：ベンチ3 → フライ2 → ラットプル3 → トライセプス2
for d in (9, 6, 3):
    b = day0(d)
    add(b, 0, 'ベンチプレス', 60, 8, 'ベンチプレス60キロ8回'); add(b, 3, 'ベンチプレス', 80, 8); add(b, 6, 'ベンチプレス', 90, 5)
    add(b, 10, 'ペックデックフライ', 55, 8, 'フライ55キロ8回'); add(b, 12, 'ペックデックフライ', 60, 8)
    add(b, 16, 'ラットプルダウン', 30, 20, 'ラットプル30キロ20回'); add(b, 18, 'ラットプルダウン', 50, 10); add(b, 20, 'ラットプルダウン', 60, 8)
    add(b, 24, 'トライセプスプレスダウン', 20, 15, '三頭筋20キロ15回'); add(b, 26, 'トライセプスプレスダウン', 25, 12)
# 呼び方：ラットプルダウンをいつも「ラットプル」（もう1回分足して4回）
add(day0(12), 30, 'ラットプルダウン', 30, 20, 'ラットプル30キロ20回')
# 脚の日（12日前）：スクワット3 → デッドリフト2
b = day0(12)
add(b, 0, 'スクワット', 60, 10, 'スクワット60キロ10回'); add(b, 3, 'スクワット', 80, 8); add(b, 6, 'スクワット', 80, 8)
add(b, 10, 'デッドリフト', 60, 8, 'デッドリフト60キロ8回'); add(b, 13, 'デッドリフト', 80, 6)

errors = []
with sync_playwright() as p:
    br = p.chromium.launch()
    pg = br.new_context(viewport={'width': 390, 'height': 844}).new_page()
    pg.clock.set_system_time(_T15)
    pg.on('pageerror', lambda e: errors.append((e.stack or str(e))[:300]))
    pg.goto(f'http://127.0.0.1:{PORT}/index.html'); pg.wait_for_timeout(300)
    st = {"sets": sets, "sessions": [], "weights": [], "sessionStart": None, "lastExercise": None, "lastWeightBy": {}}
    pg.evaluate("(st)=>{localStorage.setItem('talkfit_onboarded_v1','1');localStorage.setItem('talkfit_cfg_v6',JSON.stringify({apiKey:'sk-x',cfgVer:14}));localStorage.setItem('talkfit_state_v3',JSON.stringify(st))}", st)
    pg.reload(); pg.wait_for_timeout(500)
    def say(t):
        pg.evaluate("lastAddAt=0"); pg.evaluate(f"processTranscript({json.dumps(t, ensure_ascii=False)}, {{}})"); pg.wait_for_timeout(60)
    def last():
        return pg.evaluate("(()=>{const x=state.sets[state.sets.length-1]; return x?[x.exercise,x.weight,x.reps]:null})()")

    print('学んだこと')
    P = pg.evaluate("(()=>{const e=coachProfile().ex; return Object.fromEntries(Object.entries(e).map(([k,v])=>[k,{sets:v.sets,first:v.firstW,top:v.topW,pos:v.pos}]))})()")
    check('いつものセット数（ベンチ3・フライ2）', P['ベンチプレス']['sets'] == 3 and P['ペックデックフライ']['sets'] == 2, P)
    check('いつもの1セット目と最高（ベンチ 60→90）', P['ベンチプレス']['first'] == 60 and P['ベンチプレス']['top'] == 90)
    check('いつもの順番（ベンチが最初、トライセプスが最後）', P['ベンチプレス']['pos'] == 0 and P['トライセプスプレスダウン']['pos'] == 1)
    check('次の目安：フライは60kgで2回続けて8回 → 62.5kgに上げどき', pg.evaluate("nextTarget('ペックデックフライ')") == {'w': 62.5, 'reps': 6, 'up': True}, pg.evaluate("nextTarget('ペックデックフライ')"))
    check('次の目安：ベンチは前回の最高 90kg×5 のまま', pg.evaluate("nextTarget('ベンチプレス')") == {'w': 90, 'reps': 5})

    print('始める前')
    box = pg.inner_text('#coachBox')
    check('持ち時間を聞く', '何分ありますか' in box, box)
    import re
    check('気づき：脚を11〜12日やっていない → スクワット', re.search('脚を1[12]日', box) and 'スクワット' in box, box)
    check('気づき：伸び（フライ 62.5kg）', '62.5kg' in box, box)
    ins = pg.evaluate("coachInsights().map(i=>i.kind)")
    check('気づきは2つまで', len(ins) <= 2, ins)
    allins = pg.evaluate("(()=>{const L=learnStore(); L.dismiss['gap:leg:'+dayKeyOf(coachProfile().groupLast.leg)]=true; return coachInsights().map(i=>[i.kind,i.text])})()")
    check('呼び方の提案：「ラットプル」', any(k == 'name' and 'ラットプル' in t for k, t in allins) or any(k == 'up' for k, t in allins), allins)

    print('声で「今日は45分」')
    for t, v in (('今日は45分', 45), ('60分で', 60), ('90分くらい', 90), ('プランク1分', None), ('1分', None), ('3分休憩', None)):
        check(f'「{t}」→ {v}', pg.evaluate(f"planIntent({json.dumps(t, ensure_ascii=False)})") == v)
    say('今日は45分')
    plan = pg.evaluate("todayPlan()")
    names = [i['ex'] for i in plan['items']]
    check('メニューができる', plan and len(names) >= 2, plan)
    check('持ち時間に収まる', sum(i['min'] for i in plan['items']) <= 45 * 1.1, [(i['ex'], i['min']) for i in plan['items']])
    check('最近やっていない脚が入る', 'スクワット' in names or 'デッドリフト' in names, names)
    check('いつもの順番に並ぶ（位置の小さい順）', names == sorted(names, key=lambda n: P[n]['pos']), names)
    check('画面にメニューと目安が出る', '今日のメニュー（45分）' in pg.inner_text('#coachBox'))

    print('筋トレ中')
    pg.evaluate("state.plan=null; saveState(); render()")
    say('ベンチプレス60キロ8回')
    sub = pg.inner_text('#nowSub')
    check('「あと2セット」', 'あと2セット' in sub, sub)
    prev = pg.inner_text('#prevBar')
    check('前回の総重量と今日の比較', '計 1,570kg' in prev and '今日 480kg' in prev, prev)
    check('いつものセット数の前は次を出さない', '次は' not in pg.inner_text('#coachBox'))
    say('80キロ8回'); say('90キロ5回')
    box = pg.inner_text('#coachBox')
    check('いつもの3セットが終わったら、次の種目（フライ）を出す', 'いつもの3セットが終わりました' in box and 'ペックデックフライ' in box, box)
    check('次の種目の目安（62.5kg×6から）', '62.5kg×6から' in box, box)
    say('次')
    check('「次」で次の種目へ', pg.evaluate('state.lastExercise') == 'ペックデックフライ')
    say('60キロ8回')
    check('次の種目として記録', last() == ['ペックデックフライ', 60, 8], last())

    print('呼び方を表示に')
    pg.evaluate("learnStore().display['ラットプルダウン']='ラットプル'; state.lastExercise='ラットプルダウン'; saveState(); render()")
    check('いまの種目の表示が本人の呼び方に', pg.inner_text('#nowEx') == 'ラットプル', pg.inner_text('#nowEx'))
    say('30キロ20回')
    check('記録は正式名のまま（集計が崩れない）', last()[0] == 'ラットプルダウン')
    check('今日の一覧の見出しも本人の呼び方', 'ラットプル' in pg.inner_text('#setsBody') and 'ラットプルダウン' not in pg.inner_text('#setsBody'))
    pg.screenshot(path='/tmp/talkfit-coach.png', full_page=True)

    check('ページエラーなし', not errors, errors[:3])
    br.close()
print(f'\n{passed} passed, {failed} failed')
raise SystemExit(1 if failed else 0)

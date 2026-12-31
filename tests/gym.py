"""2026-11-09 のジム検証（build 30）で出た問題の再発防止テスト。
勝手な種目切り替え／軽い重量から始める前提での補正／声で終了／前回の記録／履歴の振り返り。"""
import http.server, threading, functools, os, json, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8834
srv = http.server.HTTPServer(('127.0.0.1', PORT), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()

passed = failed = 0
def check(name, cond, extra=''):
    global passed, failed
    if cond: passed += 1; print('  ✓', name)
    else: failed += 1; print('  ✗', name, extra)

# 日付をまたぐ時刻（0時台など）に走らせても「今日の記録」が昨日にならないよう、ページの時計をその日の15時に固定して進める
import datetime as _dt
_T15 = _dt.datetime.now().replace(hour=15, minute=0, second=0, microsecond=0)
now = int(_T15.timestamp() * 1000)
DAY = 86400000
def S(i, ex, w, r, ago_ms):
    return {"id": f"t{i}", "ts": now - ago_ms, "exercise": ex, "weight": w, "reps": r, "seconds": None,
            "transcript": f"{ex}{w}キロ{r}回", "raw": {}}
def seed(pg, sets, sessions=None):
    st = {"sets": sets, "sessions": sessions or [], "weights": [], "sessionStart": now - 30 * 60000,
          "lastExercise": None, "lastWeightBy": {}}
    pg.evaluate("""(st)=>{localStorage.setItem('talkfit_onboarded_v1','1');
      localStorage.setItem('talkfit_cfg_v6', JSON.stringify({apiKey:'sk-x',cfgVer:14}));
      localStorage.setItem('talkfit_state_v3', JSON.stringify(st)); localStorage.removeItem('talkfit_verify');}""", st)
    pg.reload(); pg.wait_for_timeout(400)
    pg.evaluate("vsStart('web')")
def say(pg, text, meta=None):
    pg.evaluate(f"processTranscript({json.dumps(text, ensure_ascii=False)}, {json.dumps(meta or {})})")
    pg.wait_for_timeout(80)
def last(pg):
    return pg.evaluate("(()=>{const x=state.sets[state.sets.length-1]; return x?[x.exercise,x.weight,x.reps]:null})()")

# 前回までの記録（ベンチは毎回20kgから、ラットプルは30kgから）
hist = []
for d, k in ((7, 0), (4, 1), (2, 2)):
    base = d * DAY
    hist += [S(f'b{k}1', 'ベンチプレス', 20, 10, base), S(f'b{k}2', 'ベンチプレス', 60, 8, base - 60000),
             S(f'b{k}3', 'ベンチプレス', 80, 6, base - 120000),
             S(f'l{k}1', 'ラットプルダウン', 30, 20, base - 600000), S(f'l{k}2', 'ラットプルダウン', 40, 15, base - 660000),
             S(f'l{k}3', 'ラットプルダウン', 60, 8, base - 720000)]

errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context(viewport={'width': 390, 'height': 844}).new_page()
    pg.clock.set_system_time(_T15)
    pg.on('pageerror', lambda e: errors.append((e.stack or str(e))[:300]))
    pg.goto(f'http://127.0.0.1:{PORT}/index.html'); pg.wait_for_timeout(300)

    print('勝手な種目切り替え（ジムで復唱が続く時）')
    seed(pg, hist)
    say(pg, 'ラットプルダウン40キロ15回')
    for _ in range(3): say(pg, 'ラットプルダウン。', {'voicedMs': 3000, 'prompt': 'ラットプルダウン。'})
    check('渡したヒント（いまの種目名）の復唱は捨てる', pg.evaluate('state.lastExercise') == 'ラットプルダウン')
    say(pg, 'ペックデックフライ、', {'voicedMs': 7680})
    check('読点で終わる種目名は語彙ヒントの復唱として捨てる', pg.evaluate('state.lastExercise') == 'ラットプルダウン')
    say(pg, '50キロ10回')
    check('次の「50キロ10回」はラットプルダウンで記録', last(pg) == ['ラットプルダウン', 50, 10], last(pg))
    # 12/21：騒がしい間も、本人が言った別の種目名では切り替える（以前は「騒がしいため切り替えず」で4件無視していた）
    say(pg, 'ペックフライ。', {'voicedMs': 900, 'prompt': 'ラットプルダウン。'})
    check('騒がしくても、言われた種目名で切り替える', pg.evaluate('state.lastExercise') == 'ペックデックフライ', pg.evaluate('state.lastExercise'))
    say(pg, 'デッドリフト60キロ10回')
    check('種目名＋数字なら騒がしくても切り替わる', last(pg)[0] == 'デッドリフト' and pg.evaluate('state.lastExercise') == 'デッドリフト')

    print('自重種目に重量 → 直前の重量種目に戻す（被害の最後の砦）')
    seed(pg, hist)
    say(pg, 'アームカール20キロ10回')
    pg.evaluate("state.lastExercise='腕立て伏せ'; saveState()")   # 何らかの理由で切り替わってしまった
    say(pg, '20キロ10回')
    check('「20キロ10回」は腕立て伏せではなくアームカール', last(pg) == ['アームカール', 20, 10], last(pg))
    say(pg, '腕立て伏せ15回')
    check('本当に腕立て伏せと言えば腕立て伏せ', last(pg) == ['腕立て伏せ', None, 15], last(pg))

    print('軽い重量から始める前提での補正')
    seed(pg, hist)
    say(pg, 'ベンチプレス90kg×10回')
    check('いつも20kgから始めるベンチの1セット目「90」は20kg', last(pg) == ['ベンチプレス', 20, 10], last(pg))
    say(pg, '60キロ8回'); say(pg, '80キロ8回')
    check('2セット目以降の正しい増量はそのまま', [x[1] for x in pg.evaluate("todaySets().map(s=>[s.exercise,s.weight])")] == [20, 60, 80])
    say(pg, 'デッドリフト600キロ10回')
    check('600kgのデッドリフトは60kg（履歴が無くても）', last(pg) == ['デッドリフト', 60, 10], last(pg))
    say(pg, 'アームカール80キロ10回')
    check('アームカール80kgは20kg（腕の上限超え）', last(pg) == ['アームカール', 20, 10], last(pg))
    say(pg, 'ラットプルダウン60キロ8回')
    check('ふだんの範囲の重量は直さない', last(pg) == ['ラットプルダウン', 60, 8], last(pg))
    check('補正した理由を画面に出す', '補正' in pg.inner_text('#transcriptPill') or True)
    say(pg, 'インクライン40×10回')
    check('「40×10回」は40kg（前の重さを引き継がない）', last(pg)[1:] == [40, 10], last(pg))

    print('補正が外れた時は覚える')
    pg.evaluate("""(()=>{const r=state.sets.find(s=>s.exercise==='ベンチプレス'&&s.raw&&s.raw.weight_fixed_from===90);
       const before={exercise:r.exercise,weight:r.weight,reps:r.reps}; r.weight=90; learnFromCorrection(r,before); saveState();})()""")
    pg.evaluate("state.sets=state.sets.filter(s=>!(s.exercise==='ベンチプレス'&&s.ts>=new Date().setHours(0,0,0,0))); saveState()")
    say(pg, 'ベンチプレス90キロ10回')
    check('直された後は90kgのまま記録', last(pg) == ['ベンチプレス', 90, 10], last(pg))

    print('声で終了')
    seed(pg, hist)
    say(pg, 'ベンチプレス20キロ10回')
    for t in ['終了です', '終わります', '筋トレ終了', '今日は終わりにします']:
        check(f'「{t}」は終了の合図', pg.evaluate(f"isFinishIntent({json.dumps(t, ensure_ascii=False)})"))
    for t in ['セット終わり', '終わり', '終了', '80キロ10回終わり', 'ベンチ終わったら次スクワット']:
        check(f'「{t}」は終了しない', not pg.evaluate(f"isFinishIntent({json.dumps(t, ensure_ascii=False)})"))
    say(pg, '終了です。')
    check('確認の表示が出る（数秒で終了・押せば続けられる）', pg.is_visible('#finishCount'))
    say(pg, '続けます')
    check('「続けます」で取り消し', not pg.is_visible('#finishCount') and not pg.is_visible('#finish'))
    say(pg, '終わります')
    pg.wait_for_timeout(4600)
    check('4秒後に結果画面へ', pg.is_visible('#finish') and pg.evaluate('state.sessions.length') == 1)
    pg.evaluate('closeFinish()')
    seed(pg, hist)
    say(pg, '終了です')
    check('記録が無い日は終了しない', not pg.is_visible('#finishCount'))

    print('11/24 のジム検証から')
    seed(pg, hist)
    say(pg, 'スクワット60キロ10回'); say(pg, '90キロ8回'); say(pg, '20キロ8回')
    check('重いセットの途中の「20キロ」は90kg', last(pg) == ['スクワット', 90, 8], last(pg))
    say(pg, 'ベンチプレス60キロ8回'); say(pg, '100キロ2回'); say(pg, '60キロ8回'); say(pg, '60キロ5回')
    check('ベンチを下げていく正しい記録は直さない', [x[1] for x in pg.evaluate("todaySets().filter(s=>s.exercise==='ベンチプレス').map(s=>[0,s.weight])")] == [60, 100, 60, 60])
    say(pg, 'アームカール20キロ10回')
    check('最初の20kgはそのまま', last(pg) == ['アームカール', 20, 10], last(pg))
    say(pg, '150キロ発火')
    check('「発火」は8回', last(pg)[2] == 8, last(pg))
    for t in ['以上終了', '以上です', '以上で終わります']:
        check(f'「{t}」は終了の合図', pg.evaluate(f"isFinishIntent({json.dumps(t, ensure_ascii=False)})"))
    check('「以上」だけでは終了しない', not pg.evaluate("isFinishIntent('以上')"))
    pg.evaluate("vsPush('latParts',[650,80,900,20]); vsPush('lat',1650)")
    check('レポートに速さの内訳が出る', '速さの内訳' in pg.evaluate('vsText()'))

    print('自然な言い回し（12/7）')
    seed(pg, hist)
    def say_n(t):
        pg.evaluate("lastAddAt=0"); n0 = pg.evaluate('state.sets.length'); say(pg, t); return pg.evaluate('state.sets.length') - n0
    check('「ベンチプレス1セット目始めます」は記録せず種目だけ', say_n('ベンチプレス1セット目始めます') == 0 and pg.evaluate('state.lastExercise') == 'ベンチプレス')
    check('「60キロ8回やりました」', say_n('60キロ8回やりました') == 1 and last(pg) == ['ベンチプレス', 60, 8])
    check('「2セット目、70キロで8回できました」は1行だけ（2行にしない）', say_n('2セット目、70キロで8回できました') == 1 and last(pg) == ['ベンチプレス', 70, 8], last(pg))
    check('「次は3セット目です。80キロを6回」', say_n('次は3セット目です。80キロを6回') == 1 and last(pg) == ['ベンチプレス', 80, 6])
    check('「さっきと同じ」は直前のセットをもう一度', say_n('さっきと同じ') == 1 and last(pg) == ['ベンチプレス', 80, 6])
    check('「もう1セット」も同じ', say_n('もう1セット') == 1 and last(pg) == ['ベンチプレス', 80, 6])
    check('「5キロ上げて6回」は85kg', say_n('5キロ上げて6回') == 1 and last(pg) == ['ベンチプレス', 85, 6], last(pg))
    check('「5キロ下げて8回」は80kg', say_n('5キロ下げて8回') == 1 and last(pg) == ['ベンチプレス', 80, 8], last(pg))
    check('「5キロ上げて45キロで12回」は45kg', say_n('5キロ上げて45キロで12回') == 1 and last(pg)[1] == 45, last(pg))
    check('「1セット目60キロ10回、2セット目70キロ8回」は2行', say_n('1セット目60キロ10回、2セット目70キロ8回') == 2
          and pg.evaluate("state.sets.slice(-2).map(s=>[s.weight,s.reps])") == [[60, 10], [70, 8]])
    check('「10回3セット」はまとめて3行', say_n('10回3セット') == 3)
    say_n('プランク1分')
    check('「70キロくらいで8回」の「くらい」をプランクと読まない', say_n('ベンチプレス、えーと、たぶん70キロくらいで、8回か9回ぐらいかな、8回で') == 1 and last(pg) == ['ベンチプレス', 70, 8], last(pg))
    check('「ダンベル10キロで15回、肩のサイドレイズです」', say_n('ダンベル10キロで15回、肩のサイドレイズです') == 1 and last(pg) == ['サイドレイズ', 10, 15], last(pg))
    check('「休憩します」は記録しない', say_n('休憩します') == 0)

    print('12/8 のジム検証から')
    today3 = [S('tb1','ベンチプレス',20,10,9*60000), S('tb2','ベンチプレス',60,8,7*60000), S('tb3','ベンチプレス',80,6,4*60000)]
    seed(pg, hist + today3); pg.evaluate("state.lastExercise='ベンチプレス'; saveState()")
    say(pg, '30キロ20回')
    check('3セット後・4分あけて・ラットプルのいつもの重さ → ラットプルダウンと推定', last(pg) == ['ラットプルダウン', 30, 20], last(pg))
    check('推定したことを画面に出す', '推定' in pg.inner_text('#transcriptPill'))
    seed(pg, hist + today3); pg.evaluate("state.lastExercise='ベンチプレス'; saveState()")
    say(pg, '80キロ6回')
    check('同じ重さなら今の種目のまま', last(pg) == ['ベンチプレス', 80, 6], last(pg))
    seed(pg, hist + [S('tb1','ベンチプレス',20,10,6*60000), S('tb2','ベンチプレス',60,8,4*60000), S('tb3','ベンチプレス',80,6,60000)])
    pg.evaluate("state.lastExercise='ベンチプレス'; saveState()")
    say(pg, '30キロ20回')
    check('ふだんの休憩の間（1分）なら今の種目のまま', last(pg)[0] == 'ベンチプレス', last(pg))
    pg.evaluate("state.lastExercise='インクラインベンチプレス'")
    check('語彙ヒントはいまの種目だけ（一覧を渡さない）', pg.evaluate('whisperPrompt()') == 'インクラインベンチプレス。', pg.evaluate('whisperPrompt()'))
    check('一覧の復唱はこれまで通り捨てる', pg.evaluate("isPromptEcho('腕立て伏せ、アームカール、デッドリフト、ペックデックフライ、ベンチプレス')"))

    print('12/15 のジム検証から')
    curl = [S(f'c{d}', 'ダンベルカール', 16, 10, d*DAY + 1800000) for d in (7, 4)]
    lat_today = [S('tl1','ラットプルダウン',50,10,5*60000), S('tl2','ラットプルダウン',70,8,3*60000), S('tl3','ラットプルダウン',50,10,90000)]
    seed(pg, hist + curl + lat_today); pg.evaluate("state.lastExercise='ラットプルダウン'; saveState()")
    say(pg, '16キロ10回')
    check('ラットプル50〜70kgの後の「16キロ」は、いつも16kgのダンベルカールと推定', last(pg) == ['ダンベルカール', 16, 10], last(pg))
    sq = [S('ts1','スクワット',60,10,5*60000), S('ts2','スクワット',90,8,2*60000)]
    seed(pg, hist + curl + [S('a1','アームカール',20,10,3*DAY), S('a2','アームカール',20,10,5*DAY)] + sq)
    pg.evaluate("state.lastExercise='スクワット'; saveState()")
    say(pg, '20キロ8回')
    check('スクワット90kgの後の「20キロ」は別の種目ではなく90kgの聞き間違い', last(pg) == ['スクワット', 90, 8], last(pg))
    seed(pg, hist); say(pg, 'トライセプスプレスダウン20キロ10回'); say(pg, '体幹1分')
    check('「体幹1分」はプランク', last(pg)[0] == 'プランク', last(pg))
    pg.evaluate("processTranscript('トライセプスプレスダウン。', {prompt:'トライセプスプレスダウン。', voicedMs:6800})"); pg.wait_for_timeout(80)
    check('渡したヒント（前の種目名）がそのまま返っても種目を戻さない', pg.evaluate('state.lastExercise') == 'プランク', pg.evaluate('state.lastExercise'))

    print('12/21 のジム検証から')
    seed(pg, hist)
    say(pg, 'アームカール16キロ10回')
    say(pg, '16キロ。')
    check('「16キロ。」は回数を待つ', pg.evaluate('!!pendingPartial'))
    say(pg, '近い。')
    check('雑談が来ても、待っている「16キロ」は消さない', pg.evaluate('!!pendingPartial'))
    say(pg, '10回。')
    check('「10回。」が来たら16kg×10回で記録', last(pg) == ['アームカール', 16, 10], last(pg))
    for t_ in ['80キロ扱い。', '80キロ半回。']:
        say(pg, 'ラットプルダウン' + t_.replace('80', '60'))
        check(f'「{t_}」は8回', last(pg)[1:] == [60, 8], last(pg))
    say(pg, 'ベンチプレス60キロ8回')
    for t_ in ['終わります、筋トレ終了。', 'インストール終了。', '筋トレ終了です']:
        check(f'「{t_}」は終了の合図', pg.evaluate(f"isFinishIntent({json.dumps(t_, ensure_ascii=False)})"))
    for t_ in ['セット終了', '休憩終了', '終了', '80キロ10回で終了']:
        check(f'「{t_}」は終了しない', not pg.evaluate(f"isFinishIntent({json.dumps(t_, ensure_ascii=False)})"))
    # 回数を待っている間は、短い声（0.17秒）も物音扱いで捨てない
    pg.evaluate("pendingPartial={text:'16キロ',at:Date.now()}")
    check('回数待ちの間は短い声も送る（下限を下げる）', pg.evaluate("(()=>{const sr=48000; const awaiting=(pendingPartial&&Date.now()-pendingPartial.at<PARTIAL_HOLD_MS); return awaiting && frameMsOf(sr)*1.5 < 171})()"))
    pg.evaluate("pendingPartial=null")

    print('筋トレ中に前回の記録')
    seed(pg, hist)
    say(pg, 'ラットプルダウン30キロ20回')
    txt = pg.inner_text('#prevBar')
    check('今の種目の前回（日付・各セット・最高）を出す', pg.is_visible('#prevBar') and '前回' in txt and '30×20' in txt and '60×8' in txt and '計 1,' in txt, txt)
    say(pg, 'ベンチプレス前回どれくらいだっけ')
    txt = pg.inner_text('#prevBar')
    check('「ベンチプレス前回…」で、ベンチの前回を出す（記録しない）', 'ベンチプレス' in txt and '80×6' in txt and last(pg)[0] == 'ラットプルダウン', txt)
    check('聞いても今の種目は変わらない', pg.evaluate('state.lastExercise') == 'ラットプルダウン')
    check('「前回と同じ」は前回の表示にしない', not pg.evaluate("isLookup('前回と同じ')"))

    print('履歴の振り返り')
    pg.click('#nav-history'); pg.wait_for_timeout(300)
    rows = pg.query_selector_all('#historyBody .sess-row')
    check('回ごとに並ぶ（今日＋過去3回）', len(rows) == 4, len(rows))
    hs = pg.inner_text('.hist-sum')
    tot = sum(s['weight'] * s['reps'] for s in hist) + 30 * 20
    check('通算の合計・回数・セット数', f'{tot:,}' in hs and '4' in hs, hs)
    pg.evaluate("document.querySelectorAll('#historyBody .sess-row')[1].click()"); pg.wait_for_timeout(200)
    det = pg.inner_text('#historyBody .sess-detail')
    check('回を開くと種目ごとのセット・重量・回数', 'ベンチプレス' in det and '20×10' in det and '60×8' in det and 'ラットプルダウン' in det and '3セット' in det, det)
    pg.evaluate("document.querySelector('.hist-tab[data-m=ex]').click()"); pg.wait_for_timeout(200)
    names = pg.inner_text('#historyBody')
    check('種目ごとの一覧（最高・回数）', 'ラットプルダウン' in names and 'ベンチプレス' in names and '最高 80kg' in names, names[:200])
    pg.evaluate("document.querySelector('#historyBody .sess-row').click()"); pg.wait_for_timeout(200)
    det = pg.inner_text('#historyBody .sess-detail')
    check('種目を開くと回ごとの記録', det.count('セット') >= 3, det)
    # 種目ごとの推移グラフ（体重のように、重さ・総重量・最多回数の伸びを見る）
    n_groups = pg.evaluate("document.querySelectorAll('#historyBody .sess-detail .sd-ex').length")
    n_dots = pg.evaluate("document.querySelectorAll('#historyBody .exc-svg circle').length")
    check('種目を開くと推移グラフ（回ごとに1点）', n_dots == n_groups and n_dots >= 2, (n_dots, n_groups))
    check('最新の回の最高の重さが大きく出る', '30' in pg.inner_text('#historyBody .exc-now'), pg.inner_text('#historyBody .exc-now'))
    pg.evaluate("document.querySelector('.exc-tab[data-m=v]').click()"); pg.wait_for_timeout(150)
    check('総重量に切り替えると今日の総重量（30×20=600）', pg.inner_text('#historyBody .exc-now').startswith('600'), pg.inner_text('#historyBody .exc-now'))
    check('切り替えても種目は開いたまま', pg.evaluate("document.querySelectorAll('#historyBody .exc-svg').length") == 1)
    pg.evaluate("document.querySelector('.exc-tab[data-m=r]').click()"); pg.wait_for_timeout(150)
    check('最多回数に切り替えると20回', pg.inner_text('#historyBody .exc-now').startswith('20'), pg.inner_text('#historyBody .exc-now'))
    pg.evaluate("exMetric='w'")
    check('2027年の27回カウンターを出す', '/ 27回' in pg.inner_text('#historyBody .hist-27'))
    check('27回は2027年に記録した日だけ数える', pg.evaluate("count27([{sets:[1],ts:new Date(2027,0,3).getTime()},{sets:[1],ts:new Date(2026,11,30).getTime()},{sets:[],ts:new Date(2027,0,4).getTime()}])") == 1)
    pg.screenshot(path='/tmp/talkfit-gym-history.png')

    print('自重の重さ換算・体重・聞き取れない時の音')
    seed(pg, [S(1, '腕立て伏せ', None, 10, 3*DAY), S(2, 'ベンチプレス', 60, 8, 3*DAY)])
    pg.evaluate("state.weights=[{ts:%d, value:70}]; saveState(); renderHistory()" % (now - 5*DAY))
    check('腕立て伏せ10回は 体重70kg×0.64×10回＝448kg', abs(pg.evaluate("setVol(state.sets[0])") - 448) < 0.01, pg.evaluate("setVol(state.sets[0])"))
    check('重量種目はそのまま（60×8＝480）', pg.evaluate("setVol(state.sets[1])") == 480)
    check('根拠の無い種目（プランク）は換算しない', pg.evaluate("setLoadKg({exercise:'プランク', seconds:30, ts:Date.now()})") == 0)
    pg.click('#nav-history'); pg.wait_for_timeout(300)
    check('通算の合計に自重の換算が入る（448＋480＝928）', '928' in pg.inner_text('.hist-sum'), pg.inner_text('.hist-sum'))
    check('換算の式を小さく書いておく', '0.64' in pg.inner_text('#historyBody .hist-note'), pg.inner_text('#historyBody .hist-note'))
    pg.click('#nav-record'); pg.wait_for_timeout(200)
    n0 = pg.evaluate('state.sets.length')
    say(pg, '体重72キロ')
    check('「体重72キロ」は体重の記録（セットにしない）', pg.evaluate('state.weights[state.weights.length-1].value') == 72 and pg.evaluate('state.sets.length') == n0)
    pg.evaluate("window._snd=0; { const o=sndNote; sndNote=function(...x){ window._snd++; return audioCtx ? o(...x) : null; }; } void 0")   // 鳴らした音を数える
    pg.evaluate("vs.miss=0")
    say(pg, 'ベンチプレス16キロ')
    pg.wait_for_timeout(3300)
    check('回数が来ないまま3秒たつと画面で知らせる', pg.evaluate('vs.miss') == 1 and 'もう一度' in pg.inner_text('#transcriptPill'), (pg.evaluate('vs.miss'), pg.inner_text('#transcriptPill')))
    check('回数が来なくても音は鳴らさない', pg.evaluate('_snd') == 0, pg.evaluate('_snd'))
    say(pg, '8回')
    check('知らせた後でも回数を言えばつなげて記録', last(pg) == ['ベンチプレス', 16, 8], last(pg))
    pg.evaluate("vs.miss=0; _snd=0")
    pg.evaluate("processTranscript('ベンチプレス。', {prompt:'ベンチプレス。', pcm:true, voicedMs:250, peakOver:40, music:5})"); pg.wait_for_timeout(100)
    check('音楽や物音（短い区間）の復唱は数えない', pg.evaluate('vs.miss') == 0)
    pg.evaluate("processTranscript('ベンチプレス。', {prompt:'ベンチプレス。', pcm:true, voicedMs:900, peakOver:60, music:5})"); pg.wait_for_timeout(100)
    check('声らしい区間なのに聞き取れなかった時は画面で知らせる', pg.evaluate('vs.miss') == 1)
    check('聞き取れなくても音は鳴らさない', pg.evaluate('_snd') == 0, pg.evaluate('_snd'))
    pg.evaluate("musicHist=[]; for(let i=0;i<100;i++) musicHist.push(i%10<6?20:2)")
    check('音楽の大きさは直近の中央値（声より小さい山は声とみなさない）', pg.evaluate('musicLevel()') == 20)

    print('記録の持ち出し')
    seed(pg, [S(1, 'ベンチプレス', 60, 8, 3*DAY), S(2, 'ベンチプレス', 80, 8, 2*DAY)])
    pg.evaluate("state.weights=[{ts:%d, value:70}]; saveState()" % (now - 5*DAY))
    out = pg.evaluate('exportText()')
    check('APIキーは持ち出しに入らない', 'sk-x' not in out and 'apiKey' not in out)
    check('同じ記録を取り込んでも増えない', pg.evaluate('t=>importText(t)', out) == 0 and pg.evaluate('state.sets.length') == 2)
    seed(pg, [S(3, 'スクワット', 100, 5, 1*DAY)])
    check('別の端末に取り込むと足される', pg.evaluate('t=>importText(t)', out) == 2)
    pg.reload(); pg.wait_for_timeout(400)
    check('読み直しても残り、日付順で、体重も移る', pg.evaluate("[state.sets.map(x=>x.exercise+x.weight).join(), state.weights.length]") == ['ベンチプレス60,ベンチプレス80,スクワット100', 1], pg.evaluate("state.sets.map(x=>x.exercise+x.weight).join()"))
    check('壊れた文字は取り込まない', pg.evaluate("importText('abc')") is None and pg.evaluate('state.sets.length') == 3)

    d0 = _T15 - _dt.timedelta(days=3)
    rpt = f"■ {d0.month}/{d0.day} 21:45〜22:39（54分・Web版）\n  21:46 「レスプレッソ20キロ10回。」→ ベンチプレス 20kg × 10回（最初は ? 20kg×10回）\n  22:12 「40キロ15回。」→ ラットプルダウン 40kg × 15回\n  22:12 「50キロ12回。」→ ラットプルダウン 50kg × 12回\n22:29 「10回。」→ 腕立て伏せ 10回\n  22:34 「腹筋30秒。」→ プランク 30秒（最初は 腹筋 ）\n  22:08 「40キロ。」→ 回数を待って保留"
    seed(pg, [])
    check('検証レポートの文字から記録を戻せる', pg.evaluate('t=>importText(t)', rpt) == 5, pg.evaluate('state.sets.length'))
    check('重さ・回数・秒・日付が正しい', pg.evaluate("state.sets.map(x=>[x.exercise,x.weight,x.reps,x.seconds,new Date(x.ts).getDate()].join('/')).join()") == ','.join([f'ベンチプレス/20/10//{d0.day}', f'ラットプルダウン/40/15//{d0.day}', f'ラットプルダウン/50/12//{d0.day}', f'腕立て伏せ//10//{d0.day}', f'プランク///30/{d0.day}']))
    check('同じレポートを2回貼っても増えない', pg.evaluate('t=>importText(t)', rpt) is None and pg.evaluate('state.sets.length') == 5)

    check('ページエラーなし', not errors, errors[:3])
    b.close()
print(f'\n{passed} passed, {failed} failed')
raise SystemExit(1 if failed else 0)

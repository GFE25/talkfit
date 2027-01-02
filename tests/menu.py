"""build 45：ランニング（距離・ペース）、自分のメニュー、種目の絞り込み、体重の推移、開くたびの言葉、終了時の一言。"""
import http.server, threading, functools, os, json, sys
import datetime as _dt
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8841
SHOT = os.environ.get('SHOT')
srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()
passed = failed = 0
def check(name, cond, extra=''):
    global passed, failed
    if cond: passed += 1; print('  ✓', name)
    else: failed += 1; print('  ✗', name, extra)
T15 = _dt.datetime.fromisoformat(os.environ.get('DATE') or _dt.date.today().isoformat()).replace(hour=15, minute=0, second=0, microsecond=0)
now = int(T15.timestamp()*1000); DAY = 86400000
n = 0
def S(ex, ago, w=None, r=None, sec=None, km=None):
    global n; n += 1
    x = {"id": f"t{n}", "ts": int(now-ago), "exercise": ex, "weight": w, "reps": r, "seconds": sec, "transcript": "x", "raw": {}}
    if km: x["km"] = km
    return x
errors = []
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width':390,'height':844}, device_scale_factor=2)
    pg = ctx.new_page(); pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.clock.install(time=T15)
    pg.goto(f'http://127.0.0.1:{PORT}/index.html')
    def seed(sets, weights=(), **more):
        st = dict({"sets": sets, "sessions": [], "weights": list(weights), "sessionStart": None, "lastExercise": None, "lastWeightBy": {}}, **more)
        pg.evaluate("""st=>{localStorage.setItem('talkfit_onboarded_v1','1');localStorage.setItem('talkfit_cfg_v6',JSON.stringify({apiKey:'sk-x',cfgVer:15}));localStorage.setItem('talkfit_state_v3',JSON.stringify(st));}""", st)
        pg.clock.set_system_time(T15)
        pg.reload(); pg.wait_for_timeout(250)
    def say(t):
        pg.evaluate("t=>processTranscript(t,{})", t); pg.wait_for_timeout(60)
    def last(): return pg.evaluate("(()=>{const x=state.sets[state.sets.length-1];return x?[x.exercise,x.weight,x.reps,x.seconds,x.km??null]:null})()")
    def cnt(): return pg.evaluate("state.sets.length")
    def shot(name, full=False):
        if SHOT: pg.wait_for_timeout(500); pg.screenshot(path=f'{SHOT}/{name}.png', full_page=full)

    print('家で自重の日')
    seed([S('スクワット', 3*DAY, w=80, r=8)], lastWeightBy={'スクワット':80})
    say('自重スクワット20回'); check('自重スクワットに前回のバーベルの重さが付かない', last()[:3]==['自重スクワット',None,20], last())
    say('15回'); check('続けて回数だけでも自重のまま', last()[:3]==['自重スクワット',None,15], last())
    say('腕立て伏せ15回'); say('自重ランジ20回'); check('自重ランジ', last()[:3]==['自重ランジ',None,20], last())
    say('プランク45秒'); check('プランク', last()[3]==45, last())
    say('スクワット25回'); check('「自重」と言わなくても、重さを言っていないスクワットは自重', last()[:3]==['自重スクワット',None,25], last())
    hd = pg.inner_text('#setsHead'); check('合計は回数で出る（kgと書かない）', '95' in hd and '回' in hd and 'kg' not in hd, hd)
    gr = pg.inner_text('#setsBody'); check('種目ごとの合計も回数', 'kg' not in gr and '25回' in gr, gr[:200]); shot('bw_record')
    pg.evaluate("switchTab('summary')"); pg.wait_for_timeout(400); check('まとめも回数', '今日の回数' in pg.inner_text('#screen-summary') and pg.inner_text('#summaryUnit')=='回'); pg.evaluate("switchTab('record')")
    R = pg.evaluate("(()=>{const r=buildReport();return [r.hero.lab,r.hero.val,r.hero.unit,r.tile2[1]]})()"); check('終了画面も回数が主役', R==['今日の回数',95,'回','種目'], R)
    pg.evaluate("finishWorkout()"); pg.wait_for_timeout(1700); check('終了画面に0kgや「重量の記録はありません」を出さない', not __import__('re').search(r'(^|\D)0 ?kg', pg.inner_text('#finish')) and '重量の記録' not in pg.inner_text('#finish'), pg.inner_text('#finish').replace(chr(10),' / ')); shot('bw_finish'); pg.evaluate("closeFinish()"); pg.wait_for_timeout(400)
    say('80キロ8回'); check('自重の途中で重さを言えば、重りのスクワット', last()[:3]==['自重ランジ',None,None] or last()[1]==80, last())
    say('スクワット80キロ8回'); say('スクワット10回'); check('今日重さを言ったスクワットは、回数だけでも同じ重さ', last()[:3]==['スクワット',80,10], last())

    print('ランニング')
    seed([])
    for text, want in [('ランニング5キロ30分', ['ランニング',None,None,1800,5]), ('ランニング 5.2キロ 27分30秒', ['ランニング',None,None,1650,5.2]),
                       ('ジョギング3km', ['ランニング',None,None,None,3]), ('ランニング20分', ['ランニング',None,None,1200,None]),
                       ('ウォーキング1時間10分', ['ウォーキング',None,None,4200,None]), ('エアロバイク 10キロ 25分', ['エアロバイク',None,None,1500,10]),
                       ('ランニング 10キロ 5分30秒ペース', ['ランニング',None,None,3300,10]), ('ローイングマシン 2000メートル 8分', ['ローイングマシン',None,None,480,2])]:
        say(text); check(f'「{text}」', last()==want, last())
    seed([])
    say('ランニング'); say('5キロ'); check('種目を言ってから「5キロ」も距離', last()==['ランニング',None,None,None,5], last())
    say('28分'); check('続けて「28分」は同じ1本にまとまる', last()==['ランニング',None,None,1680,5] and cnt()==1, last())
    pg.clock.set_system_time(T15 + _dt.timedelta(minutes=5))
    say('60キロ'); check('走った後の「60キロ」だけでは60km走ったことにしない', cnt()==1, last())
    say('ベンチプレス60キロ8回'); check('ベンチの「60キロ」は重さのまま', last()==['ベンチプレス',60,8,None,None], last())
    say('同じで'); check('ベンチの繰り返し', last()[:3]==['ベンチプレス',60,8], last())
    say('プランク60秒'); check('プランクは秒のまま', last()==['プランク',None,None,60,None], last())
    say('ランニング5キロ30分'); 
    check('最後の記録に距離とペース', '5' in pg.inner_text('#stamp') and '6:00' in pg.inner_text('#stamp'), pg.inner_text('#stamp'))
    say('違う、6キロ'); check('声で距離を直せる', last()[4]==6, last())

    print('手入力')
    pg.evaluate("openSetSheet(state.sets[state.sets.length-1])"); pg.wait_for_timeout(420)
    check('直す画面に距離と分が入っている', pg.input_value('#mKm')=='6' and pg.input_value('#mM')=='30', (pg.input_value('#mKm'), pg.input_value('#mM')))
    check('走る種目では重さと回数を出さない', not pg.is_visible('#mR') and not pg.is_visible('#mW'))
    shot('manual_run'); pg.fill('#mKm','7.5'); pg.fill('#mS','20'); pg.click('#mSave'); pg.wait_for_timeout(400)
    check('手で直した距離と時間', last()[3:]==[1820,7.5], last())

    print('種目の一覧と自分のメニュー')
    pg.evaluate("openSetSheet(null)"); pg.wait_for_timeout(420); pg.click('#mExBtn'); pg.wait_for_timeout(420)
    few = pg.evaluate("document.querySelectorAll('#pkList .pk-item').length")
    check('最初は代表的な種目だけ', few < 60 and 'スモウデッドリフト' not in pg.inner_text('#pkList'), few); shot('picker')
    pg.fill('#pkSearch','スモウ'); check('絞った種目も検索で出る', 'スモウデッドリフト' in pg.inner_text('#pkList'))
    pg.fill('#pkSearch',''); pg.click('#pkMore'); check('「すべて見る」で全部', pg.evaluate("document.querySelectorAll('#pkList .pk-item').length") > 90)
    pg.fill('#pkSearch','ケトルベルスイング'); pg.click('#pkNew'); pg.wait_for_timeout(420)
    check('探した名前が入った状態で開く', pg.input_value('#meN')=='ケトルベルスイング')
    pg.click('#meG [data-g=leg]'); pg.fill('#meGoal','15'); shot('my_ex'); pg.click('#meSave'); pg.wait_for_timeout(450)
    check('追加すると、そのまま選ばれる', pg.input_value('#mEx')=='ケトルベルスイング' and pg.input_value('#mR')=='15', pg.input_value('#mEx'))
    pg.evaluate("closeSheets()"); pg.wait_for_timeout(400)
    say('ケトルベルスイング 16キロ 20回'); check('自分のメニューを声で', last()[:3]==['ケトルベルスイング',16,20], last())
    check('部位も分かる', pg.evaluate("groupOf('ケトルベルスイング')")=='leg')
    def add(name, g, k, u='', goal=''):
        pg.evaluate("""([n,g,k,u,goal])=>{openPicker(()=>{});openMyEx(null);meGroup=g;document.getElementById('meN').value=n;document.getElementById('meK').value=k;document.getElementById('meU').value=u;document.getElementById('meGoal').value=goal;document.getElementById('meSave').click();closeSheets();}""", [name,g,k,u,goal]); pg.wait_for_timeout(420)
    add('階段ダッシュ','cardio','r','往復','10'); say('階段ダッシュ12往復')
    check('数え方を決められる（往復）', last()[:3]==['階段ダッシュ',None,12] and pg.evaluate("fmtSet(state.sets[state.sets.length-1])")=='12往復', last())
    add('水泳','cardio','d'); say('水泳 1.5キロ 40分'); check('距離の種目も足せる', last()==['水泳',None,None,2400,1.5], last())
    k0 = pg.evaluate("state.myEx.length"); add('ベンチプレス','chest','wr'); check('もうある種目は足せない', pg.evaluate("state.myEx.length")==k0)
    add('<img src=x onerror=window.X=1>','arm','wr'); pg.evaluate("render()"); check('名前に記号を入れても安全', pg.evaluate("window.X")is None and pg.evaluate("state.myEx.every(e=>!/[<>]/.test(e.n))"))
    txt = pg.evaluate("exportText()"); pg.reload(); pg.wait_for_timeout(250)
    say('ケトルベルスイング 20キロ 10回'); check('開き直しても残る', last()[:3]==['ケトルベルスイング',20,10], last())
    pg.evaluate("openPicker(()=>{})"); pg.wait_for_timeout(400); shot('picker_my')
    pg.evaluate("openMyEx('ケトルベルスイング');document.getElementById('meDel').click();closeSheets()"); pg.wait_for_timeout(400)
    check('一覧から外しても記録は読める', 'ケトルベルスイング' not in pg.inner_text('#pkList') and pg.evaluate("groupOf('ケトルベルスイング')")=='leg')
    seed([]); pg.evaluate("t=>importText(t)", txt); check('記録の持ち出しで自分のメニューも移る', pg.evaluate("!!EX_BY_NAME['階段ダッシュ']"))

    print('グラフ')
    runs = [S('ランニング', d*DAY, sec=s, km=k) for d,k,s in ((20,3,1200),(13,4,1500),(6,5,1750),(0.02,5,1680))]
    bench = [S('ベンチプレス', d*DAY-i*200000, w=w, r=r) for d,w in ((24,60),(17,62.5),(10,65),(3,67.5)) for i,r in enumerate((10,8,8))]
    ws = [{"ts": now-d*DAY, "value": round(74.5-0.03*(60-d)+(0.5 if d%3==0 else -0.3),1)} for d in range(60,0,-2)]
    seed(sorted(bench+runs, key=lambda x:x['ts']), ws)
    pg.evaluate("switchTab('history')"); pg.wait_for_timeout(500)
    pg.click('.hist-tab[data-m=ex]'); pg.click('.sess-row[data-k="eランニング"]'); pg.wait_for_timeout(100)
    check('走った距離の推移', pg.inner_text('#historyBody .exc-now').startswith('5') and '最長 5km' in pg.inner_text('#historyBody'), pg.inner_text('#historyBody .exc-now')); 
    pg.click('#historyBody .exc-tab[data-m=p]'); check('ペースの推移（5:36/km）', '5:36' in pg.inner_text('#historyBody .exc-now') and '速い' in pg.inner_text('#historyBody .exc-meta'), pg.inner_text('#historyBody .exc'))
    ys = pg.evaluate("[...document.querySelectorAll('#historyBody .exc-svg circle')].map(c=>+c.getAttribute('cy'))"); check('速いほど上に描く', ys[-1]==min(ys), ys); shot('chart_pace')
    bx = pg.query_selector('#historyBody .exc-svg').bounding_box(); pg.mouse.move(bx['x']+8, bx['y']+60)
    check('なぞるとその日の値', '6:40' in pg.inner_text('#historyBody .exc-now'), pg.inner_text('#historyBody .exc')); pg.mouse.move(5,5)
    check('離すと最新に戻る', '5:36' in pg.inner_text('#historyBody .exc-now'), pg.inner_text('#historyBody .exc-now'))
    pg.click('.sess-row[data-k="eベンチプレス"]'); pg.wait_for_timeout(80); pg.click('.sess-row[data-k="eランニング"]'); shot('chart_bench')
    pg.click('.hist-tab[data-m=weight]'); pg.wait_for_timeout(100)
    check('体重の推移と7日平均', '7日間の平均' in pg.inner_text('#historyBody') and pg.evaluate("document.querySelectorAll('#historyBody .exc-svg polyline').length")==1); shot('weight')
    a0 = pg.evaluate("document.querySelectorAll('#historyBody .exc-svg circle').length"); pg.click('#historyBody .exc-tab[data-w=m1]')
    check('期間を切り替えられる', pg.evaluate("document.querySelectorAll('#historyBody .exc-svg circle').length") < a0)
    pg.once('dialog', lambda d: d.accept()); w0 = pg.evaluate("state.weights.length"); pg.click('.wh-del >> nth=0'); check('間違えた体重を消せる', pg.evaluate("state.weights.length")==w0-1)
    pg.evaluate("switchTab('summary')"); pg.wait_for_timeout(500); check('まとめ画面にも体重のグラフ', pg.query_selector('#weightSpark .exc-svg') is not None)
    check('横にはみ出さない', pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))

    print('開くたびの言葉')
    pg.evaluate("localStorage.removeItem('talkfit_quote')"); seed([]); seen=[]
    N = pg.evaluate("QUOTES.length")
    for i in range(N): seen.append(pg.inner_text('#quoteT')); pg.reload(); pg.wait_for_timeout(60)
    check(f'一巡（{N}個）するまで同じ言葉が出ない', len(set(seen))==N, len(set(seen))); shot('quote')
    say('ベンチプレス60キロ10回'); check('始まったら引っ込む', not pg.is_visible('#quote'))
    pg.reload(); pg.wait_for_timeout(200); check('筋トレの途中で開き直した時は出さない', not pg.is_visible('#quote'))

    print('終了時の一言')
    def wits(sets, k=40, w=()):
        seed(sets, w); return pg.evaluate("k=>{const o=[];for(let i=0;i<k;i++){const R=buildReport();o.push(R.wit.text);rememberWit(R.wit.id)}return o}", k), pg.evaluate("buildReport().flow")
    t = [S('ベンチプレス', 3600000-i*180000, w=72.5, r=8) for i in range(4)]
    o, f = wits(t); check('初回は「1回目」', '1回目' in o[0], o[0]); check('初回は流れを出さない', f=='', f)
    o, f = wits(bench+t); check('自己ベストに触れる', any('ベンチプレス' in x for x in o[:4]), o[:4]); check('いつから伸びたかを1行で', '60kgから' in f and '+12.5kg' in f, f)
    check('言い回しが続かない', all(a!=b for a,b in zip(o,o[1:])), o[:6])
    o, f = wits([S('スクワット', 25*DAY, w=80, r=8)] + [S('スクワット', 40*DAY, w=80, r=8)] + [S('スクワット', 3600000-i*180000, w=60, r=8) for i in range(4)])
    check('久しぶりでも責めない', '25日' in ' '.join(o[:3]), o[:3]); check('undefined や NaN が出ない', not any(('undefined' in x or 'NaN' in x or 'Infinity' in x) for x in o+[f]), o)
    seed(sorted(runs, key=lambda x:x['ts'])); pg.evaluate("finishWorkout()"); pg.wait_for_timeout(1700); tx = pg.inner_text('#finish')
    check('走った記録だけの人を「最初の1回」と言わない', '最初の1回' not in tx, tx[:80]); check('走っただけの日は距離が主役', '今日の距離' in tx and '0kg' not in tx.split('セット')[0], tx[:200]); check('重さの無い日に「0頭分」と出さない', '通算 0' not in tx); check('前回の走りと比べる', '前回' in tx and '→ 今日' in tx, tx[:200]); shot('finish_run')
    check('シェア画像も作れる', pg.evaluate("buildFinishImage(lastReport).then(b=>b.size>5000)"))
    seed(sorted(bench+t, key=lambda x:x['ts']), ws); pg.evaluate("finishWorkout()"); pg.wait_for_timeout(1700); shot('finish')
    check('見出しのすぐ下に一言', len(pg.inner_text('#finWit p'))>10)
    check('JSエラーなし', not errors, errors[:3]); b.close()
print(f'\n{passed} passed, {failed} failed'); sys.exit(1 if failed else 0)

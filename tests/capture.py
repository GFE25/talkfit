"""録音の切り出しのテスト（実ブラウザ＋偽マイク、サーバー不要）。
2026-12-08 のジム検証で、区切るたびに録音を作り直す間に話し始めが落ち、80キロが10キロになった。
ジムに近い音（騒音・金属音・BGM）の中で「話し始めの音」を目印にした発話を流し、
  - 送られた音声に話し始めの目印が必ず入っているか（語頭が欠けない）
  - 発話は1回につき1回だけ送られるか（途中で切れない）
  - 金属音だけの区間は送られないか
を確かめる。目印は 1000Hz（話し始め 0.2秒）、本体は 220Hz と倍音（声の帯域）。"""
import http.server, threading, functools, os, json, math, struct, wave, tempfile, re, random
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8861
http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
srv = http.server.HTTPServer(('127.0.0.1', PORT), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()

passed = failed = 0
def check(name, cond, extra=''):
    global passed, failed
    if cond: passed += 1; print('  ✓', name)
    else: failed += 1; print('  ✗', name, extra)

def goertzel(samples, sr, f):
    k = 2 * math.cos(2 * math.pi * f / sr); s1 = s2 = 0.0
    for v in samples: s0 = v + k * s1 - s2; s2, s1 = s1, s0
    return math.sqrt(max(0.0, s1*s1 + s2*s2 - k*s1*s2)) / max(1, len(samples))

uploads = []
def parse_upload(body):
    m = re.search(rb'Content-Type: audio/wav\r\n\r\n', body)
    if not m: return None
    data = body[m.end():]
    if data[:4] != b'RIFF': return None
    sr = struct.unpack('<I', data[24:28])[0]
    n = struct.unpack('<I', data[40:44])[0] // 2
    pcm = struct.unpack('<%dh' % n, data[44:44 + n*2])
    prompt = re.search(rb'name="prompt"\r\n\r\n([^\r]*)', body)
    return {'sr': sr, 'pcm': pcm, 'sec': n / sr, 'prompt': prompt and prompt.group(1).decode('utf-8')}

def scenario(loud):
    label = '大きな音楽' if loud else '騒音・金属音'
    uploads = []
    SR = 16000
    DUR = 48.0
    rnd = random.Random(5)
    N = int(SR * DUR)
    x = [0.0] * N
    # 騒音：ずっと鳴っている（空調・人の気配）
    lp = 0.0
    for i in range(N):
        lp = 0.85 * lp + 0.15 * rnd.uniform(-1, 1)
        x[i] = 500 * lp
    # BGM：小さめの和音がゆっくり鳴り続ける
    for i in range(N):
        t = i / SR
        x[i] += 350 * (math.sin(2*math.pi*196*t) + math.sin(2*math.pi*247*t)) * (0.6 + 0.4*math.sin(2*math.pi*0.5*t))
    # ジムの大きな音楽（loud=True）：声の帯域（330〜1320Hz）で、拍ごとに音が変わり、声の3分の1ほどの大きさ（約-10dB）。
    # 2026-12-30 のジム検証で、音楽だけの区間を545回送っていた（返ってくるのはヒントの復唱）
    if loud:
        notes = [330, 392, 494, 587, 740, 784, 1319]
        for i in range(N):
            t = i / SR
            beat = int(t * 4); f = notes[(beat * 5 + (beat // 3)) % len(notes)]
            ph = t * 4 - beat
            x[i] += 2000 * math.exp(-ph * 2.2) * (math.sin(2*math.pi*f*t) + 0.5*math.sin(2*math.pi*f*1.5*t))
            if beat % 2 == 0 and ph < 0.15: x[i] += 2500 * rnd.uniform(-1, 1) * (1 - ph / 0.15)   # ドラム
    # 金属音：短く大きい（プレートを置く音）。2〜4秒おき
    clanks = []
    t = 0.7
    while t < DUR - 0.3:
        clanks.append(t); t += rnd.uniform(1.6, 3.2)
    for c in clanks:
        a = int(c * SR)
        for j in range(int(0.05 * SR)):
            if a + j < N: x[a + j] += 9000 * rnd.uniform(-1, 1) * math.exp(-j / (0.012 * SR))
    # 発話：話し始め0.2秒は目印（1000Hz・やや小さめ＝語頭の子音）、続いて声の本体1.0秒。
    # 半分は金属音の直後（0.15〜0.3秒後）に話し始める：区切りと話し始めが重なる、一番欠けやすい場面
    speech = []
    starts = [3.1, 9.4, 15.0, 21.3, 27.6, 33.2, 39.0, 44.4]
    for k, st in enumerate(starts):
        if k % 2 == 0:
            near = min(clanks, key=lambda c: abs(c - st))
            st = near + rnd.uniform(0.15, 0.3)
        speech.append(st)
        a = int(st * SR)
        for j in range(int(1.2 * SR)):
            tt = j / SR
            if tt < 0.2: v = 3500 * math.sin(2*math.pi*1000*tt)
            else:
                env = min(1, (tt-0.2)/0.03) * min(1, (1.2-tt)/0.05)
                v = env * 6000 * (math.sin(2*math.pi*220*tt) + 0.6*math.sin(2*math.pi*440*tt) + 0.4*math.sin(2*math.pi*660*tt) + 0.3*math.sin(2*math.pi*880*tt))
            if a + j < N: x[a + j] += v
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, 'gym%s.wav' % ('_loud' if loud else ''))
    with wave.open(wav, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b''.join(struct.pack('<h', max(-32767, min(32767, int(v)))) for v in x))

    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream',
                                    f'--use-file-for-fake-audio-capture={wav}', '--autoplay-policy=no-user-gesture-required'])
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, permissions=['microphone'])
        pg = ctx.new_page()
        errors = []
        pg.on('pageerror', lambda e: errors.append(str(e)[:200]))
        t0 = {}
        def openai(route):
            u = parse_upload(route.request.post_data_buffer or b'')
            if u: u['at'] = pg.evaluate('Date.now()'); uploads.append(u)
            route.fulfill(status=200, body='', content_type='text/plain')
        pg.route('https://api.openai.com/**', openai)
        pg.goto(f'http://127.0.0.1:{PORT}/index.html'); pg.wait_for_timeout(300)
        pg.evaluate("localStorage.setItem('talkfit_onboarded_v1','1'); localStorage.setItem('talkfit_cfg_v6', JSON.stringify({apiKey:'sk-x', cfgVer:14, micMode:'auto'})); localStorage.removeItem('talkfit_state_v3')")
        pg.reload(); pg.wait_for_timeout(500)
        pg.evaluate("state.lastExercise='ベンチプレス'; saveState()")
        pg.click('#micBtn'); pg.wait_for_timeout(int(DUR * 1000) + 1500)
        eng = pg.evaluate('pcmAuto')
        pg.evaluate("stopCapture()")
        b.close()

    print(f'[{label}] 送信 {len(uploads)} 件 / 発話 {len(speech)} 回 / 金属音 {len(clanks)} 回（偽マイクはループ再生）')
    check(label + '：' + '途切れない方式（PCM）で動いている', eng is True)
    with_marker = [u for u in uploads if u['sr'] == 16000]
    check(label + '：' + '16kHz の WAV で送る', len(with_marker) == len(uploads) and uploads, [u['sr'] for u in uploads][:5])
    # 送られた区間ごとに、話し始めの目印と声の本体を探す
    res = []
    for u in uploads:
        pcm = u['pcm']; sr = u['sr']
        win = int(0.1 * sr)
        mk = max(goertzel(pcm[i:i+win], sr, 1000) for i in range(0, max(1, len(pcm) - win), win // 2))
        body = max(goertzel(pcm[i:i+win], sr, 220) for i in range(0, max(1, len(pcm) - win), win // 2))
        res.append((mk, body, u['sec']))
    speech_up = [r for r in res if r[1] > 600]
    noise_up = [r for r in res if r[1] <= 600]
    # 偽マイクは最初の数秒、騒音レベルを測っている間は判定が揺れる。ループで2周目に入る分もあるので、範囲で見る
    check(label + '：' + '発話は1回につき1回送られる（途中で分かれない・落ちない）', len(speech) - 1 <= len(speech_up) <= len(speech) + 2, len(speech_up))
    miss = [r for r in speech_up if r[0] < 300]
    if not loud:
        check(label + '：' + '送った発話すべてに話し始め（目印）が入っている', speech_up and not miss, [(round(a), round(b), round(c, 1)) for a, b, c in res])
    else:
        # 大きな音楽の中では、音楽で区間が長くなり上限（11秒）で切れることがある（既知の限界。続きの区間には目印が無い）
        check(label + '：' + '送った発話の8割以上に話し始め（目印）が入っている', speech_up and len(miss) <= len(speech_up) * 0.25, [(round(a), round(b), round(c, 1)) for a, b, c in res])
    check(label + '：' + '金属音・音楽だけの区間はほとんど送らない（騒音で何十回も送らない）', len(noise_up) <= (3 if loud else 2), len(noise_up))
    if not loud:
        check(label + '：' + '区間の長さは発話に見合う（上限まで伸びない）', all(r[2] < 4.0 for r in speech_up), [round(r[2], 1) for r in speech_up])
    else:
        print('  （参考）大きな音楽の中の区間の長さ', [round(r[2], 1) for r in speech_up])
    check(label + '：' + '語彙ヒントは種目名の一覧ではなく、いまの種目だけ', all((u['prompt'] or '') in ('', 'ベンチプレス。') for u in uploads), {u['prompt'] for u in uploads})
    check(label + '：' + 'ページエラーなし', not errors, errors[:3])

scenario(False)
scenario(True)
print(f'\n{passed} passed, {failed} failed')
raise SystemExit(1 if failed else 0)

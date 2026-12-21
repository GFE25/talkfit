"""marketing/posts.json から、今日（日本時間）の投稿を X の公式API（v2 POST /2/tweets）で1件出す。
GitHub Actions から毎朝呼ばれる（.github/workflows/x-post.yml）。

- 鍵（X_API_KEY / X_API_SECRET / X_ACCESS_TOKEN / X_ACCESS_SECRET）が無ければ、何もせず「未設定」と出して終わる
- 同じ日に2回投稿しないよう、出した日付を marketing/posted.json に残す（ワークフローがコミットする）
- X の自動化ルールに沿う：自分のアカウントの予約投稿だけ。フォロー・いいね・返信の自動化はしない
  （https://help.x.com/en/rules-and-policies/x-automation）
- 投稿にリンクは入れない（API ではリンク付きの投稿は割高。リンクはプロフィールに置く）
"""
import base64, datetime, hashlib, hmac, json, os, secrets, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
POSTS = os.path.join(HERE, 'posts.json')
POSTED = os.path.join(HERE, 'posted.json')
URL = 'https://api.x.com/2/tweets'


def pct(s):
    return urllib.parse.quote(str(s), safe='~-._')


def oauth1_header(method, url, ck, cs, tk, ts, nonce=None, stamp=None, extra=None):
    """OAuth 1.0a（HMAC-SHA1）。JSON の本文は署名に含めない（X の仕様）。"""
    o = {'oauth_consumer_key': ck, 'oauth_nonce': nonce or secrets.token_hex(16),
         'oauth_signature_method': 'HMAC-SHA1', 'oauth_timestamp': str(stamp or int(time.time())),
         'oauth_token': tk, 'oauth_version': '1.0'}
    params = dict(o, **(extra or {}))
    base = '&'.join([method.upper(), pct(url), pct('&'.join(f'{pct(k)}={pct(v)}' for k, v in sorted(params.items())))])
    key = f'{pct(cs)}&{pct(ts)}'
    o['oauth_signature'] = base64.b64encode(hmac.new(key.encode(), base.encode(), hashlib.sha1).digest()).decode()
    return 'OAuth ' + ', '.join(f'{pct(k)}="{pct(v)}"' for k, v in sorted(o.items()))


def today_jst():
    return (datetime.datetime.utcnow() + datetime.timedelta(hours=9)).date().isoformat()


def main():
    day = os.environ.get('POST_DATE') or today_jst()
    posts = json.load(open(POSTS, encoding='utf-8'))['posts']
    todays = [p for p in posts if p['date'] == day]
    if not todays:
        print(f'{day}: 予定された投稿はありません'); return 0
    posted = json.load(open(POSTED, encoding='utf-8')) if os.path.exists(POSTED) else {}
    if day in posted:
        print(f'{day}: 投稿済み（{posted[day].get("id")}）'); return 0
    text = todays[0]['text']
    if 'http' in text:
        print('リンク入りの投稿は出しません（プロフィールに置く方針）'); return 1
    keys = [os.environ.get(k, '') for k in ('X_API_KEY', 'X_API_SECRET', 'X_ACCESS_TOKEN', 'X_ACCESS_SECRET')]
    if not all(keys) or os.environ.get('DRY_RUN') == '1':
        print(f'{day}: 鍵が未設定のため投稿しません（予定の本文）\n{text}'); return 0
    ck, cs, tk, ts = keys
    body = json.dumps({'text': text}).encode()
    req = urllib.request.Request(URL, data=body, method='POST', headers={
        'Authorization': oauth1_header('POST', URL, ck, cs, tk, ts), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        print(f'投稿に失敗：HTTP {e.code} {e.read().decode()[:500]}'); return 1
    tid = res.get('data', {}).get('id')
    posted[day] = {'id': tid, 'at': datetime.datetime.utcnow().isoformat() + 'Z'}
    json.dump(posted, open(POSTED, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{day}: 投稿しました https://x.com/i/web/status/{tid}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

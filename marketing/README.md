# マーケティング

- `posts.json` — Xの投稿予定（日付・時刻・柱・本文）。直せば自動投稿の中身も変わる
- `post_x.py` — 今日（日本時間）の投稿を X 公式APIで1件出す。`.github/workflows/x-post.yml` が毎朝7:30に呼ぶ
- `posted.json` — 出した日付と投稿ID（二重投稿を防ぐ。ワークフローが自動でコミット）
- `creatives/` — 投稿画像（Plateの見た目）

## 自動投稿を動かすまで（本人の作業）
1. X で TalkFit のアカウントを作る。プロフィールに LP のリンク
2. https://developer.x.com で開発者登録 → アプリを作り、権限を「Read and write」にする
3. クレジットを少額購入し、支出上限（Spending limit）を月 $5 に設定（1投稿 約$0.015、リンク付きは割高なので本文にリンクは入れない）
4. API Key / API Secret / Access Token / Access Token Secret を GitHub の Secrets に登録：
   `X_API_KEY` `X_API_SECRET` `X_ACCESS_TOKEN` `X_ACCESS_SECRET`
5. Actions の「Xに毎朝投稿」を手動実行して1件出るか確かめる（日付を入れるとその日の投稿を出す）

## やらないこと
フォロー・いいね・返信の自動化。X の規約で禁止され、凍結の対象になる（https://help.x.com/en/rules-and-policies/x-automation）。
人との交流は1日15分の手作業で行う（事業計画ドキュメントの「自動運用」の節）。

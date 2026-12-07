# TalkFit — 開発メモ（Claude Code 向け）

声だけで筋トレを記録する PWA。セット後に「ベンチ80キロ10回」とつぶやくと、
種目・重量・回数が記録される。ゴールは **MRR ¥100,000（有料会員 約170人）**。

## 構成

- `index.html` — アプリ本体（単一ファイル、Vanilla JS）。データは端末の localStorage
- `config.js` — 公開設定（サーバーURL `apiBase`、シェア用 `shareHost`）。秘密情報は書かない
- `worker/` — Cloudflare Worker + D1。書き起こし／解析の中継、利用権判定、Stripe、計測、管理画面
  - デプロイ手順は `worker/DEPLOY.md`
- `lp/` — ランディングページ、`legal/` — 規約・プライバシー・特商法
- `docs/` — ローンチ計画（LAUNCH.md）と集客の素材（GROWTH.md）
- `tests/e2e.py` — 実ブラウザ（偽マイク）＋実Workerランタイムで、記録→課金→引き継ぎまで通す
- `app-ios/` — iPhoneアプリ版（Capacitor）。録音だけネイティブ（`TalkFitVoicePlugin.swift`）で、音楽と共存させる。手順は `app-ios/README.md`
- `tests/learning.py`（精度・学習）、`tests/native.py`（アプリ版のJS側）、`tests/verify.py`（検証レポート）
- `tests/finish.py`（結果画面・学習・種目の誤切り替え）、`tests/gym.py`（ジム検証の再発防止：復唱・軽めスタート・声で終了・前回・履歴）
- `docs/VALIDATION.md` — ローンチ前の実機検証の手順と合格ライン（アプリの「検証レポート」と同じ基準）

## 守ること

- 記録音（サウンドロゴ）は `docs/SOUND.md` の設計ルールで決めた。変えるときはこの表に照らす
- 変更したら `index.html` の `const BUILD` を1つ上げ、`config.js?v=` も合わせる
  （iOS はキャッシュが強く、実機が新コードを読めたかをビルド番号で確認している）
- APIキーをリポジトリに絶対に書かない（Public リポジトリ。GitHub の検出で自動失効した過去がある）
- 課金判定はサーバー（`worker/src/index.js` の `entitlement`）に集約する。アプリ側の判定は表示用
- 計測イベント名は Worker の `EVENT_NAMES` に追加しないと捨てられる
- 変更後は `cd worker && npm test`、`python3 tests/e2e.py`、`python3 tests/learning.py`、`python3 tests/native.py`、`python3 tests/verify.py`、`python3 tests/finish.py`、`python3 tests/gym.py` を通す
- 認識のヒント文（whisperPrompt）に数字の例文を入れない（無音区間で例文そのものが書き起こされ、架空のセットが増える）
- 個人学習は `state.learn`（alias / numFix / noFix / pace / insight）。重量の自動補正は履歴3件以上の種目だけ。
  例外は `warmupFix`：持てる上限超え（履歴不要）、いつもの1セット目より大幅に重い1セット目、今日の重量から急に跳ねた時に「軽い方の読み」（600→60、80/90→20）へ。直されたら noFix で以後補正しない
- 種目名だけの発話は、声が0.4秒未満なら種目を切り替えない（声なし区間に語彙ヒントの一語が書き起こされるため）。語彙ヒントの復唱は破棄する
- 復唱が3分に3回以上続く（騒がしい）間は、種目名だけでは切り替えない。重量を言ったのに引き継ぎ種目が自重なら、直前の重量種目に戻す
- 「終了です」「終わります」で4秒の確認後に終了（「続けます」で取り消し）。「〇〇前回」は記録せず前回の記録を表示
- 話し終わりは「声の大きさの音（基準の0.7倍か、その区間の最大の35%）が途切れた時刻」で判定し、速さもそこから測る。記録音は画面の描き直しより先に鳴らす
- 自然な言い回し：「〇セット目」は何番目かであり数字として読まない（RE_SET_ORD）。「さっきと同じ」「もう1セット」は直前のセットを複製、「5キロ上げて」は直前の重さ±差。「1セット目…、2セット目…」は分けて記録
- コミットメッセージは日本語で、なぜ変えたかを書く

## プラン

- 初回から14日：全機能無料（カード登録なし）
- 以降の無料：手入力・履歴は無制限、音声は月4日まで
- Pro：¥680/月、¥5,800/年（Stripe Payment Link、`client_reference_id` に端末ID）
- 機種変更は「引き継ぎコード」（XXXX-XXXX）

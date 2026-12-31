-- TalkFit backend schema (Cloudflare D1 / SQLite)

-- 端末ごとの利用者。ログイン不要で使えるよう、端末で生成したIDで識別する。
CREATE TABLE IF NOT EXISTS devices (
  id          TEXT PRIMARY KEY,
  created_at  INTEGER NOT NULL,          -- ms
  license     TEXT,                      -- 紐づいた有料ライセンス
  updated_at  INTEGER NOT NULL
);

-- 有料ライセンス。1つの購入で複数端末に引き継げるよう、端末とは別に持つ。
CREATE TABLE IF NOT EXISTS licenses (
  code            TEXT PRIMARY KEY,      -- 引き継ぎコード XXXX-XXXX
  status          TEXT NOT NULL,         -- active / canceled
  plan            TEXT,                  -- monthly / yearly
  stripe_customer TEXT,
  stripe_sub      TEXT,
  email           TEXT,
  created_at      INTEGER NOT NULL,
  updated_at      INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_licenses_sub ON licenses(stripe_sub);
CREATE INDEX IF NOT EXISTS idx_licenses_customer ON licenses(stripe_customer);

-- 音声利用量（日別）。無料枠の判定と、使いすぎ防止の上限に使う。
CREATE TABLE IF NOT EXISTS voice_usage (
  device_id  TEXT NOT NULL,
  day        TEXT NOT NULL,              -- YYYY-MM-DD (JST)
  sec        REAL NOT NULL DEFAULT 0,
  req        INTEGER NOT NULL DEFAULT 0,
  sets       INTEGER NOT NULL DEFAULT 0, -- 実際に記録になった数（アプリから報告）
  PRIMARY KEY (device_id, day)
);

-- 同一IPからの乱用防止（IPはハッシュ化して保存）
CREATE TABLE IF NOT EXISTS ip_usage (
  ip_hash  TEXT NOT NULL,
  day      TEXT NOT NULL,
  req      INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (ip_hash, day)
);

-- アクティブ日（継続率の計算用）
CREATE TABLE IF NOT EXISTS active_days (
  device_id TEXT NOT NULL,
  day       TEXT NOT NULL,
  PRIMARY KEY (device_id, day)
);

-- ファネル計測（日別のイベント件数）
CREATE TABLE IF NOT EXISTS events (
  day  TEXT NOT NULL,
  name TEXT NOT NULL,
  n    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, name)
);

-- 処理済みStripeイベント（再送による二重処理を防ぐ）
CREATE TABLE IF NOT EXISTS stripe_events (
  id         TEXT PRIMARY KEY,
  created_at INTEGER NOT NULL
);

-- 招待した人（HUNDREDなど）。コードを端末に入れると、その人の利用状況として見える。
CREATE TABLE IF NOT EXISTS members (
  code        TEXT PRIMARY KEY,          -- 招待コード XXXX-XXXX
  name        TEXT NOT NULL,             -- 管理用の呼び名（Xの名前など。本名は不要）
  grp         TEXT NOT NULL DEFAULT 'HUNDRED',
  max_devices INTEGER NOT NULL DEFAULT 3,
  disabled    INTEGER NOT NULL DEFAULT 0,
  created_at  INTEGER NOT NULL
);

-- 端末の補足（devices に列を足さず別表にする：schema.sql を何度流しても安全なため）
CREATE TABLE IF NOT EXISTS device_info (
  device_id TEXT PRIMARY KEY,
  member    TEXT,                        -- members.code
  platform  TEXT,                        -- app / web
  build     INTEGER,
  last_seen INTEGER
);
CREATE INDEX IF NOT EXISTS idx_device_info_member ON device_info(member);

-- 端末ごと・日ごとの使い方（件数だけ。種目や重さは送らない）
CREATE TABLE IF NOT EXISTS device_daily (
  device_id TEXT NOT NULL,
  day       TEXT NOT NULL,
  opens     INTEGER NOT NULL DEFAULT 0,
  voice     INTEGER NOT NULL DEFAULT 0,  -- 声で記録したセット
  manual    INTEGER NOT NULL DEFAULT 0,  -- 手で足したセット
  finishes  INTEGER NOT NULL DEFAULT 0,  -- 筋トレを終了した回数
  PRIMARY KEY (device_id, day)
);

-- アプリから届く報告と、開発者の返事
CREATE TABLE IF NOT EXISTS feedback (
  id         TEXT PRIMARY KEY,           -- アプリが付けるUUID（再送しても二重にならない）
  device_id  TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  rating     INTEGER,                    -- 3=ばっちり 2=惜しい 1=ダメ
  kind       TEXT NOT NULL,              -- rating / misheard / missed / hard / idea / other
  text       TEXT NOT NULL DEFAULT '',
  report     TEXT NOT NULL DEFAULT '',   -- 聞き取りの記録（本人が付けると選んだ時だけ）
  build      INTEGER,
  platform   TEXT,
  status     TEXT NOT NULL DEFAULT 'new',-- new / doing / done / wont
  reply      TEXT NOT NULL DEFAULT '',
  replied_at INTEGER,
  seen_at    INTEGER                     -- 返事を本人が見た時刻
);
CREATE INDEX IF NOT EXISTS idx_feedback_device ON feedback(device_id, created_at);
CREATE INDEX IF NOT EXISTS idx_feedback_status ON feedback(status, created_at);

-- 1人ごとの調整。運営が報告をもとに決め、その人のアプリだけに届く（本人の画面にも表示され、本人が戻せる）
CREATE TABLE IF NOT EXISTS member_tune (
  code       TEXT PRIMARY KEY,           -- members.code
  tune       TEXT NOT NULL,              -- JSON：alias / tail / sens / note
  rev        INTEGER NOT NULL,           -- 変えるたびに増える。アプリは新しい時だけ取り込む
  updated_at INTEGER NOT NULL
);

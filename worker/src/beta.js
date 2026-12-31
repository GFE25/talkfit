// 先行テスト（HUNDRED）のための機能：招待コード・報告と返事・1人ごとの利用状況。
const DAY_MS = 86400000;
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const KINDS = new Set(['rating', 'misheard', 'missed', 'hard', 'idea', 'other']);
const STATUSES = new Set(['new', 'doing', 'done', 'wont']);
export const jstDay = (ts = Date.now()) => new Date(ts + 9 * 3600e3).toISOString().slice(0, 10);
const str = (v, n) => String(v == null ? '' : v).replace(/\u0000/g, '').slice(0, n);

export async function memberOf(env, deviceId) {
  return env.DB.prepare('SELECT m.code, m.name, m.grp FROM device_info i JOIN members m ON m.code=i.member WHERE i.device_id=? AND m.disabled=0')
    .bind(deviceId).first();
}

// ── 1人ごとの調整 ──
const clean = (v, n) => str(v, 200).replace(/[<>&"'`]/g, '').trim().slice(0, n);
// 決まった項目だけを通す。何も残らなければ null（＝調整なし）
export function cleanTune(t) {
  t = t && typeof t === 'object' ? t : {};
  const out = {}, alias = {};
  for (const [k, v] of Object.entries(t.alias && typeof t.alias === 'object' ? t.alias : {}).slice(0, 30)) {
    const a = clean(k, 20), b = clean(v, 20);
    if (a.length >= 2 && b.length >= 2) alias[a] = b;
  }
  if (Object.keys(alias).length) out.alias = alias;
  const tail = Math.round(Number(t.tail));
  if (tail >= 500 && tail <= 1000) out.tail = tail;
  if (t.sens === 'low' || t.sens === 'high') out.sens = t.sens;
  if (!Object.keys(out).length) return null;
  const note = clean(t.note, 120); if (note) out.note = note;
  return out;
}
export async function tuneOf(env, code) {
  const r = await env.DB.prepare('SELECT tune, rev FROM member_tune WHERE code=?').bind(code).first();
  if (!r) return null;
  const t = JSON.parse(r.tune); return t ? { ...t, rev: r.rev } : null;
}
export async function adminTune(env, b) {
  const code = str(b.code, 9);
  if (!(await env.DB.prepare('SELECT 1 AS x FROM members WHERE code=?').bind(code).first())) return { status: 404, error: 'not_found' };
  const tune = cleanTune(b.tune);
  await env.DB.prepare('INSERT INTO member_tune (code, tune, rev, updated_at) VALUES (?,?,1,?) ON CONFLICT(code) DO UPDATE SET rev=CASE WHEN tune=excluded.tune THEN rev ELSE rev+1 END, updated_at=excluded.updated_at, tune=excluded.tune')
    .bind(code, JSON.stringify(tune), Date.now()).run();
  return { status: 200, tune };
}

// 招待コードを端末に結びつける
export async function join(env, deviceId, code) {
  const m = await env.DB.prepare('SELECT * FROM members WHERE code=?').bind(code).first();
  if (!m || m.disabled) return { status: 404, error: 'not_found' };
  const n = await env.DB.prepare('SELECT COUNT(*) AS n FROM device_info WHERE member=? AND device_id<>?').bind(code, deviceId).first();
  if (n.n >= m.max_devices) return { status: 409, error: 'too_many_devices' };
  await env.DB.prepare('INSERT INTO device_info (device_id, member, last_seen) VALUES (?,?,?) ON CONFLICT(device_id) DO UPDATE SET member=excluded.member, last_seen=excluded.last_seen')
    .bind(deviceId, code, Date.now()).run();
  return { status: 200, member: { name: m.name, group: m.grp } };
}

// 計測を端末ごと・日ごとに足す
export function dailyStatements(env, deviceId, counts, body) {
  const build = parseInt(body.build, 10) || null;
  const platform = body.platform === 'app' ? 'app' : (body.platform === 'web' ? 'web' : null);
  return [
    env.DB.prepare('INSERT INTO device_daily (device_id, day, opens, voice, manual, finishes) VALUES (?,?,?,?,?,?) ON CONFLICT(device_id, day) DO UPDATE SET opens=opens+excluded.opens, voice=voice+excluded.voice, manual=manual+excluded.manual, finishes=finishes+excluded.finishes')
      .bind(deviceId, jstDay(), counts.app_open || 0, counts.set_voice || 0, counts.set_manual || 0, counts.session_end || 0),
    env.DB.prepare('INSERT INTO device_info (device_id, platform, build, last_seen) VALUES (?,?,?,?) ON CONFLICT(device_id) DO UPDATE SET platform=COALESCE(excluded.platform, platform), build=COALESCE(excluded.build, build), last_seen=excluded.last_seen')
      .bind(deviceId, platform, build, Date.now()),
  ];
}

// ── 報告 ──
export async function postFeedback(env, deviceId, b) {
  const id = str(b.id, 36).toLowerCase();
  if (!UUID_RE.test(id) || !KINDS.has(b.kind)) return { status: 400, error: 'bad_request' };
  const rating = [1, 2, 3].includes(b.rating) ? b.rating : null;
  const text = str(b.text, 2000).trim();
  if (!text && !rating) return { status: 400, error: 'empty' };
  const c = await env.DB.prepare('SELECT COUNT(*) AS n FROM feedback WHERE device_id=? AND created_at>?').bind(deviceId, Date.now() - DAY_MS).first();
  if (c.n >= 30) return { status: 429, error: 'too_many' };
  await env.DB.prepare('INSERT OR IGNORE INTO feedback (id, device_id, created_at, rating, kind, text, report, build, platform) VALUES (?,?,?,?,?,?,?,?,?)')
    .bind(id, deviceId, Date.now(), rating, b.kind, text, str(b.report, 20000), parseInt(b.build, 10) || null, b.platform === 'app' ? 'app' : 'web').run();
  return { status: 200, ok: true };
}
export async function listFeedback(env, deviceId) {
  const r = await env.DB.prepare("SELECT id, created_at, rating, kind, text, status, reply, replied_at, seen_at FROM feedback WHERE device_id=? AND (text<>'' OR reply<>'') ORDER BY created_at DESC LIMIT 30").bind(deviceId).all();
  return r.results || [];
}
export async function unreadReplies(env, deviceId) {
  const r = await env.DB.prepare("SELECT COUNT(*) AS n FROM feedback WHERE device_id=? AND reply<>'' AND (seen_at IS NULL OR seen_at<replied_at)").bind(deviceId).first();
  return r.n;
}
export async function markSeen(env, deviceId) {
  await env.DB.prepare("UPDATE feedback SET seen_at=? WHERE device_id=? AND reply<>''").bind(Date.now(), deviceId).run();
}

// ── 管理 ──
export async function adminPeople(env) {
  const q = (sql, ...b) => env.DB.prepare(sql).bind(...b).all().then(r => r.results || []);
  const since = jstDay(Date.now() - 59 * DAY_MS), d7 = jstDay(Date.now() - 6 * DAY_MS), d28 = jstDay(Date.now() - 27 * DAY_MS);
  const [members, infos, devices, daily, voice, fb, tunes] = await Promise.all([
    q('SELECT * FROM members ORDER BY created_at DESC'),
    q('SELECT * FROM device_info'),
    q('SELECT id, created_at FROM devices ORDER BY created_at DESC LIMIT 2000'),
    q('SELECT * FROM device_daily WHERE day>=?', since),
    q('SELECT device_id, day, sec FROM voice_usage WHERE day>=?', d28),
    q("SELECT device_id, COUNT(*) AS n, SUM(CASE WHEN status='new' AND text<>'' THEN 1 ELSE 0 END) AS open, AVG(rating) AS rating FROM feedback GROUP BY device_id"),
    q('SELECT * FROM member_tune'),
  ]);
  const active = new Set(members.map(m => m.code)), tuneBy = new Map(tunes.map(t => [t.code, { ...(JSON.parse(t.tune) || {}), updatedAt: t.updated_at }]));
  const owner = new Map(), info = new Map(infos.map(i => [i.device_id, i]));
  for (const i of infos) owner.set(i.device_id, i.member && active.has(i.member) ? 'm:' + i.member : 'd:' + i.device_id);
  const people = new Map();
  const blank = (key, name, extra) => ({ key, name, devices: 0, firstSeen: null, lastSeen: null, days7: 0, days28: 0, sets7: 0, sets28: 0, voice28: 0, manual28: 0, finishes28: 0, minutes28: 0, feedback: 0, open: 0, rating: null, week2: null, build: null, platform: null, _days: new Set(), ...extra });
  for (const m of members) people.set('m:' + m.code, blank('m:' + m.code, m.name, { code: m.code, group: m.grp, disabled: !!m.disabled, maxDevices: m.max_devices, tune: tuneBy.get(m.code) || null }));
  const get = id => {
    const k = owner.get(id) || 'd:' + id;
    if (!people.has(k)) people.set(k, blank(k, '端末 ' + id.slice(0, 6), {}));
    return people.get(k);
  };
  for (const d of devices) {
    const p = get(d.id), i = info.get(d.id);
    p.devices++;
    p.firstSeen = Math.min(p.firstSeen || Infinity, d.created_at);
    if (i && i.last_seen > (p.lastSeen || 0)) { p.lastSeen = i.last_seen; p.build = i.build; p.platform = i.platform; }
  }
  for (const r of daily) {
    const n = r.voice + r.manual; if (!n) continue;
    const p = get(r.device_id); p._days.add(r.day);
    if (r.day >= d7) p.sets7 += n;
    if (r.day >= d28) { p.sets28 += n; p.voice28 += r.voice; p.manual28 += r.manual; p.finishes28 += r.finishes; }
  }
  for (const v of voice) get(v.device_id).minutes28 += v.sec / 60;
  for (const f of fb) { const p = get(f.device_id); p.feedback += f.n; p.open += f.open || 0; if (f.rating) p.rating = f.rating; }
  const today = jstDay();
  const list = [...people.values()].map(p => {
    const days = [...p._days].sort(); delete p._days;
    p.days7 = days.filter(d => d >= d7).length; p.days28 = days.filter(d => d >= d28).length;
    if (days.length) {                       // 2週目（最初の記録から7〜13日後）にも記録したか
      const t0 = Date.parse(days[0]), at = n => new Date(t0 + n * DAY_MS).toISOString().slice(0, 10);
      p.week2 = days.some(d => d >= at(7) && d < at(14)) ? true : (today >= at(14) ? false : null);
    }
    p.minutes28 = Math.round(p.minutes28 * 10) / 10;
    return p;
  });
  // 記録も招待も無い端末（開いただけ・テスト）は数だけ返す
  const shown = list.filter(p => p.code || p.days28 || p.feedback).sort((a, b) => b.days28 - a.days28 || (b.lastSeen || 0) - (a.lastSeen || 0));
  return { people: shown.slice(0, 300), idleDevices: list.length - shown.length };
}
export async function adminFeedback(env) {
  const r = await env.DB.prepare("SELECT f.*, m.name AS member, m.code AS code FROM feedback f LEFT JOIN device_info i ON i.device_id=f.device_id LEFT JOIN members m ON m.code=i.member WHERE f.text<>'' OR f.rating<3 ORDER BY f.created_at DESC LIMIT 200").all();
  const sum = await env.DB.prepare('SELECT rating, COUNT(*) AS n FROM feedback WHERE rating IS NOT NULL AND created_at>? GROUP BY rating').bind(Date.now() - 28 * DAY_MS).all();
  return { items: r.results || [], ratings: sum.results || [] };
}
export async function adminUpdateFeedback(env, b) {
  if (!STATUSES.has(b.status)) return { status: 400, error: 'bad_status' };
  const cur = await env.DB.prepare('SELECT reply FROM feedback WHERE id=?').bind(str(b.id, 36)).first();
  if (!cur) return { status: 404, error: 'not_found' };
  const reply = str(b.reply, 1000).trim();
  await env.DB.prepare('UPDATE feedback SET status=?, reply=?, replied_at=CASE WHEN ?<>reply THEN ? ELSE replied_at END WHERE id=?')
    .bind(b.status, reply, reply, Date.now(), str(b.id, 36)).run();
  return { status: 200, ok: true };
}
export async function adminAddMember(env, b, newCode) {
  const name = str(b.name, 40).trim();
  if (!name) return { status: 400, error: 'no_name' };
  const code = newCode();
  await env.DB.prepare('INSERT INTO members (code, name, grp, created_at) VALUES (?,?,?,?)').bind(code, name, str(b.group, 20).trim() || 'HUNDRED', Date.now()).run();
  return { status: 200, code, name };
}
export async function adminToggleMember(env, b) {
  await env.DB.prepare('UPDATE members SET disabled=? WHERE code=?').bind(b.disabled ? 1 : 0, str(b.code, 9)).run();
  return { status: 200, ok: true };
}

// 管理画面。鍵はURLに載せず、入力してこのタブの間だけ持つ（URLは履歴や共有で漏れるため）。
// 利用者が書いた文章を表示するので、必ず esc() を通す。
export const ADMIN_HTML = String.raw`<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>TalkFit 管理</title>
<style>
*{box-sizing:border-box}body{font:15px/1.6 -apple-system,system-ui,"Hiragino Sans",sans-serif;background:#000;color:#F3F1EC;margin:0}
main{max-width:1000px;margin:0 auto;padding:20px 16px 60px}h1{font-size:20px;margin:0 0 12px}h2{font-size:16px;margin:28px 0 8px}
.s{color:#9C9B96;font-size:13px}.k{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}
.c{background:#151515;border-radius:12px;padding:12px 14px}.c b{display:block;font-size:26px;line-height:1.3;font-variant-numeric:tabular-nums}
nav{display:flex;gap:8px;margin:14px 0;flex-wrap:wrap}button{font:inherit;color:#F3F1EC;background:#242424;border:0;border-radius:10px;padding:9px 14px;cursor:pointer}
button.on,button.p{background:#F3F1EC;color:#000;font-weight:600}button:focus-visible,input:focus-visible,textarea:focus-visible,select:focus-visible{outline:2px solid #3D6FE0;outline-offset:2px}
input,textarea,select{font:inherit;font-size:16px;color:#F3F1EC;background:#151515;border:1px solid #3a3a3a;border-radius:10px;padding:9px 12px;width:100%}
.w{overflow-x:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}th{font-weight:500;color:#9C9B96;font-size:13px}
td,th{padding:8px;border-bottom:1px solid #242424;text-align:right}td:first-child,th:first-child{text-align:left}
.f{background:#151515;border-radius:12px;padding:14px;margin-bottom:10px}.f p{margin:6px 0;white-space:pre-wrap;overflow-wrap:anywhere}
.f pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;color:#9C9B96;max-height:320px;overflow:auto}.r{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap}.r select{width:auto}
.e{color:#ff8a80}.new{color:#ffd166}form.a{display:flex;gap:8px;max-width:460px}form.a button{white-space:nowrap;flex:none}
</style>
<main><h1>TalkFit 管理</h1><div id="o"></div></main>
<script>
const o=document.getElementById('o');let key='';try{key=sessionStorage.getItem('tf_admin')||''}catch(e){}
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
const api=async(p,b)=>{const r=await fetch('/admin/'+p,{method:b?'POST':'GET',headers:Object.assign({Authorization:'Bearer '+encodeURIComponent(key)},b?{'Content-Type':'application/json'}:{}),body:b?JSON.stringify(b):undefined});if(r.status===403||r.status===429)throw new Error(r.status);return r.json()};
const day=t=>t?new Date(t).toLocaleDateString('ja-JP',{month:'numeric',day:'numeric'}):'—';
const when=t=>new Date(t).toLocaleString('ja-JP',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'});
const KIND={rating:'評価だけ',misheard:'聞き間違い',missed:'記録されない',hard:'使いにくい',idea:'ほしい機能',other:'その他'},RATE={3:'ばっちり',2:'惜しい',1:'ダメだった'},ST={new:'未対応',doing:'対応中',done:'直した',wont:'見送り'};
let D={},tab='people';
function login(msg){o.innerHTML='<form class="a" id="lf"><input id="kk" type="password" autocomplete="current-password" aria-label="管理用の合言葉" placeholder="ADMIN_KEY に登録した文字列"><button class="p">開く</button></form><p class="e">'+esc(msg||'')+'</p>';
 document.getElementById('lf').onsubmit=e=>{e.preventDefault();key=document.getElementById('kk').value.trim();load()}}
async function load(){if(!key)return login();o.textContent='読み込み中…';
 try{const[s,p,f]=await Promise.all([api('stats'),api('people'),api('feedback')]);D={s,p,f};try{sessionStorage.setItem('tf_admin',key)}catch(e){}draw()}
 catch(e){try{sessionStorage.removeItem('tf_admin')}catch(_){}key='';login(e.message==='403'?'合言葉が違います':e.message==='429'?'まちがいが多すぎます。明日もう一度試してください':'読み込めませんでした')}}
function draw(){const{s,p,f}=D,ps=p.people,mem=ps.filter(x=>x.code),open=f.items.filter(x=>x.status==='new'&&x.text).length;
 const w2=mem.filter(x=>x.week2!==null),R={};f.ratings.forEach(r=>R[r.rating]=r.n);const rt=(R[1]||0)+(R[2]||0)+(R[3]||0);
 o.innerHTML='<div class="k"><div class="c">この7日に記録した招待者<b>'+mem.filter(x=>x.days7).length+' / '+mem.length+'人</b><span class="s">招待コードを配った人のうち</span></div>'
 +'<div class="c">2週目も使った人<b>'+(w2.length?w2.filter(x=>x.week2).length+' / '+w2.length+'人':'—')+'</b><span class="s">最初の記録から14日たった人のうち</span></div>'
 +'<div class="c">「ばっちり」の割合<b>'+(rt?Math.round((R[3]||0)/rt*100)+'%':'—')+'</b><span class="s">28日・'+rt+'回の評価</span></div>'
 +'<div class="c">未対応の報告<b class="'+(open?'new':'')+'">'+open+'件</b></div>'
 +'<div class="c">今日の音声<b>'+s.today.minutes+'分</b><span class="s">上限 '+s.today.limitMinutes+'分・約$'+s.today.usd.toFixed(2)+'</span></div></div>'
 +'<nav>'+[['people','使っている人'],['feedback','報告'],['invite','招待コード'],['daily','日別']].map(t=>'<button data-t="'+t[0]+'" class="'+(tab===t[0]?'on':'')+'">'+t[1]+'</button>').join('')+'<button id="re">更新</button></nav><div id="b"></div>';
 o.querySelectorAll('[data-t]').forEach(b=>b.onclick=()=>{tab=b.dataset.t;draw()});document.getElementById('re').onclick=load;({people,feedback,invite,daily})[tab]()}
const B=()=>document.getElementById('b');
function people(){const ps=D.p.people;B().innerHTML='<div class="w"><table><tr><th>名前</th><th>最後に使った日</th><th>記録した日（7日）</th><th>記録した日（28日）</th><th>セット（28日）</th><th>声の割合</th><th>音声（分）</th><th>2週目</th><th>報告</th><th>版</th></tr>'
 +ps.map(x=>'<tr><td>'+esc(x.name)+(x.code?'':' <span class="s">招待なし</span>')+(x.disabled?' <span class="s">停止中</span>':'')+(x.code?' <button data-tune="'+esc(x.code)+'">'+(x.tune&&(x.tune.alias||x.tune.tail||x.tune.sens)?'調整あり':'調整')+'</button>':'')+'</td><td>'+day(x.lastSeen)+'</td><td>'+x.days7+'</td><td>'+x.days28+'</td><td>'+x.sets28+'</td><td>'+(x.sets28?Math.round(x.voice28/x.sets28*100)+'%':'—')+'</td><td>'+x.minutes28+'</td><td>'+(x.week2===null?'—':x.week2?'使った':'使っていない')+'</td><td>'+x.feedback+(x.open?' <span class="new">未'+x.open+'</span>':'')+'</td><td>'+(x.build?(x.platform==='app'?'アプリ ':'Web ')+esc(x.build):'—')+'</td></tr>').join('')
 +'</table></div>'+(ps.length?'':'<p class="s">まだ誰も使っていません。「招待コード」から配り始めてください。</p>')+'<p class="s">ほかに、開いただけで記録のない端末が '+D.p.idleDevices+' 台あります。種目や重さは本人の端末だけにあり、ここには届きません。</p>';bindTune()}
function bindTune(){B().querySelectorAll('[data-tune]').forEach(b=>b.onclick=()=>tune(b.dataset.tune))}
// 1人ごとの調整：報告を読んで、その人のアプリだけを直す
function tune(code){const p=D.p.people.find(x=>x.code===code);if(!p)return;const t=p.tune||{},opt=(v,l,c)=>'<option value="'+v+'"'+(String(c||'')===v?' selected':'')+'>'+l+'</option>';
 B().innerHTML='<h2>'+esc(p.name)+' さんの調整</h2><p class="s">保存すると、この人が次にアプリを開いた時に届きます。本人の画面に内容が出て、本人が元に戻せます。</p><form id="tf" style="max-width:560px">'
 +'<p>言い方と種目名<br><span class="s">1行に1つ。例：フライ=ペックデックフライ</span></p><textarea id="ta" rows="5" aria-label="言い方と種目名">'+esc(Object.entries(t.alias||{}).map(a=>a[0]+'='+a[1]).join('\n'))+'</textarea>'
 +'<p>話し終わりを待つ長さ<br><span class="s">途中で切れる人は長く、反応が遅いと感じる人は短く。その後も自動で合っていきます</span></p><select id="tl" aria-label="話し終わりを待つ長さ">'+opt('','自動のまま',t.tail)+opt('500','短く（0.5秒）',t.tail)+opt('800','長め（0.8秒）',t.tail)+opt('1000','かなり長く（1秒）',t.tail)+'</select>'
 +'<p>声の拾い方<br><span class="s">記録されない人は小さい声も。隣の声を拾う人は大きい声だけ</span></p><select id="ts" aria-label="声の拾い方">'+opt('','標準',t.sens)+opt('low','小さい声も拾う',t.sens)+opt('high','大きい声だけ拾う',t.sens)+'</select>'
 +'<p>本人へのひとこと</p><input id="tn" maxlength="120" aria-label="本人へのひとこと" value="'+esc(t.note||'')+'" placeholder="例：フライの件、直しました"><div class="r"><button class="p">保存して届ける</button><button type="button" id="tb">戻る</button><span class="s" id="tm"></span></div></form>';
 document.getElementById('tb').onclick=()=>draw();
 document.getElementById('tf').onsubmit=async e=>{e.preventDefault();const alias={},bad=[];document.getElementById('ta').value.split('\n').forEach(l=>{if(!l.trim())return;const a=l.split(/[=＝]/).map(x=>x.trim());if(a.length===2&&a[0].length>1&&a[1].length>1)alias[a[0]]=a[1];else bad.push(l)});const m=document.getElementById('tm');
  if(bad.length){m.textContent='「言い方=種目名」の形にしてください：'+bad[0];return}
  try{const r=await api('tune',{code,tune:{alias,tail:document.getElementById('tl').value,sens:document.getElementById('ts').value,note:document.getElementById('tn').value}});if(r.error)throw 0;D.p=await api('people');m.textContent=r.tune?'保存しました。次に開いた時に届きます':'調整をなくしました'}catch(_){m.textContent='保存できませんでした'}}}
function feedback(){const it=D.f.items;B().innerHTML=it.map(x=>'<div class="f" data-id="'+esc(x.id)+'"><div class="s">'+when(x.created_at)+'・'+esc(x.member||'端末 '+x.device_id.slice(0,6))+'・'+esc(KIND[x.kind]||x.kind)+(x.rating?'・'+RATE[x.rating]:'')+'・'+(x.platform==='app'?'アプリ':'Web')+' '+esc(x.build||'')+(x.status==='new'?'・<span class="new">未対応</span>':'')+'</div><p>'+esc(x.text||'（コメントなし）')+'</p>'
 +(x.report?'<details><summary class="s">聞き取りの記録を見る</summary><pre>'+esc(x.report)+'</pre></details>':'')
 +'<textarea rows="2" aria-label="返事" placeholder="返事（本人のアプリに届きます）">'+esc(x.reply)+'</textarea><div class="r"><select aria-label="状態">'+Object.keys(ST).map(k=>'<option value="'+k+'"'+(k===x.status?' selected':'')+'>'+ST[k]+'</option>').join('')+'</select><button class="p">保存</button>'+(x.code?'<button data-tune="'+esc(x.code)+'">この人を調整</button>':'')+'<span class="s"></span></div></div>').join('')||'<p class="s">まだ報告はありません。</p>';
 bindTune();B().querySelectorAll('.f').forEach(d=>d.querySelector('button.p').onclick=async()=>{const m=d.querySelector('.r .s');try{const r=await api('feedback',{id:d.dataset.id,status:d.querySelector('select').value,reply:d.querySelector('textarea').value});m.textContent=r.ok?'保存しました':'保存できませんでした';if(r.ok)D.f=await api('feedback')}catch(e){m.textContent='保存できませんでした'}})}
function invite(){const ms=D.p.people.filter(x=>x.code);B().innerHTML='<p class="s">1人に1つ発行し、DMで送ります。名前はXの表示名など、自分が分かる呼び名で十分です。1コードで3台まで使えます。</p><form class="a" id="nf"><input id="nn" maxlength="40" aria-label="名前" placeholder="例：@bench120"><button class="p">発行</button></form><p id="nr"></p><div class="w"><table><tr><th>名前</th><th>コード</th><th>端末</th><th></th></tr>'
 +ms.map(x=>'<tr><td>'+esc(x.name)+'</td><td>'+esc(x.code)+'</td><td>'+x.devices+' / '+x.maxDevices+'</td><td><button data-c="'+esc(x.code)+'" data-d="'+(x.disabled?0:1)+'">'+(x.disabled?'再開':'停止')+'</button></td></tr>').join('')+'</table></div>';
 document.getElementById('nf').onsubmit=async e=>{e.preventDefault();const n=document.getElementById('nn').value.trim();if(!n)return;const r=await api('member',{name:n});if(r.code){D.p=await api('people');invite();document.getElementById('nr').textContent=r.name+' さんのコード： '+r.code}};
 B().querySelectorAll('[data-c]').forEach(b=>b.onclick=async()=>{await api('member/toggle',{code:b.dataset.c,disabled:b.dataset.d==='1'});D.p=await api('people');invite()})}
function daily(){const s=D.s,g=(a,d)=>a.find(r=>r.day===d)||{},ev=(d,n)=>(s.events.find(r=>r.day===d&&r.name===n)||{}).n||0;
 const days=[...new Set(s.dau.map(r=>r.day).concat(s.events.map(r=>r.day)))].sort().reverse();
 B().innerHTML='<div class="w"><table><tr><th>日</th><th>新しい端末</th><th>開いた端末</th><th>声で記録</th><th>手で追加</th><th>筋トレ終了</th><th>音声（分）</th><th>紹介ページ</th></tr>'+days.map(d=>'<tr><td>'+d.slice(5)+'</td><td>'+(g(s.newDevices,d).n||0)+'</td><td>'+(g(s.dau,d).n||0)+'</td><td>'+ev(d,'set_voice')+'</td><td>'+ev(d,'set_manual')+'</td><td>'+ev(d,'session_end')+'</td><td>'+(g(s.voiceDays,d).minutes||0)+'</td><td>'+ev(d,'lp_view')+'</td></tr>').join('')+'</table></div>'}
load();
</script></html>`;

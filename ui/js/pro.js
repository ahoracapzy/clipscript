'use strict';
/* Clipscript Pro (key, price, crypto payment details signed by the author) and the text/subtitle options in Settings. */

const PRO_FEATS = ['bilingual', 'hide', 'clip', 'minutes', 'dictate'];
const REDACT_KINDS = ['email', 'phone', 'card', 'iban', 'url', 'ip'];

async function secPro(b) {
  b.innerHTML = '<div class="skel" style="height:140px"></div>';
  let st = await api.license_state();
  if (S.view !== 'settings' || ST.sec !== 'pro') return;
  drawPro(b, st);
  if (!ST.payTried) {
    ST.payTried = true;
    const r = await api.pay_refresh();
    const body = $('#setBody');
    if (r && r.state && body && S.view === 'settings' && ST.sec === 'pro' && !document.activeElement.closest('#proKey')) drawPro(body, r.state);
  }
}

function proAddress(c, i) {
  return `<div class="pro-coin" data-ci="${i}"><div class="pro-coin-h"><b>${esc(t('pro.coin', { coin: c.coin, net: c.network || '' }))}</b></div>
    <div class="ph-url"><code dir="ltr" style="word-break:break-all">${esc(c.address)}</code>
    <button class="btn sm" data-copyaddr="${i}">${ic('copy')}${esc(t('pro.addr.copy'))}</button><button class="btn sm" data-qr="${i}">${esc(t('pro.addr.qr'))}</button></div>
    <div class="pro-qr" data-qrbox="${i}" hidden></div></div>`;
}

function drawPro(b, st) {
  const s = st.status || {}, pay = st.pay || {}, pro = !!s.pro;
  const feats = PRO_FEATS.map((k) => `<li>${ic('check')}<div><b>${esc(t('pro.f.' + k))}</b><span>${esc(t('pro.f.' + k + '.d'))}</span></div></li>`).join('');
  const banner = pro
    ? `<div class="banner info">${ic('check')}<div class="grow"><b>${esc(t('pro.active'))}</b><div class="muted">${esc(t('pro.active.d', { who: s.holder || '', exp: s.expires ? t('pro.exp.on', { d: s.expires }) : t('pro.exp.never') }))}</div></div><button class="btn sm" id="proRemove">${esc(t('pro.remove'))}</button></div>`
    : `<div class="banner info">${ic('sparkles')}<div class="grow"><b>${esc(t('pro.free'))}</b><div class="muted">${esc(t('pro.free.d'))}</div></div></div>`;
  const coins = (pay.coins || []).filter((c) => c && c.address);
  const buy = pro ? '' : (coins.length
    ? card(t('pro.get'), t('pro.steps', { contact: pay.contact || '' }), `<div class="pro-price"><b>${esc(t('pro.price', { p: pay.price_usd }))}</b>${pay.pay_note ? `<span class="muted"> ${esc(pay.pay_note)}</span>` : ''}</div>${coins.map(proAddress).join('')}
        <div class="note">${ic('alert')}<span>${esc(t('pro.warn'))}</span></div><div style="margin-top:12px"><button class="btn" id="proOrder">${ic('copy')}${esc(t('pro.order'))}</button></div>`)
    : card(t('pro.get'), '', `<p class="muted">${esc(t('pro.nopay'))}</p><button class="btn" id="proRetry">${ic('refresh')}${esc(t('pro.retry'))}</button>`));
  const keyCard = pro ? '' : card(t('pro.key'), '', `<textarea class="input" id="proKey" rows="3" placeholder="${esc(t('pro.key.ph'))}" spellcheck="false" dir="ltr" style="font-family:var(--mono,monospace)"></textarea>
      <div style="display:flex;gap:10px;align-items:center;margin-top:10px"><button class="btn primary" id="proAct">${esc(t('pro.activate'))}</button><span id="proRes" class="res"></span></div>`);
  b.innerHTML = banner + card(t('pro.feats'), t('pro.free.all'), `<div class="notes"><ul>${feats}</ul></div>`) + buy + keyCard
    + `<p class="faint" style="font-size:12.5px;margin-top:8px">${ic('info')} ${esc(t('pro.honest'))}</p>`;

  const rm = $('#proRemove'); if (rm) rm.onclick = async () => { const r = await api.license_remove(); drawPro($('#setBody'), r.state); };
  const rt = $('#proRetry'); if (rt) rt.onclick = async () => { rt.disabled = true; const r = await api.pay_refresh(); drawPro($('#setBody'), r.state); };
  $$('[data-copyaddr]', b).forEach((x) => { x.onclick = () => { copyText(coins[+x.dataset.copyaddr].address); toast(t('pro.addr.copied'), { kind: 'ok' }); }; });
  $$('[data-qr]', b).forEach((x) => {
    x.onclick = async () => {
      const i = +x.dataset.qr, box = $(`[data-qrbox="${i}"]`, b);
      if (!box.hidden) { box.hidden = true; return; }
      const q = await api.qr_svg(coins[i].address);
      box.innerHTML = `<svg viewBox="0 0 ${q.side} ${q.side}" width="168" height="168" role="img" aria-label="${esc(t('phone.qr'))}" shape-rendering="crispEdges"><rect width="${q.side}" height="${q.side}" fill="#fff"/><path d="${q.d}" fill="#0b0f24"/></svg>`;
      box.hidden = false;
    };
  });
  const od = $('#proOrder'); if (od) od.onclick = () => {
    const c = coins[0];
    copyText(`Clipscript Pro order\nPrice: ${pay.price_usd} USD\nCoin / network: ${c.coin} ${c.network || ''}\nTransaction ID: \nMy e-mail or Telegram: `);
    toast(t('pro.order.copied'), { kind: 'ok' });
  };
  const act = $('#proAct'); if (act) act.onclick = async () => {
    const res = $('#proRes'), key = $('#proKey').value.trim(); if (!key) return;
    res.style.color = ''; res.innerHTML = ic('refresh', 'spin');
    const r = await api.license_activate(key);
    if (r.ok) { toast(t('pro.ok'), { kind: 'ok' }); drawPro($('#setBody'), r.state); }
    else { res.style.color = 'var(--bad)'; res.textContent = tOr('pro.err.' + r.reason, t('pro.err.format')); }
  };
}

/* ----- Settings > General: text and subtitles, private details ----- */
function textCards() {
  const s = S.settings, kinds = new Set(s.redact_kinds || []);
  return card(t('set.text'), '', [
    row(t('set.fapolish'), t('set.fapolish.d'), sw('swFa', s.fa_polish !== false)),
    row(t('set.digits'), t('set.digits.d'), segHtml('digSeg', [['keep', t('set.digits.keep')], ['fa', '۱۲۳'], ['en', '123']], s.fa_digits || 'keep')),
    row(t('set.layout'), t('layout.' + (s.sub_layout || 'standard') + '.d'), segHtml('layoutSeg', ['standard', 'social', 'wide'].map((k) => [k, t('layout.' + k)]), s.sub_layout || 'standard')),
  ].join('')) + card(t('set.hide'), t('set.hide.d'), [
    row(t('set.hide.kinds'), '', `<div class="chips" id="redKinds">${REDACT_KINDS.map((k) => `<label class="chipbtn ${kinds.has(k) ? 'on' : ''}" style="cursor:pointer"><input type="checkbox" data-rk="${k}" ${kinds.has(k) ? 'checked' : ''} style="display:none">${esc(t('red.' + k))}</label>`).join('')}</div>`, true),
    row(t('set.hide.words'), t('set.hide.words.d'), `<textarea class="input" id="redWords" rows="2" spellcheck="false" dir="auto">${esc(s.redact_words || '')}</textarea>`, true),
  ].join(''));
}
function bindTextCards() {
  bindSw('swFa', 'fa_polish');
  bindSeg('digSeg', (v) => saveSettings({ fa_digits: v }));
  bindSeg('layoutSeg', async (v) => { await saveSettings({ sub_layout: v }); drawSection(); });
  $$('[data-rk]').forEach((x) => { x.onchange = async () => { x.parentElement.classList.toggle('on', x.checked); await saveSettings({ redact_kinds: $$('[data-rk]').filter((y) => y.checked).map((y) => y.dataset.rk) }); }; });
  const w = $('#redWords'); if (w) w.onchange = () => saveSettings({ redact_words: w.value });
}

/* ----- Pro features used from other screens ----- */
function proToast(err) {
  if (err && err.code === 'pro_required') { toast(tOr('err.pro_required.title', err.title), { kind: 'info', action: { label: t('err.open.pro'), fn: () => go('#/settings/pro') } }); return true; }
  return false;
}

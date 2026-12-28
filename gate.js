(() => {
const sb = supabase.createClient('__URL__', '__KEY__', {auth: {persistSession: true, autoRefreshToken: true}});
const $ = id => document.getElementById(id);
let factor = null, forced = false, started = false, first = null;
function step(name, err) {
  $('gate').hidden = false;
  for (const n of ['wait', 'login', 'enroll', 'code', 'newpass', 'retry']) $('step-' + n).hidden = n !== name;
  $('gate-error').textContent = err || '';
}
// ends the sign-in on this computer even when the server does not answer
async function leave() {
  try { await sb.auth.signOut({scope: 'local'}); } catch { /* cleared below */ }
  for (const k of Object.keys(localStorage)) if (k.startsWith('__STORE__')) localStorage.removeItem(k);
}
async function read() {
  const {data, error} = await sb.functions.invoke('board', {body: {}});
  if (error) { const e = new Error('read'); e.code = error.context && error.context.status; throw e; }
  return data;
}
// the dashboard asks for the cards here; the first read is the one that opened it
window.readCards = async () => {
  if (first) { const f = first; first = null; return f; }
  try {
    const d = await read();
    if (JSON.stringify(d.team) !== JSON.stringify(window.TEAM)) location.reload();
    return d.cards;
  } catch (e) { if (e.code === 401) { await leave(); location.reload(); } throw e; }
};
async function enter() {
  if (started) { $('gate').hidden = true; return; }
  step('wait');
  let d;
  try { d = await read(); } catch (e) {
    if (e.code === 401) { await leave(); return step('login', 'Please sign in again.'); }
    return step('retry', 'Trello could not be read just now.');
  }
  window.TEAM = d.team; first = d.cards; started = true;
  $('gate').hidden = true;
  window.startDash();
}
async function gate(err) {
  const {data: {session}} = await sb.auth.getSession();
  if (!session) return step('login', err);
  const {data: {user}, error: gone} = await sb.auth.getUser();
  if (gone) {
    if (gone.status && gone.status < 500) { await leave(); return step('login', err); }
    return step('retry', 'No connection just now.');
  }
  const {data: aal} = await sb.auth.mfa.getAuthenticatorAssuranceLevel();
  if (aal && aal.currentLevel === 'aal2') return user.user_metadata.must_change_pw ? newpass(true) : enter();
  const factors = user.factors || [], ok = factors.find(x => x.factor_type === 'totp' && x.status === 'verified');
  if (ok) { factor = ok.id; return step('code', err); }
  for (const x of factors) await sb.auth.mfa.unenroll({factorId: x.id});
  const {data, error} = await sb.auth.mfa.enroll({factorType: 'totp', friendlyName: 'Phone ' + new Date().toISOString().slice(0, 19), issuer: 'Design dashboard'});
  if (error) return step('login', error.message);
  factor = data.id;
  $('qr').src = data.totp.qr_code;
  $('secret').textContent = data.totp.secret;
  step('enroll', err);
}
$('form-login').addEventListener('submit', async e => {
  e.preventDefault();
  const {error} = await sb.auth.signInWithPassword({email: $('email').value.trim(), password: $('password').value});
  $('password').value = '';
  if (error) return step('login', error.status === 400 ? 'Email or password not right.' : 'Could not sign in: ' + error.message);
  gate();
});
for (const id of ['form-enroll', 'form-code']) $(id).addEventListener('submit', async e => {
  e.preventDefault();
  const input = e.target.querySelector('input');
  const {error} = await sb.auth.mfa.challengeAndVerify({factorId: factor, code: input.value.trim()});
  input.value = '';
  if (!error) { $('qr').removeAttribute('src'); $('secret').textContent = ''; }
  if (error) return step(id === 'form-enroll' ? 'enroll' : 'code', 'That code did not work. Try the newest one.');
  gate();
});
function newpass(must) {
  forced = must;
  $('newpass-cancel').hidden = must;
  $('newpass-note').textContent = must ? 'First sign-in: pick your own password now. At least 10 characters.' : 'Pick a new password. At least 10 characters.';
  step('newpass');
}
$('newpass-cancel').addEventListener('click', () => { $('gate').hidden = true; });
for (const b of document.querySelectorAll('.other')) b.addEventListener('click', async () => { await leave(); step('login'); });
$('retry').addEventListener('click', () => gate());
$('form-newpass').addEventListener('submit', async e => {
  e.preventDefault();
  const a = $('newpass1').value, b = $('newpass2').value;
  if (a.length < 10) return step('newpass', 'Use at least 10 characters.');
  if (a !== b) return step('newpass', 'The two passwords are not the same.');
  const {error} = await sb.auth.updateUser({password: a, data: {must_change_pw: false}});
  if (error) return step('newpass', /different/i.test(error.message) ? 'That is your current password. Pick a new one.' : 'Could not change it: ' + error.message);
  $('newpass1').value = $('newpass2').value = '';
  if (forced) return gate();
  $('gate').hidden = true;
});
window.account = {change: () => newpass(false), out: async () => { await leave(); location.reload(); }};
gate();
})();

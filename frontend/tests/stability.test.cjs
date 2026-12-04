const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const { randomUUID } = require('node:crypto');

// A small hook boundary harness: fake sockets and timers, no network or provider calls.
function harness() {
  const slots = [], effects = [], timers = new Map(), sockets = [];
  let cursor = 0, timerId = 0, token = 'access token', problemId = 'first';
  const storage = new Map();
  let latest = Promise.resolve(null);
  const same = (a, b) => a && b && a.length === b.length && a.every((v, i) => Object.is(v, b[i]));
  const react = {
    useState(initial) {
      const i = cursor++;
      if (!(i in slots)) slots[i] = typeof initial === 'function' ? initial() : initial;
      return [slots[i], value => { slots[i] = typeof value === 'function' ? value(slots[i]) : value; }];
    },
    useRef(initial) {
      const i = cursor++;
      if (!(i in slots)) slots[i] = { current: initial };
      return slots[i];
    },
    useCallback(fn, deps) {
      const i = cursor++;
      if (!slots[i] || !same(slots[i].deps, deps)) slots[i] = { deps, fn };
      return slots[i].fn;
    },
    useEffect(fn, deps) {
      const i = cursor++;
      if (!slots[i] || !same(slots[i].deps, deps)) effects.push(() => {
        slots[i]?.cleanup?.();
        slots[i] = { deps, cleanup: fn() };
      });
    },
  };
  class Socket {
    static OPEN = 1;
    constructor(url) { this.url = url; this.readyState = 0; this.sent = []; sockets.push(this); }
    open() { this.readyState = 1; this.onopen?.(); }
    send(message) { this.sent.push(JSON.parse(message)); }
    emit(data) { this.onmessage?.({ data: JSON.stringify(data) }); }
    close() { this.readyState = 3; this.onclose?.(); }
  }
  const module = { exports: {} };
  const code = ts.transpileModule(fs.readFileSync(path.join(__dirname, '../src/features/auth/useTutorWebSocket.ts'), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  vm.runInNewContext(code, {
    exports: module.exports,
    require: name => name === 'react' ? react : { WS_BASE: 'ws://test/ws', platformApi: { getLatestTutorSession: () => latest } },
    localStorage: { getItem: key => key === 'access_token' ? token : storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) }, WebSocket: Socket,
    crypto: { randomUUID }, console, AbortController,
    setTimeout: fn => { timers.set(++timerId, fn); return timerId; },
    clearTimeout: id => timers.delete(id),
  });
  return {
    sockets, timers, storage, setLatest: value => { latest = value; }, validate: module.exports.validateCoachingData,
    render(id = problemId, ownerId = 'student-1') {
      problemId = id; cursor = 0;
      const result = module.exports.useTutorWebSocket(id, ownerId);
      while (effects.length) effects.shift()();
      return result;
    },
    setToken: value => { token = value; },
    unmount() { slots.forEach(slot => slot?.cleanup?.()); },
  };
}

const valid = { observation: 'Check this loop.', key_question: 'What ends the loop?', hint: 'Check the boundary.' };

test('validated coaching trims strings and preserves source references', () => {
  const h = harness();
  const result = h.validate({ ...valid, hint: '  Check the boundary.  ' }, ['DSA notes']);
  assert.equal(result.hint, valid.hint);
  assert.equal(result.sources[0], 'DSA notes');
});

test('malformed coaching shapes and source types are rejected', () => {
  const h = harness();
  for (const value of [null, [], {}, { ...valid, hint: 123 }, { ...valid, hint: ' ' },
    { ...valid, hint: 'a'.repeat(601) }, { ...valid, unexpected: true }]) {
    assert.throws(() => h.validate(value));
  }
  assert.throws(() => h.validate(valid, [123]));
});

function connected() {
  const h = harness(); h.render(); h.sockets[0].open(); h.render(); return h;
}

test('structured error retains fallback guidance and clears pending request', () => {
  const h = connected();
  h.render().askAction('socratic_guide', 'pass', 'Hint');
  assert.equal(h.render().isStreaming, true);
  h.sockets[0].emit({ event: 'structured_coaching_error', error: 'Unavailable', fallback_guidance: 'Trace base cases.' });
  const result = h.render();
  assert.match(result.messages.at(-1).text, /Trace base cases/);
  assert.equal(result.isStreaming, false);
  assert.equal(h.timers.size, 0);
});

test('valid coaching reaches the card while invalid data never becomes structured UI', () => {
  const h = connected(), socket = h.sockets[0];
  socket.emit({ event: 'structured_coaching', data: valid, sources: [] });
  assert.equal(h.render().messages.at(-1).structured.hint, valid.hint);
  socket.emit({ event: 'structured_coaching', data: { ...valid, hint: null } });
  assert.equal(h.render().messages.at(-1).structured, undefined);
  assert.match(h.render().messages.at(-1).text, /invalid feedback/);
});

test('pending requests disable duplicates immediately', () => {
  const h = connected(), result = h.render();
  result.askAction('socratic_guide', 'pass', 'Hint');
  result.askAction('socratic_guide', 'pass', 'Hint again');
  assert.equal(h.sockets[0].sent.length, 1);
  assert.equal(h.render().messages.filter(message => message.sender === 'user').length, 1);
});

test('a sanitization warning does not finish the request before coaching arrives', () => {
  const h = connected(); h.render().requestReview('pass', { success: false, error: 'Failed' });
  assert.equal(h.sockets[0].sent[0].execution_result.error, 'Failed');
  h.sockets[0].emit({ event: 'guardrail_warning', message: 'Input sanitized.' });
  assert.equal(h.render().isStreaming, true);
  h.sockets[0].emit({ event: 'stream_end' });
  assert.equal(h.render().isStreaming, false);
});

test('disconnected requests show a notice and do not stay thinking', () => {
  const h = connected(); h.sockets[0].close();
  h.render().requestReview('pass');
  assert.equal(h.render().isStreaming, false);
  assert.match(h.render().messages.at(-1).text, /disconnected/);
});

test('problem changes clear messages and ignore callbacks from the old socket', () => {
  const h = connected(), oldSocket = h.sockets[0];
  h.render('second'); h.sockets[1].open();
  oldSocket.emit({ message: 'Old answer' }); oldSocket.onclose();
  assert.equal(h.render().status, 'connected');
  assert.equal(h.render().messages.some(message => message.text === 'Old answer'), false);
  assert.equal(oldSocket.readyState, 3);
  assert.match(h.sockets[1].url, /access%20token/);
});

test('timeouts stop pending state and close the abandoned socket', () => {
  const h = connected(); h.render().requestReview('pass');
  [...h.timers.values()][0]();
  assert.equal(h.render().isStreaming, false);
  assert.equal(h.render().status, 'error');
  assert.equal(h.sockets[0].readyState, 3);
  h.sockets[0].emit({ event: 'structured_coaching', data: valid });
  assert.match(h.render().messages.at(-1).text, /timed out/);
});

test('unmount closes sockets and clears request timers', () => {
  const h = connected(); h.render().requestReview('pass'); h.unmount();
  assert.equal(h.timers.size, 0);
  assert.equal(h.sockets[0].readyState, 3);
});

test('missing access token does not create a socket', () => {
  const h = harness(); h.setToken(null); h.render();
  assert.equal(h.sockets.length, 0);
  assert.equal(h.render().status, 'disconnected');
});


test('switching accounts closes the old socket and creates an isolated saved session', () => {
  const h = harness(); h.render('first', 'alice'); h.sockets[0].open();
  h.render('first', 'alice').requestReview('alice code');
  const firstSession = h.sockets[0].sent[0].session_id;
  assert.equal(h.storage.get('tutor_session_alice_first'), firstSession);
  h.render('first', 'bob'); h.sockets[1].open();
  h.render('first', 'bob').requestReview('bob code');
  assert.equal(h.sockets[0].readyState, 3);
  assert.notEqual(h.sockets[1].sent[0].session_id, firstSession);
  assert.equal(h.storage.get('tutor_session_bob_first'), h.sockets[1].sent[0].session_id);
  h.sockets[0].emit({ message: 'stale Alice feedback' });
  assert.equal(h.render('first', 'bob').messages.some(m => m.text.includes('Alice')), false);
  h.unmount();
});

test('late session-history restoration cannot overwrite a new coaching request', async () => {
  const h = harness(); let resolve;
  h.setLatest(new Promise(done => { resolve = done; }));
  h.render(); h.sockets[0].open();
  h.render().askAction('socratic_guide', 'pass', 'New question');
  resolve({ session_id: 'old-history', messages: [{ role: 'assistant', content: 'Stale history' }] });
  await Promise.resolve(); await Promise.resolve();
  const result = h.render();
  assert.equal(result.messages.some(m => m.text === 'New question'), true);
  assert.equal(result.messages.some(m => m.text === 'Stale history'), false);
  assert.notEqual(result.sessionId, 'old-history');
  h.unmount();
});


test('review before any code run omits execution evidence instead of sending a wrapper as a result', () => {
  const h = connected();
  h.render().requestReview('pass', { executionResult: null });
  assert.equal(h.sockets[0].sent[0].execution_result, undefined);
  assert.equal(h.sockets[0].sent[0].require_live, true);
  h.unmount();
});


test('retry clears the previous provider error while the new request is pending', () => {
  const h = connected();
  h.render().askAction('socratic_guide', 'pass', 'Help');
  h.sockets[0].emit({ error: 'AI coaching unavailable.', code: 'AI_COACH_UNAVAILABLE' });
  assert.match(h.render().coachError, /unavailable/);
  h.render().askAction('socratic_guide', 'pass', 'Try again');
  assert.equal(h.render().coachError, null);
  assert.equal(h.render().isStreaming, true);
  h.sockets[0].emit({ event: 'structured_coaching', data: valid });
  assert.equal(h.render().isStreaming, false);
  assert.equal(h.render().coachError, null);
  h.unmount();
});

test('request timeout exposes a recoverable coaching error and reconnect clears it', () => {
  const h = connected();
  h.render().requestReview('pass');
  [...h.timers.values()][0]();
  assert.match(h.render().coachError, /timed out/);
  h.render().reconnect();
  assert.equal(h.render().coachError, null);
  h.sockets.at(-1).open();
  assert.equal(h.render().status, 'connected');
  h.unmount();
});

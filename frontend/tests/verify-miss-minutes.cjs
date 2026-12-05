/* Real Chromium rendering with offline fixture transport. No claim of live-provider E2E. */
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const playwright = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const root = path.resolve(__dirname, '../..');
const dist = path.join(root, 'scratch/miss-minutes-browser');
const output = path.join(root, 'scratch/miss-minutes-evidence');
fs.mkdirSync(output, { recursive: true });
const exerciseId = 'ex_fruit_into_baskets';
const studentCode = 'def totalFruit(fruits):\n    return -123  # preserved student draft\n';
const exercise = {
  id: exerciseId,
  title: 'Fruit Into Baskets',
  difficulty: 'medium',
  concept_name: 'Sliding Window',
  instructions: 'Find the longest continuous row containing at most two fruit types.',
  starter_code: 'def totalFruit(fruits):\n    pass\n',
  entrypoint: 'totalFruit',
  lesson_id: 'fruit-lesson',
  test_cases_json: [{ input: { fruits: [1, 2, 1, 3, 2, 2] }, expected: 3 }],
};

async function setup(context, authenticated = false) {
  const requests = [],
    coaching = [],
    errors = [];
  await context.addInitScript(
    ({ authenticated, code, id }) => {
      if (authenticated) {
        localStorage.setItem('access_token', 'fixture-access-token');
        if (localStorage.getItem(`dsa_draft_student-1_${id}`) === null)
          localStorage.setItem(`dsa_draft_student-1_${id}`, code);
      }
    },
    { authenticated, code: studentCode, id: exerciseId },
  );
  const tutor = { manual: false, send: null };
  await context.routeWebSocket('**/ws/tutor?*', (ws) => {
    ws.onMessage((raw) => {
      coaching.push(JSON.parse(String(raw)));
      if (tutor.manual) {
        tutor.send = (event) => ws.send(JSON.stringify(event));
        return;
      }
      ws.send(
        JSON.stringify({
          error: 'AI coaching is unavailable. Walkthrough remains usable.',
          code: 'AI_COACH_UNAVAILABLE',
        }),
      );
    });
  });
  await context.route('**/*', async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.startsWith('/api/')) {
      requests.push({ path: url.pathname, method: route.request().method() });
      let data = null;
      if (url.pathname.endsWith('/users/me'))
        data = {
          id: 'student-1',
          email: 'learner@example.test',
          full_name: 'Learner',
          profile: {
            preferred_language: 'python',
            experience_level: 'beginner',
            career_goal: 'Learning',
          },
        };
      else if (url.pathname.endsWith(`/exercises/${exerciseId}`)) data = exercise;
      else if (url.pathname.endsWith('/ai/tutor-sessions/latest'))
        data = { session_id: null, messages: [] };
      else
        return route.fulfill({
          status: 503,
          contentType: 'application/json',
          body: JSON.stringify({ detail: 'Offline browser fixture: service unavailable' }),
        });
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(data),
      });
    }
    if (url.pathname.includes('/vs/') && /cdn/.test(url.hostname)) {
      const monacoRoot = path.join(root, 'frontend/node_modules/monaco-editor/min/vs');
      const file = path.resolve(monacoRoot, url.pathname.split('/vs/')[1]);
      if (!file.startsWith(monacoRoot + path.sep) || !fs.existsSync(file)) return route.abort();
      return route.fulfill({
        path: file,
        headers: { 'access-control-allow-origin': '*' },
        contentType: file.endsWith('.css')
          ? 'text/css'
          : file.endsWith('.ttf')
            ? 'font/ttf'
            : 'application/javascript',
      });
    }
    if (url.pathname.startsWith('/assets/')) {
      const file = path.join(dist, 'assets', path.basename(url.pathname));
      if (!fs.existsSync(file)) return route.abort();
      return route.fulfill({
        path: file,
        contentType: file.endsWith('.css') ? 'text/css' : 'application/javascript',
      });
    }
    if (url.hostname === 'localhost')
      return route.fulfill({
        path: path.join(dist, 'tests/miss-minutes.browser.html'),
        contentType: 'text/html',
      });
    return route.abort(); // No CDN, model, microphone or external-network dependency.
  });
  const page = await context.newPage();
  page.on('pageerror', (e) => errors.push(e.message));
  return { page, requests, coaching, errors, tutor };
}

async function noOverflow(page) {
  assert.equal(
    await page.evaluate(() => document.documentElement.scrollWidth > innerWidth),
    false,
    'horizontal page overflow',
  );
}
async function freezeSnapshot(page, name) {
  await page.screenshot({ path: path.join(output, name), fullPage: true });
}
async function run() {
  const browser = await playwright.chromium.launch({
    ...(process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE
      ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE }
      : {}),
    args: ['--disable-gpu'],
    timeout: 20000,
  });
  try {
    const desktop = await browser.newContext({
      viewport: { width: 1440, height: 1000 },
      deviceScaleFactor: Number(process.env.MISS_MINUTES_CAPTURE_SCALE || 1),
    });
    const { page, errors } = await setup(desktop);
    await page.goto('http://localhost/dev/miss-minutes');
    await page.getByRole('heading', { name: 'Two baskets. One moving window.' }).waitFor();
    await noOverflow(page);
    const allStates = [
      'greeting',
      'idle',
      'thinking',
      'explaining',
      'pointing',
      'encouragement',
      'celebrating',
      'error',
      'unavailable',
    ];
    for (const state of allStates) {
      await page.getByLabel('Animation state', { exact: true }).selectOption(state);
      await page.waitForTimeout(260);
      await page
        .locator('[data-preview-state]')
        .screenshot({ path: path.join(output, `rig-${state}.png`) });
      assert.equal(
        await page.locator('[data-preview-state]').getAttribute('data-preview-state'),
        state,
      );
    }
    await page.getByLabel('Animation state', { exact: true }).selectOption('idle');
    await page.waitForTimeout(650);
    const rightWrist = page.locator('[data-preview-state] [data-rig-wrist="1"]');
    const wristPosition = () =>
      rightWrist.evaluate((el) => {
        const matrix = el.transform.baseVal.consolidate().matrix;
        return { x: matrix.e, y: matrix.f };
      });
    const tuckedStart = await wristPosition();
    await page.getByLabel('Animation state', { exact: true }).selectOption('thinking');
    await page.waitForTimeout(100);
    const movingWrist = await wristPosition();
    await page.waitForTimeout(650);
    const tuckedEnd = await wristPosition();
    assert.ok(Math.hypot(movingWrist.x - tuckedStart.x, movingWrist.y - tuckedStart.y) > 0.5);
    assert.ok(
      Math.hypot(movingWrist.x - tuckedEnd.x, movingWrist.y - tuckedEnd.y) > 0.5,
      'the wrist glides through an intermediate position rather than snapping',
    );
    const anchorToggle = page.getByLabel('Show wrist and foot anchors');
    assert.equal(await anchorToggle.isChecked(), false);
    await anchorToggle.check();
    await page
      .locator('[data-preview-state]')
      .screenshot({ path: path.join(output, 'rig-anchors.png') });
    await anchorToggle.uncheck();
    for (const state of ['idle', 'thinking', 'pointing']) {
      await page.getByLabel('Animation state', { exact: true }).selectOption(state);
      await page.waitForTimeout(600);
      const soles = await page.locator('[data-preview-state] [data-rig-foot]').evaluateAll((feet) =>
        feet.map((foot) => {
          const matrix = foot.getCTM();
          return { x: matrix.b, y: matrix.d * 12 + matrix.f };
        }),
      );
      assert.equal(soles.length, 2);
      assert.ok(
        soles.every((sole) => Math.abs(sole.x) < 1e-8),
        'shoe soles stay level',
      );
      assert.ok(Math.abs(soles[0].y - soles[1].y) < 0.01, 'both soles share the ground');
    }
    await page.getByLabel('Animation state', { exact: true }).selectOption('greeting');
    const motionFrames = [];
    for (const state of ['greeting', 'thinking', 'pointing', 'celebrating', 'unavailable']) {
      await page.getByLabel('Animation state', { exact: true }).selectOption(state);
      for (let frame = 0; frame < 12; frame++) {
        await page.waitForTimeout(100);
        const name = `motion-${String(motionFrames.length).padStart(2, '0')}.png`;
        await page.locator('[data-preview-state]').screenshot({ path: path.join(output, name) });
        motionFrames.push({ name, time: Date.now(), state });
      }
    }
    fs.writeFileSync(
      path.join(output, 'motion-timing.json'),
      JSON.stringify(motionFrames, null, 2),
    );
    await page.getByLabel('Animation state', { exact: true }).selectOption('greeting');
    // A hidden tab must stop the animation loop until visibility returns.
    await page.evaluate(() => {
      Object.defineProperty(document, 'hidden', { configurable: true, value: true });
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await page.waitForTimeout(60);
    const hiddenRig = await page.locator('[data-preview-state] svg').innerHTML();
    await page.waitForTimeout(180);
    assert.equal(await page.locator('[data-preview-state] svg').innerHTML(), hiddenRig);
    await page.evaluate(() => {
      Object.defineProperty(document, 'hidden', { configurable: true, value: false });
      document.dispatchEvent(new Event('visibilitychange'));
    });
    // Actual poses must change over time; pause must freeze the rendered character.
    const rig = page.locator('[data-preview-state] svg');
    const first = await rig.innerHTML();
    await page.waitForTimeout(280);
    assert.notEqual(await rig.innerHTML(), first);
    await page.getByRole('button', { name: 'Pause preview motion', exact: true }).click();
    await page.waitForTimeout(60);
    const paused = await rig.innerHTML();
    await page.waitForTimeout(200);
    assert.equal(await rig.innerHTML(), paused);
    await freezeSnapshot(page, 'desktop-greeting.png');
    await page.getByRole('button', { name: 'Move left: remove a tree', exact: true }).click();
    await page.getByText('Take another look.', { exact: false }).waitFor();
    await page.getByRole('button', { name: 'Move right: add a tree', exact: true }).click();
    await page.getByText('Exactly.', { exact: false }).waitFor();
    for (let i = 0; i < 7; i++)
      await page.getByRole('button', { name: 'Next', exact: true }).click();
    assert.equal(
      await page.locator('[data-character-state]').getAttribute('data-character-state'),
      'pointing',
    );
    await page.getByRole('button', { name: 'A small clue' }).click();
    await freezeSnapshot(page, 'desktop-third-fruit.png');
    await page.getByRole('button', { name: 'Light theme', exact: true }).click();
    await noOverflow(page);
    await freezeSnapshot(page, 'desktop-light-theme.png');
    await page.getByRole('button', { name: 'Dark theme', exact: true }).click();
    await page.getByRole('button', { name: 'Back', exact: true }).click();
    await page.getByRole('button', { name: 'Next', exact: true }).click();
    while (await page.getByRole('button', { name: 'Next', exact: true }).isEnabled())
      await page.getByRole('button', { name: 'Next', exact: true }).click();
    assert.equal(await page.getByTestId('mm-best').innerText(), '3');
    assert.equal(
      await page.getByRole('button', { name: 'Compare with the explanation' }).isEnabled(),
      false,
    );
    await page
      .getByLabel('Your explanation', { exact: true })
      .fill('Both pointers move forward at most n times.');
    await page.getByRole('button', { name: 'Compare with the explanation' }).click();
    await page
      .getByText('This is a reference explanation, not an AI assessment', { exact: false })
      .waitFor();
    await page.getByLabel('Example', { exact: true }).selectOption('4');
    await page.getByRole('button', { name: 'Next', exact: true }).click();
    assert.equal(await page.getByTestId('mm-best').innerText(), '0');
    await page.getByLabel('Example', { exact: true }).selectOption('0');
    await page.getByRole('button', { name: 'Replay', exact: true }).click();
    await page.waitForTimeout(2050);
    assert.match(await page.locator('.mm-example-row').innerText(), /Step 2/);
    await page.getByRole('button', { name: 'Stop replay', exact: true }).click();
    await page.getByRole('button', { name: 'Reset', exact: true }).click();
    await page.getByRole('button', { name: 'Minimize character', exact: true }).click();
    assert.equal(await page.locator('[data-character-state]').count(), 0);
    await page.getByRole('button', { name: 'Show Miss Minutes', exact: true }).click();
    assert.deepEqual(errors, []);
    await desktop.close();

    const mobile = await browser.newContext({
      viewport: { width: 390, height: 844 },
      reducedMotion: 'reduce',
    });
    const mobileFixture = await setup(mobile);
    await mobileFixture.page.goto('http://localhost/dev/miss-minutes');
    await mobileFixture.page
      .getByRole('heading', { name: 'Two baskets. One moving window.' })
      .waitFor();
    await noOverflow(mobileFixture.page);
    const mobileRig = mobileFixture.page.locator('[data-preview-state] svg');
    const still = await mobileRig.innerHTML();
    await mobileFixture.page.waitForTimeout(220);
    assert.equal(await mobileRig.innerHTML(), still);
    await freezeSnapshot(mobileFixture.page, 'mobile-reduced-motion.png');
    await mobile.close();

    const workspace = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const integrated = await setup(workspace, true),
      p = integrated.page;
    await p.goto(`http://localhost/workspace/${exerciseId}`);
    const mascotDock = p.locator('[data-companion-mini]');
    const mascotSvg = mascotDock.locator('svg');
    await mascotSvg.evaluate((svg) => { window.__originalMascotSvg = svg; });
    await p.getByRole('button', { name: 'Minimize Mascot' }).click();
    await p.waitForTimeout(120);
    const shrinkingWidth = (await mascotDock.boundingBox()).width;
    assert.ok(shrinkingWidth >= 48 && shrinkingWidth <= 135);
    assert.ok(
      await mascotSvg.evaluate((svg) => parseFloat(getComputedStyle(svg.parentElement.parentElement).transitionDuration) >= 0.5),
      'the clock rotates and scales through a half-second transition',
    );
    assert.match(await mascotSvg.locator('..').locator('..').getAttribute('style'), /rotate\(360deg\) scale\(0\.5\)/);
    await freezeSnapshot(p, 'desktop-mascot-shrinking.png');
    await p.waitForTimeout(520);
    assert.equal(await mascotDock.getAttribute('data-companion-mini'), 'true');
    assert.ok((await mascotDock.boundingBox()).width <= 49);
    assert.equal(await mascotSvg.evaluate((svg) => svg === window.__originalMascotSvg), true);
    await freezeSnapshot(p, 'desktop-mascot-minimized.png');
    await p.getByRole('button', { name: 'Expand Mascot' }).click();
    await p.waitForTimeout(520);
    assert.equal(await mascotDock.getAttribute('data-companion-mini'), 'false');
    assert.equal(await mascotSvg.evaluate((svg) => svg === window.__originalMascotSvg), true);
    await p.emulateMedia({ reducedMotion: 'reduce' });
    await p.getByRole('button', { name: 'Minimize Mascot' }).click();
    assert.ok(
      await mascotDock.evaluate((dock) => parseFloat(getComputedStyle(dock).transitionDuration) < 0.001),
      'reduced motion removes the swirl transition',
    );
    await p.getByRole('button', { name: 'Expand Mascot' }).click();
    await p.emulateMedia({ reducedMotion: 'no-preference' });
    await p.getByRole('button', { name: 'Guided walkthrough', exact: true }).click();
    await p.getByRole('dialog').waitFor();
    await p
      .getByText('Connection ready. Provider availability is checked when you request coaching.', {
        exact: true,
      })
      .waitFor();
    assert.equal(
      await p
        .getByRole('button', { name: 'Back to my code' })
        .evaluate((el) => el === document.activeElement),
      true,
    );
    await p.keyboard.press('Shift+Tab');
    assert.equal(
      await p.getByRole('dialog').evaluate((el) => el.contains(document.activeElement)),
      true,
    );
    await p.keyboard.press('Tab');
    assert.equal(
      await p
        .getByRole('button', { name: 'Back to my code' })
        .evaluate((el) => el === document.activeElement),
      true,
    );
    await p.getByRole('button', { name: 'Next', exact: true }).click();
    await p.keyboard.press('Escape');
    await p.locator('[data-code-editor] textarea').first().focus();
    await p.waitForTimeout(550);
    const editingDock = await p.getByRole('button', { name: /DSA AI Coach Mascot:/ }).boundingBox();
    assert.ok(editingDock.height < 100);
    await p.reload();
    await p.getByRole('button', { name: 'Guided walkthrough', exact: true }).click();
    assert.match(await p.locator('.mm-example-row').innerText(), /Step 2/);
    await p.getByRole('button', { name: 'Ask for a coaching hint', exact: true }).click();
    await p
      .getByText('AI coaching is unavailable. Walkthrough remains usable.', { exact: false })
      .first()
      .waitFor();
    assert.equal(integrated.coaching.length, 1);
    const payload = integrated.coaching[0];
    assert.equal(payload.code, studentCode);
    assert.equal(payload.exercise_id, exerciseId);
    assert.equal(payload.require_live, true);
    assert.equal(payload.learning_context.intent, 'hint');
    assert.equal(payload.learning_context.right, 0);
    assert.equal(payload.execution_result, undefined);
    assert.equal(await p.getByRole('dialog').count(), 1);
    assert.equal(
      await p.locator('[data-character-state]').getAttribute('data-character-state'),
      'unavailable',
    );
    await p.getByText('AI coaching unavailable.', { exact: false }).waitFor();
    await freezeSnapshot(p, 'desktop-workspace-unavailable.png');
    integrated.tutor.manual = true;
    await p.getByRole('button', { name: 'Try coaching again', exact: true }).click();
    await p.getByText('Miss Minutes is considering your question...', { exact: true }).waitFor();
    assert.equal(
      await p.locator('[data-character-state]').getAttribute('data-character-state'),
      'thinking',
    );
    assert.equal(await p.getByRole('dialog').count(), 1);
    integrated.tutor.send({ event: 'stream_start', action: 'socratic_guide' });
    integrated.tutor.send({
      event: 'structured_coaching',
      data: {
        observation: 'Two fruit types are present in this example window.',
        key_question: 'Which pointer should move to inspect the next tree?',
        hint: 'Keep the left edge while the window remains valid.',
      },
      sources: ['fixture-sliding-window-note'],
    });
    integrated.tutor.send({ event: 'stream_end', action: 'socratic_guide' });
    const feedback = p.getByRole('region', { name: 'AI coaching feedback' });
    await feedback
      .getByText('Which pointer should move to inspect the next tree?', { exact: true })
      .waitFor();
    assert.equal(
      await p.locator('[data-character-state]').getAttribute('data-character-state'),
      'explaining',
    );
    assert.match(await feedback.innerText(), /fixture-sliding-window-note/);
    assert.match(await feedback.innerText(), /L=0, R=0/);
    await freezeSnapshot(p, 'desktop-workspace-session.png');
    while (await p.getByRole('button', { name: 'Next', exact: true }).isEnabled()) {
      await p.getByRole('button', { name: 'Next', exact: true }).click();
    }
    await p
      .getByLabel('Your explanation', { exact: true })
      .fill('Both pointers only move forward, so each fruit enters and leaves at most once.');
    await p.getByRole('button', { name: 'Check my explanation with AI', exact: true }).click();
    await p.getByText('Miss Minutes is considering your question...', { exact: true }).waitFor();
    integrated.tutor.send({ event: 'stream_start', action: 'socratic_guide' });
    integrated.tutor.send({
      event: 'structured_coaching',
      data: {
        observation: 'Your explanation identifies the forward movement of both pointers.',
        key_question: 'Why may removing just one tree leave three fruit types?',
        hint: 'Explain the while loop as maintaining the two-type invariant.',
      },
      sources: [],
    });
    integrated.tutor.send({ event: 'stream_end', action: 'socratic_guide' });
    await feedback
      .getByText('Why may removing just one tree leave three fruit types?', { exact: true })
      .waitFor();
    assert.equal(integrated.coaching.at(-1).learning_context.intent, 'explanation_check');
    assert.match(integrated.coaching.at(-1).learning_context.reflection, /Both pointers/);
    assert.equal(integrated.coaching.at(-1).execution_result, undefined);
    assert.match(await feedback.innerText(), /Your explanation and the selected fruit example/);
    assert.equal(
      await p.evaluate((id) => localStorage.getItem(`dsa_draft_student-1_${id}`), exerciseId),
      studentCode,
    );
    assert.equal(
      integrated.requests.some((r) => /execut|submission/.test(r.path) && r.method === 'POST'),
      false,
    );
    await p.setViewportSize({ width: 390, height: 844 });
    await noOverflow(p);
    await freezeSnapshot(p, 'mobile-workspace-session.png');
    await p.keyboard.press('Escape');
    await noOverflow(p);
    await p.getByRole('button', { name: 'Code', exact: true }).click();
    assert.equal(await p.getByRole('region', { name: 'Mascot Coaching Message' }).count(), 0);
    await p.waitForTimeout(550);
    const dock = await p.getByRole('button', { name: /DSA AI Coach Mascot:/ }).boundingBox();
    assert.ok(dock.height < 100);
    await freezeSnapshot(p, 'mobile-workspace-code.png');
    await p.getByRole('button', { name: 'Guided walkthrough', exact: true }).click();
    await p.getByRole('button', { name: 'Review my code', exact: true }).click();
    await p.getByText('Miss Minutes is considering your question...', { exact: true }).waitFor();
    integrated.tutor.send({ event: 'stream_start', action: 'code_auditor' });
    integrated.tutor.send({ event: 'token', chunk: 'Inspect the frequency map. ' });
    await p
      .getByRole('region', { name: 'AI coaching feedback' })
      .getByText('Inspect the frequency map.', { exact: true })
      .waitFor();
    assert.equal(
      await p.locator('[data-character-state]').getAttribute('data-character-state'),
      'thinking',
    );
    integrated.tutor.send({
      event: 'token',
      chunk: 'This is a fixture review, not code execution.',
    });
    integrated.tutor.send({ event: 'stream_end', action: 'code_auditor' });
    await p
      .getByRole('region', { name: 'AI coaching feedback' })
      .getByText('Inspect the frequency map. This is a fixture review, not code execution.', {
        exact: true,
      })
      .waitFor();
    assert.equal(
      await p.locator('[data-character-state]').getAttribute('data-character-state'),
      'explaining',
    );
    assert.equal(await p.getByRole('dialog').count(), 1);
    assert.equal(integrated.coaching.length, 4);
    assert.equal(integrated.coaching[3].action, 'code_auditor');
    assert.equal(integrated.coaching[3].code, studentCode);
    assert.equal(integrated.coaching[3].execution_result, undefined);
    await freezeSnapshot(p, 'mobile-workspace-coaching.png');
    assert.deepEqual(integrated.errors, []);
    await workspace.close();
    console.log(
      'MISS_MINUTES_BROWSER_OK: animation, pause, 9 states, reduced motion, predictions, replay, empty input, reflection, account storage, draft preservation, contextual WS payload, explicit AI failure, desktop/mobile. Fixture transport; no live provider claim.',
    );
  } finally {
    await browser.close();
  }
}
run().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});

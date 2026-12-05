const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

function load(name) {
  const module = { exports: {} };
  const result = ts.transpileModule(
    fs.readFileSync(path.join(__dirname, '../src/features/companion', name), 'utf8'),
    {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
    },
  );
  vm.runInNewContext(result.outputText, {
    exports: module.exports,
    require: (name) => load(name.replace('./', '') + '.ts'),
  });
  return module.exports;
}
const { buildFruitWalkthrough, nextWindowAction, FRUIT_EXAMPLES } = load('fruitWalkthrough.ts');
const { getCompanionPose } = load('animationMath.ts');
function oracle(values) {
  let best = 0;
  for (let left = 0; left < values.length; left++) {
    const types = new Set();
    for (let right = left; right < values.length; right++) {
      types.add(values[right]);
      if (types.size <= 2) best = Math.max(best, right - left + 1);
    }
  }
  return best;
}

test('all 3,280 arrays of length zero through seven match a brute-force oracle and maintain honest snapshots', () => {
  let tested = 0;
  for (let length = 0; length <= 7; length++) {
    for (let encoded = 0; encoded < 3 ** length; encoded++) {
      let rest = encoded;
      const fruits = Array.from({ length }, () => {
        const value = rest % 3;
        rest = Math.floor(rest / 3);
        return value;
      });
      const frames = buildFruitWalkthrough(fruits);
      assert.equal(frames.at(-1).best, oracle(fruits), JSON.stringify(fruits));
      let previousBest = 0;
      for (let i = 0; i < frames.length; i++) {
        const frame = frames[i],
          counts = {};
        for (const value of fruits.slice(frame.left, frame.right + 1))
          counts[value] = (counts[value] || 0) + 1;
        assert.equal(JSON.stringify(frame.counts), JSON.stringify(counts));
        assert.ok(frame.best >= previousBest);
        if (frame.best > previousBest) assert.ok(Object.keys(counts).length <= 2);
        previousBest = frame.best;
        if (i < frames.length - 1)
          assert.equal(nextWindowAction(frame, length), frames[i + 1].action);
        else assert.equal(nextWindowAction(frame, length), null);
      }
      tested++;
    }
  }
  assert.equal(tested, 3280);
});

test('a repeated left fruit requires more than one removal before measuring', () => {
  const frames = buildFruitWalkthrough([1, 2, 1, 3, 2, 2]);
  const invalid = frames.findIndex((f) => Object.keys(f.counts).length === 3);
  assert.equal(frames[invalid + 1].action, 'shrink');
  assert.equal(Object.keys(frames[invalid + 1].counts).length, 3);
  assert.equal(nextWindowAction(frames[invalid + 1], 6), 'shrink');
  assert.equal(frames.at(-1).best, 3);
  assert.equal(buildFruitWalkthrough(FRUIT_EXAMPLES[1].fruits).at(-1).best, 5);
});

test('every animation state has finite bounded poses, and reduced motion is independent of time', () => {
  const states = [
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
  for (const state of states) {
    assert.deepEqual(getCompanionPose(state, 0, true), getCompanionPose(state, 100_000, true));
    for (let time = 0; time < 30_000; time += 97) {
      const pose = getCompanionPose(state, time);
      for (const value of Object.values(pose))
        if (typeof value === 'number') assert.ok(Number.isFinite(value));
      assert.ok(pose.bodyScaleX > 0.95 && pose.bodyScaleX < 1.05);
      assert.ok(pose.leftEyeOpen >= 0 && pose.leftEyeOpen <= 1);
      assert.ok(pose.rightEyeOpen >= 0 && pose.rightEyeOpen <= 1);
    }
  }
  assert.equal(getCompanionPose('pointing', 0).rightHandPose, 'point');
  assert.equal(getCompanionPose('unavailable', 0).mouthShape, 'concerned');
  assert.ok(Math.abs(getCompanionPose('celebrating', 5000).bodyOffsetY) < 0.001);
});

const { armRig, legRig, clockPoint, SOLE_Y } = load('rigGeometry.ts');
test('feet stay planted through body tilts and breathing; celebration lifts both feet together', () => {
  for (const state of [
    'greeting',
    'idle',
    'thinking',
    'explaining',
    'pointing',
    'encouragement',
    'celebrating',
    'error',
    'unavailable',
  ]) {
    for (let time = 0; time <= 3000; time += 37) {
      const pose = getCompanionPose(state, time);
      const feet = [-1, 1].map((side) => legRig(side, pose));
      for (const foot of feet) {
        assert.ok(Number.isFinite(foot.hip.x) && Number.isFinite(foot.knee.y));
        assert.ok(foot.hip.y < foot.knee.y && foot.knee.y < foot.ankle.y);
        assert.ok(foot.soleY <= SOLE_Y);
        if (state !== 'celebrating' || time >= 940) assert.equal(foot.soleY, SOLE_Y);
      }
      assert.equal(feet[0].soleY, feet[1].soleY);
    }
  }
  const tilted = { ...getCompanionPose('idle', 0), rotation: 90, bodyOffsetY: 4 };
  const hip = clockPoint({ x: 141, y: 157 }, tilted);
  assert.ok(Math.abs(hip.x - 78) < 1e-9);
  assert.ok(Math.abs(hip.y - 140) < 1e-9);
  assert.equal(legRig(1, tilted).soleY, SOLE_Y);
});

test('all glove poses join the forearm along the cuff axis, including the tucked thinking hand', () => {
  for (const state of [
    'greeting',
    'idle',
    'thinking',
    'explaining',
    'pointing',
    'encouragement',
    'celebrating',
    'unavailable',
  ]) {
    for (let time = 0; time < 1600; time += 41) {
      const pose = getCompanionPose(state, time);
      for (const side of [-1, 1]) {
        const arm = armRig(side, pose);
        const dx = arm.wrist.x - arm.control2.x;
        const dy = arm.wrist.y - arm.control2.y;
        const angle = (arm.handRotation * Math.PI) / 180;
        assert.ok(Math.abs(dx * -Math.cos(angle) - dy * Math.sin(angle)) < 1e-8);
        assert.ok(dx * Math.sin(angle) - dy * Math.cos(angle) > 0);
        assert.ok(Math.hypot(dx, dy) > 10);
        assert.ok(arm.wrist.x > 20 && arm.wrist.x < 220);
        assert.ok(arm.wrist.y > 40 && arm.wrist.y < 170);
      }
    }
  }
  assert.equal(armRig(1, getCompanionPose('explaining', 0)).hand, 'present');
  assert.equal(armRig(-1, getCompanionPose('idle', 0)).hand, 'hip');
});

test('wrist position and palm rotation blend continuously between pinned and extended gestures', () => {
  for (const [from, to] of [
    ['idle', 'thinking'],
    ['thinking', 'pointing'],
    ['pointing', 'idle'],
  ]) {
    const start = getCompanionPose(from, 1000);
    const target = getCompanionPose(to, 1000);
    const halfway = { ...target };
    for (const key of Object.keys(target)) {
      if (typeof target[key] === 'number') halfway[key] = (start[key] + target[key]) / 2;
    }
    const before = armRig(1, start),
      after = armRig(1, target),
      middle = armRig(1, halfway);
    assert.ok(Math.abs(middle.wrist.x - (before.wrist.x + after.wrist.x) / 2) < 1e-8);
    assert.ok(Math.abs(middle.wrist.y - (before.wrist.y + after.wrist.y) / 2) < 1e-8);
    assert.ok(
      Math.abs(middle.handRotation - (before.handRotation + after.handRotation) / 2) < 1e-8,
    );
    assert.ok(Math.hypot(middle.wrist.x - before.wrist.x, middle.wrist.y - before.wrist.y) > 1);
  }
});

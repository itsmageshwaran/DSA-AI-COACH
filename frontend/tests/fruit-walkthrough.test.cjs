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
  vm.runInNewContext(result.outputText, { exports: module.exports });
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

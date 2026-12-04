import type { CompanionPose } from './types';
import { armRig, legRig, GLOVE_SCALE, SOLE_Y } from './rigGeometry';
import type { RigSide } from './rigGeometry';

const INK = '#453020';
const GLOVE = '#fff1d9';

/** Four-digit cartoon gloves. Every contour closes at the same cuff anchor. */
function Glove({ hand }: { hand: string }) {
  const shape =
    hand === 'point'
      ? 'M-6 -4 C-9 -7 -10 -11 -8 -13 Q-5 -16 -2 -11 L-2 -29 C-2 -34 4 -34 4 -29 L4 -17 Q10 -20 10 -14 Q17 -16 16 -10 Q15 -5 6 -4 Z'
      : hand === 'cheer'
        ? 'M-6 -4 Q-12 -9 -10 -14 L-8 -25 Q-7 -29 -3 -27 Q0 -25 -2 -18 L0 -16 Q5 -20 8 -16 Q14 -18 15 -12 L14 -7 Q11 -3 6 -4 Z'
        : hand === 'wave'
          ? 'M-6 -4 Q-12 -6 -14 -12 Q-16 -17 -12 -18 Q-9 -19 -5 -13 L-7 -26 C-8 -31 -3 -33 -1 -28 L2 -17 L2 -31 C2 -36 8 -36 8 -31 L8 -17 L12 -28 C14 -33 19 -30 17 -25 L14 -11 Q13 -5 6 -4 Z'
          : hand === 'present'
            ? 'M-6 -4 Q-12 -7 -13 -12 Q-14 -16 -10 -16 L-4 -10 L-4 -22 Q-4 -27 0 -26 L4 -16 L5 -25 Q7 -29 10 -25 L11 -15 L15 -21 Q19 -23 19 -18 L15 -9 Q12 -3 6 -4 Z'
            : hand === 'chin'
              ? 'M-6 -4 Q-11 -8 -9 -14 Q-7 -18 -3 -15 L-3 -23 Q-3 -28 2 -27 Q5 -27 5 -21 L5 -18 Q11 -22 13 -17 Q18 -17 16 -11 Q15 -5 6 -4 Z'
              : 'M-6 -4 Q-11 -7 -10 -12 Q-10 -17 -5 -16 L-3 -21 Q0 -25 4 -21 Q9 -24 11 -19 Q17 -20 17 -14 Q17 -7 6 -4 Z';
  return (
    <g stroke={INK} strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round">
      <path d="M-5.2 1 L-5.2 5 Q0 7 5.2 5 L5.2 1 Z" fill="#e49a36" strokeWidth="1" />
      <path d="M-5 2.5 Q0 4 5 2.5 M-5 4.5 Q0 6 5 4.5" fill="none" strokeWidth=".7" />
      <path d="M-6 1 Q-8 -1 -6 -5 Q0 -7 6 -5 Q8 -1 6 1 Z" fill="#e9dfc9" />
      <path d={shape} fill={GLOVE} />
      <path d="M-6 -4 Q0 -2 6 -4" fill="none" stroke="#b6a48a" strokeWidth="1" />
      {hand === 'wave' || hand === 'present' ? (
        <path
          d="M-3 -10 Q1 -14 7 -11 M0 -9 Q3 -11 6 -9"
          fill="none"
          stroke="#b6a48a"
          strokeWidth=".9"
        />
      ) : (
        <path
          d="M0 -13 Q4 -16 8 -13 M1 -10 Q5 -12 8 -10"
          fill="none"
          stroke="#b6a48a"
          strokeWidth=".9"
        />
      )}
    </g>
  );
}

export function CharacterArm({
  side,
  pose,
  layer,
  showRig = false,
}: {
  side: RigSide;
  pose: CompanionPose;
  layer: 'arm' | 'hand';
  showRig?: boolean;
}) {
  const rig = armRig(side, pose);
  if (layer === 'arm')
    return (
      <g>
        <path d={rig.path} fill="none" stroke={INK} strokeWidth="6.8" strokeLinecap="round" />
        <path d={rig.path} fill="none" stroke="#ee982d" strokeWidth="4" strokeLinecap="round" />
      </g>
    );
  return (
    <g>
      <g
        data-rig-wrist={side}
        transform={`translate(${rig.wrist.x} ${rig.wrist.y}) rotate(${rig.handRotation}) scale(${side * GLOVE_SCALE} ${GLOVE_SCALE})`}
      >
        <Glove hand={rig.hand} />
      </g>
      {showRig && (
        <g fill="none" stroke="#69cde4" strokeWidth=".8">
          <circle cx={rig.wrist.x} cy={rig.wrist.y} r="2" />
          <path d={`M${rig.control2.x} ${rig.control2.y} L${rig.wrist.x} ${rig.wrist.y}`} />
        </g>
      )}
    </g>
  );
}

export function CharacterLegs({
  pose,
  showRig = false,
}: {
  pose: CompanionPose;
  showRig?: boolean;
}) {
  return (
    <g>
      {([-1, 1] as const).map((side) => {
        const rig = legRig(side, pose);
        return (
          <g key={side}>
            <path d={rig.path} fill="none" stroke="#352b22" strokeWidth="3.8" strokeLinecap="round" />
            <g
              data-rig-foot={side}
              data-sole-y={rig.soleY}
              transform={`translate(${rig.ankle.x} ${rig.ankle.y}) scale(${side * .80} 1)`}
            >
              <path
                d="M-7 -2 Q-2 -5 5 -2 Q6 2 10 3 C19 3 23 6 22 10 Q22 12 18 12 L-8 12 Q-11 11 -10 7 Z"
                fill="#e98330"
                stroke="#714425"
                strokeWidth="1.8"
                strokeLinejoin="round"
              />
              <ellipse
                cx="0"
                cy="-1"
                rx="5.5"
                ry="1.6"
                fill="#f1deb6"
                stroke={INK}
                strokeWidth=".8"
              />
              <path
                d="M6 3 Q12 3 15 5 Q10 4.5 8 6 Z"
                fill="#fff2d0"
                stroke="#fff2d0"
                strokeWidth=".8"
                strokeLinecap="round"
              />
              <path
                d="M-8 10 Q4 11 22 10"
                fill="none"
                stroke="#f7dfab"
                strokeWidth="1.5"
                strokeLinecap="round"
              />
            </g>
            {showRig && (
              <g fill="none" stroke="#69cde4" strokeWidth=".8">
                <circle cx={rig.hip.x} cy={rig.hip.y} r="2" />
                <circle cx={rig.ankle.x} cy={rig.ankle.y} r="2" />
              </g>
            )}
          </g>
        );
      })}
      {showRig && (
        <path d={`M60 ${SOLE_Y} H180`} stroke="#69cde4" strokeWidth=".8" strokeDasharray="3 3" />
      )}
    </g>
  );
}

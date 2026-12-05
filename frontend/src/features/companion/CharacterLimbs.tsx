import type { CompanionPose } from './types';
import { armRig, legRig, GLOVE_SCALE, SOLE_Y } from './rigGeometry';
import type { RigSide } from './rigGeometry';

const INK = '#453020';
const GLOVE = '#FFFFFF';

/** Four-digit cartoon gloves. Every contour closes at the same cuff anchor. */
function Glove({ hand }: { hand: string }) {
  const shape =
    hand === 'point'
      ? 'M-6 -4 C-9 -7 -10 -11 -8 -13 Q-5 -16 -2 -11 L-2 -29 C-2 -34 4 -34 4 -29 L4 -17 Q10 -20 10 -14 Q17 -16 16 -10 Q15 -5 6 -4 Z'
      : hand === 'cheer'
        ? 'M-6 -4 Q-12 -9 -10 -14 L-8 -25 Q-7 -29 -3 -27 Q0 -25 -2 -18 L0 -16 Q5 -20 8 -16 Q14 -18 15 -12 L14 -7 Q11 -3 6 -4 Z'
        : hand === 'wave'
          ? 'M-6 -4 Q-11 -6 -15 -13 Q-17 -17 -14 -19 Q-11 -21 -8 -17 L-4 -13 L-7 -27 Q-8 -31 -5 -32 Q-2 -33 -1 -29 L1 -19 L0 -32 Q0 -36 3 -36 Q6 -36 6 -32 L6 -19 L9 -29 Q10 -33 13 -32 Q16 -31 15 -27 L12 -13 Q12 -6 6 -4 Z'
          : hand === 'present'
            ? 'M-6 -4 Q-12 -7 -13 -12 Q-14 -16 -10 -16 L-4 -10 L-4 -22 Q-4 -27 0 -26 L4 -16 L5 -25 Q7 -29 10 -25 L11 -15 L15 -21 Q19 -23 19 -18 L15 -9 Q12 -3 6 -4 Z'
            : hand === 'chin'
              ? 'M-6 -4 Q-11 -8 -9 -14 Q-7 -18 -3 -15 L-3 -23 Q-3 -28 2 -27 Q5 -27 5 -21 L5 -18 Q11 -22 13 -17 Q18 -17 16 -11 Q15 -5 6 -4 Z'
              : hand === 'hip'
                ? 'M-6 -4 Q-10 -4 -13 0 Q-18 5 -20 12 Q-21 16 -18 18 Q-15 20 -12 16 L-9 11 L-13 21 Q-14 25 -11 27 Q-8 29 -6 25 L-2 17 L-5 26 Q-5 30 -2 30 Q1 30 2 26 L5 18 L3 23 Q3 27 6 27 Q9 26 9 22 L11 11 Q12 1 6 -4 Z'
                : 'M-6 -4 Q-11 -5 -12 -12 Q-13 -16 -10 -18 Q-7 -19 -5 -16 L-3 -13 L-4 -23 Q-4 -27 -1 -28 Q2 -28 2 -24 L3 -19 L4 -25 Q5 -29 8 -28 Q11 -27 10 -23 L9 -18 L12 -21 Q15 -24 17 -21 Q19 -18 16 -15 L12 -9 Q10 -5 6 -4 Z';
  return (
    <g stroke="#2A1608" strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round">
      <path d="M-5.2 1 L-5.2 5 Q0 7 5.2 5 L5.2 1 Z" fill="#e49a36" strokeWidth="1" />
      <path d="M-5 2.5 Q0 4 5 2.5 M-5 4.5 Q0 6 5 4.5" fill="none" strokeWidth=".7" />
      <path d="M-6 1 Q-8 -1 -6 -5 Q0 -7 6 -5 Q8 -1 6 1 Z" fill={GLOVE} />
      <path d={shape} fill={GLOVE} />
      <path
        d={hand === 'hip' ? 'M-17 12 Q-13 6 -9 7 Q-5 11 -7 17 Q-11 23 -15 21 Q-18 19 -17 12Z' : 'M-7 -7 Q-5 -4 0 -4 Q5 -4 8 -7 Q5 -3 0 -3 Q-5 -3 -7 -7Z'}
        fill="#E3E8EE"
        stroke="none"
      />
      <path d="M-6 -4 Q0 -2 6 -4" fill="none" stroke="#B9C4CE" strokeWidth=".8" />
      {hand === 'hip' ? (
        <path
          d="M-12 15 Q-10 13 -8 13 M-5 21 Q-3 18 -1 18"
          fill="none"
          stroke="#B9C4CE"
          strokeWidth=".9"
        />
      ) : hand === 'wave' || hand === 'present' ? (
        <path
          d="M-3 -10 Q1 -14 7 -11 M0 -9 Q3 -11 6 -9"
          fill="none"
          stroke="#B9C4CE"
          strokeWidth=".9"
        />
      ) : (
        <path
          d="M0 -13 Q4 -16 8 -13 M1 -10 Q5 -12 8 -10"
          fill="none"
          stroke="#B9C4CE"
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
            <path d={rig.path} fill="none" stroke="#2B1A10" strokeWidth="4.75" strokeLinecap="round" />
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

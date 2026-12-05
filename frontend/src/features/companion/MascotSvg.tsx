import { useId } from 'react';
import type { CompanionPose } from './types';
import { CharacterArm, CharacterLegs } from './CharacterLimbs';

interface MascotSvgProps {
  pose: CompanionPose;
  size?: number;
  className?: string;
  onClick?: () => void;
  showRig?: boolean;
}
export function MascotSvg({
  pose: p,
  size = 140,
  className,
  onClick,
  showRig = false,
}: MascotSvgProps) {
  const id = useId().replace(/:/g, '');
  const worried = p.mouthShape === 'concerned';
  const open = p.mouthShape === 'open-o' || p.mouthShape === 'speaking-open';
  return (
    <svg
      width={size}
      height={size * 1.08}
      viewBox="0 0 240 260"
      className={className}
      onClick={onClick}
      role="img"
      aria-label="Miss Minutes, an expressive amber clock character"
    >
      <defs>
        <radialGradient id={`${id}face`} cx="35%" cy="25%" r="85%">
          <stop stopColor="#ffad42" />
          <stop offset=".7" stopColor="#fa9737" />
          <stop offset="1" stopColor="#f1842e" />
        </radialGradient>
        <linearGradient id={`${id}rim`} x2="1" y2="1">
          <stop stopColor="#ffbd51" />
          <stop offset=".5" stopColor="#eb7e19" />
          <stop offset="1" stopColor="#ffad32" />
        </linearGradient>
        <filter id={`${id}glow`} x="-35%" y="-35%" width="170%" height="170%">
          <feGaussianBlur stdDeviation="3" />
        </filter>
        <clipPath id={`${id}eye`}>
          <path d="M-12 9 C-12 -1 -11 -16 -3 -18 C6 -21 11 -11 12 0 L12 11 Q11 16 4 16 L-5 16 Q-12 16 -12 9Z" />
        </clipPath>
        <pattern id={`${id}scan`} width="3" height="3" patternUnits="userSpaceOnUse">
          <path d="M0 0 H3" stroke="#713f1c" strokeWidth=".35" opacity=".13" />
        </pattern>
      </defs>
      <ellipse cx="120" cy="221" rx="47" ry="5" fill="#f3aa43" opacity=".12" />
      <ellipse cx="120" cy="220" rx="30" ry="2" fill="#f3aa43" opacity=".22" />
      <CharacterLegs pose={p} showRig={showRig} />
      <g
        transform={`translate(120 ${115 + p.bodyOffsetY}) rotate(${p.rotation}) scale(${p.bodyScaleX} ${p.bodyScaleY}) translate(-120 -115)`}
      >
        <circle cx="122" cy="109" r="61" fill="#f2a236" opacity=".12" filter={`url(#${id}glow)`} />
        <CharacterArm side={-1} pose={p} layer="arm" />
        <CharacterArm side={1} pose={p} layer="arm" />
        <circle cx="123" cy="109" r="58" fill="#a85a21" stroke="#773d1b" strokeWidth="1.2" />
        <circle
          cx="120"
          cy="108"
          r="58"
          fill={`url(#${id}rim)`}
          stroke="#674122"
          strokeWidth="1.2"
        />
        <circle
          cx="120"
          cy="108"
          r="56.4"
          fill={`url(#${id}face)`}
          stroke="#ffb74a"
          strokeWidth="1"
        />
        <circle cx="120" cy="108" r="56" fill={`url(#${id}scan)`} />
        {Array.from({ length: 12 }, (_, i) => (
          <line
            key={i}
            x1="120"
            y1={i % 3 === 0 ? 58 : 60}
            x2="120"
            y2={i % 3 === 0 ? 70 : 65}
            transform={`rotate(${i * 30} 120 108)`}
            stroke="#823d23"
            strokeWidth={i % 3 === 0 ? 2.8 : 1.2}
            opacity={i % 3 === 0 ? 1 : 0.5}
            strokeLinecap="round"
          />
        ))}
        {[
          { x: 99, open: p.leftEyeOpen, brow: p.leftBrowOffset, side: -1 },
          { x: 139, open: p.rightEyeOpen, brow: p.rightBrowOffset, side: 1 },
        ].map((eye) => {
          const height = Math.max(.055, eye.open);
          const tilt = eye.side * (worried ? -7 : 3) + eye.brow;
          return (
            <g key={eye.x} transform={`translate(${eye.x} 101) rotate(${tilt})`}>
              <g transform={`translate(0 ${8 * (1 - height)}) scale(1 ${height})`}>
                <g clipPath={`url(#${id}eye)`}>
                  <rect x="-14" y="-21" width="28" height="40" fill="#fff1ce" />
                  <g transform={`translate(${2 + p.pupilOffsetX * 7} ${-5 + p.pupilOffsetY * 5})`}>
                    <ellipse rx="8.2" ry="16" fill="#45241e" />
                    <ellipse cx="-3" cy="-9" rx="1.2" ry="2.5" fill="#ffd99c" />
                  </g>
                </g>
                <path d="M-12 9 C-12 -1 -11 -16 -3 -18 C6 -21 11 -11 12 0 L12 11 Q11 16 4 16 L-5 16 Q-12 16 -12 9Z" fill="none" stroke="#783620" strokeWidth="1.35" />
                <path d="M-11 -3 Q-8 -25 4 -17" fill="none" stroke="#68321e" strokeWidth="2.1" />
              </g>
              <path d="M-8 -13 q-3 -2 -4 -7 M-4 -17 q-2 -4 -2 -8 M1 -18 q1 -3 1 -7"
                transform={`translate(0 ${26 * (1 - height)})`}
                fill="none" stroke="#70351e" strokeWidth="1.35" strokeLinecap="round" />
            </g>
          );
        })}
        <circle cx="119" cy="111" r="2.3" fill="#75351f" />
        <g transform="translate(120 131) scale(.71 .64) translate(-120 -131)">
          {open ? (
            <ellipse
              cx="120"
              cy="132"
              rx={p.mouthShape === 'open-o' ? 5 : 11}
              ry={4 + p.mouthOpen * 8}
              fill="#623321"
              stroke="#7c411f"
              strokeWidth="1.5"
            />
          ) : worried ? (
            <path
              d="M108 133 Q120 126 132 133"
              fill="none"
              stroke="#713b20"
              strokeWidth="2"
              strokeLinecap="round"
            />
          ) : (
            <g>
              <path
                d={`M105 128 Q120 ${p.mouthShape === 'wide-smile' ? 155 : 145} 136 127 Q121 134 105 128Z`}
                fill="#713b20"
              />
              <path d="M108 129 Q120 133 133 128.5 Q123 136 108 129Z" fill="#fff5dd" />
            </g>
          )}
        </g>
        <CharacterArm side={-1} pose={p} layer="hand" showRig={showRig} />
        <CharacterArm side={1} pose={p} layer="hand" showRig={showRig} />
      </g>
    </svg>
  );
}

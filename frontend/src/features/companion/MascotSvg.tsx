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
          <stop stopColor="#ffb43e" />
          <stop offset=".7" stopColor="#f6a12b" />
          <stop offset="1" stopColor="#ed9025" />
        </radialGradient>
        <linearGradient id={`${id}rim`} x2="1" y2="1">
          <stop stopColor="#ffbd51" />
          <stop offset=".5" stopColor="#eb7e19" />
          <stop offset="1" stopColor="#ffad32" />
        </linearGradient>
        <filter id={`${id}glow`} x="-35%" y="-35%" width="170%" height="170%">
          <feGaussianBlur stdDeviation="3" />
        </filter>
        <clipPath id={`${id}eyeL`}>
          <ellipse cx="100" cy="96" rx="12" ry={18 * p.leftEyeOpen} />
        </clipPath>
        <clipPath id={`${id}eyeR`}>
          <ellipse cx="137" cy="96" rx="12" ry={18 * p.rightEyeOpen} />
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
            stroke="#633719"
            strokeWidth={i % 3 === 0 ? 2.8 : 1.2}
            opacity={i % 3 === 0 ? 1 : 0.5}
            strokeLinecap="round"
          />
        ))}
        <path
          d={
            worried
              ? `M88 ${73 + p.leftBrowOffset} Q98 ${77 + p.leftBrowOffset} 108 ${70 + p.leftBrowOffset} M129 ${70 + p.rightBrowOffset} Q139 ${77 + p.rightBrowOffset} 149 ${73 + p.rightBrowOffset}`
              : `M87 ${73 + p.leftBrowOffset} Q97 ${65 + p.leftBrowOffset} 108 ${71 + p.leftBrowOffset} M128 ${71 + p.rightBrowOffset} Q139 ${65 + p.rightBrowOffset} 149 ${73 + p.rightBrowOffset}`
          }
          fill="none"
          stroke="#66351d"
          strokeWidth="1.6"
          opacity={worried ? 0.7 : 0.35}
          strokeLinecap="round"
        />
        {[
          { x: 100, clip: 'eyeL', openness: p.leftEyeOpen },
          { x: 137, clip: 'eyeR', openness: p.rightEyeOpen },
        ].map((e) => (
          <g key={e.x}>
            <ellipse
              cx={e.x}
              cy="96"
              rx="12"
              ry={Math.max(1, 18 * e.openness)}
              fill="#fff5d9"
              stroke="#734322"
              strokeWidth="1.5"
            />
            <g clipPath={`url(#${id}${e.clip})`}>
              <ellipse
                cx={e.x + 2 + p.pupilOffsetX * 5}
                cy={98 + p.pupilOffsetY * 5}
                rx="6.3"
                ry="13"
                fill="#302418"
              />
              <ellipse
                cx={e.x + p.pupilOffsetX * 5}
                cy={92 + p.pupilOffsetY * 5}
                rx="2.5"
                ry="4"
                fill="#fff9e9"
                opacity=".8"
              />
            </g>
            <path
              d={`M${e.x - 9} ${100 - 18 * e.openness} q-4 -2 -5 -7 M${e.x - 3} ${97 - 18 * e.openness} l-2 -7 M${e.x + 3} ${97 - 18 * e.openness} l1 -6`}
              stroke="#734322"
              strokeWidth="1.4"
              strokeLinecap="round"
            />
          </g>
        ))}
        <circle cx="120" cy="114" r="1.8" fill="#744020" />
        <g transform="translate(120 131) scale(.78 .72) translate(-120 -131)">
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
              <path d="M108 129 Q120 134 133 129 L130 133 Q120 137 111 133Z" fill="#fff5dd" />
            </g>
          )}
        </g>
        <CharacterArm side={-1} pose={p} layer="hand" showRig={showRig} />
        <CharacterArm side={1} pose={p} layer="hand" showRig={showRig} />
      </g>
    </svg>
  );
}

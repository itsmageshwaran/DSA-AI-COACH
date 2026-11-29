import React from 'react';
import type { CompanionPose } from './types';

interface MascotSvgProps {
  pose: CompanionPose;
  size?: number;
  className?: string;
  onClick?: () => void;
}

export const MascotSvg: React.FC<MascotSvgProps> = ({
  pose,
  size = 140,
  className = '',
  onClick
}) => {
  const {
    bodyScaleX,
    bodyScaleY,
    bodyOffsetY,
    rotation,
    leftEyeOpen,
    rightEyeOpen,
    pupilOffsetX,
    pupilOffsetY,
    mouthShape,
    mouthOpen,
    leftArmAngle,
    rightArmAngle,
    leftHandPose,
    rightHandPose,
    leftLegOffsetY,
    rightLegOffsetY
  } = pose;

  // ViewBox coordinates: 200 x 220
  // Mascot center at (100, 105) with radius 52
  const cx = 100;
  const cy = 105;
  const radius = 52;

  // Eye dimensions
  const eyeRadiusX = 11;
  const eyeBaseRadiusY = 15;
  const leftEyeRY = Math.max(1, eyeBaseRadiusY * leftEyeOpen);
  const rightEyeRY = Math.max(1, eyeBaseRadiusY * rightEyeOpen);
  const leftEyeX = cx - 18;
  const rightEyeX = cx + 18;
  const eyeY = cy - 14;

  // Pupil offset clamp
  const px = pupilOffsetX * 4.5;
  const py = pupilOffsetY * 4.5;

  // Clock ticks (12 hour indicators around the circumference)
  const ticks = Array.from({ length: 12 }, (_, i) => {
    const angle = (i * Math.PI) / 6;
    const r1 = radius - 7;
    const r2 = radius - 2;
    return {
      x1: cx + r1 * Math.cos(angle),
      y1: cy + r1 * Math.sin(angle),
      x2: cx + r2 * Math.cos(angle),
      y2: cy + r2 * Math.sin(angle),
      isMajor: i % 3 === 0
    };
  });

  // Calculate arm endpoints from shoulder pins (cx - 46, cy) and (cx + 46, cy)
  const leftShoulderX = cx - 45;
  const leftShoulderY = cy + 5;
  const leftArmRad = ((180 + leftArmAngle) * Math.PI) / 180;
  const leftArmLength = 34;
  const leftElbowX = leftShoulderX + (leftArmLength * 0.5) * Math.cos(leftArmRad) - 6;
  const leftElbowY = leftShoulderY + (leftArmLength * 0.5) * Math.sin(leftArmRad) + 4;
  const leftHandX = leftShoulderX + leftArmLength * Math.cos(leftArmRad);
  const leftHandY = leftShoulderY + leftArmLength * Math.sin(leftArmRad);

  const rightShoulderX = cx + 45;
  const rightShoulderY = cy + 5;
  const rightArmRad = (-rightArmAngle * Math.PI) / 180;
  const rightArmLength = 34;
  const rightElbowX = rightShoulderX + (rightArmLength * 0.5) * Math.cos(rightArmRad) + 6;
  const rightElbowY = rightShoulderY + (rightArmLength * 0.5) * Math.sin(rightArmRad) + 4;
  const rightHandX = rightShoulderX + rightArmLength * Math.cos(rightArmRad);
  const rightHandY = rightShoulderY + rightArmLength * Math.sin(rightArmRad);

  // Legs and boots
  const leftHipX = cx - 18;
  const rightHipX = cx + 18;
  const hipY = cy + 47;
  const footY = 190;

  // Dynamic mouth rendering
  const renderMouth = () => {
    const mouthY = cy + 18;
    switch (mouthShape) {
      case 'wide-smile': {
        const height = 12 + mouthOpen * 14;
        return (
          <g>
            <path
              d={`M ${cx - 24} ${mouthY} Q ${cx} ${mouthY + height} ${cx + 24} ${mouthY} Z`}
              fill="#8B1E0F"
              stroke="#431407"
              strokeWidth="2.5"
            />
            {/* Cute pink tongue */}
            <path
              d={`M ${cx - 14} ${mouthY + height * 0.55} Q ${cx} ${mouthY + height * 0.95} ${cx + 14} ${mouthY + height * 0.55} Z`}
              fill="#F472B6"
            />
            {/* Top cartoon teeth band */}
            <path
              d={`M ${cx - 20} ${mouthY} Q ${cx} ${mouthY + 4} ${cx + 20} ${mouthY} L ${cx + 16} ${mouthY + 4} Q ${cx} ${mouthY + 7} ${cx - 16} ${mouthY + 4} Z`}
              fill="#FFFFFF"
            />
          </g>
        );
      }
      case 'speaking-open': {
        const height = 8 + mouthOpen * 12;
        return (
          <g>
            <ellipse
              cx={cx}
              cy={mouthY + 2}
              rx={16}
              ry={height * 0.7}
              fill="#8B1E0F"
              stroke="#431407"
              strokeWidth="2.5"
            />
            <ellipse
              cx={cx}
              cy={mouthY + height * 0.5}
              rx={9}
              ry={4}
              fill="#F472B6"
            />
            <path
              d={`M ${cx - 11} ${mouthY - 1} Q ${cx} ${mouthY + 2} ${cx + 11} ${mouthY - 1} Z`}
              fill="#FFFFFF"
            />
          </g>
        );
      }
      case 'open-o': {
        return (
          <ellipse
            cx={cx}
            cy={mouthY + 2}
            rx={9}
            ry={9 + mouthOpen * 5}
            fill="#8B1E0F"
            stroke="#431407"
            strokeWidth="2.5"
          />
        );
      }
      case 'concerned': {
        return (
          <path
            d={`M ${cx - 18} ${mouthY + 6} Q ${cx} ${mouthY - 3} ${cx + 18} ${mouthY + 6}`}
            fill="none"
            stroke="#431407"
            strokeWidth="3"
            strokeLinecap="round"
          />
        );
      }
      case 'smile':
      default: {
        return (
          <path
            d={`M ${cx - 20} ${mouthY} Q ${cx} ${mouthY + 12} ${cx + 20} ${mouthY}`}
            fill="none"
            stroke="#431407"
            strokeWidth="3"
            strokeLinecap="round"
          />
        );
      }
    }
  };

  return (
    <svg
      width={size}
      height={size * 1.1}
      viewBox="0 0 200 220"
      className={className}
      onClick={onClick}
      style={{ overflow: 'visible', cursor: onClick ? 'pointer' : 'default' }}
      role="img"
      aria-label="DSA AI Clock Companion"
    >
      <defs>
        {/* Soft shadow under boots */}
        <radialGradient id="companionShadow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#000000" stopOpacity="0.25" />
          <stop offset="100%" stopColor="#000000" stopOpacity="0" />
        </radialGradient>

        {/* Vintage warm clock face gradient */}
        <radialGradient id="clockFaceGrad" cx="35%" cy="30%" r="70%">
          <stop offset="0%" stopColor="#FED7AA" />
          <stop offset="35%" stopColor="#FB923C" />
          <stop offset="85%" stopColor="#EA580C" />
          <stop offset="100%" stopColor="#C2410C" />
        </radialGradient>

        {/* Yellow-gold rim gradient */}
        <linearGradient id="rimGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#FDE047" />
          <stop offset="60%" stopColor="#F59E0B" />
          <stop offset="100%" stopColor="#B45309" />
        </linearGradient>

        {/* Glove shading */}
        <linearGradient id="gloveGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#FFFFFF" />
          <stop offset="100%" stopColor="#E2E8F0" />
        </linearGradient>

        {/* Boot shading */}
        <linearGradient id="bootGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#475569" />
          <stop offset="100%" stopColor="#0F172A" />
        </linearGradient>
      </defs>

      {/* Ground contact shadow */}
      <ellipse
        cx={cx}
        cy={206}
        rx={46 * bodyScaleX}
        ry={7}
        fill="url(#companionShadow)"
      />

      {/* Legs & Boots (drawn behind torso) */}
      <g>
        {/* Left Leg */}
        <path
          d={`M ${leftHipX} ${hipY} Q ${leftHipX - 4} ${hipY + 16} ${leftHipX - 2} ${footY - 4 + leftLegOffsetY}`}
          fill="none"
          stroke="#431407"
          strokeWidth="6"
          strokeLinecap="round"
        />
        {/* Left Boot */}
        <g transform={`translate(${leftHipX - 8}, ${footY - 8 + leftLegOffsetY})`}>
          <ellipse cx="6" cy="10" rx="14" ry="7" fill="url(#bootGrad)" stroke="#1E293B" strokeWidth="2" />
          <circle cx="12" cy="8" r="4" fill="#94A3B8" opacity="0.6" />
        </g>

        {/* Right Leg */}
        <path
          d={`M ${rightHipX} ${hipY} Q ${rightHipX + 4} ${hipY + 16} ${rightHipX + 2} ${footY - 4 + rightLegOffsetY}`}
          fill="none"
          stroke="#431407"
          strokeWidth="6"
          strokeLinecap="round"
        />
        {/* Right Boot */}
        <g transform={`translate(${rightHipX + 2}, ${footY - 8 + rightLegOffsetY})`}>
          <ellipse cx="6" cy="10" rx="14" ry="7" fill="url(#bootGrad)" stroke="#1E293B" strokeWidth="2" />
          <circle cx="12" cy="8" r="4" fill="#94A3B8" opacity="0.6" />
        </g>
      </g>

      {/* Main Animated Torso & Clock Face */}
      <g
        transform={`
          translate(${cx}, ${cy + bodyOffsetY})
          rotate(${rotation})
          scale(${bodyScaleX}, ${bodyScaleY})
          translate(${-cx}, ${-cy})
        `}
      >
        {/* Outer Clock Casing Rim */}
        <circle
          cx={cx}
          cy={cy}
          r={radius + 4}
          fill="url(#rimGrad)"
          stroke="#78350F"
          strokeWidth="3.5"
        />

        {/* Warm Vintage Orange Clock Face */}
        <circle
          cx={cx}
          cy={cy}
          r={radius}
          fill="url(#clockFaceGrad)"
          stroke="#431407"
          strokeWidth="3"
        />

        {/* Clock Ticks */}
        {ticks.map((t, idx) => (
          <line
            key={idx}
            x1={t.x1}
            y1={t.y1}
            x2={t.x2}
            y2={t.y2}
            stroke="#7C2D12"
            strokeWidth={t.isMajor ? 3 : 1.8}
            strokeLinecap="round"
          />
        ))}

        {/* Animated Cute Rosy Cheeks */}
        <ellipse cx={cx - 30} cy={cy + 10} rx={8} ry={5} fill="#EF4444" opacity="0.35" />
        <ellipse cx={cx + 30} cy={cy + 10} rx={8} ry={5} fill="#EF4444" opacity="0.35" />

        {/* Expressive Eyes & Eyelids */}
        {/* Left Eye */}
        <g>
          <ellipse
            cx={leftEyeX}
            cy={eyeY}
            rx={eyeRadiusX}
            ry={leftEyeRY}
            fill="#FFFFFF"
            stroke="#431407"
            strokeWidth="2.5"
          />
          {leftEyeOpen > 0.25 && (
            <circle
              cx={leftEyeX + px}
              cy={eyeY + py}
              r={5.5}
              fill="#1C1917"
            >
              {/* Highlight gleam */}
              <circle cx={leftEyeX + px - 2} cy={eyeY + py - 2} r={1.8} fill="#FFFFFF" />
            </circle>
          )}
          {/* Eyebrow */}
          <path
            d={`M ${leftEyeX - 10} ${eyeY - 14 + (mouthShape === 'concerned' ? 3 : 0)} Q ${leftEyeX} ${eyeY - 18 - (mouthShape === 'concerned' ? 2 : 0)} ${leftEyeX + 10} ${eyeY - 13}`}
            fill="none"
            stroke="#431407"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
        </g>

        {/* Right Eye */}
        <g>
          <ellipse
            cx={rightEyeX}
            cy={eyeY}
            rx={eyeRadiusX}
            ry={rightEyeRY}
            fill="#FFFFFF"
            stroke="#431407"
            strokeWidth="2.5"
          />
          {rightEyeOpen > 0.25 && (
            <circle
              cx={rightEyeX + px}
              cy={eyeY + py}
              r={5.5}
              fill="#1C1917"
            >
              <circle cx={rightEyeX + px - 2} cy={eyeY + py - 2} r={1.8} fill="#FFFFFF" />
            </circle>
          )}
          {/* Eyebrow */}
          <path
            d={`M ${rightEyeX - 10} ${eyeY - 13} Q ${rightEyeX} ${eyeY - 18 - (mouthShape === 'concerned' ? 2 : 0)} ${rightEyeX + 10} ${eyeY - 14 + (mouthShape === 'concerned' ? 3 : 0)}`}
            fill="none"
            stroke="#431407"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
        </g>

        {/* Clock Hands Pin Center */}
        <circle cx={cx} cy={cy} r={4} fill="#431407" />
        <circle cx={cx} cy={cy} r={2} fill="#FDE047" />

        {/* Expressive Mouth */}
        {renderMouth()}

        {/* Left Arm & Cartoon Glove */}
        <g>
          <path
            d={`M ${leftShoulderX} ${leftShoulderY} Q ${leftElbowX} ${leftElbowY} ${leftHandX} ${leftHandY}`}
            fill="none"
            stroke="#431407"
            strokeWidth="5"
            strokeLinecap="round"
          />
          {/* Left Glove */}
          <g transform={`translate(${leftHandX}, ${leftHandY}) rotate(${leftArmAngle})`}>
            {leftHandPose === 'cheer' ? (
              // Open raised hand
              <path
                d="M -6 -2 C -10 -8, -4 -14, 0 -12 C 4 -14, 8 -8, 6 -2 Z"
                fill="url(#gloveGrad)"
                stroke="#431407"
                strokeWidth="2"
              />
            ) : (
              // Rounded fist / gentle glove
              <circle cx="0" cy="0" r="7.5" fill="url(#gloveGrad)" stroke="#431407" strokeWidth="2" />
            )}
            <ellipse cx="0" cy="5" rx="5" ry="2.5" fill="#CBD5E1" />
          </g>
        </g>

        {/* Right Arm & Cartoon Glove */}
        <g>
          <path
            d={`M ${rightShoulderX} ${rightShoulderY} Q ${rightElbowX} ${rightElbowY} ${rightHandX} ${rightHandY}`}
            fill="none"
            stroke="#431407"
            strokeWidth="5"
            strokeLinecap="round"
          />
          {/* Right Glove */}
          <g transform={`translate(${rightHandX}, ${rightHandY}) rotate(${-rightArmAngle})`}>
            {rightHandPose === 'wave' ? (
              // 4-finger cartoon waving glove
              <g>
                <circle cx="0" cy="0" r="7.5" fill="url(#gloveGrad)" stroke="#431407" strokeWidth="2" />
                <path d="M 0 -7 L 0 -13" stroke="#431407" strokeWidth="2" strokeLinecap="round" />
                <path d="M 4 -6 L 7 -11" stroke="#431407" strokeWidth="2" strokeLinecap="round" />
                <path d="M -4 -6 L -7 -11" stroke="#431407" strokeWidth="2" strokeLinecap="round" />
                <ellipse cx="0" cy="6" rx="5" ry="2.5" fill="#CBD5E1" />
              </g>
            ) : rightHandPose === 'point' ? (
              // Pointing finger
              <g>
                <circle cx="0" cy="0" r="7" fill="url(#gloveGrad)" stroke="#431407" strokeWidth="2" />
                <path d="M 2 -4 L 14 -8" stroke="#431407" strokeWidth="3" strokeLinecap="round" />
                <ellipse cx="0" cy="5" rx="5" ry="2.5" fill="#CBD5E1" />
              </g>
            ) : rightHandPose === 'chin' ? (
              // Hand thoughtfully under chin
              <g>
                <circle cx="0" cy="0" r="7" fill="url(#gloveGrad)" stroke="#431407" strokeWidth="2" />
                <path d="M -3 -4 Q 0 -8 4 -4" stroke="#431407" strokeWidth="2" fill="none" />
              </g>
            ) : rightHandPose === 'cheer' ? (
              // Raised high cheering glove
              <g>
                <circle cx="0" cy="0" r="8" fill="url(#gloveGrad)" stroke="#431407" strokeWidth="2" />
                <path d="M -4 -7 L -2 -13" stroke="#431407" strokeWidth="2" strokeLinecap="round" />
                <path d="M 0 -7 L 2 -14" stroke="#431407" strokeWidth="2" strokeLinecap="round" />
                <path d="M 4 -7 L 6 -13" stroke="#431407" strokeWidth="2" strokeLinecap="round" />
              </g>
            ) : (
              // Resting relaxed glove
              <g>
                <circle cx="0" cy="0" r="7" fill="url(#gloveGrad)" stroke="#431407" strokeWidth="2" />
                <ellipse cx="0" cy="5" rx="5" ry="2.5" fill="#CBD5E1" />
              </g>
            )}
          </g>
        </g>
      </g>
    </svg>
  );
};

import type { CompanionState, CompanionPose } from './types';

export function getCompanionPose(
  state: CompanionState,
  timeMs: number,
  reducedMotion: boolean = false
): CompanionPose {
  if (reducedMotion) {
    // Stable still pose per state with zero oscillation
    switch (state) {
      case 'greeting':
        return {
          bodyScaleX: 1, bodyScaleY: 1, bodyOffsetY: 0, rotation: 0,
          leftEyeOpen: 1, rightEyeOpen: 1, pupilOffsetX: 0, pupilOffsetY: -0.1,
          mouthShape: 'wide-smile', mouthOpen: 0.6,
          leftArmAngle: 15, rightArmAngle: 75,
          leftHandPose: 'rest', rightHandPose: 'wave',
          leftLegOffsetY: 0, rightLegOffsetY: 0
        };
      case 'thinking':
        return {
          bodyScaleX: 0.98, bodyScaleY: 1.02, bodyOffsetY: -2, rotation: -4,
          leftEyeOpen: 0.85, rightEyeOpen: 0.85, pupilOffsetX: 0.4, pupilOffsetY: -0.6,
          mouthShape: 'open-o', mouthOpen: 0.3,
          leftArmAngle: -10, rightArmAngle: 45,
          leftHandPose: 'rest', rightHandPose: 'chin',
          leftLegOffsetY: 0, rightLegOffsetY: 0
        };
      case 'explaining':
        return {
          bodyScaleX: 1.02, bodyScaleY: 0.98, bodyOffsetY: 0, rotation: 2,
          leftEyeOpen: 1, rightEyeOpen: 1, pupilOffsetX: 0.1, pupilOffsetY: 0,
          mouthShape: 'speaking-open', mouthOpen: 0.5,
          leftArmAngle: 25, rightArmAngle: 65,
          leftHandPose: 'rest', rightHandPose: 'point',
          leftLegOffsetY: 0, rightLegOffsetY: 0
        };
      case 'celebrating':
        return {
          bodyScaleX: 1.05, bodyScaleY: 1.05, bodyOffsetY: -6, rotation: 0,
          leftEyeOpen: 1, rightEyeOpen: 1, pupilOffsetX: 0, pupilOffsetY: -0.2,
          mouthShape: 'wide-smile', mouthOpen: 0.8,
          leftArmAngle: 70, rightArmAngle: 70,
          leftHandPose: 'cheer', rightHandPose: 'cheer',
          leftLegOffsetY: -2, rightLegOffsetY: -2
        };
      case 'unavailable':
        return {
          bodyScaleX: 0.95, bodyScaleY: 0.95, bodyOffsetY: 3, rotation: 0,
          leftEyeOpen: 0.6, rightEyeOpen: 0.6, pupilOffsetX: 0, pupilOffsetY: 0.3,
          mouthShape: 'concerned', mouthOpen: 0.2,
          leftArmAngle: -15, rightArmAngle: -15,
          leftHandPose: 'rest', rightHandPose: 'rest',
          leftLegOffsetY: 0, rightLegOffsetY: 0
        };
      case 'idle':
      default:
        return {
          bodyScaleX: 1, bodyScaleY: 1, bodyOffsetY: 0, rotation: 0,
          leftEyeOpen: 1, rightEyeOpen: 1, pupilOffsetX: 0, pupilOffsetY: 0,
          mouthShape: 'smile', mouthOpen: 0.1,
          leftArmAngle: 10, rightArmAngle: -10,
          leftHandPose: 'rest', rightHandPose: 'rest',
          leftLegOffsetY: 0, rightLegOffsetY: 0
        };
    }
  }

  const sec = timeMs / 1000;

  // Natural periodic blinking: blink for ~150ms every 3.5 seconds
  const blinkCycle = timeMs % 3500;
  const isBlinking = blinkCycle < 150;
  const eyeBlink = isBlinking ? 0.05 : 1.0;

  // Idle organic breathing / float
  const floatY = Math.sin(sec * 2.5) * 4;
  const breatheSquash = Math.sin(sec * 2.5) * 0.03;

  // Wandering eye saccades (smooth periodic wandering)
  const wanderX = Math.sin(sec * 0.8) * 0.25 + Math.cos(sec * 1.7) * 0.15;
  const wanderY = Math.cos(sec * 1.1) * 0.2;

  switch (state) {
    case 'greeting': {
      // Friendly cartoon wave with slight tilt and excited bounce
      const waveAngle = 60 + Math.sin(sec * 9) * 25;
      const greetSquash = Math.abs(Math.sin(sec * 4)) * 0.05;
      return {
        bodyScaleX: 1.02 + greetSquash,
        bodyScaleY: 1.02 - greetSquash,
        bodyOffsetY: floatY - 3,
        rotation: Math.sin(sec * 3) * 3,
        leftEyeOpen: eyeBlink,
        rightEyeOpen: eyeBlink,
        pupilOffsetX: 0.1,
        pupilOffsetY: -0.15,
        mouthShape: 'wide-smile',
        mouthOpen: 0.5 + Math.sin(sec * 6) * 0.2,
        leftArmAngle: 15 + Math.sin(sec * 2) * 5,
        rightArmAngle: waveAngle,
        leftHandPose: 'rest',
        rightHandPose: 'wave',
        leftLegOffsetY: Math.sin(sec * 4) * 2,
        rightLegOffsetY: -Math.sin(sec * 4) * 2
      };
    }

    case 'thinking': {
      // Tilted head, gazing up-right, tapping chin/scratching head
      const thinkTilt = -5 + Math.sin(sec * 1.5) * 2;
      const chinTap = Math.sin(sec * 5) * 8;
      return {
        bodyScaleX: 0.97 - breatheSquash * 0.5,
        bodyScaleY: 1.03 + breatheSquash * 0.5,
        bodyOffsetY: floatY * 0.5 - 2,
        rotation: thinkTilt,
        leftEyeOpen: Math.min(eyeBlink, 0.9),
        rightEyeOpen: Math.min(eyeBlink, 0.85),
        pupilOffsetX: 0.45 + Math.sin(sec * 1.2) * 0.1,
        pupilOffsetY: -0.55 + Math.cos(sec * 1.2) * 0.1,
        mouthShape: 'open-o',
        mouthOpen: 0.25 + Math.sin(sec * 3) * 0.08,
        leftArmAngle: -12 + Math.sin(sec * 2) * 4,
        rightArmAngle: 42 + chinTap,
        leftHandPose: 'rest',
        rightHandPose: 'chin',
        leftLegOffsetY: 0,
        rightLegOffsetY: 0
      };
    }

    case 'explaining': {
      // Animated speech mouth, lively pointing gesture with hand gestures
      const speechMouth = 0.35 + Math.abs(Math.sin(sec * 8)) * 0.45;
      const pointAngle = 55 + Math.sin(sec * 5) * 15;
      const gestureLeft = 20 + Math.sin(sec * 4) * 12;
      return {
        bodyScaleX: 1.01 + breatheSquash,
        bodyScaleY: 0.99 - breatheSquash,
        bodyOffsetY: floatY,
        rotation: Math.sin(sec * 3.5) * 2.5,
        leftEyeOpen: eyeBlink,
        rightEyeOpen: eyeBlink,
        pupilOffsetX: wanderX * 0.4,
        pupilOffsetY: wanderY * 0.3,
        mouthShape: 'speaking-open',
        mouthOpen: speechMouth,
        leftArmAngle: gestureLeft,
        rightArmAngle: pointAngle,
        leftHandPose: 'rest',
        rightHandPose: 'point',
        leftLegOffsetY: Math.sin(sec * 3) * 1.5,
        rightLegOffsetY: -Math.sin(sec * 3) * 1.5
      };
    }

    case 'celebrating': {
      // Big squash & stretch jumps, double hands in the air, joyous smile
      const jumpProgress = (sec * 3.5) % Math.PI;
      const jumpY = -Math.abs(Math.sin(jumpProgress)) * 14;
      const jumpSquash = Math.sin(jumpProgress) * 0.12;
      const cheerArmLeft = 70 + Math.sin(sec * 10) * 15;
      const cheerArmRight = 70 - Math.sin(sec * 10) * 15;
      return {
        bodyScaleX: 1.0 + jumpSquash,
        bodyScaleY: 1.0 - jumpSquash * 0.8,
        bodyOffsetY: jumpY,
        rotation: Math.sin(sec * 7) * 4,
        leftEyeOpen: 1.0,
        rightEyeOpen: 1.0,
        pupilOffsetX: 0,
        pupilOffsetY: -0.2,
        mouthShape: 'wide-smile',
        mouthOpen: 0.7 + Math.sin(sec * 6) * 0.2,
        leftArmAngle: cheerArmLeft,
        rightArmAngle: cheerArmRight,
        leftHandPose: 'cheer',
        rightHandPose: 'cheer',
        leftLegOffsetY: jumpY * 0.3,
        rightLegOffsetY: jumpY * 0.3
      };
    }

    case 'unavailable': {
      // Empathetic, supportive, slightly drooped pose with gentle breathing
      const droopY = 4 + Math.sin(sec * 1.8) * 2;
      return {
        bodyScaleX: 0.96 + breatheSquash * 0.5,
        bodyScaleY: 0.95 - breatheSquash * 0.5,
        bodyOffsetY: droopY,
        rotation: Math.sin(sec * 1.2) * 1.5,
        leftEyeOpen: Math.min(eyeBlink, 0.7),
        rightEyeOpen: Math.min(eyeBlink, 0.7),
        pupilOffsetX: 0,
        pupilOffsetY: 0.35,
        mouthShape: 'concerned',
        mouthOpen: 0.2,
        leftArmAngle: -20 + Math.sin(sec * 1.5) * 4,
        rightArmAngle: -20 - Math.sin(sec * 1.5) * 4,
        leftHandPose: 'rest',
        rightHandPose: 'rest',
        leftLegOffsetY: 0,
        rightLegOffsetY: 0
      };
    }

    case 'idle':
    default: {
      // Gentle buoyant idle: subtle float, soft eye wander, breathing squash
      return {
        bodyScaleX: 1.0 + breatheSquash,
        bodyScaleY: 1.0 - breatheSquash,
        bodyOffsetY: floatY,
        rotation: Math.sin(sec * 1.5) * 1.5,
        leftEyeOpen: eyeBlink,
        rightEyeOpen: eyeBlink,
        pupilOffsetX: wanderX,
        pupilOffsetY: wanderY,
        mouthShape: 'smile',
        mouthOpen: 0.1,
        leftArmAngle: 12 + Math.sin(sec * 2) * 5,
        rightArmAngle: -12 - Math.sin(sec * 2) * 5,
        leftHandPose: 'rest',
        rightHandPose: 'rest',
        leftLegOffsetY: Math.sin(sec * 2.5) * 2,
        rightLegOffsetY: -Math.sin(sec * 2.5) * 2
      };
    }
  }
}

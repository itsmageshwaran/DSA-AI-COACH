import { armTarget } from './rigGeometry';
import type { CompanionState, CompanionPose } from './types';

export function getCompanionPose(
  state: CompanionState,
  timeMs: number,
  reducedMotion = false,
): CompanionPose {
  const t = reducedMotion ? 0 : timeMs / 1000;
  const phase = (t + 1.8) % 5.7;
  const blink = reducedMotion || phase > 0.18 ? 1 : 0.08 + Math.abs(phase - 0.09) * 10;
  const pose: CompanionPose = {
    bodyScaleX: 1 + Math.sin(t * 1.4) * 0.006,
    bodyScaleY: 1 - Math.sin(t * 1.4) * 0.006,
    bodyOffsetY: Math.sin(t * 1.4) * 0.65,
    rotation: 0,
    leftEyeOpen: blink,
    rightEyeOpen: blink,
    leftBrowOffset: 0,
    rightBrowOffset: 0,
    leftWristX: 0,
    leftWristY: 0,
    rightWristX: 0,
    rightWristY: 0,
    leftPalmRotation: 0,
    rightPalmRotation: 0,
    leftWristAngle: 0,
    rightWristAngle: 0,
    pupilOffsetX: 0,
    pupilOffsetY: 0,
    mouthShape: 'smile',
    mouthOpen: 0,
    leftArmAngle: -48,
    rightArmAngle: -48,
    leftHandPose: 'hip',
    rightHandPose: 'hip',
    leftKneeBend: 3,
    rightKneeBend: 3,
    leftLegOffsetY: 0,
    rightLegOffsetY: 0,
  };
  const gesture = reducedMotion ? 0 : Math.sin(t * 4) * Math.exp(-t / 1.5);
  switch (state) {
    case 'greeting':
      pose.rightArmAngle = reducedMotion ? 66 : 35 + 31 * (1 - Math.exp(-t / 0.45)) + gesture * 18;
      pose.rightWristAngle = reducedMotion ? 0 : Math.sin(t * 4 - 0.8) * 15 * Math.exp(-t / 1.5);
      pose.leftBrowOffset = -1;
      pose.rightBrowOffset = -1;
      pose.rightHandPose = 'wave';
      pose.rotation = -3;
      pose.mouthShape = 'wide-smile';
      break;
    case 'thinking':
      pose.leftKneeBend = 2;
      pose.rightKneeBend = 8;
      pose.leftBrowOffset = 2;
      pose.rightBrowOffset = -4;
      pose.rotation = -5;
      pose.pupilOffsetX = 0.45;
      pose.pupilOffsetY = -0.5;
      pose.rightArmAngle = 122;
      pose.rightHandPose = 'chin';
      pose.mouthShape = 'open-o';
      pose.leftEyeOpen *= 0.82;
      break;
    case 'explaining':
      pose.rightBrowOffset = -2;
      pose.rightWristAngle = reducedMotion
        ? -8
        : -8 + Math.sin(t * 4 - 0.7) * 8 * Math.exp(-t / 1.5);
      pose.rightArmAngle = 18 + gesture * 5;
      pose.rightHandPose = 'present';
      pose.leftArmAngle = -24;
      pose.mouthShape = 'speaking-open';
      pose.mouthOpen = reducedMotion ? 0.25 : (0.25 + Math.sin(t * 9) * 0.2) * Math.exp(-t / 6);
      break;
    case 'pointing':
      pose.rightBrowOffset = -2;
      pose.rightArmAngle = -35;
      pose.rightHandPose = 'point';
      pose.pupilOffsetX = 0.75;
      pose.rotation = 3;
      break;
    case 'encouragement':
      pose.rightArmAngle = 36;
      pose.rightHandPose = 'cheer';
      pose.rotation = -2;
      pose.mouthShape = 'wide-smile';
      break;
    case 'celebrating':
      pose.leftBrowOffset = -3;
      pose.rightBrowOffset = -3;
      pose.leftWristAngle = reducedMotion ? 0 : -gesture * 10;
      pose.rightWristAngle = reducedMotion ? 0 : gesture * 12;
      pose.leftArmAngle = 63;
      pose.rightArmAngle = 70;
      pose.leftHandPose = 'cheer';
      pose.rightHandPose = 'cheer';
      pose.mouthShape = 'wide-smile';
      {
        const anticipation = !reducedMotion && t < 0.14 ? Math.sin((t / 0.14) * Math.PI) * 2.2 : 0;
        const jump =
          !reducedMotion && t >= 0.14 && t < 0.94 ? -Math.sin(((t - 0.14) / 0.8) * Math.PI) * 7 : 0;
        pose.bodyOffsetY = anticipation + jump;
        pose.leftLegOffsetY = jump;
        pose.rightLegOffsetY = jump;
        pose.leftKneeBend = 4 + anticipation * 1.5;
        pose.rightKneeBend = pose.leftKneeBend;
      }
      pose.rotation = gesture * 3;
      break;
    case 'error':
    case 'unavailable':
      pose.leftBrowOffset = -2;
      pose.rightBrowOffset = -2;
      pose.pupilOffsetY = 0.2;
      pose.rotation = -2;
      pose.rightArmAngle = -20;
      pose.rightHandPose = 'wave';
      pose.mouthShape = 'concerned';
      break;
  }
  const left = armTarget(-1, pose);
  const right = armTarget(1, pose);
  pose.leftWristX = left.wrist.x;
  pose.leftWristY = left.wrist.y;
  pose.rightWristX = right.wrist.x;
  pose.rightWristY = right.wrist.y;
  pose.leftPalmRotation = left.handRotation;
  pose.rightPalmRotation = right.handRotation;
  return pose;
}

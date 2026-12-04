import type { CompanionPose } from './types';

export interface RigPoint {
  x: number;
  y: number;
}
export type RigSide = -1 | 1;
export const SOLE_Y = 218;
export const GLOVE_SCALE = 0.68;

/** Same transform as the clock SVG group; feet deliberately remain in world space. */
export function clockPoint(point: RigPoint, pose: CompanionPose): RigPoint {
  const angle = (pose.rotation * Math.PI) / 180;
  const x = (point.x - 120) * pose.bodyScaleX;
  const y = (point.y - 115) * pose.bodyScaleY;
  return {
    x: 120 + x * Math.cos(angle) - y * Math.sin(angle),
    y: 115 + pose.bodyOffsetY + x * Math.sin(angle) + y * Math.cos(angle),
  };
}

export function armTarget(side: RigSide, pose: CompanionPose) {
  const angle = ((side < 0 ? pose.leftArmAngle : pose.rightArmAngle) * Math.PI) / 180;
  const hand = side < 0 ? pose.leftHandPose : pose.rightHandPose;
  const wristRoll = side < 0 ? pose.leftWristAngle : pose.rightWristAngle;
  const shoulder = { x: 120 + side * 49, y: 111 };
  const wrist =
    hand === 'hip'
      ? { x: 120 + side * 51, y: 142 }
      : hand === 'chin'
        ? { x: 139, y: 141 }
        : { x: shoulder.x + side * Math.cos(angle) * 43, y: shoulder.y - Math.sin(angle) * 43 };
  // Gloves are drawn with fingers pointing along local -Y. The final arm tangent
  // follows that axis, so wrists never detach or intersect at an arbitrary angle.
  const handRotation =
    hand === 'hip'
      ? -side * 45 + wristRoll
      : hand === 'chin'
        ? -18 + wristRoll
        : hand === 'cheer'
          ? side * 10 + wristRoll
          : (Math.atan2(wrist.y - shoulder.y, wrist.x - shoulder.x) * 180) / Math.PI +
            90 +
            wristRoll;
  return { wrist, handRotation };
}

export function armRig(side: RigSide, pose: CompanionPose) {
  const shoulder = { x: 120 + side * 49, y: 111 };
  const wrist =
    side < 0
      ? { x: pose.leftWristX, y: pose.leftWristY }
      : { x: pose.rightWristX, y: pose.rightWristY };
  const handRotation = side < 0 ? pose.leftPalmRotation : pose.rightPalmRotation;
  const hand = side < 0 ? pose.leftHandPose : pose.rightHandPose;
  const rotation = (handRotation * Math.PI) / 180;
  const tangent = { x: Math.sin(rotation), y: -Math.cos(rotation) };
  const control1 = { x: shoulder.x + side * 27, y: shoulder.y + 14 };
  const control2 = { x: wrist.x - tangent.x * 15, y: wrist.y - tangent.y * 15 };
  return {
    shoulder,
    wrist,
    control1,
    control2,
    handRotation,
    hand,
    path: `M${shoulder.x} ${shoulder.y} C${control1.x} ${control1.y} ${control2.x} ${control2.y} ${wrist.x} ${wrist.y}`,
  };
}

export function legRig(side: RigSide, pose: CompanionPose) {
  const lift = side < 0 ? pose.leftLegOffsetY : pose.rightLegOffsetY;
  const bend = side < 0 ? pose.leftKneeBend : pose.rightKneeBend;
  const hip = clockPoint({ x: 120 + side * 21, y: 157 }, pose);
  const ankle = { x: 120 + side * 17, y: SOLE_Y - 12 + lift };
  const knee = { x: (hip.x + ankle.x) / 2 + side * bend, y: (hip.y + ankle.y) / 2 };
  return {
    hip,
    ankle,
    knee,
    soleY: SOLE_Y + lift,
    path: `M${hip.x} ${hip.y} C${hip.x} ${hip.y + 12} ${knee.x} ${knee.y - 8} ${knee.x} ${knee.y} C${knee.x} ${knee.y + 8} ${ankle.x} ${ankle.y - 10} ${ankle.x} ${ankle.y}`,
  };
}

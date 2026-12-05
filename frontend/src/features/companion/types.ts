export type CompanionState =
  | 'idle'
  | 'greeting'
  | 'thinking'
  | 'explaining'
  | 'celebrating'
  | 'unavailable'
  | 'pointing'
  | 'encouragement'
  | 'error';

export interface CompanionPose {
  bodyScaleX: number;
  bodyScaleY: number;
  bodyOffsetY: number;
  rotation: number;
  leftEyeOpen: number; // 0 (closed) to 1 (wide open)
  rightEyeOpen: number; // 0 to 1
  leftBrowOffset: number;
  rightBrowOffset: number;
  leftWristX: number;
  leftWristY: number;
  rightWristX: number;
  rightWristY: number;
  leftPalmRotation: number;
  rightPalmRotation: number;
  leftWristAngle: number;
  rightWristAngle: number;
  pupilOffsetX: number; // -1 to 1
  pupilOffsetY: number; // -1 to 1
  mouthShape: 'smile' | 'wide-smile' | 'open-o' | 'speaking-open' | 'concerned' | 'confused';
  mouthOpen: number; // 0 to 1
  leftArmAngle: number; // degrees
  rightArmAngle: number;
  leftHandPose: 'wave' | 'point' | 'rest' | 'cheer' | 'scratch' | 'present' | 'hip';
  rightHandPose: 'wave' | 'point' | 'rest' | 'cheer' | 'chin' | 'present' | 'hip';
  leftKneeBend: number;
  rightKneeBend: number;
  leftLegOffsetY: number;
  rightLegOffsetY: number;
}

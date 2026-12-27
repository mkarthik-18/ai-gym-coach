"""2D joint geometry and an exercise-specific repetition state machine.

Thresholds are uncalibrated counting heuristics, not safe/unsafe judgments.
"""
from __future__ import annotations
from dataclasses import dataclass
import math

MIN_VISIBILITY = .65
SIDES = {"left":{"shoulder":11,"elbow":13,"wrist":15,"hip":23,"knee":25,"ankle":27},
         "right":{"shoulder":12,"elbow":14,"wrist":16,"hip":24,"knee":26,"ankle":28}}

@dataclass(frozen=True)
class Exercise:
    name: str
    joint: str
    chain: tuple[str,...]
    secondary: tuple[str,...]
    start: str
    low: float
    high: float
    view: str

EXERCISES = {
    "squat": Exercise("Squat","Knee angle",("hip","knee","ankle"),("shoulder","hip"),"high",100,155,"Side view; keep shoulders, hips, knees and ankles visible."),
    "pushup": Exercise("Push-up","Elbow angle",("shoulder","elbow","wrist"),("hip","ankle"),"high",95,155,"Side view; keep your shoulder, elbow, wrist, hip and ankle visible."),
    "curl": Exercise("Biceps curl","Elbow angle",("shoulder","elbow","wrist"),("hip",),"high",65,150,"Side view; keep shoulder, elbow, wrist and hip visible."),
    "press": Exercise("Shoulder press","Elbow angle",("shoulder","elbow","wrist"),("hip",),"low",105,155,"Front or slightly angled view; keep the working arm and torso visible."),
    "lunge": Exercise("Lunge","Knee angle",("hip","knee","ankle"),("shoulder","hip"),"high",105,150,"Side view; choose the leg you want to track and keep it visible."),
}

@dataclass(frozen=True)
class Landmark:
    x:float
    y:float
    visibility:float=1.0

def angle(a,b,c):
    """Angle in degrees, using aspect-corrected image coordinates."""
    ax,ay=a[0]-b[0],a[1]-b[1]
    cx,cy=c[0]-b[0],c[1]-b[1]
    ma,mc=math.hypot(ax,ay),math.hypot(cx,cy)
    if ma<1e-7 or mc<1e-7:
        return None
    cos=max(-1,min(1,(ax*cx+ay*cy)/(ma*mc)))
    return math.degrees(math.acos(cos))

def valid(p):
    return all(math.isfinite(v) for v in (p.x,p.y,p.visibility)) and p.visibility>=MIN_VISIBILITY and -0.05<=p.x<=1.05 and -0.05<=p.y<=1.05

def pixel(point,width,height):
    return (point.x*width,point.y*height)

def vertical_angle(top,bottom,width,height):
    a=pixel(top,width,height);b=pixel(bottom,width,height)
    dx,dy=a[0]-b[0],a[1]-b[1]
    if math.hypot(dx,dy)<1e-7:
        return None
    return math.degrees(math.atan2(abs(dx),abs(dy)))

class RepCounter:
    """Start → target → return; two stable observations per transition."""
    def __init__(self,exercise:Exercise,stable_frames=2):
        self.exercise=exercise
        self.stable_frames=stable_frames
        self.reps=0
        self.reset_cycle()

    def reset_cycle(self):
        self.phase="find_start"
        self._zone=None
        self._streak=0

    def update(self,value):
        if value is None or not math.isfinite(value):
            self.reset_cycle()
            return False
        zone="low" if value<=self.exercise.low else "high" if value>=self.exercise.high else "middle"
        if zone==self._zone:
            self._streak+=1
        else:
            self._zone=zone
            self._streak=1
        if self._streak<self.stable_frames or zone=="middle":
            return False
        starting=self.exercise.start
        target="low" if starting=="high" else "high"
        if self.phase=="find_start" and zone==starting:
            self.phase="ready"
        elif self.phase=="ready" and zone==target:
            self.phase="return"
        elif self.phase=="return" and zone==starting:
            self.phase="ready"
            self.reps+=1
            return True
        return False

class PoseTracker:
    def __init__(self,exercise,side="auto"):
        if exercise not in EXERCISES or side not in {"auto","left","right"}:
            raise ValueError("Unknown exercise or side")
        self.key=exercise
        self.exercise=EXERCISES[exercise]
        self.requested_side=side
        self.active_side=None
        self.counter=RepCounter(self.exercise)

    def _side(self,landmarks):
        acceptable=[]
        for side,ids in SIDES.items():
            if self.requested_side!="auto" and side!=self.requested_side:
                continue
            points=[landmarks[ids[name]] for name in self.exercise.chain]
            if all(valid(p) for p in points):
                acceptable.append((min(p.visibility for p in points),side))
        if any(side==self.active_side for _,side in acceptable):
            return self.active_side
        return max(acceptable)[1] if acceptable else None

    def observe(self,landmarks,width,height):
        result={"tracked":False,"side":None,"primary_label":self.exercise.joint,"primary_angle":None,
                "secondary_label":"Alignment estimate","secondary_angle":None,"phase":"find_start",
                "cue":"Move into the camera frame; keep the tracked joints visible.","rep_added":False}
        if landmarks is None or len(landmarks)!=33 or width<=0 or height<=0:
            self.counter.reset_cycle()
            self.active_side=None
            return result
        side=self._side(landmarks)
        if side is None:
            self.counter.reset_cycle()
            self.active_side=None
            return result
        if self.active_side!=side:
            self.counter.reset_cycle()
            self.active_side=side
        ids=SIDES[side]
        points=[pixel(landmarks[ids[k]],width,height) for k in self.exercise.chain]
        primary=angle(*points)
        if primary is None:
            self.counter.reset_cycle()
            return result
        rep=self.counter.update(primary)
        result.update(tracked=True,side=side,primary_angle=round(primary),phase=self.counter.phase,rep_added=rep)
        if self.counter.phase=="find_start":
            result["cue"]="Waiting for a clear starting position."
        elif self.counter.phase=="return":
            result["cue"]="Movement phase detected. Return comfortably to your starting position."
        else:
            result["cue"]="Tracking the selected limb. Move at your own comfortable pace."
        if self.key=="pushup":
            body=[landmarks[ids[k]] for k in ("shoulder","hip","ankle")]
            result["secondary_label"]="Body-line angle"
            if all(valid(p) for p in body):
                line=angle(*[pixel(p,width,height) for p in body])
                if line is not None:
                    result["secondary_angle"]=round(line)
                    if line<145:
                        result["cue"]="The projected body line appears bent. Check your camera view and form with a trainer."
        else:
            shoulder,hip=[landmarks[ids[k]] for k in ("shoulder","hip")]
            result["secondary_label"]="Torso tilt"
            if valid(shoulder) and valid(hip):
                tilt=vertical_angle(shoulder,hip,width,height)
                if tilt is not None:
                    result["secondary_angle"]=round(tilt)
                    if tilt>40:
                        result["cue"]="A large torso tilt is estimated. Camera angle or exercise variation may affect this."
        if rep:
            result["cue"]="Repetition counted."
        return result

def demo_landmarks(exercise,index,side):
    """Synthetic, deterministic joint coordinates to exercise the exact counter.

    Not human images, not model inference, not an exercise demonstration.
    """
    key=EXERCISES[exercise]
    segment=(index//4)%3 # 4 stable samples per start, target, return
    zone=key.start if segment in (0,2) else ("low" if key.start=="high" else "high")
    desired=175 if zone=="high" else max(25,key.low-20)
    used="left" if side=="auto" else side
    points=[Landmark(0,0,0) for _ in range(33)]
    ids=SIDES[used]
    if exercise in {"squat","lunge"}:
        center=(.52,.55)
        theta=math.radians(270+desired)
        points[ids["knee"]]=Landmark(*center)
        points[ids["hip"]]=Landmark(.52,.38)
        points[ids["ankle"]]=Landmark(center[0]+.15*math.cos(theta),center[1]+.15*math.sin(theta))
        points[ids["shoulder"]]=Landmark(.52,.20)
    else:
        center=(.50,.46)
        points[ids["elbow"]]=Landmark(*center)
        # angle between a vertical upper arm and rotating lower arm
        points[ids["shoulder"]]=Landmark(.50,.30)
        theta=math.radians(270+desired)
        points[ids["wrist"]]=Landmark(center[0]+.15*math.cos(theta),center[1]+.15*math.sin(theta))
        if exercise=="pushup":
            points[ids["hip"]]=Landmark(.36,.49)
            points[ids["ankle"]]=Landmark(.18,.73)
        else:
            points[ids["hip"]]=Landmark(.50,.66)
            points[ids["knee"]]=Landmark(.50,.80)
            points[ids["ankle"]]=Landmark(.50,.94)
    return points

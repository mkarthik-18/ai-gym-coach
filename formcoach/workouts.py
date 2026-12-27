"""Bounded in-memory workout sessions with per-workout locks and saved summaries."""
from __future__ import annotations
from datetime import datetime, timezone
import secrets
import threading
import time
import math
from .exercises import EXERCISES,PoseTracker,demo_landmarks
from .vision import PoseVision
from . import database

class WorkoutError(RuntimeError):
    def __init__(self,message,status=409):
        super().__init__(message)
        self.status=status

class Workout:
    def __init__(self,owner,exercise,side,mode,sets,reps):
        self.id=secrets.token_urlsafe(18)
        self.owner=owner
        self.exercise=exercise
        self.side=side
        self.mode=mode
        self.target_sets=sets
        self.target_reps=reps
        self.tracker=PoseTracker(exercise,side)
        self.vision=PoseVision() if mode=="camera" else None
        self.started=time.monotonic()
        self.touched=self.started
        self.last_frame=0
        self.demo_index=0
        self.finished=False
        self.ended_at=None
        self.duration=0
        self.saved=False
        self.lock=threading.RLock()
        self.latest=self.tracker.observe(None,1,1)

    def snapshot(self,points=None,width=1,height=1):
        count=min(self.tracker.counter.reps,self.target_sets*self.target_reps)
        sets=count//self.target_reps
        complete=count>=self.target_sets*self.target_reps
        payload={"id":self.id,"exercise":self.exercise,"exercise_name":EXERCISES[self.exercise].name,"side":self.side,
                 "mode":self.mode,"target_sets":self.target_sets,"target_reps":self.target_reps,"counted_reps":count,
                 "completed_sets":sets,"current_set_reps":count%self.target_reps,
                 "duration_seconds":self.duration if self.finished else int(time.monotonic()-self.started),
                 "completed":complete,"finished":self.finished,"ended_at":self.ended_at,"tracking":self.latest.copy(),
                 "landmarks":[],"frame_width":width,"frame_height":height}
        if points:
            payload["landmarks"]=[{"x":round(p.x,5),"y":round(p.y,5),"visibility":round(p.visibility,3)}
                if all(math.isfinite(v) for v in (p.x,p.y,p.visibility)) else {"x":0,"y":0,"visibility":0} for p in points]
        return payload

    def _finish(self):
        if not self.finished:
            self.finished=True
            self.duration=int(time.monotonic()-self.started)
            self.ended_at=datetime.now(timezone.utc).isoformat()
            if self.vision:self.vision.close()
        if not self.saved:
            database.save(self.owner,self.snapshot())
            self.saved=True
        return self.snapshot()

    def end(self):
        with self.lock:
            self.touched=time.monotonic()
            return self._finish()

    def step(self,image=None):
        if not self.lock.acquire(blocking=False):
            raise WorkoutError("A frame is already being processed.",429)
        try:
            if self.finished:
                return self._finish()
            now=time.monotonic()
            if self.mode=="camera" and now-self.last_frame<.075:
                raise WorkoutError("Frame rate limit. Try again.",429)
            self.last_frame=now
            self.touched=now
            if self.mode=="demo":
                if image is not None:raise WorkoutError("This is a synthetic demo workout.")
                points=demo_landmarks(self.exercise,self.demo_index,self.side)
                self.demo_index+=1
                width=height=640
            else:
                if image is None:raise WorkoutError("This workout requires a camera frame.")
                points=self.vision.detect(image)
                width,height=image.size
            self.latest=self.tracker.observe(points,width,height)
            if self.tracker.counter.reps>=self.target_sets*self.target_reps:
                self._finish()
            return self.snapshot(points,width,height)
        finally:
            self.lock.release()

class WorkoutRegistry:
    def __init__(self,capacity=12,ttl=1800):
        self.capacity=capacity;self.ttl=ttl
        self._lock=threading.RLock()
        self._items={}
    def _cleanup(self):
        now=time.monotonic()
        for key,item in list(self._items.items()):
            if now-item.touched>self.ttl and item.lock.acquire(blocking=False):
                try:
                    if item.vision:item.vision.close()
                    self._items.pop(key,None)
                finally:item.lock.release()
    def start(self,owner,exercise,side,mode,sets,reps):
        with self._lock:
            self._cleanup()
            if any(item.owner==owner and not item.finished for item in self._items.values()):
                raise WorkoutError("Finish the active workout before starting another.")
            # Retain only the newest finished object per browser; DB contains summaries.
            for key,item in list(self._items.items()):
                if item.owner==owner and item.finished:self._items.pop(key)
            if len(self._items)>=self.capacity:
                raise WorkoutError("Local session capacity reached. Try again later.",503)
            item=Workout(owner,exercise,side,mode,sets,reps);self._items[item.id]=item
            return item
    def get(self,owner,ident):
        with self._lock:
            self._cleanup()
            item=self._items.get(ident)
            if item is None or item.owner!=owner:raise WorkoutError("Workout not found.",404)
            return item
    def active(self,owner):
        with self._lock:
            self._cleanup()
            return next((item for item in self._items.values() if item.owner==owner and not item.finished),None)
    def shutdown(self):
        with self._lock:
            for item in self._items.values():
                with item.lock:
                    if item.vision:item.vision.close()
            self._items.clear()
registry=WorkoutRegistry()

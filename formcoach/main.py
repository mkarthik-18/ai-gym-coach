"""FastAPI local UI and webcam analysis endpoints."""
from contextlib import asynccontextmanager
from pathlib import Path
import secrets
import hashlib
import os
import re
import logging
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel,Field
from typing import Literal
from . import database
from .workouts import registry,WorkoutError
from .vision import model_status,decode_frame,VisionUnavailable,InvalidFrame,MAX_ENCODED
from .exercises import EXERCISES

WEB=Path(__file__).resolve().parent.parent/"web"
COOKIE="formcoach_browser"
LOG=logging.getLogger("formcoach")

@asynccontextmanager
async def lifespan(app):
    database.initialize()
    yield
    registry.shutdown()

app=FastAPI(title="FormCoach",version="1.0.0",lifespan=lifespan,docs_url=None,redoc_url=None)
app.mount("/assets",StaticFiles(directory=WEB),name="assets")

class SizeLimit:
    def __init__(self,app,maximum=800_000):
        self.app=app;self.maximum=maximum
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http" or scope["method"]!="POST":
            return await self.app(scope,receive,send)
        chunks=[];total=0
        while True:
            message=await receive()
            if message["type"]=="http.disconnect":return
            b=message.get("body",b"");total+=len(b)
            if total>self.maximum:
                return await JSONResponse({"detail":"Request exceeds size limit."},status_code=413)(scope,receive,send)
            chunks.append(b)
            if not message.get("more_body",False):break
        body=b"".join(chunks);delivered=False
        async def replay():
            nonlocal delivered
            if not delivered:
                delivered=True
                return {"type":"http.request","body":body,"more_body":False}
            return await receive()
        await self.app(scope,replay,send)
app.add_middleware(SizeLimit)

@app.exception_handler(RequestValidationError)
async def validation_error(request,exc):
    return JSONResponse({"detail":"Invalid request fields."},status_code=422)

@app.middleware("http")
async def headers(request,call_next):
    if request.method not in {"GET","HEAD","OPTIONS"} and request.headers.get("x-formcoach")!="1":
        return JSONResponse({"detail":"Invalid request."},status_code=403)
    result=await call_next(request)
    result.headers["X-Content-Type-Options"]="nosniff"
    result.headers["Referrer-Policy"]="no-referrer"
    result.headers["X-Frame-Options"]="DENY"
    result.headers["Permissions-Policy"]="camera=(self), microphone=()"
    result.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    if request.url.path=="/" or request.url.path.startswith("/api/"):result.headers["Cache-Control"]="no-store"
    return result

def valid_cookie(token):
    return bool(token and re.fullmatch(r"[A-Za-z0-9_-]{43}",token))

def owner(request):
    token=request.cookies.get(COOKIE)
    if not valid_cookie(token):raise HTTPException(401,"Open the studio first.")
    return hashlib.sha256(token.encode()).hexdigest()

@app.get("/")
def home(request:Request):
    result=FileResponse(WEB/"index.html")
    if not valid_cookie(request.cookies.get(COOKIE)):
        result.set_cookie(COOKIE,secrets.token_urlsafe(32),max_age=365*24*3600,httponly=True,
                          samesite="strict",secure=os.getenv("FORMCOACH_SECURE_COOKIE","false").lower()=="true")
    return result

@app.get("/health")
def health():return {"status":"ok"}

@app.get("/api/status")
def status():return model_status()

@app.get("/api/exercises")
def exercises():
    return [{"key":key,"name":ex.name,"joint":ex.joint,"view":ex.view} for key,ex in EXERCISES.items()]

class Plan(BaseModel):
    exercise:Literal["squat","pushup","curl","press","lunge"]
    side:Literal["auto","left","right"]="auto"
    mode:Literal["demo","camera"]
    sets:int=Field(ge=1,le=10)
    reps:int=Field(ge=1,le=30)

class Frame(BaseModel):
    data:str=Field(max_length=MAX_ENCODED)

def fail(exc):raise HTTPException(exc.status,str(exc))

@app.post("/api/workouts",status_code=201)
def start(plan:Plan,request:Request):
    if plan.mode=="camera" and not model_status()["configured"]:
        raise HTTPException(503,"Pose model setup is incomplete. Try the synthetic demo.")
    try:return registry.start(owner(request),plan.exercise,plan.side,plan.mode,plan.sets,plan.reps).snapshot()
    except WorkoutError as exc:fail(exc)

@app.get("/api/workouts/active")
def active(request:Request):
    item=registry.active(owner(request))
    if item:
        with item.lock:return item.snapshot()
    return None

@app.post("/api/workouts/{ident}/demo-step")
def demo_step(ident:str,request:Request):
    try:
        item=registry.get(owner(request),ident)
        if item.mode!="demo":raise WorkoutError("Not a demo workout.")
        return item.step()
    except WorkoutError as e:fail(e)

@app.post("/api/workouts/{ident}/frame")
def frame(ident:str,payload:Frame,request:Request):
    try:
        item=registry.get(owner(request),ident)
        if item.mode!="camera":raise WorkoutError("Not a camera workout.")
        return item.step(decode_frame(payload.data))
    except WorkoutError as e:fail(e)
    except InvalidFrame as e:raise HTTPException(400,str(e))
    except VisionUnavailable as e:raise HTTPException(503,str(e))
    except Exception:
        LOG.exception("Pose processing failed")
        raise HTTPException(500,"Pose processing failed. Check the local model and camera settings.")

@app.post("/api/workouts/{ident}/end")
def end(ident:str,request:Request):
    try:return registry.get(owner(request),ident).end()
    except WorkoutError as e:fail(e)

@app.get("/api/history")
def history(request:Request):return database.history(owner(request))

@app.delete("/api/history")
def clear(request:Request):
    user=owner(request)
    if registry.active(user):raise HTTPException(409,"End your workout before clearing history.")
    database.clear(user);return {"ok":True}

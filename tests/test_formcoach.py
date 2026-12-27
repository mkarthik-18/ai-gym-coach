import base64
import io
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient
from formcoach.exercises import angle, RepCounter, EXERCISES, PoseTracker, demo_landmarks, Landmark
from formcoach.vision import decode_frame, InvalidFrame, model_status, PoseVision
from formcoach.main import app
from formcoach.workouts import registry

class GeometryTests(unittest.TestCase):
    def test_angles(self):
        self.assertAlmostEqual(angle((0,1),(0,0),(1,0)),90)
        self.assertAlmostEqual(angle((0,1),(0,0),(0,-1)),180)
        self.assertIsNone(angle((0,0),(0,0),(1,0)))

    def test_aspect_ratio(self):
        points=[Landmark(0,0,0)]*33
        points[23]=Landmark(.4,.4)
        points[25]=Landmark(.5,.5)
        points[27]=Landmark(.6,.3)
        r=PoseTracker("squat","left").observe(points,200,100)
        self.assertEqual(r["primary_angle"],108)

    def test_all_five_exercises(self):
        for ex in EXERCISES:
            with self.subTest(exercise=ex):
                tracker=PoseTracker(ex)
                for index in range(36):
                    tracker.observe(demo_landmarks(ex,index,"auto"),640,640)
                self.assertEqual(tracker.counter.reps,3)

    def test_initial_target_does_not_count(self):
        c=RepCounter(EXERCISES["squat"])
        for v in [60,60,170,170,170]:c.update(v)
        self.assertEqual(c.reps,0)

    def test_glitch_rejected(self):
        c=RepCounter(EXERCISES["squat"])
        for v in [170,170,60,170,170]:c.update(v)
        self.assertEqual(c.reps,0)
        for v in [60,60,170,170]:c.update(v)
        self.assertEqual(c.reps,1)

    def test_lost_tracking_resets_cycle(self):
        c=RepCounter(EXERCISES["squat"])
        for v in [170,170,60,60,None,170,170]:c.update(v)
        self.assertEqual(c.reps,0)

    def test_visibility_and_side(self):
        tracker=PoseTracker("curl","right")
        self.assertFalse(tracker.observe(demo_landmarks("curl",0,"left"),640,640)["tracked"])
        self.assertTrue(tracker.observe(demo_landmarks("curl",0,"right"),640,640)["tracked"])
        self.assertFalse(tracker.observe(None,640,640)["tracked"])

class FrameTests(unittest.TestCase):
    @staticmethod
    def image_payload(size=(64,48),format="JPEG"):
        b=io.BytesIO()
        Image.new("RGB",size,"#334455").save(b,format=format)
        return base64.b64encode(b.getvalue()).decode()
    def test_valid_jpeg(self):
        self.assertEqual(decode_frame(self.image_payload()).size,(64,48))
    def test_bad_base64(self):
        with self.assertRaises(InvalidFrame):decode_frame("bad!")
    def test_large_dimensions(self):
        with self.assertRaises(InvalidFrame):decode_frame(self.image_payload((1100,1100),"PNG"))
    def test_unsupported_type(self):
        with self.assertRaises(InvalidFrame):decode_frame(self.image_payload(format="GIF"))

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"FORMCOACH_DB":str(Path(self.tmp.name)/"history.sqlite3"),"FORMCOACH_MODEL":str(Path(self.tmp.name)/"missing.task")})
        self.env.start()
        self.client=TestClient(app,headers={"X-FormCoach":"1"})
        self.client.__enter__()
        self.assertEqual(self.client.get("/").status_code,200)
    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.env.stop();self.tmp.cleanup()
    def start(self,mode="demo",exercise="squat",sets=1,reps=1,client=None):
        return (client or self.client).post("/api/workouts",json={"exercise":exercise,"mode":mode,"sets":sets,"reps":reps})
    def test_ui_and_security_headers(self):
        r=self.client.get("/")
        self.assertIn("FormCoach",r.text)
        self.assertIn("default-src 'self'",r.headers["content-security-policy"])
        self.assertEqual(self.client.get("/assets/app.js").status_code,200)
        self.assertEqual(len(self.client.get("/api/exercises").json()),5)
        self.assertEqual(self.client.get("/health").json(),{"status":"ok"})
    def test_invalid_plan(self):
        self.assertEqual(self.start(reps=0).status_code,422)
        self.assertEqual(self.start(exercise="unknown").status_code,422)
    def test_demo_auto_finish_and_save(self):
        for ex in EXERCISES:
            with self.subTest(exercise=ex):
                r=self.start(exercise=ex);self.assertEqual(r.status_code,201)
                ident=r.json()["id"]
                for _ in range(12):
                    result=self.client.post(f"/api/workouts/{ident}/demo-step")
                    self.assertEqual(result.status_code,200)
                    if result.json()["finished"]:break
                self.assertTrue(result.json()["completed"])
                self.assertEqual(result.json()["counted_reps"],1)
                self.assertEqual(len(self.client.get("/api/history").json()),list(EXERCISES).index(ex)+1)
                self.assertEqual(self.client.get("/api/history").json()[0]["mode"],"demo")
    def test_early_end_idempotency(self):
        ident=self.start(reps=4).json()["id"]
        self.assertEqual(self.start().status_code,409)
        self.assertEqual(self.client.get("/api/workouts/active").json()["id"],ident)
        first=self.client.post(f"/api/workouts/{ident}/end").json()
        again=self.client.post(f"/api/workouts/{ident}/end").json()
        self.assertEqual(first,again)
        self.assertFalse(first["completed"]);self.assertEqual(len(self.client.get("/api/history").json()),1)
        self.assertIsNone(self.client.get("/api/workouts/active").json())
    def test_owner_isolation(self):
        ident=self.start().json()["id"]
        with TestClient(app,headers={"X-FormCoach":"1"}) as other:
            other.get("/")
            self.assertEqual(other.post(f"/api/workouts/{ident}/end").status_code,404)
            self.assertEqual(other.get("/api/history").json(),[])
    def test_clear_history(self):
        ident=self.start().json()["id"]
        self.assertEqual(self.client.delete("/api/history").status_code,409)
        self.client.post(f"/api/workouts/{ident}/end")
        self.assertEqual(self.client.delete("/api/history").status_code,200)
        self.assertEqual(self.client.get("/api/history").json(),[])
    def test_missing_model(self):
        self.assertFalse(self.client.get("/api/status").json()["configured"])
        self.assertEqual(self.start(mode="camera").status_code,503)
    def test_camera_with_stub_not_real_inference(self):
        with patch("formcoach.main.model_status",return_value={"configured":True}),patch.object(PoseVision,"detect",side_effect=[demo_landmarks("curl",i,"auto") for i in range(12)]):
            ident=self.start(mode="camera",exercise="curl").json()["id"]
            self.assertEqual(self.client.post(f"/api/workouts/{ident}/frame",json={"data":"bad!"}).status_code,400)
            for _ in range(12):
                registry.get(registry._items[ident].owner,ident).last_frame=0
                r=self.client.post(f"/api/workouts/{ident}/frame",json={"data":FrameTests.image_payload()})
                self.assertEqual(r.status_code,200)
                if r.json()["finished"]:break
            self.assertTrue(r.json()["completed"])
            self.assertEqual(self.client.get("/api/history").json()[0]["mode"],"camera")
    def test_reject_wrong_mode(self):
        ident=self.start().json()["id"]
        self.assertEqual(self.client.post(f"/api/workouts/{ident}/frame",json={"data":FrameTests.image_payload()}).status_code,409)
    def test_missing_header_and_oversize(self):
        self.assertEqual(TestClient(app).post("/api/workouts",json={}).status_code,403)
        self.assertEqual(self.client.post("/api/workouts",content=b"a"*800001).status_code,413)

class OptionalModelTests(unittest.TestCase):
    @unittest.skipUnless(model_status()["configured"],"Optional MediaPipe/model not available; real inference unverified")
    def test_model_initialization_and_blank_frame(self):
        with tempfile.TemporaryDirectory():
            v=PoseVision()
            try:
                points=v.detect(Image.new("RGB",(320,240),"black"))
                self.assertTrue(points is None or len(points)==33)
            finally:v.close()

if __name__=="__main__":unittest.main()

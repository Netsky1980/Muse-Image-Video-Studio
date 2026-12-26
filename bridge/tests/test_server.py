import base64
import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer

from app import config
from app.server import Handler

class FakeMeta:
    def __init__(self,*a,**k): pass
    def upload_file(self,path): return 'file-test'
    def create_video(self,prompt,file_ids,duration=8,ratio='9:16',**kwargs): return {'id':'video-server-test','status':'queued'}

class ServerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); root=Path(self.temp.name).resolve()
        self.patches=[
            patch.object(config,'DATA_DIR',root),
            patch.object(config,'ASSET_DIR',root/'assets'/'images'),
            patch.object(config,'OUTPUT_DIR',root/'outputs'),
            patch.object(config,'JOBS_FILE',root/'jobs.json'),
            patch.object(config,'ASSETS_FILE',root/'assets.json'),
        ]
        for p in self.patches:p.start()
        config.ASSET_DIR.mkdir(parents=True,exist_ok=True);config.OUTPUT_DIR.mkdir(parents=True,exist_ok=True)
        self.httpd=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.thread=threading.Thread(target=self.httpd.serve_forever,daemon=True);self.thread.start()
        self.base=f'http://127.0.0.1:{self.httpd.server_port}'

    def tearDown(self):
        self.httpd.shutdown();self.httpd.server_close();self.thread.join(timeout=2)
        for p in reversed(self.patches):p.stop()
        self.temp.cleanup()

    def call(self,path,method='GET',body=None):
        data=None if body is None else json.dumps(body).encode()
        req=urllib.request.Request(self.base+path,data=data,method=method,headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=3) as r:return r.status,json.loads(r.read().decode())

    def test_health_endpoint(self):
        status,result=self.call('/api/health')
        self.assertEqual(status,200);self.assertEqual(result['version'],'1.7-B')

    def test_asset_upload_and_retrieve(self):
        status,asset=self.call('/api/assets','POST',{'name':'frame.png','mime_type':'image/png','data_base64':base64.b64encode(b'abc').decode()})
        self.assertEqual(status,201)
        req=urllib.request.Request(self.base+f"/api/assets/{asset['id']}/file")
        with urllib.request.urlopen(req) as r:self.assertEqual(r.read(),b'abc')

    def test_create_video_job_endpoint(self):
        status,asset=self.call('/api/assets','POST',{'name':'frame.png','mime_type':'image/png','data_base64':base64.b64encode(b'abc').decode()})
        with patch('app.pipeline.MetaMuseProvider',FakeMeta):
            status,job=self.call('/api/jobs','POST',{'provider':'meta','image_mode':'existing','image_asset_ids':[asset['id']],'video_prompt':'A woman walks','duration':8,'ratio':'9:16'})
        self.assertEqual(status,201);self.assertEqual(job['remote_task_id'],'video-server-test')

    def test_invalid_request_returns_400(self):
        try:
            self.call('/api/jobs','POST',{'provider':'meta','image_mode':'existing','image_asset_ids':[],'video_prompt':'','duration':8,'ratio':'9:16'})
        except Exception as exc:
            self.assertIn('400',str(exc))
        else:
            self.fail('Expected HTTP 400')

if __name__=='__main__':
    unittest.main()

import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import config
from app import pipeline, store

class FakeMeta:
    image_sizes = []
    def __init__(self, *a, **k): self.polls = 0
    def generate_image(self, prompt, size='720x1280', output_format='png', safety_identifier=None):
        FakeMeta.image_sizes.append(size)
        return b'generated-png-bytes'
    def upload_file(self, path): return 'file-' + path.stem
    def create_video(self, prompt, file_ids, duration=8, ratio='9:16', previous_video_id=None, **kwargs):
        self.last_prompt = prompt
        self.last_files = file_ids
        self.last_previous = previous_video_id
        return {'id': 'meta-video-001', 'status': 'queued', 'progress': 0}
    def get_video(self, video_id): return {'id': video_id, 'status': 'completed', 'progress': 100}
    def download_video(self, video_id, output_path):
        output_path.parent.mkdir(parents=True, exist_ok=True); output_path.write_bytes(b'fake-mp4'); return output_path

class FakeSeedance:
    def __init__(self, *a, **k): pass
    def create_video(self, prompt, image_paths, duration=8, ratio='9:16', previous_video_url=None):
        self.last_images = image_paths
        return {'id': 'seedance-task-001', 'status': 'queued'}
    def get_video(self, task_id): return {'id': task_id, 'status': 'completed', 'progress': 100, 'metadata': {'url': 'https://cdn.example/video.mp4'}}
    def download_video_url(self, url, output_path):
        output_path.parent.mkdir(parents=True, exist_ok=True); output_path.write_bytes(b'fake-mp4-seedance'); return output_path

class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.patches = [
            patch.object(config, 'DATA_DIR', self.root),
            patch.object(config, 'ASSET_DIR', self.root/'assets'/'images'),
            patch.object(config, 'OUTPUT_DIR', self.root/'outputs'),
            patch.object(config, 'JOBS_FILE', self.root/'jobs.json'),
            patch.object(config, 'ASSETS_FILE', self.root/'assets.json'),
        ]
        for p in self.patches: p.start()
        config.ASSET_DIR.mkdir(parents=True, exist_ok=True)
        config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        for p in reversed(self.patches): p.stop()
        self.temp.cleanup()

    def add_asset(self, name='ref.png'):
        return pipeline.save_uploaded_asset(name, 'image/png', base64.b64encode(b'img').decode())

    def test_rejects_duration_above_30(self):
        with self.assertRaises(pipeline.ValidationError):
            pipeline.create_video_job({'provider':'meta','image_mode':'existing','image_asset_ids':['x'],'video_prompt':'move','duration':31})

    def test_rejects_empty_prompt(self):
        with self.assertRaises(pipeline.ValidationError):
            pipeline.create_video_job({'provider':'meta','image_mode':'existing','image_asset_ids':['x'],'video_prompt':' '})

    def test_rejects_invalid_ratio(self):
        with self.assertRaises(pipeline.ValidationError):
            pipeline.create_video_job({'provider':'meta','image_mode':'existing','image_asset_ids':['x'],'video_prompt':'move','ratio':'2:1'})

    def test_existing_image_to_meta_video_and_poll_download(self):
        asset = self.add_asset()
        with patch.object(pipeline, 'MetaMuseProvider', FakeMeta):
            job = pipeline.create_video_job({'provider':'meta','image_mode':'existing','image_asset_ids':[asset['id']], 'video_prompt':'She walks forward','duration':8,'ratio':'9:16'})
            self.assertEqual(job['status'], 'queued')
            self.assertIn('@Image1', job['compiled_video_prompt'])
            done = pipeline.refresh_job(job['id'])
        self.assertEqual(done['status'], 'completed')
        self.assertTrue((self.root / done['video_path']).is_file())

    def test_generate_muse_image_first_then_meta_video(self):
        with patch.object(pipeline, 'MetaMuseProvider', FakeMeta):
            job = pipeline.create_video_job({'provider':'meta','image_mode':'generate','image_prompt':'A portrait opening frame','video_prompt':'She waves to camera','duration':8,'ratio':'9:16'})
        self.assertIsNotNone(job['generated_first_frame_asset_id'])
        self.assertEqual(job['status'], 'queued')
        asset = store.get_asset(job['generated_first_frame_asset_id'])
        self.assertEqual(asset['tags'][0], 'generated_first_frame')

    def test_seedance_video_adapter_polls_and_downloads(self):
        asset = self.add_asset()
        with patch.object(pipeline, 'SeedanceMuse2Provider', FakeSeedance):
            job = pipeline.create_video_job({'provider':'seedance','image_mode':'existing','image_asset_ids':[asset['id']], 'video_prompt':'She turns','duration':8,'ratio':'9:16'})
            self.assertEqual(job['status'], 'queued')
            done = pipeline.refresh_job(job['id'])
        self.assertEqual(done['status'], 'completed')
        self.assertEqual(done['video_url'], 'https://cdn.example/video.mp4')
        self.assertTrue((self.root / done['video_path']).exists())

    def test_meta_continuation_without_new_frame(self):
        with patch.object(pipeline, 'MetaMuseProvider', FakeMeta):
            job = pipeline.create_video_job({'provider':'meta','image_mode':'existing','image_asset_ids':[], 'previous_video_id':'video-prev', 'video_prompt':'The character walks out of the room','duration':8,'ratio':'9:16'})
        self.assertEqual(job['status'], 'queued')
        self.assertEqual(job['previous_video_id'], 'video-prev')

    def test_seedance_continuation_requires_public_url(self):
        with self.assertRaises(pipeline.ValidationError):
            pipeline.create_video_job({'provider':'seedance','image_mode':'existing','image_asset_ids':[], 'previous_video_id':'meta-video', 'video_prompt':'Continue','duration':8,'ratio':'9:16'})

    def test_generated_first_frame_matches_landscape_video_ratio(self):
        FakeMeta.image_sizes.clear()
        with patch.object(pipeline, 'MetaMuseProvider', FakeMeta):
            job = pipeline.create_video_job({'provider':'meta','image_mode':'generate','image_prompt':'landscape key frame','video_prompt':'Camera pans slowly','duration':8,'ratio':'16:9'})
        self.assertEqual(FakeMeta.image_sizes[-1], '1280x720')
        self.assertIsNotNone(job['generated_first_frame_asset_id'])

    def test_retry_reuses_generated_first_frame(self):
        class FailingMeta(FakeMeta):
            def get_video(self, video_id): return {'id':video_id,'status':'failed','error':{'message':'temporary provider failure'}}
        with patch.object(pipeline, 'MetaMuseProvider', FailingMeta):
            first = pipeline.create_video_job({'provider':'meta','image_mode':'generate','image_prompt':'stable first frame','video_prompt':'She turns','duration':8,'ratio':'9:16'})
            failed = pipeline.refresh_job(first['id'])
        self.assertEqual(failed['status'], 'failed')
        with patch.object(pipeline, 'MetaMuseProvider', FakeMeta):
            retried = pipeline.retry_video_job(first['id'])
        self.assertEqual(retried['retry_of'], first['id'])
        self.assertEqual(retried['image_mode'], 'existing')
        self.assertEqual(retried['image_asset_ids'][0], first['generated_first_frame_asset_id'])

    def test_batch_creates_two_shot_jobs(self):
        asset = self.add_asset()
        with patch.object(pipeline, 'MetaMuseProvider', FakeMeta):
            result = pipeline.create_batch({'provider':'meta','image_mode':'existing','image_asset_ids':[asset['id']], 'shots':[{'shot_id':'S1','video_prompt':'Shot one'},{'shot_id':'S2','video_prompt':'Shot two'}]})
        self.assertEqual(result['created'], 2)
        self.assertEqual(result['failed'], 0)
        self.assertEqual(len(store.list_jobs()), 2)

    def test_batch_rejects_more_than_20(self):
        with self.assertRaises(pipeline.ValidationError):
            pipeline.create_batch({'shots':[{}] * 21})

    def test_upload_rejects_invalid_mime(self):
        with self.assertRaises(pipeline.ValidationError):
            pipeline.save_uploaded_asset('x.exe','application/octet-stream','aGVsbG8=')

    def test_asset_id_and_file_path_are_safe(self):
        asset = self.add_asset('../../evil.png')
        self.assertNotIn('..', asset['name'])
        path = pipeline._asset_path(asset)
        self.assertTrue(path.is_relative_to(config.DATA_DIR.resolve()))

    def test_asset_path_rejects_absolute_path_outside_data_dir(self):
        asset = self.add_asset('frame.png')
        asset['path'] = str(self.root.parent / 'outside.png')
        with self.assertRaises(pipeline.ValidationError):
            pipeline._asset_path(asset)

    def test_asset_record_update_persists_meta_file_id(self):
        asset = self.add_asset()
        asset['meta_file_id'] = 'file-persisted'
        store.save_asset(asset)
        loaded = store.get_asset(asset['id'])
        self.assertEqual(loaded['meta_file_id'], 'file-persisted')

    def test_existing_job_reuses_uploaded_meta_file_id(self):
        asset = self.add_asset()
        asset['meta_file_id'] = 'file-already-uploaded'
        store.save_asset(asset)
        class NoUploadMeta(FakeMeta):
            def upload_file(self, path):
                raise AssertionError('should reuse stored file_id')
        with patch.object(pipeline, 'MetaMuseProvider', NoUploadMeta):
            job = pipeline.create_video_job({'provider':'meta','image_mode':'existing','image_asset_ids':[asset['id']], 'video_prompt':'She turns','duration':8,'ratio':'9:16'})
        self.assertEqual(job['status'], 'queued')

    def test_seedance_rejects_images_when_extending(self):
        asset = self.add_asset()
        with self.assertRaises(pipeline.ValidationError):
            pipeline.create_video_job({'provider':'seedance','image_mode':'existing','image_asset_ids':[asset['id']], 'previous_video_url':'https://cdn.example/prev.mp4', 'video_prompt':'Continue','duration':8,'ratio':'9:16'})

if __name__ == '__main__':
    unittest.main()

import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.http_client import ProviderError
from app.providers.meta import MetaMuseProvider
from app.providers.seedance import SeedanceMuse2Provider

class ProviderTests(unittest.TestCase):
    def test_meta_image_generation_returns_decoded_image(self):
        png = b'fake-png-bytes'
        payload = {'data': [{'b64_json': base64.b64encode(png).decode()}]}
        with patch('app.providers.meta.request_json', return_value=payload) as mocked:
            provider = MetaMuseProvider(api_key='test')
            result = provider.generate_image('opening frame', '720x1280', 'png')
        self.assertEqual(result, png)
        args = mocked.call_args.args
        self.assertEqual(args[0], 'POST')
        self.assertTrue(args[1].endswith('/images/generations'))
        self.assertEqual(mocked.call_args.args[3]['model'], 'muse-image-2.0')

    def test_meta_video_payload_maps_references_and_continuation(self):
        with patch('app.providers.meta.request_json', return_value={'id': 'video-1', 'status': 'queued'}) as mocked:
            provider = MetaMuseProvider(api_key='test')
            provider.create_video('Use @Image1', ['file-a'], duration=10, ratio='9:16', previous_video_id='video-prev')
        body = mocked.call_args.args[3]
        self.assertEqual(body['model'], 'muse-video-2.0')
        self.assertEqual(body['reference_images'], [{'file_id': 'file-a'}])
        self.assertEqual(body['previous_video'], {'video_id': 'video-prev'})
        self.assertEqual(body['resolution'], '720p')

    def test_meta_files_upload_returns_id(self):
        with tempfile.TemporaryDirectory() as d:
            image = Path(d) / 'frame.png'
            image.write_bytes(b'png')
            with patch('app.providers.meta.upload_multipart', return_value={'id': 'file-123'}) as mocked:
                result = MetaMuseProvider(api_key='test').upload_file(image)
        self.assertEqual(result, 'file-123')
        self.assertEqual(mocked.call_args.kwargs['extra_fields']['purpose'], 'user_data')
        self.assertEqual(mocked.call_args.kwargs['extra_fields']['expires_after[seconds]'], '2592000')

    def test_seedance_single_image_uses_frame_mode(self):
        with tempfile.TemporaryDirectory() as d:
            image = Path(d) / 'frame.png'
            image.write_bytes(b'fake image')
            with patch('app.providers.seedance.request_json', return_value={'id': 'task-1', 'status': 'queued'}) as mocked:
                provider = SeedanceMuse2Provider(api_key='test')
                provider.create_video('Animate @Image1', [image], duration=8, ratio='9:16')
            body = mocked.call_args.args[3]
        self.assertEqual(body['model'], 'zhenzhen-video-muse2')
        self.assertEqual(body['generation_type'], 'frame')
        self.assertTrue(body['images'][0].startswith('data:image/png;base64,'))
        self.assertEqual(body['aspect_ratio'], '9:16')

    def test_seedance_multiple_images_uses_reference_mode(self):
        with tempfile.TemporaryDirectory() as d:
            files=[]
            for i in range(2):
                p=Path(d)/f'{i}.png';p.write_bytes(b'x');files.append(p)
            with patch('app.providers.seedance.request_json', return_value={'id': 'task-2'}) as mocked:
                SeedanceMuse2Provider(api_key='test').create_video('Use refs', files)
            self.assertEqual(mocked.call_args.args[3]['generation_type'], 'reference')
            self.assertEqual(len(mocked.call_args.args[3]['images']), 2)

    def test_seedance_extend_mode_uses_video_url(self):
        with patch('app.providers.seedance.request_json', return_value={'id': 'task-3'}) as mocked:
            SeedanceMuse2Provider(api_key='test').create_video('Continue previous video', [], previous_video_url='https://example.com/a.mp4')
        body = mocked.call_args.args[3]
        self.assertEqual(body['generation_type'], 'extend')
        self.assertEqual(body['metadata']['video_url'], ['https://example.com/a.mp4'])

    def test_seedance_rejects_over_11_mib(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'large.png'
            with p.open('wb') as f:
                f.truncate(11 * 1024 * 1024 + 1)
            with self.assertRaises(ProviderError):
                SeedanceMuse2Provider(api_key='test').create_video('Too large', [p])

    def test_download_video_url_rejects_non_https(self):
        with tempfile.TemporaryDirectory() as d:
            provider = SeedanceMuse2Provider(api_key='test')
            for url in ('file:///etc/passwd', 'http://127.0.0.1:8765/secret'):
                with self.assertRaises(ProviderError):
                    provider.download_video_url(url, Path(d) / 'out.mp4')

    def test_missing_provider_key_is_rejected(self):
        with patch('app.providers.meta.config.META_API_KEY', ''):
            with self.assertRaises(ProviderError):
                MetaMuseProvider(api_key='')
        with patch('app.providers.seedance.config.SEEDANCE_API_KEY', ''):
            with self.assertRaises(ProviderError):
                SeedanceMuse2Provider(api_key='')

if __name__ == '__main__':
    unittest.main()

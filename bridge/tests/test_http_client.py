import unittest
from unittest.mock import patch

from app.http_client import ProviderError, request_bytes


class FakeResponse:
    def __init__(self, chunks, content_length=None):
        self.chunks = list(chunks)
        self.headers = {'Content-Length': str(content_length)} if content_length is not None else {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.chunks.pop(0) if self.chunks else b''


class HttpClientTests(unittest.TestCase):
    def test_request_bytes_streams_within_limit(self):
        with patch('app.http_client.urllib.request.urlopen', return_value=FakeResponse([b'abc', b'def'])):
            self.assertEqual(request_bytes('GET', 'https://cdn.example/a.mp4', {}, max_bytes=6), b'abcdef')

    def test_request_bytes_rejects_declared_oversize(self):
        with patch('app.http_client.urllib.request.urlopen', return_value=FakeResponse([], content_length=2048)):
            with self.assertRaises(ProviderError):
                request_bytes('GET', 'https://cdn.example/a.mp4', {}, max_bytes=1024)

    def test_request_bytes_rejects_streamed_oversize(self):
        with patch('app.http_client.urllib.request.urlopen', return_value=FakeResponse([b'x' * 600, b'y' * 600])):
            with self.assertRaises(ProviderError):
                request_bytes('GET', 'https://cdn.example/a.mp4', {}, max_bytes=1024)


if __name__ == '__main__':
    unittest.main()

import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import os, tempfile
from PIL import Image as PILImage

from server.video_jobs import render_page_video

class TestRenderPageVideo(unittest.TestCase):
    @patch('server.video_jobs.subprocess')
    def test_static_page_positions_text(self, mock_subproc):
        def fake_run(cmd, stdout=None, stderr=None):
            # create the output file specified at end of command
            out_path = Path(cmd[-1])
            out_path.touch()
            return MagicMock(returncode=0, stdout=b'')

        mock_subproc.run.side_effect = fake_run
        with tempfile.TemporaryDirectory() as tmpdir:
            img_path = Path(tmpdir) / 'img.png'
            PILImage.new('RGB', (100,100), color='white').save(img_path)
            out_path = Path(tmpdir) / 'out.mp4'
            ass_path = render_page_video(
                img_path,
                'hello',
                out_path,
                1.0,
                scroll=False,
            )
            text = ass_path.read_text(encoding='utf-8')
            self.assertIn("\\pos(", text)
            self.assertNotIn("\\move(", text)


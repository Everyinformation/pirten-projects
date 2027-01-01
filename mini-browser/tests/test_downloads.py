import tempfile, unittest
from pathlib import Path
from minibrowser.downloads import DownloadManager, sanitize_filename, collision_free_path
class DownloadTests(unittest.TestCase):
    def test_names_and_collision(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.txt'; p.write_text('x'); self.assertEqual(collision_free_path(d,'a.txt').name,'a (1).txt'); self.assertNotIn('..',sanitize_filename('../x'))
    def test_resume_progress_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            m=DownloadManager(d); t=m.new_task('https://e/x','x.bin'); Path(t.path).write_bytes(b'old')
            seen=[]; result=m.start(t,lambda url,offset: (seen.append(offset) or [b'new']),on_progress=lambda x: seen.append(x.received)); self.assertEqual(result.status,'complete'); self.assertEqual(Path(t.path).read_bytes(),b'oldnew'); self.assertEqual(seen,[3,6])
            t2=m.new_task('https://e/y','y'); self.assertEqual(m.start(t2,lambda u,o:[b'a',b'b'],cancel=lambda:True).status,'cancelled')
if __name__=='__main__': unittest.main()

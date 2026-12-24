import unittest
from unittest.mock import patch
import importlib.util
from pathlib import Path
import torch

spec = importlib.util.spec_from_file_location("h3", Path(__file__).resolve().parents[1] / "nodes.py")
h3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h3)

class VideoTests(unittest.TestCase):
    def test_frames(self):
        schema = h3.Qwen36MultiImageH3ChinesePrompt.INPUT_TYPES()["optional"]
        for n in range(1,4):
            self.assertEqual(schema[f"Video {n}"][0],"IMAGE")
            self.assertEqual(schema[f"Video Audio {n}"][0],"AUDIO")
        clip = torch.arange(100).view(100,1,1,1).expand(-1,8,8,3)
        videos, audio = h3._h3_video_refs({"Video 1":clip, "Video 3":clip, "Video Audio 3":"track","Audio 1":"other"},2)
        self.assertEqual(audio,["track","other"])
        self.assertEqual(videos[0][0][:,0,0,0].tolist(),[0,12,24,36,48])
        self.assertEqual([v[1] for v in videos],[None,1])
        with self.assertRaises(ValueError):
            h3._h3_video_refs({"Video 1":clip[:4]},2)
        with self.assertRaises(ValueError):
            h3._h3_video_refs({"Video Audio 1":"track"},2)
        self.assertNotEqual(h3._VisionRuntime._signature("a","b",-1,8192,False),h3._VisionRuntime._signature("a","b",-1,8192,False,True))

    def test_video_only(self):
        node = h3.Qwen36MultiImageH3ChinesePrompt()
        for mode in ("Auto Detect","Multi-Reference"):
            with patch.object(h3._VisionRuntime,"load") as load, patch.object(h3,"_stream_completion",side_effect=RuntimeError("captured")) as call:
                with self.assertRaisesRegex(RuntimeError,"captured"):
                    node.生成(**{"Generation Type":mode,"Video 1":torch.rand(48,8,8,3),"Video Audio 1":{}})
                self.assertTrue(load.call_args.kwargs["video_frames"])
                parts=call.call_args.kwargs["messages"][-1]["content"]
                self.assertEqual(sum(p["type"]=="image_url" for p in parts),4)
                self.assertIn("<Audio 1>",str(parts))
                self.assertIn("<Video 1>",str(parts))
                self.assertNotIn("指定生成类型：Text-to-Video",str(parts))

if __name__=="__main__":
    unittest.main()

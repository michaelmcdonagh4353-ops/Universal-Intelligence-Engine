import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/universal-intelligence-engine/scripts"))
import gameport as g


class GamePort(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.p=self.root/"sample"
        self.out=self.root/"result"

    def run_tool(self,name,data):
        if self.out.exists():self.out.unlink()
        self.p.write_bytes(data if isinstance(data,bytes) else json.dumps(data).encode())
        return g.TOOLS[name](self.p,self.out)

    def test_inventory(self):
        self.assertEqual(len(g.TOOLS),21)
        with zipfile.ZipFile(self.p,"w") as z:z.writestr("lib/arm64-v8a/libunity.so",b"")
        self.assertIn("Unity",g.EngineDetect(self.p,None)["matches"])
        self.assertIn("sha256",g.BinaryAnalyzer(self.p,None)["source"])
        self.assertEqual(self.run_tool("DependencyMapper",{"name":"demo","dependencies":{"ui":"1.0"}})[0]["to"],"ui")
        self.assertEqual(self.run_tool("TypeRecovery",[{"x":1},{}])["x"]["missing"],1)

    def test_split_engine_markers(self):
        with zipfile.ZipFile(self.p, "w") as z:
            z.writestr("assets/bin/Data/data.unity3d", b"")
        result = g.EngineDetect(self.p, None)
        self.assertIn("Unity", result["matches"])
        self.assertEqual(result["backend_markers"], [])
        with zipfile.ZipFile(self.p, "w") as z:
            z.writestr("lib/arm64-v8a/libunity.so", b"")
            z.writestr("lib/arm64-v8a/libil2cpp.so", b"")
        self.assertEqual(g.EngineDetect(self.p, None)["backend_markers"], ["IL2CPP"])

    def test_scene_trs(self):
        self.run_tool("SceneRebuilder", {"nodes": [
            {"name": "root", "translation": [1, 2, 3], "rotation": [0, 0, 0, 2], "scale": [2, 3, 4]},
            {"name": "child", "parent": 0}]})
        nodes = json.loads(self.out.read_text())["nodes"]
        self.assertEqual(nodes[0]["rotation"], [0, 0, 0, 1])
        self.assertEqual(nodes[0]["scale"], [2, 3, 4])
        self.assertEqual(nodes[0]["translation"], [1, 2, 3])
        self.assertEqual(nodes[0]["children"], [1])
        with self.assertRaises(ValueError):
            self.run_tool("SceneRebuilder", {"nodes": [{"name": "bad", "rotation": [0, 0, 0, 0]}]})

    def test_automatic_reconstruction(self):
        import game_reconstruct as r
        self.assertTrue(r.self_test()["passed"])
        self.p.write_text(json.dumps(r.EXAMPLE))
        result = g.AutomaticGameReconstruction(self.p, self.out)
        self.assertEqual(result["blocks"], 1)
        self.assertFalse(result["compiled"])
        self.assertFalse(result["source_equivalence_verified"])
        self.assertTrue((self.out / "Cargo.toml").is_file())

    def test_programs(self):
        code=bytes.fromhex("410241036a0b")
        self.assertEqual(self.run_tool("AssemblyAnalyzer",code)[2]["instruction"],"i32.add")
        self.assertIn("wrap_i32(2 + 3)",self.run_tool("DecompilerEngine",code)["pseudocode"])
        with self.assertRaises(ValueError):self.run_tool("DecompilerEngine",b"\xff")
        self.run_tool("SourceReconstructor",b"x=2+3")
        self.assertEqual(self.out.read_text().strip(),"x = 2 + 3")
        self.run_tool("RustTranslator",b"2*3")
        self.assertIn("wrapping_mul",self.out.read_text())
        with self.assertRaises(ValueError):self.run_tool("RustTranslator",b"run()")

    def test_assets(self):
        self.run_tool("AssetImporter",b"hello")
        self.assertEqual(self.out.read_bytes(),b"hello")
        with self.assertRaises(FileExistsError):g.AssetImporter(self.p,self.out)
        self.run_tool("ModelConverter",b"v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n")
        self.assertTrue(self.out.read_text().endswith("3 0 1 2\n"))
        self.run_tool("AnimationConverter",{"gltf":{"asset":{"version":"2.0"},"nodes":[{"name":"Hip"}],"skins":[{"joints":[0]}],"animations":[{"channels":[{"target":{"node":0}}]}]},"rename":{"Hip":"Pelvis"}})
        self.assertEqual(json.loads(self.out.read_text())["nodes"][0]["name"],"Pelvis")
        self.run_tool("ShaderTranslator",b"vec4(1, 0.2, 0, 1)")
        self.assertIn("@fragment",self.out.read_text())
        self.run_tool("SceneRebuilder",{"nodes":[{"name":"root"},{"name":"hand","parent":0}]})
        self.assertEqual(json.loads(self.out.read_text())["nodes"][0]["children"],[1])
        box=self.run_tool("PhysicsTranslator",{"boxes":[{"size_cm":[100,50,25],"center_cm":[0,0,0]}]})
        self.assertEqual(box[0]["size_m"],[1,.5,.25])

    def test_image(self):
        from PIL import Image
        Image.new("RGB",(4,3),(10,20,30)).save(self.p,"PNG")
        g.TextureConverter(self.p,self.out)
        with Image.open(self.out) as img:self.assertEqual(img.getpixel((0,0)),(10,20,30,255))

    def test_gameplay(self):
        self.assertEqual(self.run_tool("GameplayMapper",["run","stop","run","stop"])[0]["count"],2)
        self.run_tool("UIRebuilder",{"widgets":[{"kind":"button","text":"<play>"}]})
        self.assertIn("&lt;play&gt;",self.out.read_text())
        self.assertEqual(self.run_tool("BehaviourValidator",{"reference":[1,2],"ported":[1]})["first_difference"],1)
        self.assertEqual(self.run_tool("ReconstructionVerifier",{"reference":{"a":"a"*64},"ported":{}})["missing"],["a"])

    def test_build_dispatch(self):
        p=self.root/"Cargo.toml"
        p.touch()
        with patch("gameport.shutil.which",return_value="cargo"), patch("gameport.subprocess.run") as run:
            g.AndroidBuilder(p,None)
            self.assertEqual(run.call_args.args[0],["cargo","apk","build","--release"])
            self.assertEqual(run.call_args.kwargs["cwd"],p.parent.resolve())


if __name__=="__main__":unittest.main()

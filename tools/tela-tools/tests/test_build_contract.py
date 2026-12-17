import sys,unittest,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent.parent))
from build_contract import *
class ContractTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  p=Path(self.t.name);self.stage=p/"native-verify-test";self.pkg=p/"pkg";self.rt=p/"runtime";self.deps=p/"deps"
  self.stage.mkdir();self.pkg.mkdir();self.rt.mkdir();self.deps.mkdir()
  for k in ("gpu","pipeline"):(p/k).touch()
  self.gpu=p/"gpu";self.pipe=p/"pipeline"
  def put(p,b=b"x"):
   p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
  put(self.stage/"tela/code.cu");put(self.pkg/"tela/source-tree.json",json.dumps({"patched":tree(self.stage/"tela")}).encode())
  put(self.pkg/"source-reference.json",json.dumps({"tela":{"commit":"a"*40,"source_tree_manifest_sha256":sha(self.pkg/"tela/source-tree.json")}}).encode())
  for n,k in (("configure-template.json","tela/configure-template.json"),):
   put(self.stage/n);put(self.pkg/k)
  for k in ("cuda13/toolkit/bin/nvcc","toolchains/gcc13/usr/bin/aarch64-linux-gnu-g++-13","toolchains/gcc13/usr/bin/aarch64-linux-gnu-gcc-13","toolchains/gcc13/g++-thor","cuda13/cublas/lib/libcublas.so.13","cuda13/cublas/lib/libcublasLt.so.13","cuda13/rt/lib/libcudart.so.13","cuda13/compat/libcuda.so.1","cudnn/lib/libcudnn.so.9"):put(self.rt/k)
  for k in ("cmake/data/bin/cmake","ninja-1.15.0.data/scripts/ninja","cudnn-frontend/include/cudnn_frontend.h"):put(self.deps/k)
  for k in ("build_components.py","build_contract.py"):put(self.pkg/k)
 def snap(self):return snapshot(self.pkg,self.stage,"tela",self.rt,self.deps,23040,None,self.gpu,self.pipe)
 def receipt(self,**kwargs):
  d={"contract_sha256":write_contract(self.stage,self.snap()),**kwargs}
  (self.stage/"full-validation.json").write_text(json.dumps(d));return d
 def test_verified_resume(self):
  d=self.receipt(error="deadline");self.assertEqual(verify_resume(self.stage,self.snap()),d["contract_sha256"])
 def test_legacy_rejected(self):
  with self.assertRaises(ValueError):verify_resume(self.stage,self.snap())
 def test_changed_source_rejected(self):
  self.receipt(error="deadline");(self.stage/"tela/code.cu").write_bytes(b"changed")
  with self.assertRaises(ValueError):self.snap()
 def test_changed_tool_rejected(self):
  self.receipt(error="deadline");(self.rt/"cuda13/toolkit/bin/nvcc").write_bytes(b"changed")
  with self.assertRaises(ValueError):verify_resume(self.stage,self.snap())
 def test_changed_c_compiler_rejected(self):
  self.receipt(error="deadline");(self.rt/"toolchains/gcc13/usr/bin/aarch64-linux-gnu-gcc-13").write_bytes(b"changed")
  with self.assertRaises(ValueError):verify_resume(self.stage,self.snap())
 def test_external_adapter_binding(self):
  a=self.pkg/"tela/adapter";a.mkdir();(a/"integration.cmake").write_bytes(b"original")
  import shutil
  shutil.copytree(a,self.stage/"tela-adapter")
  (self.pkg/"tela/adapter-manifest.json").write_text(json.dumps(tree(a)))
  self.assertIn("adapter_manifest_sha256",self.snap()["sources"]["tela"])
  (self.stage/"tela-adapter/integration.cmake").write_bytes(b"changed")
  with self.assertRaises(ValueError):self.snap()
 def test_changed_template_rejected(self):
  self.receipt(error="deadline");(self.stage/"configure-template.json").write_bytes(b"changed")
  with self.assertRaises(ValueError):self.snap()
 def test_completed_not_resumed(self):
  self.receipt(full_build=True)
  with self.assertRaises(ValueError):verify_resume(self.stage,self.snap())
 def test_assembly_binding(self):
  d=self.receipt(full_build=True);self.assertEqual(verify_assembly(self.pkg,self.stage,"tela",self.rt,self.deps,d)["component"],"tela")
  d["contract_sha256"]="bad"
  with self.assertRaises(ValueError):verify_assembly(self.pkg,self.stage,"tela",self.rt,self.deps,d)
 def test_unrelated_component_rejected(self):
  d=self.receipt(full_build=True)
  with self.assertRaises(ValueError):verify_assembly(self.pkg,self.stage,"pico",self.rt,self.deps,d)
 def test_frontend_change_rejected(self):
  self.receipt(error="deadline");(self.deps/"cudnn-frontend/include/cudnn_frontend.h").write_bytes(b"changed")
  with self.assertRaises(ValueError):verify_resume(self.stage,self.snap())
 def test_fresh_program_permissions(self):
  p=self.stage/"program";p.mkdir();f=p/"app.py";f.write_text("pass")
  normalize_program(p)
  if os.name=="posix":self.assertEqual(f.stat().st_mode&0o777,0o644)
if __name__=="__main__":unittest.main()

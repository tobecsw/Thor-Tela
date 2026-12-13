import json,hashlib,os,shutil,subprocess as sp,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
def sha(b):return hashlib.sha256(b).hexdigest()
def tree(p):return {q.relative_to(p).as_posix():sha(q.read_bytes()) for q in p.rglob('*') if q.is_file() and '.git' not in q.parts}
def dump(p,v):p.write_text(json.dumps(v,indent=2),encoding='utf8')
class RefreshTests(unittest.TestCase):
 def test_independent_forward_replay(self):
  git=os.environ.get('THOR_TEST_GIT') or shutil.which('git')
  if not git:self.skipTest('Git required')
  def run(p,*args):
   return sp.check_output([git,'-C',str(p),'-c','core.autocrlf=false','-c','user.name=Fixture','-c','user.email=fixture@localhost',*args],stderr=sp.STDOUT,timeout=90)
  with tempfile.TemporaryDirectory() as td:
   d=Path(td);up=d/'upstream';up.mkdir();run(up,'init','-q')
   (up/'LICENSE').write_bytes(b'Fixture license\n');(up/'engine.txt').write_bytes(b'line one\nline two\nline three\n')
   run(up,'add','-A');run(up,'commit','-qm','base');base=run(up,'rev-parse','HEAD').decode().strip();orig=tree(up)
   (up/'engine.txt').write_bytes(b'local adaptation\nline two\nline three\n');run(up,'add','-A')
   patch=run(up,'diff','--cached','--binary','--full-index','HEAD');patched=tree(up)
   run(up,'reset','--hard','HEAD');(up/'upstream-new.txt').write_bytes(b'new upstream file\n');run(up,'add','-A');run(up,'commit','-qm','upstream update');target=run(up,'rev-parse','HEAD').decode().strip()
   source=d/'tela-repo';shutil.copytree(ROOT,source,ignore=shutil.ignore_patterns('.git','__pycache__'))
   f=d/'foundation';(f/'foundation').mkdir(parents=True);(f/'foundation/resource_pool.py').write_text('pass\n')
   h=f/'include/kernels/linear/thor_foundation_algo.hpp';h.parent.mkdir(parents=True);h.write_text('// common\n')
   t=source/'tela';(t/'thor.patch').write_bytes(patch);dump(t/'source-tree.json',{'upstream':orig,'patched':patched})
   dump(t/'source-reference.json',{'tela':{'commit':base,'source_tree_manifest_sha256':sha((t/'source-tree.json').read_bytes()),'patch_sha256':sha(patch),'license_sha256':orig['LICENSE']}})
   out=d/'candidate'
   proc=sp.run([sys.executable,'-B',str(source/'refresh_tela.py'),'--foundation',str(f),'--repo',str(up),'--commit',target,'--output',str(out),'--git',git],capture_output=True,text=True,timeout=180)
   self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
   self.assertEqual(json.loads((out/'tela/source-reference.json').read_bytes())['tela']['commit'],target)
   m=json.loads((out/'tela/source-tree.json').read_bytes())
   self.assertIn('upstream-new.txt',m['patched']);self.assertEqual(m['patched']['engine.txt'],patched['engine.txt'])
   self.assertTrue(json.loads((out/'refresh-receipt.json').read_bytes())['source_replay'])
   self.assertFalse((out/'pico').exists());self.assertFalse((out/'studio').exists())
   self.assertFalse((out/'tela/adapter/kernels/linear/thor_foundation_algo.hpp').exists())
   self.assertEqual(json.loads((source/'tela/source-reference.json').read_bytes())['tela']['commit'],base)
   pkg=d/'independent-package';stage=d/'native-verify-fixture'
   proc=sp.run([sys.executable,'-B',str(out/'prepare_build_workspace.py'),'--foundation',str(f),'--output',str(pkg),'--repo',str(up),'--stage',str(stage),'--git',git],capture_output=True,text=True,timeout=120)
   self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
   self.assertEqual(tree(stage/'tela'),m['patched'])
   self.assertEqual(tree(stage/'tela-adapter'),json.loads((pkg/'tela/adapter-manifest.json').read_bytes()))
   self.assertFalse((stage/'makefile.sha256').exists())
if __name__=='__main__':unittest.main()

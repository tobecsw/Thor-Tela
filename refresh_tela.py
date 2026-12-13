#!/usr/bin/env python3
from pathlib import Path
import argparse,json,shutil,subprocess as sp,sys,tempfile
def main():
 p=argparse.ArgumentParser()
 p.add_argument('--foundation',type=Path,required=True);p.add_argument('--repo',type=Path,required=True)
 p.add_argument('--commit',required=True);p.add_argument('--output',type=Path,required=True)
 p.add_argument('--git',default='git');p.add_argument('--review',type=Path)
 a=p.parse_args();root=Path(__file__).resolve().parent;out=a.output.resolve()
 if out.exists() or out.is_relative_to(root):raise ValueError('Fresh external output required')
 with tempfile.TemporaryDirectory(prefix='thor-refresh-') as td:
  scratch=Path(td)/'package';candidate=Path(td)/'candidate'
  sp.run([sys.executable,'-B',str(root/'prepare_build_workspace.py'),'--foundation',str(a.foundation.resolve()),'--output',str(scratch)],check=True)
  cmd=[sys.executable,'-B',str(scratch/'refresh_upstream.py'),'tela','--repo',str(a.repo.resolve()),'--commit',a.commit,'--output',str(candidate),'--git',a.git]
  if a.review:cmd+=['--review',str(a.review.resolve())]
  proc=sp.run(cmd)
  if proc.returncode:
   conflicts=candidate.with_name(candidate.name+'.conflicts')
   if conflicts.is_dir():shutil.copytree(conflicts,out.with_name(out.name+'.conflicts'))
   return proc.returncode
  shutil.copytree(root,out,ignore=shutil.ignore_patterns('.git','__pycache__'))
  for name in ('source-tree.json','thor.patch'):
   src=candidate/'tela'/name;dst=out/'tela'/name
   if src.exists():shutil.copy2(src,dst)
   elif dst.exists():dst.unlink()
  shutil.copy2(candidate/'source-reference.json',out/'tela/source-reference.json')
  shutil.copy2(candidate/'refresh-receipt.json',out/'refresh-receipt.json')
  print(json.dumps({'candidate':str(out),'source_replay':True,'runtime_validation_pending':True}))
 return 0
if __name__=='__main__':raise SystemExit(main())

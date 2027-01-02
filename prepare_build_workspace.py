#!/usr/bin/env python3
from pathlib import Path
import argparse,json,shutil,hashlib,subprocess as sp,sys
def tree(r):return {p.relative_to(r).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in r.rglob('*') if p.is_file()}
def main():
 p=argparse.ArgumentParser()
 p.add_argument('--foundation',required=True,type=Path)
 p.add_argument('--output',required=True,type=Path)
 p.add_argument('--repo',type=Path,help='Optional local official Tela Git checkout')
 p.add_argument('--stage',type=Path,help='Optional fresh native-verify-* stage; requires --repo')
 p.add_argument('--git',default='git')
 p.add_argument('--stack',choices=['v0.6.3-r6','v0.6.4-r4'],default='v0.6.3-r6',help='Pinned source stack; legacy default preserved for existing installations')
 a=p.parse_args();f=a.foundation.resolve();o=a.output.resolve();r=Path(__file__).resolve().parent
 if bool(a.repo)!=bool(a.stage):p.error('--repo and --stage must be supplied together')
 stage=a.stage.resolve() if a.stage else None
 if stage and (stage.exists() or not stage.name.startswith('native-verify-') or any(stage.is_relative_to(x) or x.is_relative_to(stage) for x in (r,f,o,a.repo.resolve()))):raise ValueError('Use a fresh independent native-verify-* stage')
 if o.exists() or any(o.is_relative_to(x) for x in (r,f)):raise ValueError('Use a fresh scratch directory outside either repository')
 header='kernels/linear/thor_foundation_algo.hpp'
 assert (f/'foundation/resource_pool.py').is_file() and (f/'include'/header).is_file()
 o.mkdir(parents=True)
 stack=r/'tela'/'stacks'/a.stack if a.stack!='v0.6.3-r6' else r/'tela'
 shutil.copytree(r/'tela',o/'tela',ignore=shutil.ignore_patterns('stacks'))
 if stack!=r/'tela':
  for n in ('source-reference.json','source-tree.json','thor.patch','patch-stack.json'):
   shutil.copy2(stack/n,o/'tela'/n)
 shutil.copytree(f/'foundation',o/'foundation')
 for n in ('build_components.py','build_contract.py','prepare_sources.py','refresh_upstream.py'):
  shutil.copy2(r/'tools/tela-tools'/n,o/n)
 shutil.copy2(stack/'source-reference.json',o/'source-reference.json')
 dest=o/'tela/adapter'/header;dest.parent.mkdir(parents=True,exist_ok=True)
 shutil.copy2(f/'include'/header,dest)
 adapter_tree=tree(o/'tela/adapter')
 if a.stack!='v0.6.3-r6':
  pin=json.loads((stack/'patch-stack.json').read_bytes())
  if adapter_tree!=pin['adapter_files_sha256'] or hashlib.sha256((o/'tela/configure-template.json').read_bytes()).hexdigest()!=pin['configure_template_sha256']:
   raise RuntimeError('Pinned source-stack adapter or Foundation header differs; use the documented exact dependency versions')
 (o/'tela/adapter-manifest.json').write_text(json.dumps(adapter_tree,indent=2))
 (o/'tela/source-reference.json').unlink()
 if stage:
  stage.mkdir(parents=True)
  try:
   sp.run([sys.executable,'-B',str(o/'prepare_sources.py'),'tela','--repo',str(a.repo.resolve()),'--output',str(stage/'tela'),'--git',a.git],check=True)
   shutil.copytree(o/'tela/adapter',stage/'tela-adapter')
   shutil.copy2(o/'tela/configure-template.json',stage/'configure-template.json')
  except BaseException:
   shutil.rmtree(stage);raise
  print('Prepared Tela-only build stage:',stage)
 print('Tela-only scratch workspace:',o)
if __name__=='__main__':main()

#!/usr/bin/env python3
from pathlib import Path
import argparse,json,shutil,hashlib
def tree(r):return {p.relative_to(r).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in r.rglob('*') if p.is_file()}
def main():
 p=argparse.ArgumentParser()
 p.add_argument('--foundation',required=True,type=Path)
 p.add_argument('--output',required=True,type=Path)
 a=p.parse_args();f=a.foundation.resolve();o=a.output.resolve();r=Path(__file__).resolve().parent
 if o.exists() or any(o.is_relative_to(x) for x in (r,f)):raise ValueError('Use a fresh scratch directory outside either repository')
 header='kernels/linear/thor_foundation_algo.hpp'
 assert (f/'foundation/resource_pool.py').is_file() and (f/'include'/header).is_file()
 o.mkdir(parents=True)
 shutil.copytree(r/'tela',o/'tela')
 shutil.copytree(f/'foundation',o/'foundation')
 shutil.copy2(r/'tela/configure-template.json',o/'foundation/configure-template.json')
 shutil.copy2(r/'tools/legacy-build/pico-makefile.sha256',o/'foundation/pico-makefile.sha256')
 for n in ('build_components.py','build_contract.py','prepare_sources.py','refresh_upstream.py'):
  shutil.copy2(r/'tools/legacy-build'/n,o/n)
 shutil.copy2(r/'tela/source-reference.json',o/'upstream-lock.json')
 dest=o/'tela/adapter'/header;dest.parent.mkdir(parents=True,exist_ok=True)
 shutil.copy2(f/'include'/header,dest)
 (o/'tela/adapter-manifest.json').write_text(json.dumps(tree(o/'tela/adapter'),indent=2))
 (o/'tela/source-reference.json').unlink()
 print('Tela-only scratch workspace:',o)
if __name__=='__main__':main()

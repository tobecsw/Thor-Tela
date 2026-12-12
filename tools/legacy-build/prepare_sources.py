#!/usr/bin/env python3
"""Prepare pinned upstream source from a local Git object database; verify exact bytes."""
from pathlib import Path
import argparse,hashlib,json,subprocess as sp,tarfile,io,shutil
R=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def tree(root):return {x.relative_to(root).as_posix():sha(x.read_bytes()) for x in root.rglob('*') if x.is_file()}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("component",choices=["pico","tela","studio"])
 p.add_argument("--repo",type=Path,required=True)
 p.add_argument("--output",type=Path,required=True)
 p.add_argument("--git",default="git")
 a=p.parse_args()
 l=json.loads((R/"upstream-lock.json").read_bytes())[a.component]
 root=R/a.component;raw=(root/"source-tree.json").read_bytes()
 if sha(raw)!=l["source_tree_manifest_sha256"]:raise RuntimeError("Tree manifest mismatch")
 expected=json.loads(raw)
 if a.output.exists():raise FileExistsError(a.output)
 tmp=a.output.with_name(a.output.name+".staging");tmp.mkdir(parents=True,exist_ok=False)
 try:
  data=sp.check_output([a.git,"-c","core.autocrlf=false","-c","core.eol=lf","-C",str(a.repo.resolve()),"archive","--format=tar",l["commit"]],timeout=120)
  with tarfile.open(fileobj=io.BytesIO(data)) as t:
   if any(not (m.isdir() or m.isfile()) for m in t.getmembers()):raise RuntimeError("Unexpected archive member")
   t.extractall(tmp,filter="data")
  if tree(tmp)!=expected["upstream"]:raise RuntimeError("Upstream bytes differ")
  if l["patch_sha256"]:
   f=root/"thor.patch"
   if sha(f.read_bytes())!=l["patch_sha256"]:raise RuntimeError("Patch hash mismatch")
   sp.run([a.git,"-c","core.autocrlf=false","-c","core.eol=lf","apply","--check",str(f)],cwd=tmp,check=True,timeout=60)
   sp.run([a.git,"-c","core.autocrlf=false","-c","core.eol=lf","apply",str(f)],cwd=tmp,check=True,timeout=60)
  if tree(tmp)!=expected["patched"]:raise RuntimeError("Patched bytes differ")
  tmp.rename(a.output);print(json.dumps({"component":a.component,"commit":l["commit"],"prepared":True}))
 except BaseException:
  shutil.rmtree(tmp);raise
if __name__=="__main__":main()

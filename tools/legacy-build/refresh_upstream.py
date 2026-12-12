#!/usr/bin/env python3
"""Refresh one pinned component; three-way rebase, exact replay, no production promotion."""
from pathlib import Path,PurePosixPath
import argparse,hashlib,json,subprocess as sp,tarfile,io,shutil,tempfile,re,sys
R=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,v):p.write_bytes(json.dumps(v,ensure_ascii=False,indent=2).encode())
def tree(p):return {x.relative_to(p).as_posix():sha(x.read_bytes()) for x in sorted(p.rglob('*')) if x.is_file() and '.git' not in x.relative_to(p).parts}
def run(git,cwd,*args):
 return sp.check_output([git,'-c','core.autocrlf=false','-c','core.eol=lf','-C',str(cwd),*args],stderr=sp.STDOUT,timeout=120)
def archive(git,repo,commit,out):
 data=run(git,repo,'archive','--format=tar',commit)
 out.mkdir()
 with tarfile.open(fileobj=io.BytesIO(data)) as t:
  seen=set()
  for m in t:
   q=PurePosixPath(m.name)
   if q.is_absolute() or '..' in q.parts or m.name in seen or not (m.isfile() or m.isdir()):raise RuntimeError('Unsafe archive member')
   seen.add(m.name)
   p=out.joinpath(*q.parts)
   if m.isdir():p.mkdir(parents=True,exist_ok=True)
   else:p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(t.extractfile(m).read())
 return tree(out)
def read(p,k):return (p/k).read_bytes() if (p/k).is_file() else None
def lf(b):return b.replace(b'\r\n',b'\n') if b is not None else None
def merge(git,base,local,upstream,scratch):
 if local==base:return upstream,False
 if upstream==base or local==upstream:return local,False
 if None in (base,local,upstream):return None,True
 try:
  for b in (base,local,upstream):
   if b'\0' in b:return None,True
   b.decode('utf8')
 except UnicodeDecodeError:return None,True
 b,l,u=map(lf,(base,local,upstream))
 if l==b:return upstream,False
 if u==b:return local,False
 if l==u:return upstream,False
 for name,data in [('local',l),('base',b),('upstream',u)]:(scratch/name).write_bytes(data)
 r=sp.run([git,'merge-file','-p','-L','THOR_CURRENT','-L','LOCKED_UPSTREAM','-L','NEW_UPSTREAM',str(scratch/'local'),str(scratch/'base'),str(scratch/'upstream')],capture_output=True,timeout=60)
 if r.returncode==0:return r.stdout,False
 if 1<=r.returncode<=127:return r.stdout,True
 raise RuntimeError(r.stderr.decode(errors='replace'))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('component',choices=['pico','tela','studio']);p.add_argument('--repo',type=Path,required=True);p.add_argument('--commit',required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--git',default='git')
 p.add_argument('--review',type=Path,help='Explicit reviewed conflict resolutions bound to source hashes')
 a=p.parse_args();repo=a.repo.resolve();out=a.output.resolve();git=a.git
 if not re.fullmatch('[0-9a-f]{40}',a.commit):raise ValueError('Use an explicit full commit hash')
 if out.exists() or out.is_relative_to(R):raise ValueError('Use a fresh candidate outside this package')
 locks=json.loads((R/'upstream-lock.json').read_bytes());l=locks[a.component];c=R/a.component
 # Never treat an older release tag or an unproven divergent history as an upgrade.
 if a.commit!=l['commit']:
  rc=sp.run([git,'-C',str(repo),'merge-base','--is-ancestor',l['commit'],a.commit],capture_output=True,timeout=60).returncode
  if rc!=0:raise RuntimeError('Forward ancestry not proven; fetch sufficient upstream history and review. Rollback is a separate operation.')
 raw=(c/'source-tree.json').read_bytes()
 if sha(raw)!=l['source_tree_manifest_sha256']:raise RuntimeError('Existing source manifest invalid')
 prev=json.loads(raw)
 if l['patch_sha256'] and sha((c/'thor.patch').read_bytes())!=l['patch_sha256']:raise RuntimeError('Existing patch invalid')
 with tempfile.TemporaryDirectory() as td:
  d=Path(td);base=d/'base';local=d/'local';up=d/'up';scratch=d/'scratch';scratch.mkdir()
  if archive(git,repo,l['commit'],base)!=prev['upstream']:raise RuntimeError('Locked upstream differs')
  sp.run([sys.executable,str(R/'prepare_sources.py'),a.component,'--repo',str(repo),'--output',str(local),'--git',git],check=True,timeout=180)
  if tree(local)!=prev['patched']:raise RuntimeError('Locked patched baseline differs')
  new=archive(git,repo,a.commit,up)
  if new.get('LICENSE')!=l['license_sha256']:raise RuntimeError('Upstream license changed; review before refresh')
  changes=sorted(k for k in prev['upstream'].keys()|new.keys() if prev['upstream'].get(k)!=new.get(k))
  conflicts=[];merged={};reviewed=[];review={}
  if a.review:
   doc=json.loads(a.review.read_bytes())
   if doc.get('component')!=a.component or doc.get('base_commit')!=l['commit'] or doc.get('commit')!=a.commit:raise RuntimeError('Review revision mismatch')
   review=doc['files']

  for k in sorted(prev['upstream'].keys()|prev['patched'].keys()|new.keys()):
   b0,l0,u0=read(base,k),read(local,k),read(up,k)
   value,conflict=merge(git,b0,l0,u0,scratch)
   if conflict and k in review:
    r=review[k]
    if [sha(x) if x is not None else None for x in (b0,l0,u0)]!=[r['base'],r['local'],r['upstream']]:raise RuntimeError('Stale conflict review: '+k)
    f=(a.review.parent/r['file']).resolve()
    if not f.is_relative_to(a.review.parent.resolve()) or not f.is_file():raise RuntimeError('Invalid reviewed file')
    value=f.read_bytes()
    if sha(value)!=r['sha256'] or re.search(rb'(?m)^(<<<<<<< |=======\r?$|>>>>>>> )',value):raise RuntimeError('Invalid reviewed resolution: '+k)
    conflict=False;reviewed.append(k)

   if conflict:
    conflicts.append(k)
    if value is not None:
     f=out.with_name(out.name+'.conflicts')/k;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(value)
   if value is not None:merged[k]=value
  if set(review)!=set(reviewed):raise RuntimeError('Review has unused or missing resolution entries')
  receipt={'reviewed_conflicts':reviewed,'component':a.component,'base_commit':l['commit'],'commit':a.commit,'changed_upstream_files':changes,'conflicts':conflicts,'source_replay':False,'runtime_validated':False,'deployed':False}
  if conflicts:
   f=out.with_name(out.name+'.conflicts');f.mkdir(parents=True,exist_ok=True);dump(f/'receipt.json',receipt)
   print(json.dumps(receipt),flush=True);return 3
  run(git,up,'init','-q');run(git,up,'add','-f','-A');run(git,up,'-c','user.email=local@localhost','-c','user.name=Thor maintenance','commit','-qm','New locked upstream baseline')
  for k in new.keys()-merged.keys():(up/k).unlink()
  for k,b in merged.items():
   q=up/k;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
  run(git,up,'add','-f','-A')
  patch=run(git,up,'diff','--cached','--binary','--full-index','--no-ext-diff','HEAD','--')
  candidate=out.with_name(out.name+'.staging')
  if candidate.exists():raise FileExistsError(candidate)
  try:
   shutil.copytree(R,candidate,ignore=shutil.ignore_patterns('__pycache__'))
   root=candidate/a.component;f=root/'source-tree.json';expected={'upstream':new,'patched':{k:sha(b) for k,b in merged.items()}};dump(f,expected)
   if patch:(root/'thor.patch').write_bytes(patch)
   elif (root/'thor.patch').exists():(root/'thor.patch').unlink()
   l.update(commit=a.commit,patch_sha256=sha(patch) if patch else None,source_tree_manifest_sha256=sha(f.read_bytes()))
   dump(candidate/'upstream-lock.json',locks)
   if a.component=='pico':(candidate/'foundation/pico-makefile.sha256').write_text(new['Makefile']+'\n',encoding='ascii')
   sp.run([sys.executable,str(candidate/'prepare_sources.py'),a.component,'--repo',str(repo),'--output',str(d/'replay'),'--git',git],check=True,timeout=180)
   if tree(d/'replay')!=expected['patched']:raise RuntimeError('Candidate exact replay mismatch')
   receipt['source_replay']=True;dump(candidate/'refresh-receipt.json',receipt)
   dump(candidate/'SHA256SUMS.json',[{'path':k,'bytes':(candidate/k).stat().st_size,'sha256':h} for k,h in tree(candidate).items() if k!='SHA256SUMS.json'])
   candidate.rename(out);print(json.dumps(receipt),flush=True);return 0
  except BaseException:
   if candidate.exists():shutil.rmtree(candidate)
   raise
if __name__=='__main__':raise SystemExit(main())

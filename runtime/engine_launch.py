#!/usr/bin/env python3
"""Portable managed Tela entrypoint. No host-specific paths or credentials."""
import fcntl,json,os,signal,subprocess,sys,time,tempfile,re,hashlib,struct
from pathlib import Path
def req(name):
 v=os.environ.get(name)
 if not v:raise ValueError('Required environment variable: '+name)
 return Path(v).expanduser().resolve()
def inside(path,root):
 p=Path(path).expanduser().resolve()
 if not p.is_relative_to(root) or p==root:raise ValueError('Path outside managed root: '+str(p))
 return p
def value(args,flag,default=None):
 if any(x.startswith(flag+'=') for x in args):raise ValueError('Use separate flag and value: '+flag)
 n=args.count(flag)
 if n>1:raise ValueError('Repeated protected flag: '+flag)
 if not n:return default
 i=args.index(flag)+1
 if i>=len(args):raise ValueError('Missing value for '+flag)
 return args[i]
def setflag(args,flag,val):
 if value(args,flag) is None:args.extend([flag,val])
 else:args[args.index(flag)+1]=val
def mem():
 return {x.split(':')[0]:int(x.split()[1]) for x in Path('/proc/meminfo').read_text().splitlines() if len(x.split())>1 and x.split()[1].isdigit()}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def validate_safetensors(p):
 size=p.stat().st_size
 with p.open('rb') as f:
  n=struct.unpack('<Q',f.read(8))[0]
  if n<2 or n>100*1024**2 or n+8>size:raise ValueError('Invalid safetensors header size')
  h=json.loads(f.read(n))
 offsets=[]
 for k,v in h.items():
  if k=='__metadata__':continue
  a,b=v['data_offsets']
  if not isinstance(a,int) or not isinstance(b,int) or not 0<=a<=b<=size-8-n:raise ValueError('Invalid tensor offsets')
  offsets.append((a,b))
 if not offsets:raise ValueError('No tensors')
 offsets.sort()
 if offsets[0][0]!=0 or offsets[-1][1]!=size-8-n or any(a[1]!=b[0] for a,b in zip(offsets,offsets[1:])):raise ValueError('Incomplete tensor data')
 return len(offsets)
def probe(ff,p):
 return json.loads(subprocess.check_output([str(ff),'-v','error','-show_streams','-of','json',str(p)],text=True,timeout=45))
def frames(ff,p):
 s=next(x for x in probe(ff,p)['streams'] if x['codec_type']=='video')
 return int(s.get('nb_frames') or 1)

def large_video_plan(info,minimum,frames,size,verified_r4,env):
 """Use Tela native RAM budget on qualified large video; do not invent a new allocator."""
 geo=re.fullmatch(r"([0-9]+)x([0-9]+)",size or "")
 if not verified_r4 or frames<124 or not geo or int(geo[1])*int(geo[2])<928*544:return None
 floor=int(env.get("THOR_SPILL_MIN_GIB","8"))
 limit=int(env.get("THOR_LARGE_VIDEO_HOST_CAP_MIB","0"))
 if floor<6 or (limit!=0 and limit<512):raise ValueError("Invalid protected spill/host policy")
 physical=info["MemTotal"]-info["HugePages_Total"]*info["Hugepagesize"]
 cap=min(physical,info["MemAvailable"]-minimum-512*1024)//1024
 if limit:cap=min(cap,limit)
 if cap<512:raise RuntimeError("Large video host admission: insufficient protected RAM")
 return cap,floor*1024**3
def spill_free(path):
 d=os.statvfs(path);return d.f_bavail*d.f_frsize
def run():
 args=sys.argv[1:];r=req('THOR_CUDA_ROOT');engine=req('THOR_TELA_BINARY')
 models=req('THOR_TELA_MODELS');spill=req('THOR_TELA_SPILL')
 if not models.is_dir() or not spill.is_dir():raise ValueError('Missing model or spill directory')
 out=req('THOR_OUTPUT_ROOT');stage=req('THOR_STAGING_ROOT');ff=req('THOR_FFPROBE')
 locks=[req('THOR_GPU_LOCK'),req('THOR_PIPELINE_LOCK')]
 import resource_pool
 minimum=int(os.environ.get('THOR_HOST_MIN_KIB',str(2500*1024)))
 if minimum<2500*1024 or locks[0]==locks[1]:raise ValueError('Invalid resource guard')
 env=os.environ.copy();env['LD_LIBRARY_PATH']=':'.join(str(r/x) for x in ('cuda13/compat','cuda13/toolkit/lib','cuda13/cublas/lib','toolchains/gcc13/usr/lib/aarch64-linux-gnu','cudnn/lib','cuda13/toolkit/nvvm/lib64','link-libs'))
 env.update(TELA_THOR_NVFP4='1',PATH=str(ff.parent)+':'+env.get('PATH',''),TELA_MODELS=str(models),TMPDIR=str(spill))
 if not args or args[0] in ('--version','--help','help'):os.execve(str(engine),[str(engine),*args],env)
 kind=args[0];cmd=args.copy()
 if kind not in ('doctor','render','refmod','quantize'):raise ValueError('Unsupported managed operation')
 if value(cmd,'--models') and Path(value(cmd,'--models')).resolve()!=models:raise ValueError('Model root is managed')
 setflag(cmd,'--models',str(models))
 if value(cmd,'--device','0')!='0':raise ValueError('Only configured Thor GPU is available')
 if kind=='doctor':os.execve(str(engine),[str(engine),*cmd],env)
 if kind=='refmod':
  if os.environ.get('THOR_ENABLE_REFMOD')!='1':raise ValueError('RefMod requires a validated engine capability')
  for i,a in enumerate(cmd):
   if a not in ('--ref','--mask'):continue
   if i+1>=len(cmd):raise ValueError('Missing media path')
   raw=cmd[i+1]
   if a=='--ref' and re.search(r':[0-9.]+mp$',raw):raw=raw.rsplit(':',1)[0]
   p=Path(raw).resolve()
   if not p.is_file() or not any(p.is_relative_to(out/k) for k in ('uploads','images','videos','swaps','upscales')):raise ValueError('Reference outside output library')
 if kind=='quantize' and os.environ.get('THOR_ENABLE_QUANTIZE')!='1':raise ValueError('Quantize requires a validated engine capability')
 if kind=='render' and '--upscaler' in cmd and os.environ.get('THOR_ENABLE_UPSCALE')!='1':raise ValueError('Upscale requires a validated engine capability')
 if '--output' in cmd or any(x.startswith('--output=') for x in cmd):raise ValueError('Use one canonical -o')
 raw=value(cmd,'-o')
 if not raw:raise ValueError('Exactly one output is required')
 model_job=kind!='render'
 if model_job:
  if kind=='refmod':
   final=inside(models/'refmods'/(raw if raw.endswith('.safetensors') else raw+'.safetensors'),models/'refmods') if not Path(raw).is_absolute() else inside(raw,models/'refmods')
  else:
   source=inside(value(cmd,'--in'),models)
   final=inside(raw,models)
   if final.parent not in (models/'diffusion_models',models/'text_encoders') or value(cmd,'--format')!='int4':raise ValueError('Only audited INT4 model exports are permitted')
  if final.suffix!='.safetensors':raise ValueError('Invalid model output')
  jobstage=models/'.studio-build'
  jobstage.mkdir(exist_ok=True)
  jobstage=inside(jobstage,models)
 else:
  final=inside(raw,out);jobstage=stage
  if final.suffix.lower() not in ('.mp4','.png','.jpg','.jpeg','.webp','.wav'):raise ValueError('Invalid media output')
 if final.exists() or final.is_symlink():raise ValueError('Existing output preserved')
 if not final.parent.is_dir() or not jobstage.is_dir() or final.parent.stat().st_dev!=jobstage.stat().st_dev:raise ValueError('Staging/output filesystem mismatch')
 expected=1;verified_r4=False;large_floor=0
 if kind=='render':
  expected=int(value(cmd,'--frames','1'))
  if '-i' in cmd and '--upscaler' in cmd and '--checkpoint' not in cmd:
   inp=inside(value(cmd,'-i'),out);expected=frames(ff,inp)
  if expected<1:raise ValueError('Invalid frame count')
  setflag(cmd,'--preload-codecs','off')
  # Only this manually selected, verified build supports the DRIVE-specific ledger.
  if engine.stat().st_size in (47859552,47792608,47986712):
   with engine.open('rb') as exe:
    engine_sha=hashlib.file_digest(exe,'sha256').hexdigest()
    if engine_sha in ('4937d5f4a5479d4ef43707c2ceee3558f3e4e6c849f8b6e56d43d404f1fd1f9d','de8b823dc72316800ad51cecc6d2964ca9eb0a4ee54c14728204a5a622819f6f','4d865e84eadb85fea7517b60aafc8d021d568cdec149d0f6af80ba7e0d8c7818'):
     verified_r4=engine_sha in ('de8b823dc72316800ad51cecc6d2964ca9eb0a4ee54c14728204a5a622819f6f','4d865e84eadb85fea7517b60aafc8d021d568cdec149d0f6af80ba7e0d8c7818')
     info=mem()
     reserved=info['HugePages_Total']*info['Hugepagesize']
     if reserved!=info['Hugetlb'] or not 0<reserved<info['MemTotal']:
      raise RuntimeError('Reserved pool topology mismatch')
     env['TELA_THOR_RESERVED_POOL']='1'
     env['TELA_RAM_BUDGET']=str((info['MemTotal']-reserved)//1024)+'mb'

  from resource_pool import validate_budget, snapshot
  def launch_budget(raw):
   m=re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)(gb|mb)",raw.lower())
   if not m:raise ValueError("Invalid GPU budget")
   validate_budget(float(m[1])/(1024 if m[2]=="mb" else 1),snapshot())
   return raw.lower()
  budget=value(cmd,'--vram-budget')
  if budget is not None:launch_budget(budget)
  if '--knots' in cmd and '--steps' in cmd:
   i=cmd.index('--steps');del cmd[i:i+2]
 # The managed state defines the only permitted spill location.
 if '--spill-dir' in cmd:
  if Path(value(cmd,'--spill-dir')).resolve()!=spill:raise ValueError('Spill outside managed stage')
 if '--ram-budget' in cmd:raise ValueError('Managed host memory budget is automatic')
 held=[];child=None;tmp=None;cancel=False
 def stop(sig,frame):
  nonlocal cancel
  cancel=True
  if child and child.poll() is None:
   try:os.killpg(child.pid,signal.SIGTERM)
   except ProcessLookupError:pass
 signal.signal(signal.SIGINT,stop);signal.signal(signal.SIGTERM,stop)
 def finish():
  if child and child.poll() is None:
   stop(signal.SIGTERM,None)
   try:child.wait(timeout=15)
   except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
 try:
  for p in locks:
   f=p.open('r');held.append(f);fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  m=mem()
  pool=resource_pool.snapshot(m)
  if not resource_pool.available_for_job(pool,minimum):raise RuntimeError('GPU or host resources are not idle')
  if kind=='render':
   plan=large_video_plan(m,minimum,expected,value(cmd,'--size',''),verified_r4,os.environ)
   if plan:
    cap,large_floor=plan
    if spill_free(spill)<large_floor:raise RuntimeError(f'Large video requires {large_floor//1024**3} GiB free spill space')
    env['TELA_RAM_BUDGET']=str(cap)+'mb'
    print(f'Thor host planner: cap={cap} MiB; available={m["MemAvailable"]//1024} MiB, guard={minimum//1024} MiB',flush=True)
  if kind=='render' and budget is not None:launch_budget(budget)
  if not model_job and os.environ.get('THOR_LIFECYCLE_MODULE'):
   sys.path.insert(0,os.environ['THOR_LIFECYCLE_MODULE'])
   from product_lifecycle import Lifecycle
   life=Lifecycle();life.preflight(frames=expected,kind='video' if expected>1 else 'image')
  else:life=None
  fd,n=tempfile.mkstemp(prefix='thor-'+kind+'-',suffix=final.suffix,dir=jobstage);os.close(fd);tmp=Path(n);tmp.unlink();setflag(cmd,'-o',str(tmp))
  if cancel:return 143
  child=subprocess.Popen([str(engine),*cmd],env=env,start_new_session=True)
  start=time.monotonic();low=0
  while child.poll() is None:
   m=mem();low=low+1 if m['MemAvailable']<minimum else 0
   disk_low=bool(large_floor and spill_free(spill)<large_floor)
   if cancel or low>=3 or m['SwapTotal']!=0 or disk_low or time.monotonic()-start>7200:
    reason='external cancellation' if cancel else (f'ordinary RAM {m["MemAvailable"]//1024} MiB below {minimum//1024} MiB for {low} consecutive samples' if low>=3 else ('swap detected' if m['SwapTotal'] else (f'spill volume below {large_floor//1024**3} GiB reserve' if disk_low else 'runtime limit')))
    finish();raise RuntimeError('Resource guard: '+reason)
   try:child.wait(timeout=1)
   except subprocess.TimeoutExpired:pass
  if cancel:return 143
  if child.returncode:return child.returncode if child.returncode>0 else 128-child.returncode
  if not tmp.is_file() or not tmp.stat().st_size:raise RuntimeError('No output')
  if model_job:
   count=validate_safetensors(tmp);digest=sha(tmp)
  else:
   streams=probe(ff,tmp).get('streams',[])
   if not streams:raise RuntimeError('Invalid media')
   if expected>1 and frames(ff,tmp)!=expected:raise RuntimeError('Frame count mismatch')
  os.link(tmp,final);tmp.unlink();tmp=None
  if model_job:
   receipts=models/'.studio-receipts';receipts.mkdir(exist_ok=True)
   receipt=receipts/(final.name+'.json')
   receipt.write_text(json.dumps({'operation':kind,'relative':str(final.relative_to(models)),'sha256':digest,'tensors':count,'bytes':final.stat().st_size}))
  if life:
   logical=Path(os.environ.get('THOR_LOGICAL_OUTPUT_ROOT',str(out)))/final.relative_to(out);life.record([str(logical)])
  print('Thor guard: output verified; GPU released on exit',flush=True)
  return 0
 finally:
  finish()
  if tmp and tmp.exists():tmp.unlink()
  for f in reversed(held):f.close()
if __name__=='__main__':
 try:sys.exit(run())
 except Exception as e:print('Thor guard:',str(e),file=sys.stderr,flush=True);sys.exit(3)

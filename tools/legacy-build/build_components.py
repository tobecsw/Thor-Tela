import hashlib,json,os,subprocess,sys,time,urllib.request,signal
from pathlib import Path
import argparse
from build_contract import snapshot,write_contract,verify_contract,verify_resume
cli=argparse.ArgumentParser(description='Build isolated SM110a source candidates; no automatic deployment')
cli.add_argument('stage',type=Path)
cli.add_argument('--stage-root',type=Path,required=True)
cli.add_argument('--runtime',type=Path,required=True)
cli.add_argument('--deps',type=Path)
cli.add_argument('--gpu-lock',type=Path,required=True)
cli.add_argument('--pipeline-lock',type=Path,required=True)
health=cli.add_mutually_exclusive_group(required=True)
health.add_argument('--health-url',help='Existing scheduler health endpoint; recommended on managed devices')
health.add_argument('--standalone',action='store_true',help='Dedicated board only: every GPU workload must honor the supplied shared locks')
cli.add_argument('--gcc-wrapper',type=Path,help='Optional GCC wrapper prepared by foundation/check_foundation.py')
cli.add_argument('--component',choices=['pico','tela','both'],default='both')
cli.add_argument('--pool-pages',type=int)
sys.path.insert(0,str(Path(__file__).resolve().parent/'foundation'))
from resource_pool import snapshot as pool_snapshot,available_for_job
cli.add_argument('--deadline',type=int,default=2400)
cli.add_argument('--resume',action='store_true')
args=cli.parse_args()
if args.pool_pages is None:args.pool_pages=pool_snapshot()['pages']
import fcntl
stage=args.stage.resolve()
assert stage.parent==args.stage_root.resolve() and stage.name.startswith('native-verify-')
assert args.pool_pages>0 and args.deadline>0
r=args.runtime.resolve();deps=args.deps.resolve() if args.deps else None
assert args.component=='pico' or (deps and deps.is_dir())
assert r.is_dir() and stage.is_dir()
locks=[];receipt={};deadline=time.monotonic()+args.deadline
pkg=Path(__file__).resolve().parent
def mem():
 return {x.split(':')[0]:int(x.split()[1]) for x in Path('/proc/meminfo').read_text().splitlines() if len(x.split())>1 and x.split()[1].isdigit()}
def idle():
 m=mem();h=json.load(urllib.request.urlopen(args.health_url,timeout=2)) if args.health_url else {'queued':0,'external_tasks':[],'current':'tela-external' if len(locks)==2 else None}
 return pool_snapshot(m)['pages']==args.pool_pages and available_for_job(pool_snapshot(m),2500*1024) and h['queued']==0 and not h.get('external_tasks',[]) and h['current']==('tela-external' if len(locks)==2 else None)
def save():
 p=stage/'full-validation.json';q=p.with_suffix('.tmp');q.write_text(json.dumps(receipt,indent=2));q.replace(p)
def run(name,cmd,env,timeout):
 assert idle(),'precheck: '+name
 log=stage/(name.replace('/','_')+'.log');print('START',name,flush=True)
 st=time.monotonic()
 with log.open('w') as f:
  proc=subprocess.Popen([str(x) for x in cmd],cwd=stage,env=env,stdout=f,stderr=subprocess.STDOUT,start_new_session=True,preexec_fn=lambda:os.nice(10))
  try:
   while proc.poll() is None:
    if time.monotonic()>min(st+timeout,deadline) or not idle():raise RuntimeError('deadline or resource guard: '+name)
    time.sleep(2)
  finally:
   if proc.poll() is None:
    os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
 if proc.returncode:raise RuntimeError(name+': '+log.read_text(errors='replace')[-3000:])
 receipt[name]={'pass':True,'seconds':round(time.monotonic()-st,2)};save();print('PASS',name,receipt[name],flush=True)
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def binary(name,p,env):
 run(name+'-ldd',['ldd',p],env,30)
 assert 'not found' not in (stage/(name+'-ldd.log')).read_text()
 receipt[name]={'path':str(p.relative_to(stage)),'sha256':digest(p),'bytes':p.stat().st_size};save();print('CANDIDATE',name,receipt[name],flush=True)
try:
 assert idle()
 for path in [args.gpu_lock,args.pipeline_lock]:
  h=path.open('r');fcntl.flock(h,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(h)
 assert idle() and mem()['MemAvailable']>=3500*1024
 contract=snapshot(pkg,stage,args.component,r,deps,args.pool_pages,args.health_url,args.gpu_lock,args.pipeline_lock,args.gcc_wrapper)
 if args.resume:
  receipt['contract_sha256']=verify_resume(stage,contract)
  import uuid
  suffix='.interrupted-'+uuid.uuid4().hex[:8]
  for log in (stage/'full-validation.json',stage/'tela-configure.log',stage/'tela-compile.log'):
   if log.is_file() and not log.is_symlink():log.rename(log.with_name(log.name+suffix))
 else:
  receipt['contract_sha256']=write_contract(stage,contract)
 save()

 cuda=r/'cuda13/toolkit';gcc=r/'toolchains/gcc13';gpp=args.gcc_wrapper.resolve() if args.gcc_wrapper else gcc/'g++-thor';usr=gcc/'usr';libs=r/'link-libs';nvcc=cuda/'bin/nvcc'
 env=os.environ.copy();env['PATH']=str(cuda/'bin')+':'+str(usr/'bin')+':'+env['PATH']
 env['LD_LIBRARY_PATH']=':'.join(str(x) for x in [usr/'lib/aarch64-linux-gnu',cuda/'nvvm/lib64',r/'cuda13/compat',r/'cuda13/toolkit/lib',r/'cuda13/cublas/lib',r/'cudnn/lib',libs,Path('/usr/lib')])
 tmp=stage/'tmp';assert not tmp.is_symlink();tmp.mkdir(exist_ok=args.resume);env['TMPDIR']=str(tmp)
 if args.component in ('pico','both'):
  import re
  src=stage/'pico';mf=(src/'Makefile').read_bytes();assert hashlib.sha256(mf).hexdigest()==(stage/'makefile.sha256').read_text().strip()
  m=mf.decode().replace(chr(92)+chr(10),' ')
  def sources(k,ext):
   line=re.search(r'^'+k+r'\s*:?=\s*(.+)$',m,re.M);assert line,k
   out=[]
   for x in line[1].split():
    assert x.startswith('$(SRC_DIR)/') and x.endswith(ext),x
    y=Path(x.removeprefix('$(SRC_DIR)/'));assert not y.is_absolute() and '..' not in y.parts and (src/'src'/y).is_file();out.append(y)
   return out
  b=stage/'pico-build';b.mkdir();(stage/'cuda13').symlink_to(r/'cuda13')
  objects=[]
  for s in sources('CU_SRCS','.cu'):
   obj=b/s.with_suffix('.o');obj.parent.mkdir(parents=True,exist_ok=True);objects.append(obj)
   run('pico-'+str(s),[nvcc,'-ccbin',gpp,'-O3','-std=c++20','-gencode','arch=compute_110a,code=sm_110a','--use_fast_math','-lineinfo','-Xcompiler','-O3 -pthread -fopenmp -Wall -Wno-unused-parameter -Wno-sign-compare','-Xptxas','-v','-I'+str(src/'src'),'-I'+str(r/'cuda13/cublas/include'),'-I'+str(r/'cuda13/toolkit/include'),'-c',src/'src'/s,'-o',obj],env,360)
  for s in sources('CPP_SRCS','.cpp'):
   obj=b/s.with_suffix('.o');obj.parent.mkdir(parents=True,exist_ok=True);objects.append(obj)
   run('pico-'+str(s),[gpp,'-O3','-std=c++20','-Wall','-Wextra','-Wno-unused-parameter','-pthread','-fopenmp','-I'+str(src/'src'),'-c',src/'src'/s,'-o',obj],env,90)
  out=b/'pico-qwen4'
  run('pico-link',[nvcc,'-ccbin',gpp,'-gencode','arch=compute_110a,code=sm_110a','--cudart','shared',*objects,'-o',out,'-L'+str(r/'cuda13/cublas/lib'),'-L'+str(r/'cuda13/compat'),'-L'+str(r/'cuda13/rt/lib'),'-L'+str(usr/'lib/gcc/aarch64-linux-gnu/13'),'-Xlinker','--disable-new-dtags','-Xlinker','-rpath,$ORIGIN/../cuda13/cublas/lib:$ORIGIN/../cuda13/compat:$ORIGIN/../cuda13/rt/lib','-lcublas','-lcublasLt','-lcuda','-lcudart','-lpthread','-lgomp'],env,120)
  binary('pico-binary',out,env)
 if args.component in ('tela','both'):
  cmd=json.loads((stage/'configure-template.json').read_text());subs={'@SOURCE@':stage/'tela','@BUILD@':stage/'tela-build','@DEPS@':deps,'@RUNTIME@':r,'@ADAPTER@':stage/'tela-adapter'}
  for i,c in enumerate(cmd):
   for key,val in subs.items():c=c.replace(key,str(val))
   cmd[i]=c.replace(str(r/'toolchains/gcc13/g++-thor'),str(gpp))
  run('tela-configure',cmd,env,120)
  run('tela-compile',[deps/'ninja-1.13.2.data/scripts/ninja','-C',stage/'tela-build','-j1','h3-cli'],env,1800)
  binary('tela-binary',stage/'tela-build/tela',env)
 verify_contract(stage,snapshot(pkg,stage,args.component,r,deps,args.pool_pages,args.health_url,args.gpu_lock,args.pipeline_lock,args.gcc_wrapper))
 receipt['full_build']=True
except BaseException as e:
 if 'contract_sha256' in receipt:receipt['error']=repr(e)
 raise
finally:
 if 'contract_sha256' in receipt:save()
 for h in reversed(locks):h.close()
 print('RECEIPT',json.dumps(receipt),flush=True)

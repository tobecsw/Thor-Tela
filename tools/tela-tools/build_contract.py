"""Bind guarded builds, resume and assembly to exact sources and runtime identity."""
from pathlib import Path
import hashlib,json,os,stat
def sha(p):
 with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def require(condition,message):
 if not condition:raise ValueError(message)
def tree(root):
 require(root.is_dir() and not root.is_symlink(),"Missing source directory")
 result={}
 for p in root.rglob("*"):
  require(not p.is_symlink(),"Unexpected source link: "+str(p))
  if p.is_file():result[p.relative_to(root).as_posix()]=sha(p)
 return result
def components(component):
 require(component=="tela","Only Tela is supported")
 return ("tela",)
def tool_paths(deps):
 # Exact selected executables are bound in the current build receipt, not
 # a version gate on the next clean build.
 def choose(primary,candidates):
  found=[p for p in primary if p.is_file()]
  if not found:found=[p for p in candidates if p.is_file()]
  require(len(found)==1,"Select one unambiguous tool in the dependency directory")
  return found[0].resolve()
 cmake=choose([deps/"cmake/data/bin/cmake",deps/"bin/cmake"],sorted(deps.glob("cmake*/data/bin/cmake")))
 ninja=choose([deps/"bin/ninja",deps/"ninja"],sorted(deps.glob("ninja-*.data/scripts/ninja")))
 frontend=deps/"cudnn-frontend/include"
 require(frontend.is_dir(),"Missing Tela cuDNN frontend")
 return cmake,ninja,frontend.resolve()
def snapshot(pkg,stage,component,runtime,deps,pool_pages,health_url,gpu_lock,pipeline_lock,gcc_wrapper=None):
 stage=stage.resolve();runtime=runtime.resolve();deps=deps.resolve() if deps else None
 pins=json.loads((pkg/"source-reference.json").read_bytes())
 source={}
 for c in components(component):
  m=pkg/c/"source-tree.json"
  require(sha(m)==pins[c]["source_tree_manifest_sha256"],"Untrusted source manifest")
  require(tree(stage/c)==json.loads(m.read_bytes())["patched"],"Build source changed: "+c)
  source[c]={"commit":pins[c]["commit"],"manifest_sha256":sha(m)}
  if c=="tela" and (pkg/c/"adapter-manifest.json").is_file():
   a=pkg/c/"adapter-manifest.json"
   expected=json.loads(a.read_bytes())
   require(tree(pkg/c/"adapter")==expected,"Package adapter changed")
   require(tree(stage/"tela-adapter")==expected,"Staged adapter changed")
   source[c]["adapter_manifest_sha256"]=sha(a)
 templates={"configure-template.json":"tela/configure-template.json"}
 for f,k in templates.items():
  require(sha(stage/f)==sha(pkg/k),"Build template changed: "+f)
 files=[runtime/"cuda13/toolkit/bin/nvcc",runtime/"toolchains/gcc13/usr/bin/aarch64-linux-gnu-gcc-13",runtime/"toolchains/gcc13/usr/bin/aarch64-linux-gnu-g++-13",gcc_wrapper or runtime/"toolchains/gcc13/g++-thor",runtime/"cuda13/cublas/lib/libcublas.so.13",runtime/"cuda13/cublas/lib/libcublasLt.so.13",runtime/"cuda13/rt/lib/libcudart.so.13",runtime/"cuda13/compat/libcuda.so.1"]
 cmake,ninja,frontend=tool_paths(deps)
 files.extend([runtime/"cudnn/lib/libcudnn.so.9",cmake,ninja])
 frontend_identity=tree(frontend)
 f=runtime/"foundation-manifest.json"
 if f.is_file():files.append(f)
 # Hash only explicitly selected build inputs, not private user/model data.
 identities={str(p):{"resolved":str(p.resolve()),"sha256":sha(p)} for p in files}
 return {"schema":1,"stage":str(stage),"component":component,"sources":source,"runtime":str(runtime),"deps":str(deps) if deps else None,"pool_pages":pool_pages,"gcc_wrapper":str(gcc_wrapper.resolve()) if gcc_wrapper else None,"health_url":health_url,"gpu_lock":str(gpu_lock.resolve()),"pipeline_lock":str(pipeline_lock.resolve()),"templates":{k:sha(stage/k) for k in templates},"tools":identities,"frontend_headers":frontend_identity,"builder":sha(pkg/"build_components.py"),"contract_code":sha(pkg/"build_contract.py")}
def write_contract(stage,value):
 p=stage/"build-contract.json"
 require(not p.exists() and not p.is_symlink(),"Build contract already exists")
 with p.open("x",encoding="utf8") as f:json.dump(value,f,sort_keys=True,indent=2)
 return sha(p)
def verify_contract(stage,value):
 p=stage/"build-contract.json"
 require(p.is_file() and not p.is_symlink(),"Missing original build contract")
 require(json.loads(p.read_bytes())==value,"Build inputs changed; use a new build")
 return sha(p)
def verify_resume(stage,value):
 digest=verify_contract(stage,value)
 receipt=stage/"full-validation.json"
 require(receipt.is_file() and not receipt.is_symlink(),"Missing interrupted build receipt")
 r=json.loads(receipt.read_bytes())
 require(not r.get("full_build") and r.get("contract_sha256")==digest and r.get("error"),"Not a verified interrupted build")
 require(value["component"]=="tela","Only Tela Ninja builds can resume")
 return digest
def verify_assembly(pkg,stage,component,runtime,deps,receipt):
 p=stage/"build-contract.json"
 require(p.is_file() and not p.is_symlink(),"Missing build contract")
 c=json.loads(p.read_bytes())
 require(component in components(c["component"]),"Binary component mismatch")
 require(receipt.get("full_build") and receipt.get("contract_sha256")==sha(p),"Binary not bound to build contract")
 current=snapshot(pkg,stage,c["component"],runtime,deps,c["pool_pages"],c["health_url"],Path(c["gpu_lock"]),Path(c["pipeline_lock"]),Path(c["gcc_wrapper"]) if c.get("gcc_wrapper") else None)
 verify_contract(stage,current)
 return c
def normalize_program(root):
 # Fresh assembled program only; do not change user/model/output directories.
 require(root.is_dir() and not root.is_symlink(),"Invalid assembly root")
 for p in root.rglob("*"):
  if p.is_symlink():continue
  mode=p.stat().st_mode
  if p.is_dir():p.chmod(0o755)
  elif p.is_file():p.chmod(0o755 if mode & stat.S_IXUSR else 0o644)
 root.chmod(0o755)

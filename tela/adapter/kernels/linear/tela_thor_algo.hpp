#pragma once
// Opt-in application adapter, does not alter upstream descriptors or precision.
// A tune run is permitted only in an explicitly isolated model validation.
#include "kernels/linear/thor_foundation_algo.hpp"
#include <map>
#include <tuple>
#include <cstdlib>
#include <iostream>
#include <mutex>
#include <unordered_map>
namespace h3::thor_algo {
struct Config {
 std::string mode, tag, dir;
 Config(){auto get=[](const char* n){const char* s=std::getenv(n);return s?std::string(s):std::string();};
 mode=get("TELA_THOR_ALGO_MODE");tag=get("TELA_THOR_ALGO_TAG");dir=get("TELA_THOR_ALGO_CACHE");
 if((mode!="read"&&mode!="tune")||tag.empty()||dir.empty())mode.clear();}
};
inline const Config& config(){static Config c;return c;}
inline bool enabled(){return !config().mode.empty();}
struct OutputScratch{void* p=nullptr;~OutputScratch(){if(p)cudaFree(p);}};
inline void select(thor_foundation::Operation op,const void* alpha,const void* beta,
                   size_t output_bytes,cublasLtMatmulAlgo_t& baseline,bool private_output=false){
 const auto& cfg=config();if(cfg.mode.empty())return;
 op.environment_tag=cfg.tag;
 std::string k;
 try{k=thor_foundation::key(op);}catch(const std::exception&){return;}
 static thread_local std::unordered_map<std::string,cublasLtMatmulAlgo_t> plans;
 if(auto it=plans.find(k);it!=plans.end()){baseline=it->second;return;}
 cudaStreamCaptureStatus cap{};if(cudaStreamIsCapturing(op.stream,&cap)!=cudaSuccess||cap!=cudaStreamCaptureStatusNone)return;
 auto keep=[&](){if(plans.size()>=1024)plans.clear();plans.emplace(k,baseline);};
 if(cfg.mode=="read"){
  try{auto s=thor_foundation::choose(op,cfg.dir,false,[](const auto&){},[](){return false;});
   if(s.source=="cache"){baseline=s.algo;std::cerr<<"thor-algo "<<op.operation_tag<<" cache\n";}}
  catch(const std::exception& e){std::cerr<<"thor-algo read fallback "<<e.what()<<"\n";}
  keep();return;
 }
 // Dedicated scratch: NEVER overwrite live model output while testing.
 // Limit both the device allocation and host comparisons to 32MiB per output.
 // This is deliberately strict: all bytes must match the existing original path.
 if(!output_bytes||(!private_output&&output_bytes>(32u<<20))){keep();return;}
 size_t free=0,total=0;thor_foundation::ck(cudaMemGetInfo(&free,&total));
 if(!private_output&&free<output_bytes+(128u<<20)){keep();return;}
 OutputScratch scratch;
 if(!private_output&&cudaMalloc(&scratch.p,output_bytes)!=cudaSuccess){(void)cudaGetLastError();keep();return;}
 void* dst=private_output?const_cast<void*>(op.dp):scratch.p;
 const bool full=output_bytes<=(32u<<20);
 const size_t sample=full?output_bytes:128*256;
 std::vector<unsigned char> reference(sample),actual(sample);
 auto launch=[&](const cublasLtMatmulAlgo_t& a){
  thor_foundation::lt(cublasLtMatmul(op.handle,op.descriptor,alpha,op.ap,op.a,op.bp,op.b,beta,
     dst,op.c,dst,op.d,&a,const_cast<void*>(op.workspace),op.workspace_bytes,op.stream));
 };
 auto read=[&](auto& v){if(full)thor_foundation::ck(cudaMemcpyAsync(v.data(),dst,v.size(),cudaMemcpyDeviceToHost,op.stream));else for(size_t i=0;i<128;i++){size_t off=((output_bytes-256)*i/127)&~size_t(3);thor_foundation::ck(cudaMemcpyAsync(v.data()+i*256,static_cast<unsigned char*>(dst)+off,256,cudaMemcpyDeviceToHost,op.stream));}thor_foundation::ck(cudaStreamSynchronize(op.stream));};
 launch(baseline);read(reference);
 auto verify=[&](){read(actual);return reference==actual;};
 try{
  auto s=thor_foundation::choose(op,cfg.dir,true,launch,verify);
  launch(s.algo);thor_foundation::ck(cudaStreamSynchronize(op.stream));
  if(verify()){baseline=s.algo;std::cerr<<"thor-algo "<<op.operation_tag<<" "<<s.source<<" index="<<s.index<<" base_ms="<<s.baseline_ms<<" selected_ms="<<s.selected_ms<<" check="<<(full?"full":"sampled")<<"\n";}
 }catch(const std::exception& e){std::cerr<<"thor-algo tune fallback "<<e.what()<<"\n";throw;}
 keep();
}

template<class Default>
inline cublasLtMatmulAlgo_t raw_plan(thor_foundation::Operation op,int m,int n,int k,
 const void* alpha,const void* beta,size_t bytes,Default make_default){
 if(!enabled())return make_default();
 int dev=0;thor_foundation::ck(cudaGetDevice(&dev));
 using Key=std::tuple<std::string,int,int,int,int,size_t,uint32_t,uint32_t,uint32_t,uint32_t>;
 static thread_local std::map<Key,cublasLtMatmulAlgo_t> plans;
 Key key{op.operation_tag,dev,m,n,k,op.workspace_bytes,thor_foundation::alignment(op.ap),thor_foundation::alignment(op.bp),thor_foundation::alignment(op.dp),thor_foundation::alignment(op.workspace)};
 // C/D alias, scale mode, fixed alpha/beta and scale allocation alignment are
 // fixed by each raw call site. Explicitly include scale alignment too below.
 const void *as=nullptr,*bs=nullptr;size_t z=0;
 thor_foundation::lt(cublasLtMatmulDescGetAttribute(op.descriptor,CUBLASLT_MATMUL_DESC_A_SCALE_POINTER,&as,sizeof(as),&z));
 thor_foundation::lt(cublasLtMatmulDescGetAttribute(op.descriptor,CUBLASLT_MATMUL_DESC_B_SCALE_POINTER,&bs,sizeof(bs),&z));
 std::get<0>(key)+=":"+std::to_string(thor_foundation::alignment(as))+":"+std::to_string(thor_foundation::alignment(bs));
 if(auto it=plans.find(key);it!=plans.end())return it->second;
 auto algo=make_default();
 cudaStreamCaptureStatus cap{};if(cudaStreamIsCapturing(op.stream,&cap)==cudaSuccess&&cap==cudaStreamCaptureStatusNone){
  select(op,alpha,beta,bytes,algo,true);if(plans.size()>=1024)plans.clear();plans.emplace(std::move(key),algo);
 }
 return algo;
}
}

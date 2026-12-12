#pragma once
// cuDNN frontend plan selection, opt-in maintenance. C++17+.
// Caller builds the original graph and supplies scratch output/variant pack.
// Keep plan index with this graph instance; never persist raw index.
#include <cudnn_frontend.h>
#include <cuda_runtime.h>
#include <algorithm>
#include <array>
#include <string>
#include <vector>
#include <cmath>
#include <stdexcept>
namespace thor_foundation {
struct CudnnChoice {int64_t index=-1;std::string name="upstream-default";float baseline_ms=0,selected_ms=0;int built=0,verified=0;};
inline void sdpa_ck(cudaError_t s){if(s!=cudaSuccess)throw std::runtime_error(cudaGetErrorString(s));}
template<class Run,class Verify>
CudnnChoice choose_cudnn(cudnn_frontend::graph::Graph& graph,cudnnHandle_t h,
 cudaStream_t stream,size_t workspace_bytes,Run run,Verify verify,int max_plans=16) {
 cudaStreamCaptureStatus cap{};sdpa_ck(cudaStreamIsCapturing(stream,&cap));
 if(cap!=cudaStreamCaptureStatusNone)throw std::runtime_error("cuDNN selection before capture");
 CudnnChoice c;
 struct Events{cudaEvent_t a{},b{};Events(){sdpa_ck(cudaEventCreate(&a));try{sdpa_ck(cudaEventCreate(&b));}catch(...){cudaEventDestroy(a);throw;}}~Events(){cudaEventDestroy(a);cudaEventDestroy(b);}} ev;
 // run(-1) is the already built upstream default. All candidates write the
 // same dedicated scratch; verify independently checks output.
 auto time=[&](int64_t i){
  for(int j=0;j<2;j++)if(!run(i))return 0.f;
  sdpa_ck(cudaStreamSynchronize(stream));sdpa_ck(cudaEventRecord(ev.a,stream));
  for(int j=0;j<5;j++)if(!run(i))return 0.f;
  sdpa_ck(cudaEventRecord(ev.b,stream));sdpa_ck(cudaEventSynchronize(ev.b));float t=0;sdpa_ck(cudaEventElapsedTime(&t,ev.a,ev.b));return t/5;
 };
 if(!run(-1))throw std::runtime_error("default execute failed");
 sdpa_ck(cudaStreamSynchronize(stream));if(!verify(-1))throw std::runtime_error("default numeric check failed");
 c.baseline_ms=time(-1);if(!(c.baseline_ms>0))throw std::runtime_error("default timing failed");
 c.selected_ms=c.baseline_ms;
 int64_t count=std::min<int64_t>(graph.get_execution_plan_count(),max_plans);
 for(int64_t i=0;i<count;i++){
  if(graph.build_plan_at_index(h,i).is_bad())continue;
  int64_t ws=0;if(graph.get_workspace_size_plan_at_index(i,ws).is_bad()||ws<0||uint64_t(ws)>workspace_bytes)continue;
  c.built++;
  if(!run(i))continue;sdpa_ck(cudaStreamSynchronize(stream));if(!verify(i))continue;
  c.verified++;float t=time(i);
  if(t>0&&t<c.selected_ms){c.index=i;c.selected_ms=t;}
 }
 if(c.index>=0){
  std::array<float,3> a{},b{};
  for(int r=0;r<3;r++){if(r%2){b[r]=time(c.index);a[r]=time(-1);}else{a[r]=time(-1);b[r]=time(c.index);}}
  std::sort(a.begin(),a.end());std::sort(b.begin(),b.end());c.baseline_ms=a[1];c.selected_ms=b[1];
  if(!(b[1]>0&&a[1]>0&&b[1]<a[1]*.97f)){c.index=-1;c.selected_ms=c.baseline_ms;}
  else if(graph.get_plan_name_at_index(c.index,c.name).is_bad()){c.index=-1;c.name="upstream-default";c.selected_ms=c.baseline_ms;}
 }
 if(!run(c.index))throw std::runtime_error("winner execute failed");sdpa_ck(cudaStreamSynchronize(stream));
 if(!verify(c.index))throw std::runtime_error("winner numeric check failed");
 return c;
}
}

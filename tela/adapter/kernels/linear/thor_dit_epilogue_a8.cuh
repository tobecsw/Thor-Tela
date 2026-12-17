#pragma once
#include "kernels/linear/nvfp4_internal.h"
#include <cuda_bf16.h>
#include <cuda_runtime.h>
namespace tela::linear::nvfp4::thor_dit {
using detail::EpilogueKind;
struct Branches { SwiGLUBranch values[4]; int count; };
__device__ inline float dot(const __nv_bfloat16* mid,const __nv_bfloat16* up,int r,int j,int rank) {
 float sum=0; for(int k=0;k<rank;++k)sum=fmaf(__bfloat162float(mid[size_t(r)*rank+k]),__bfloat162float(up[size_t(j)*rank+k]),sum);
 return sum;
}
__device__ inline float value(const float* raw,int r,int j,int n,const Coded& x,const Weight& w,const Branches& b) {
 float v=raw[size_t(r)*n+j]*(x.scale?x.scale[r]:1.f)*(*w.scale);
 if(w.rank) v+=dot(x.lora_t,w.lora_up,r,j,w.rank);
 for(int i=0;i<b.count;++i)v+=dot(b.values[i].mid,b.values[i].up,r,j,b.values[i].rank);
 if(w.bias)v+=__bfloat162float(w.bias[j]);
 return v;
}
__global__ void finish(const float* raw,Coded x,Weight w,__nv_bfloat16* y,Gate gate,Branches branches,EpilogueKind epilogue) {
 int n=w.rows,cols=epilogue==EpilogueKind::dual_swiglu?n/2:n;
 size_t i=size_t(blockIdx.x)*blockDim.x+threadIdx.x;if(i>=size_t(x.rows)*cols)return;
 int r=i/cols,j=i%cols;float a=value(raw,r,j,n,x,w,branches);
 if(epilogue==EpilogueKind::dual_swiglu) {
  float z=value(raw,r,j+cols,n,x,w,branches);
  y[i]=__float2bfloat16_rn(a/(1.f+expf(-a))*z);
 } else if(epilogue==EpilogueKind::gate) {
  int row=gate.begin+r,mod=0;
  if(gate.row_mod)mod=gate.row_mod[row];
  else for(int k=0;k<gate.count;++k)if(row>=gate.ranges[k].begin&&row<gate.ranges[k].end){mod=gate.ranges[k].mod;break;}
  // Match upstream residual gate: BF16-round projection before gating.
  float v=__bfloat162float(__float2bfloat16_rn(a));
  size_t h=size_t(row)*n+j;
  gate.h[h]=__float2bfloat16_rn(__bfloat162float(gate.h[h])+v*gate.table[size_t(mod)*gate.stride+j]);
 } else y[i]=__float2bfloat16_rn(a);
}
}

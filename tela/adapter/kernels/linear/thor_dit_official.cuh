#pragma once
#include "thor_dit_epilogue_a8.cuh"
#include <stdexcept>
#include <cublasLt.h>
#include "kernels/linear/tela_thor_algo.hpp"
#include "kernels/linear/nvfp4_format.h"
namespace h3::linear::nvfp4::thor_dit {
__device__ size_t swidx(int r,int k,int kb){return (((((size_t(r/128)*(kb/4)+k/4)*32+(r&31))*4+((r&127)/32))*4)+(k&3));}
__global__ void swizzle(const uint8_t* src,uint8_t* dst,int rows,int padded,int kb,int stride){
 size_t i=size_t(blockIdx.x)*blockDim.x+threadIdx.x;if(i>=size_t(padded)*kb)return;
 int r=i/kb,k=i%kb;dst[swidx(r,k,kb)]=r<rows?src[(size_t(k/4)*stride+r)*4+k%4]:0;
}

// Same NVFP4 -> MXFP8 block conversion as upstream Tela A8 (two 16-value groups).
// Caller owns temporary codes/scales; never changes source weights.
__global__ void convert_a8_weight(const uint8_t* src,const uint8_t* sf,uint8_t* dst,uint8_t* ds,int rows,int padded,int k,int stride){
 size_t i=size_t(blockIdx.x)*blockDim.x+threadIdx.x;int kb=k/32;
 if(i>=size_t(padded)*kb)return;
 int r=i/kb,b=i%kb;
 float s0=0,s1=0;
 if(r<rows){
  s0=decode_ue4m3(sf[(size_t((2*b)/4)*stride+r)*4+(2*b)%4]);
  s1=decode_ue4m3(sf[(size_t((2*b+1)/4)*stride+r)*4+(2*b+1)%4]);
 }
 float s=fmaxf(s0,s1);
 uint8_t e=encode_ue8m0_ceil(s*(6.f/448.f));
 float inv=s>0?1.f/decode_ue8m0(e):0.f;
 ds[swidx(r,b,kb)]=e;
 for(int j=0;j<32;++j){
  uint8_t c=r<rows?src[size_t(r)*k/2+b*16+j/2]:0;
  float v=decode_e2m1((c>>(4*(j%2)))&15)*((j<16?s0:s1)*inv);
  dst[size_t(r)*k+b*32+j]=encode_e4m3(v);
 }
}
__global__ void swizzle_a8(const uint8_t* src,uint8_t* dst,int rows,int padded,int kb,int stride){
 size_t i=size_t(blockIdx.x)*blockDim.x+threadIdx.x;if(i>=size_t(padded)*kb)return;
 int r=i/kb,b=i%kb;
 dst[swidx(r,b,kb)]=r<rows?src[(size_t(b/2)*stride+r)*2+b%2]:127;
}
inline size_t a8_codes_bytes(int r,int k){return ((size_t(r)+127)&~size_t(127))*k;}
inline size_t a8_scale_bytes(int r,int k){return ((size_t(r)+127)&~size_t(127))*size_t(k/32);}
// Official cuBLASLt only. All GPU scratch belongs to the caller.
struct SharedScratch {
 uint8_t* xcodes;uint8_t* wcodes;uint8_t* xscale;uint8_t* wscale;float* raw;void* workspace;size_t workspace_bytes;
};
inline size_t pad128(int n){return (size_t(n)+127)&~size_t(127);}
inline size_t codes_bytes(int r,int k){return pad128(r)*k/2;}
inline size_t scale_bytes(int r,int k){return pad128(r)*(k/16);}
inline void ck(cudaError_t e){if(e!=cudaSuccess)throw std::runtime_error(cudaGetErrorString(e));}
inline void official_gemm(EpilogueKind kind,const Coded& x,const Weight& w,__nv_bfloat16* y,Gate gate,Branches br,SharedScratch mem,cudaStream_t st,bool a8=false){
 int m=x.rows,n=w.rows,k=w.cols,kb=k/16;
 if(!m||!n)return;
 if(m<0||n<0||x.cols!=k||k<=0||k%64||x.hadamard!=w.hadamard||!x.codes||!w.codes||(!a8&&!x.scale)||!w.scale||!x.block_scale||!w.block_scale||x.group_size!=(a8?32:16)||br.count<0||br.count>4)throw std::invalid_argument("Tela NVFP4 shared adapter: shape/format");
 if(w.rank!=x.rank||(w.rank&&(!x.lora_t||!w.lora_up)))throw std::invalid_argument("Tela NVFP4 shared adapter: low rank");
 if(kind==EpilogueKind::dual_swiglu&&(w.bias||n%2))throw std::invalid_argument("Tela NVFP4 shared adapter: dual");
 if(kind==EpilogueKind::gate&&(!gate.h||!gate.table||(!gate.ranges&&!gate.row_mod)))throw std::invalid_argument("Tela NVFP4 shared adapter: gate");
 if(kind!=EpilogueKind::gate&&!y)throw std::invalid_argument("Tela NVFP4 shared adapter: output");
 int xs=x.scale_stride?x.scale_stride:(a8?(m+7)&~7:(m+3)&~3),ws=w.scale_stride?w.scale_stride:(n+3)&~3;
 if(xs<m||ws<n)throw std::invalid_argument("Tela NVFP4 shared adapter: stride");
 if(a8){
  if(k%128)throw std::invalid_argument("MXFP8 requires K multiple of 128 for this layout");
  ck(cudaMemsetAsync(mem.xcodes,0,a8_codes_bytes(m,k),st));
  ck(cudaMemcpyAsync(mem.xcodes,x.codes,size_t(m)*k,cudaMemcpyDeviceToDevice,st));
  swizzle_a8<<<(a8_scale_bytes(m,k)+255)/256,256,0,st>>>(x.block_scale,mem.xscale,m,pad128(m),k/32,xs);
  convert_a8_weight<<<(a8_scale_bytes(n,k)+255)/256,256,0,st>>>(static_cast<const uint8_t*>(w.codes),w.block_scale,mem.wcodes,mem.wscale,n,pad128(n),k,ws);
 }else{
 ck(cudaMemsetAsync(mem.xcodes,0,codes_bytes(m,k),st));
 ck(cudaMemcpyAsync(mem.xcodes,x.codes,size_t(m)*k/2,cudaMemcpyDeviceToDevice,st));
 ck(cudaMemsetAsync(mem.wcodes,0,codes_bytes(n,k),st));
 ck(cudaMemcpyAsync(mem.wcodes,w.codes,size_t(n)*k/2,cudaMemcpyDeviceToDevice,st));
 swizzle<<<(scale_bytes(m,k)+255)/256,256,0,st>>>(x.block_scale,mem.xscale,m,pad128(m),kb,xs);
 swizzle<<<(scale_bytes(n,k)+255)/256,256,0,st>>>(w.block_scale,mem.wscale,n,pad128(n),kb,ws);
 }
 ck(cudaGetLastError());
 // Column-major TN with swapped operands produces row-major output.
 if(n%8||!mem.workspace||!mem.workspace_bytes)throw std::invalid_argument("unaligned output or missing workspace");
 struct Desc{cublasLtHandle_t h{};cublasLtMatmulDesc_t d{};cublasLtMatrixLayout_t a{},b{},c{};cublasLtMatmulPreference_t p{};
 ~Desc(){if(p)cublasLtMatmulPreferenceDestroy(p);if(c)cublasLtMatrixLayoutDestroy(c);if(b)cublasLtMatrixLayoutDestroy(b);if(a)cublasLtMatrixLayoutDestroy(a);if(d)cublasLtMatmulDescDestroy(d);if(h)cublasLtDestroy(h);}} d;
 auto lt=[](cublasStatus_t e){if(e!=CUBLAS_STATUS_SUCCESS)throw std::runtime_error("cuBLASLt status "+std::to_string(int(e)));};
 int mp=(m+15)&~15;
 lt(cublasLtCreate(&d.h));lt(cublasLtMatmulDescCreate(&d.d,CUBLAS_COMPUTE_32F,CUDA_R_32F));
 auto t=CUBLAS_OP_T,nn=CUBLAS_OP_N;auto mode=a8?CUBLASLT_MATMUL_MATRIX_SCALE_VEC32_UE8M0:CUBLASLT_MATMUL_MATRIX_SCALE_VEC16_UE4M3; auto type=a8?CUDA_R_8F_E4M3:CUDA_R_4F_E2M1;
 lt(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_TRANSA,&t,sizeof(t)));
 lt(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_TRANSB,&nn,sizeof(nn)));
 lt(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_A_SCALE_MODE,&mode,sizeof(mode)));
 lt(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_B_SCALE_MODE,&mode,sizeof(mode)));
 lt(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_A_SCALE_POINTER,&mem.wscale,sizeof(mem.wscale)));
 lt(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_B_SCALE_POINTER,&mem.xscale,sizeof(mem.xscale)));
 lt(cublasLtMatrixLayoutCreate(&d.a,type,k,n,k));lt(cublasLtMatrixLayoutCreate(&d.b,type,k,mp,k));lt(cublasLtMatrixLayoutCreate(&d.c,CUDA_R_32F,n,mp,n));
 lt(cublasLtMatmulPreferenceCreate(&d.p));lt(cublasLtMatmulPreferenceSetAttribute(d.p,CUBLASLT_MATMUL_PREF_MAX_WORKSPACE_BYTES,&mem.workspace_bytes,sizeof(mem.workspace_bytes)));
 float alpha=1.f,beta=0.f;
 thor_foundation::Operation op{d.h,d.d,d.a,d.b,d.c,d.c,mem.wcodes,mem.xcodes,mem.raw,mem.raw,mem.workspace,mem.workspace_bytes,st,"",a8?"tela-mxfp8-fp32":"tela-nvfp4-fp32"};
 auto algo=thor_algo::raw_plan(op,mp,n,k,&alpha,&beta,size_t(mp)*n*4,[&](){
  cublasLtMatmulHeuristicResult_t h{};int count=0;lt(cublasLtMatmulAlgoGetHeuristic(d.h,d.d,d.a,d.b,d.c,d.c,d.p,1,&h,&count));if(!count)throw std::runtime_error("No official NVFP4 algorithm");return h.algo;});
 lt(cublasLtMatmul(d.h,d.d,&alpha,mem.wcodes,d.a,mem.xcodes,d.b,&beta,mem.raw,d.c,mem.raw,d.c,&algo,mem.workspace,mem.workspace_bytes,st));
  size_t num=size_t(m)*(kind==EpilogueKind::dual_swiglu?n/2:n);
 finish<<<(num+255)/256,256,0,st>>>(mem.raw,x,w,y,gate,br,kind);
 ck(cudaGetLastError());
}
}

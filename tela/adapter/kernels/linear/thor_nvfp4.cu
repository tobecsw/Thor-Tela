// Thor SM110 NVFP4 adapter, cuBLASLt layout based on tu95/pico-thor-qwen4 MIT.
#include "core/check.h"
#include "kernels/linear/linear.h"
#include "kernels/linear/nvfp4_format.h"
#include "nn/ctx.h"
#include <cublasLt.h>
#include "kernels/linear/tela_thor_algo.hpp"
#include <stdexcept>
#include <string>
namespace h3::text_encoder::thor {
namespace {
void ltcheck(cublasStatus_t s){if(s!=CUBLAS_STATUS_SUCCESS)throw std::runtime_error("Thor NVFP4 cuBLASLt: "+std::to_string(int(s)));}
__device__ size_t swidx(int r,int k,int kb){return (((((size_t(r/128)*(kb/4)+k/4)*32+(r&31))*4+((r&127)/32))*4)+(k&3));}
__global__ void swizzle(const uint8_t* src,uint8_t* dst,int rows,int padded,int kb,int stride){
 size_t i=size_t(blockIdx.x)*blockDim.x+threadIdx.x;if(i>=size_t(padded)*kb)return;
 int r=i/kb,k=i%kb;dst[swidx(r,k,kb)]=r<rows?src[(size_t(k/4)*stride+r)*4+k%4]:0;
}
__global__ void nibble(uint8_t* x,size_t n){size_t i=size_t(blockIdx.x)*blockDim.x+threadIdx.x;if(i<n)x[i]=(x[i]>>4)|(x[i]<<4);}
__global__ void comfy_scales(const uint8_t* in,uint8_t* out,int rows,int total,int kb,int offset,float ratio){
 size_t i=size_t(blockIdx.x)*blockDim.x+threadIdx.x;if(i>=size_t(rows)*kb)return;
 int r=i/kb,k=i%kb;auto q=in[swidx(r,k,kb)];
 if(ratio!=1.f)q=linear::nvfp4::encode_ue4m3(linear::nvfp4::decode_ue4m3(q)*ratio);
 out[(size_t(k/4)*total+offset+r)*4+k%4]=q;
}
__global__ void finish(const __nv_bfloat16* raw,__nv_bfloat16* y,const float* xs,const float* ws,int m,int n,bool glu){
 int cols=glu?n/2:n;size_t i=size_t(blockIdx.x)*blockDim.x+threadIdx.x;if(i>=size_t(m)*cols)return;
 int r=i/cols,j=i%cols;float s=xs[r]*(*ws);float a=__bfloat162float(raw[size_t(r)*n+j])*s;
 if(glu){float z=__bfloat162float(raw[size_t(r)*n+j+cols])*s;a=(a/(1.f+expf(-a)))*z;}
 y[i]=__float2bfloat16_rn(a);
}
struct Lt {cublasLtHandle_t h{};Lt(){ltcheck(cublasLtCreate(&h));}~Lt(){cublasLtDestroy(h);}};
struct Desc {cublasLtMatmulDesc_t d{};cublasLtMatrixLayout_t a{},b{},c{};cublasLtMatmulPreference_t p{};
 ~Desc(){if(p)cublasLtMatmulPreferenceDestroy(p);if(c)cublasLtMatrixLayoutDestroy(c);if(b)cublasLtMatrixLayoutDestroy(b);if(a)cublasLtMatrixLayoutDestroy(a);if(d)cublasLtMatmulDescDestroy(d);}};
}
void swap_codes(uint8_t* x,size_t n,cudaStream_t st){nibble<<<(n+255)/256,256,0,st>>>(x,n);CUDA_CHECK(cudaGetLastError());}
void pack_comfy(const uint8_t* in,uint8_t* out,int rows,int total,int cols,int offset,float ratio,cudaStream_t st){
 if(rows%128||total%128||cols%64)throw std::runtime_error("Thor NVFP4 unaligned projection");
 size_t n=size_t(rows)*(cols/16);comfy_scales<<<(n+255)/256,256,0,st>>>(in,out,rows,total,cols/16,offset,ratio);CUDA_CHECK(cudaGetLastError());
}
void gemm(nn::Ctx& c,const linear::Coded& x,const linear::Weight& w,__nv_bfloat16* y,bool glu){
 auto scope=c.scope();int m=x.rows,n=w.rows,k=w.cols,kb=k/16,mp=(m+15)&~15,ms=(m+127)&~127,ns=(n+127)&~127;
 if(m<=0||n<=0||k%64||n%16)throw std::runtime_error("Thor NVFP4 invalid shape");
 auto xc=c.alloc_ws(size_t(mp)*k/2);auto xs=c.alloc_ws(size_t(ms)*kb);auto ws=c.alloc_ws(size_t(ns)*kb);
 auto raw=c.alloc<__nv_bfloat16>(mp,n);auto work=c.alloc_ws(4ul<<20);
 if(c.is_measuring())return;
 if(!x.scale||!w.scale||!x.block_scale||!w.block_scale||x.rank||w.rank||w.bias||x.group_size!=16)throw std::runtime_error("Thor NVFP4 unsupported weight variant");
 auto st=c.stream;
 CUDA_CHECK(cudaMemsetAsync(xc.data,0,xc.bytes,st));
 CUDA_CHECK(cudaMemcpyAsync(xc.data,x.codes,size_t(m)*k/2,cudaMemcpyDeviceToDevice,st));
 swizzle<<<(xs.bytes+255)/256,256,0,st>>>(x.block_scale,(uint8_t*)xs.data,m,ms,kb,x.scale_stride);
 swizzle<<<(ws.bytes+255)/256,256,0,st>>>(w.block_scale,(uint8_t*)ws.data,n,ns,kb,(n+3)&~3);
 CUDA_CHECK(cudaGetLastError());
 static thread_local Lt lt;Desc d;
 ltcheck(cublasLtMatmulDescCreate(&d.d,CUBLAS_COMPUTE_32F,CUDA_R_32F));
 auto trans=CUBLAS_OP_T,non=CUBLAS_OP_N;auto mode=CUBLASLT_MATMUL_MATRIX_SCALE_VEC16_UE4M3;
 ltcheck(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_TRANSA,&trans,sizeof(trans)));
 ltcheck(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_TRANSB,&non,sizeof(non)));
 ltcheck(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_A_SCALE_MODE,&mode,sizeof(mode)));
 ltcheck(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_B_SCALE_MODE,&mode,sizeof(mode)));
 ltcheck(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_A_SCALE_POINTER,&ws.data,sizeof(ws.data)));
 ltcheck(cublasLtMatmulDescSetAttribute(d.d,CUBLASLT_MATMUL_DESC_B_SCALE_POINTER,&xs.data,sizeof(xs.data)));
 ltcheck(cublasLtMatrixLayoutCreate(&d.a,CUDA_R_4F_E2M1,k,n,k));ltcheck(cublasLtMatrixLayoutCreate(&d.b,CUDA_R_4F_E2M1,k,mp,k));ltcheck(cublasLtMatrixLayoutCreate(&d.c,CUDA_R_16BF,n,mp,n));
 ltcheck(cublasLtMatmulPreferenceCreate(&d.p));ltcheck(cublasLtMatmulPreferenceSetAttribute(d.p,CUBLASLT_MATMUL_PREF_MAX_WORKSPACE_BYTES,&work.bytes,sizeof(work.bytes)));
 float alpha=1,beta=0;
 thor_foundation::Operation op{lt.h,d.d,d.a,d.b,d.c,d.c,w.codes,xc.data,raw.data,raw.data,work.data,work.bytes,st,"","tela-te-nvfp4-bf16"};
 auto algo=thor_algo::raw_plan(op,mp,n,k,&alpha,&beta,size_t(mp)*n*2,[&](){
  cublasLtMatmulHeuristicResult_t h{};int count=0;ltcheck(cublasLtMatmulAlgoGetHeuristic(lt.h,d.d,d.a,d.b,d.c,d.c,d.p,1,&h,&count));if(!count)throw std::runtime_error("Thor NVFP4 no GEMM algorithm");return h.algo;});
 ltcheck(cublasLtMatmul(lt.h,d.d,&alpha,w.codes,d.a,xc.data,d.b,&beta,raw.data,d.c,raw.data,d.c,&algo,work.data,work.bytes,st));
 size_t elements=size_t(m)*(glu?n/2:n);finish<<<(elements+255)/256,256,0,st>>>(raw.data,y,x.scale,w.scale,m,n,glu);CUDA_CHECK(cudaGetLastError());
}
}

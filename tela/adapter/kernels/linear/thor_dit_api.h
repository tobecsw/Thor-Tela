#pragma once
#include "kernels/linear/nvfp4_internal.h"
namespace h3::linear::nvfp4::thor_dit {
bool active(Format fmt, Path path) noexcept;
size_t scratch_bytes(int m,int n,int k,bool a8=false);
void launch(detail::EpilogueKind kind,const Coded& x,const Weight& w,__nv_bfloat16* y,Gate gate,
            void* scratch,size_t bytes,cudaStream_t stream,const SwiGLUBranch* branches=nullptr,int count=0,bool a8=false);
}

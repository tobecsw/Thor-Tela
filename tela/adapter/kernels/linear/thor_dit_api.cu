#include "kernels/linear/thor_dit_api.h"
#include "kernels/linear/thor_dit_official.cuh"
#include "core/bump.h"
namespace h3::linear::nvfp4::thor_dit {
bool active(Format fmt, Path path) noexcept {
 if(fmt!=Format::nvfp4||(path!=Path::base&&path!=Path::w4a8))return false;
 int d=0,major=0,minor=0;
 return cudaGetDevice(&d)==cudaSuccess &&
        cudaDeviceGetAttribute(&major,cudaDevAttrComputeCapabilityMajor,d)==cudaSuccess &&
        cudaDeviceGetAttribute(&minor,cudaDevAttrComputeCapabilityMinor,d)==cudaSuccess && major==11 && minor==0;
}
static SharedScratch allocate(h3::Bump& b,int m,int n,int k,bool a8) {
 if(m<=0||n<=0||k<=0||k%(a8?128:64)||n%8)throw std::invalid_argument("Thor NVFP4 invalid shape");
 return {b.alloc<uint8_t>((a8?a8_codes_bytes(m,k):codes_bytes(m,k))),b.alloc<uint8_t>((a8?a8_codes_bytes(n,k):codes_bytes(n,k))),
         b.alloc<uint8_t>((a8?a8_scale_bytes(m,k):scale_bytes(m,k))),b.alloc<uint8_t>((a8?a8_scale_bytes(n,k):scale_bytes(n,k))),
         b.alloc<float>(size_t((m+15)&~15)*n),b.alloc<std::byte>(16ul<<20),16ul<<20};
}
size_t scratch_bytes(int m,int n,int k,bool a8){auto b=h3::Bump::measure();allocate(b,m,n,k,a8);return b.bytes();}
void launch(detail::EpilogueKind kind,const Coded& x,const Weight& w,__nv_bfloat16* y,Gate gate,
            void* scratch,size_t bytes,cudaStream_t stream,const SwiGLUBranch* branches,int count,bool a8){
 if(!x.rows||!w.rows)return;
 if(count<0||count>4||(count&&!branches))throw std::invalid_argument("Thor NVFP4 invalid branches");
 Branches br{};br.count=count;for(int i=0;i<count;++i)br.values[i]=branches[i];
 auto b=h3::Bump::over(scratch,bytes);auto mem=allocate(b,x.rows,w.rows,w.cols,a8);
 official_gemm(kind,x,w,y,gate,br,mem,stream,a8);
}
}

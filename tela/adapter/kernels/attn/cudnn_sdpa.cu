#include "kernels/attn/cudnn_sdpa.h"
#include "kernels/attn/rows.cuh"
#include "core/check.h"
#include "core/math.h"
namespace tela::attn {
#ifdef H3_USE_CUDNN_SDPA
namespace {
constexpr int k_warps = 8;

__global__ void __launch_bounds__(k_warps * 32)
norm_rope_qkv_inplace_kernel(__nv_bfloat16* q, __nv_bfloat16* k, const __nv_bfloat16* q_norm,
                             const __nv_bfloat16* k_norm, const __nv_bfloat16* rope, float eps,
                             int queries, int rows, long long row_stride, long long head_stride) {
  const int h = blockIdx.x;
  const int warp = threadIdx.x >> 5;
  const int lane = threadIdx.x & 31;
  const int e = blockIdx.y * k_warps + warp;
  if (e >= rows) return;

  if (e < queries) {
    __nv_bfloat16* qp = q + e * row_stride + h * head_stride + 4 * lane;
    float x[4];
    unpack_bf16x4(*reinterpret_cast<const uint2*>(qp), x);
    apply_norm_rope(x, q_norm, rope, eps, e, lane);
    *reinterpret_cast<uint2*>(qp) = pack_bf16x4(x);
  }
  {
    __nv_bfloat16* kp = k + e * row_stride + h * head_stride + 4 * lane;
    float x[4];
    unpack_bf16x4(*reinterpret_cast<const uint2*>(kp), x);
    apply_norm_rope(x, k_norm, rope, eps, e, lane);
    *reinterpret_cast<uint2*>(kp) = pack_bf16x4(x);
  }
}

}
void launch_cudnn_norm_rope(const Args& args, const Source& src, cudaStream_t stream) {
    dim3 grid(args.heads, div_up(args.rows, k_warps));
    norm_rope_qkv_inplace_kernel<<<grid, k_warps * 32, 0, stream>>>(
        const_cast<__nv_bfloat16*>(src.q), const_cast<__nv_bfloat16*>(src.k), src.q_norm, src.k_norm, src.rope,
        src.eps, src.queries, args.rows, src.row_stride, src.head_stride);
    CUDA_CHECK(cudaGetLastError());
}
#endif
}

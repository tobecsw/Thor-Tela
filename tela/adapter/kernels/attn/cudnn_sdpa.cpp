#include "kernels/attn/cudnn_sdpa.h"

#include "core/check.h"
#include "core/math.h"

#ifdef H3_USE_CUDNN_SDPA
#include <cudnn_frontend.h>
#include "kernels/attn/thor_cudnn_plan.hpp"
#include "kernels/linear/tela_thor_algo.hpp"
#include <cstring>
#include <map>
#include <memory>
#include <mutex>
#include <tuple>
#include <unordered_map>
#endif

namespace tela::attn {

#ifdef H3_USE_CUDNN_SDPA
void launch_cudnn_norm_rope(const Args&, const Source&, cudaStream_t);
#endif

#ifdef H3_USE_CUDNN_SDPA
namespace {

namespace fe = cudnn_frontend;

struct CachedGraph {
  std::unique_ptr<fe::graph::Graph> graph;
  int64_t ws_bytes = 0;
  bool ok = false;
  bool profiled=false;
  int64_t selected=-1;
  std::string key;
};

struct CudnnSdpaState {
  std::mutex mu;
  cudnnHandle_t handle = nullptr;
  bool init_failed = false;
  using Key=std::tuple<int,int,int,long long,long long,int,size_t,uint64_t>;
  std::map<Key, CachedGraph> cache;

  cudnnHandle_t ensure_handle() {
    if (handle) return handle;
    if (init_failed) return nullptr;
    if (cudnnCreate(&handle) != CUDNN_STATUS_SUCCESS) {
      init_failed = true;
      handle = nullptr;
    }
    return handle;
  }

  CachedGraph* get_or_build(int queries, int rows, int heads, long long row_stride, long long head_stride,
                            bool is_capturing,int dev,size_t budget,uint64_t align) {
    const Key key{queries,rows,heads,row_stride,head_stride,dev,budget,align};
    auto it = cache.find(key);
    if (it != cache.end()) return it->second.ok ? &it->second : nullptr;
    if (is_capturing) return nullptr;

    cudnnHandle_t h = ensure_handle();
    if (!h) return nullptr;

    CachedGraph entry;
    auto g = std::make_unique<fe::graph::Graph>();
    g->set_io_data_type(fe::DataType_t::BFLOAT16)
        .set_intermediate_data_type(fe::DataType_t::FLOAT)
        .set_compute_data_type(fe::DataType_t::FLOAT);

    const int64_t B = 1, H = heads, Sq = queries, Skv = rows, D = head_dim;
    const int64_t out_row_stride = H * D;

    auto Q = g->tensor(fe::graph::Tensor_attributes()
                           .set_name("Q")
                           .set_uid(1)
                           .set_dim({B, H, Sq, D})
                           .set_stride({Sq * row_stride, head_stride, row_stride, 1}));
    auto K = g->tensor(fe::graph::Tensor_attributes()
                           .set_name("K")
                           .set_uid(2)
                           .set_dim({B, H, Skv, D})
                           .set_stride({Skv * row_stride, head_stride, row_stride, 1}));
    auto V = g->tensor(fe::graph::Tensor_attributes()
                           .set_name("V")
                           .set_uid(3)
                           .set_dim({B, H, Skv, D})
                           .set_stride({Skv * row_stride, head_stride, row_stride, 1}));

    auto sdpa_opts = fe::graph::SDPA_attributes()
                         .set_name("sdpa")
                         .set_generate_stats(false)
                         .set_attn_scale(0.08838834764831845f);
    auto [O, Stats] = g->sdpa(Q, K, V, sdpa_opts);
    O->set_output(true)
        .set_uid(4)
        .set_dim({B, H, Sq, D})
        .set_stride({Sq * out_row_stride, D, out_row_stride, 1});

    bool ok = !g->validate().is_bad() && !g->build_operation_graph(h).is_bad() &&
              !g->create_execution_plans({fe::HeurMode_t::A}).is_bad() && !g->check_support(h).is_bad() &&
              !g->build_plans(h).is_bad();
    int64_t ws = 0;
    if (ok) ok = !g->get_workspace_size(ws).is_bad();
    entry.ok = ok;
    entry.ws_bytes = ws;
    if (ok) {
      entry.graph=std::move(g);
      if(thor_algo::enabled()){
        auto& cfg=thor_algo::config();cudaDeviceProp prop{};int driver=0,runtime=0;
        if(cudaGetDeviceProperties(&prop,dev)==cudaSuccess&&cudaDriverGetVersion(&driver)==cudaSuccess&&cudaRuntimeGetVersion(&runtime)==cudaSuccess){
          std::ostringstream keystr;
          keystr<<"THOR-SDPA1|"<<cfg.tag<<"|"<<driver<<"|"<<runtime<<"|"<<cudnnGetVersion()<<"|"<<thor_foundation::hex(&prop.uuid,sizeof(prop.uuid))<<"|"<<queries<<"|"<<rows<<"|"<<heads<<"|"<<row_stride<<"|"<<head_stride<<"|"<<budget<<"|"<<align<<"|BF16-FP32-scale-1sqrt128";
          entry.key=keystr.str();
        }
      }
    }
    auto [ins, _] = cache.emplace(key, std::move(entry));
    return ins->second.ok ? &ins->second : nullptr;
  }
};

CudnnSdpaState& sdpa_state() {
  static CudnnSdpaState state;
  return state;
}

}  // namespace

bool try_attend_dense_cudnn(const Args& args, const Source& src, cudaStream_t stream) {
  if (src.reuse_tail || args.rows <= 0 || src.queries <= 0 || args.heads <= 0) return false;
  if (args.qkv == nullptr || args.out == nullptr) return false;

  cudaStreamCaptureStatus cap_status = cudaStreamCaptureStatusNone;
  const bool is_capturing = (cudaStreamIsCapturing(stream, &cap_status) == cudaSuccess &&
                             cap_status != cudaStreamCaptureStatusNone);

  auto& st = sdpa_state();
  std::lock_guard<std::mutex> lock(st.mu);
  int dev=0;CUDA_CHECK(cudaGetDevice(&dev));
  uint64_t align=0;for(auto p:{static_cast<const void*>(src.q),static_cast<const void*>(src.k),static_cast<const void*>(src.v),static_cast<const void*>(args.out),static_cast<const void*>(args.workspace)})align=(align<<9)|thor_foundation::alignment(p);
  CachedGraph* cg=st.get_or_build(src.queries,args.rows,args.heads,src.row_stride,src.head_stride,is_capturing,dev,args.workspace_bytes,align);
  if (!cg || !cg->graph) return false;
  if (cg->ws_bytes > 0 && static_cast<std::size_t>(cg->ws_bytes) > args.workspace_bytes) return false;

  if (src.input == Input::qkv) {
    launch_cudnn_norm_rope(args, src, stream);
  }

  if (cudnnSetStream(st.handle, stream) != CUDNN_STATUS_SUCCESS) return false;
  std::unordered_map<int64_t, void*> vpack = {
      {1, const_cast<__nv_bfloat16*>(src.q)},
      {2, const_cast<__nv_bfloat16*>(src.k)},
      {3, const_cast<__nv_bfloat16*>(src.v)},
      {4, args.out},
  };
  void* ws=cg->ws_bytes>0?args.workspace:nullptr;
  const auto& cfg=thor_algo::config();
  // New plan search is a maintenance-only initialization operation. Normal
  // model execution retains the original graph unless a matching cache exists.
  if(!is_capturing&&!cg->profiled&&!cg->key.empty()){
    cg->profiled=true;
    auto& graph=*cg->graph;
    const auto path=std::filesystem::path(cfg.dir)/("sdpa-"+thor_foundation::file_id(cg->key)+".txt");
    std::string orig;int64_t original=-1;
    if(!graph.get_plan_name(orig).is_bad()){
      for(int64_t i=0;i<graph.get_execution_plan_count();i++){
        std::string name;int64_t bytes=0;
        if(!graph.get_plan_name_at_index(i,name).is_bad()&&name==orig&&!graph.get_workspace_size_plan_at_index(i,bytes).is_bad()&&bytes==cg->ws_bytes){
          if(original!=-1){original=-1;break;}original=i;
        }
      }
    }
    if(original>=0){
      cg->selected=original;
      auto run=[&](int64_t i){return !graph.execute_plan_at_index(st.handle,vpack,args.workspace,i<0?original:i).is_bad();};
      // Work in the caller's output before it is consumed; q/k were normalized
      // once above, never re-normalize during candidate timing.
      size_t bytes=size_t(src.queries)*args.heads*head_dim*sizeof(__nv_bfloat16);
      if(cfg.mode=="tune"&&bytes>0){
        const bool full=bytes<=(32u<<20);
        const size_t sample=full?bytes:128*256;
        std::vector<unsigned char> ref(sample),actual(sample);
        auto read=[&](auto& buf){
          if(full)CUDA_CHECK(cudaMemcpyAsync(buf.data(),args.out,bytes,cudaMemcpyDeviceToHost,stream));
          else for(size_t i=0;i<128;i++){size_t off=((bytes-256)*i/127)&~size_t(1);CUDA_CHECK(cudaMemcpyAsync(buf.data()+i*256,reinterpret_cast<unsigned char*>(args.out)+off,256,cudaMemcpyDeviceToHost,stream));}
          CUDA_CHECK(cudaStreamSynchronize(stream));
        };
        if(run(-1)){
          read(ref);
          auto verify=[&](int64_t){read(actual);return ref==actual;};
          try {
            if(!run(-1)||!verify(-1))throw std::runtime_error("SDPA original not repeatable");
            auto c=thor_foundation::choose_cudnn(graph,st.handle,stream,args.workspace_bytes,run,verify);
            cg->selected=c.index<0?original:c.index;
            int64_t chosen_ws=0;std::string chosen;
            if(!graph.get_workspace_size_plan_at_index(cg->selected,chosen_ws).is_bad()&&!graph.get_plan_name_at_index(cg->selected,chosen).is_bad()){
              cg->ws_bytes=chosen_ws;
              std::filesystem::create_directories(path.parent_path());
              std::string tmp=path.string()+".XXXXXX";std::vector<char> nm(tmp.begin(),tmp.end());nm.push_back(0);
              int fd=mkstemp(nm.data());
              if(fd>=0){std::ostringstream os;os<<cg->key<<'\n'<<chosen<<'\n'<<chosen_ws<<'\n'<<c.baseline_ms<<' '<<c.selected_ms<<'\n'<<(full?"full":"sampled")<<'\n';auto b=os.str();bool ok=write(fd,b.data(),b.size())==ssize_t(b.size())&&fsync(fd)==0;close(fd);if(!ok||rename(nm.data(),path.c_str())!=0)unlink(nm.data());}
            }
          }catch(const std::exception& e){cg->selected=original;std::cerr<<"SDPA tune rejected "<<e.what()<<"\n";throw;}
        }
      }else if(cfg.mode=="read"){
        std::ifstream f(path);std::string key,name;int64_t needed=0;
        if(f&&std::getline(f,key)&&std::getline(f,name)&&f>>needed&&key==cg->key&&needed>=0&&uint64_t(needed)<=args.workspace_bytes){
          // Original plan wins without building additional plans.
          if(name!=orig||needed!=cg->ws_bytes){
            int64_t match=-1;
            for(int64_t i=0;i<std::min<int64_t>(graph.get_execution_plan_count(),16);i++){
              if(graph.build_plan_at_index(st.handle,i).is_bad())continue;
              std::string n;int64_t b=0;
              if(!graph.get_plan_name_at_index(i,n).is_bad()&&n==name&&!graph.get_workspace_size_plan_at_index(i,b).is_bad()&&b==needed){
                if(match>=0){match=-1;break;}match=i;
              }
            }
            if(match>=0){cg->selected=match;cg->ws_bytes=needed;}
          }
        }
      }
    }
    // Explicit trace independent of TUI output suppression. Only one record
    // per graph key and process, no prompts/weights or user data.
    std::filesystem::create_directories(cfg.dir);
    std::ofstream trace(std::filesystem::path(cfg.dir)/("sdpa-observed-"+thor_foundation::file_id(cg->key)+".log"),std::ios::app);
    trace<<"backend=cudnn-bf16 requested_path="<<int(args.path)<<" q="<<src.queries<<" kv="<<args.rows<<" heads="<<args.heads<<" index="<<cg->selected<<" ws="<<cg->ws_bytes<<"\n";
  }
  ws=cg->ws_bytes>0?args.workspace:nullptr;
  if(cg->selected>=0)return !cg->graph->execute_plan_at_index(st.handle,vpack,ws,cg->selected).is_bad();
  return !cg->graph->execute(st.handle,vpack,ws).is_bad();
}

#else

bool try_attend_dense_cudnn(const Args&, const Source&, cudaStream_t) { return false; }

#endif

}  // namespace tela::attn

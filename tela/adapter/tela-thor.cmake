# Thor/Tela specific build integration, included only for project tela.
# The official upstream CMakeLists.txt remains byte-identical.
if(NOT PROJECT_NAME STREQUAL "tela")
  message(FATAL_ERROR "Thor Tela adapter is intended for tela only")
endif()
if(NOT DEFINED H3_THOR_RUNTIME_ROOT OR NOT DEFINED H3_THOR_CUDNN_FRONTEND)
  message(FATAL_ERROR "Missing explicit Thor runtime or cuDNN frontend")
endif()
if(NOT CMAKE_CUDA_ARCHITECTURES MATCHES "^110a(-real)?$")
  message(FATAL_ERROR "This adapter is validated only for Thor SM110a")
endif()
include_directories(SYSTEM "${H3_THOR_RUNTIME_ROOT}/nvidia-cu130/cu13/include")
function(thor_attach_validated_kernels)
  set(_adapter "${CMAKE_CURRENT_FUNCTION_LIST_DIR}")
  if(NOT TARGET tela_kernels OR NOT TARGET tela_core OR NOT EXISTS "${H3_THOR_RUNTIME_ROOT}/nvidia-cu130/cudnn/lib/libcudnn.so.9")
    message(FATAL_ERROR "Upstream tela target or validated cuDNN missing")
  endif()
  target_include_directories(tela_core PUBLIC "${_adapter}")
  if(TARGET tela_w4a4)
    target_include_directories(tela_w4a4 PRIVATE "${_adapter}")
  endif()
  target_sources(tela_kernels PRIVATE
    "${_adapter}/kernels/attn/cudnn_sdpa.cpp"
    "${_adapter}/kernels/attn/cudnn_sdpa.cu"
    "${_adapter}/kernels/linear/thor_dit_api.cu"
    "${_adapter}/kernels/linear/thor_nvfp4.cu")
  target_compile_definitions(tela_kernels PRIVATE H3_USE_CUDNN_SDPA=1)
  target_include_directories(tela_kernels SYSTEM PRIVATE
    "${H3_THOR_CUDNN_FRONTEND}"
    "${H3_THOR_RUNTIME_ROOT}/nvidia-cu130/cudnn/include"
    "${H3_THOR_RUNTIME_ROOT}/nvidia-cu130/cu13/include")
  target_link_libraries(tela_kernels PUBLIC "${H3_THOR_RUNTIME_ROOT}/nvidia-cu130/cudnn/lib/libcudnn.so.9" CUDA::nvrtc)
  target_link_options(tela_kernels INTERFACE "-Wl,-rpath,${H3_THOR_RUNTIME_ROOT}/nvidia-cu130/cudnn/lib")
  add_compile_definitions(H3_THOR_SM110A_BUILD=1)
endfunction()
cmake_language(DEFER CALL thor_attach_validated_kernels)

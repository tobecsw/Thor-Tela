# Thor-H3 / NVIDIA Thor 专版
tobecsw · 专版适配与优化｜2026-12-17｜AWQ 按层加载实验候选

## 适用范围
基于 sfumato-ai/tela 49afb35b1b6383ce01b79a4842da5cdbe8132ed9 已叠加 Thor-Tela 0.5.22 适配的源码副本。补丁依赖 Thor 已有上下文，不能直接套用裸上游。保留上游版权、致谢和许可。未修改生产安装或上游仓库。

在隔离构建副本核对 native/src/models/qwen3vl/ 下两文件 SHA-256 后，先 git apply --check thor-stream-awq.patch，再 git apply thor-stream-awq.patch，沿用 Thor SM110a 构建。已逐块核对正向结果与板端编译源码相同，逆向还原相同。仅在候选进程设置 TELA_THOR_STREAM_AWQ=1。取消变量恢复默认加载，撤销补丁用 git apply -R thor-stream-awq.patch。不得覆盖现役引擎。

- qwen3vl_weights.cpp  e4744b62d4fc5bf6652756875358c2787f26e92ea30f37514f26295d9dfd301a
- qwen3vl.cpp  7bd242a4e00a21d6eab458bb8eda90ea4769c2b095d29bf35e055a31dc9584ee
- 测试二进制 d42d4e76c7bf6a5009c9aa5595e4f7579f66cebb080bc22bb2416f85f670c73b
- Comfy-Org/MiniMax-H3 qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors 35a88d51044231fe332301d7a62aa81e3f2cba62febeb446e2c1e3e0ef76f2c6

## 验证
Studio 0.5.2，INT8 DiT、8 步、seed 42、768×448、56 帧带音频。每轮重启隔离 Studio，空缓存指空应用缓存，未刷新 OS 页缓存。提交至输出探测约 1 秒轮询粒度。下表单位秒。

|场景|原候选|按层候选|按层候选编码|
|---|---:|---:|---:|
|空缓存首次|117.92|52.33 / 49.20|10.7 / 10.5|
|原词复跑|38.88|38.95|0.0|
|换词，无完整缓存|未独测|52.33|10.9|
|换词，有完整缓存|45.05|45.04|6.8|

receipt.json 的 stream2/result 为首次、换词、原词，stream2cold/result 为独立空缓存，stream1/hit 为新版读取前一轮测试生成的匹配缓存。解码 rawvideo 和 PCM s16le 均逐项对照原候选 SHA-256，45 GiB 池全部归还。完整缓存测试目录已经清理。
启用时仅在 Comfy NVFP4 有预缩放且未找到上游匹配缓存时按层重排，不写整模缓存。该分支不使用语言层常驻缓存。尚未验证图片输入、长视频、常驻服务、其它权重和长时热稳定性，保持显式开关。仅限 NAS 候选。

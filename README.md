\# ComfyUI-Qwen2.1-PE2.0-PGS



Qwen2.1 PE 2.0 提示词增强节点。匹配 ComfyUI-LLM-PGS 的 LLM 加载器。



\## 用法



1\. 用 LLM 加载器加载 PE 模型（GGUF），后端选 \*\*本地模型\*\*

2\. 连接本节点的 `LLM模型` 输入

3\. 填提示词，选模式，运行

4\. 输出 `改写后提示词` 喂给下游



\## 只支持本地后端



本节点只处理 `本地模型` 后端。API 后端请用 ComfyUI-LLM-PGS 的推理节点。


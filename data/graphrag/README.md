# GraphRAG 工作目录

本目录是 `GraphRAG` 的工作根目录，对应 `.env` 中的 `GRAPHRAG_ROOT=./data/graphrag`。

## 目录用途

- `input/`：原始非结构化保险文档
- `settings.yaml`：`graphrag init` 生成的配置文件
- `prompts/`：初始化后生成的提示词模板
- `output/`：索引结果目录

## 初始化

```powershell
& '.\.venv\Scripts\graphrag.exe' init --root .\data\graphrag --force
```

## 建索引

```powershell
& '.\.venv\Scripts\graphrag.exe' index --root .\data\graphrag --verbose
```

## 测试查询

```powershell
& '.\.venv\Scripts\graphrag.exe' query --root .\data\graphrag --method local "安心百万医疗2025 的核心保障是什么？"
& '.\.venv\Scripts\graphrag.exe' query --root .\data\graphrag --method global "当前知识库中的保险公司和产品结构是什么？"
```

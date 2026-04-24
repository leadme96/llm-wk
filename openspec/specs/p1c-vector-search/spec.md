# Spec: 向量搜索（Vector Search）

## Context

当前系统仅支持 TF-IDF 关键词搜索，无法处理语义相似性。用户查询「心脏病」无法匹配「心肌梗死」等同义概念。

**目标：** 引入向量搜索，支持语义相似性检索，与 BM25 融合实现混合搜索。

## Requirements

### R1: 向量嵌入

使用 `sentence-transformers` 生成向量嵌入：

```python
from sentence_transformers import SentenceTransformer

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
model = SentenceTransformer(MODEL_NAME)

def embed_text(text: str) -> np.ndarray:
    return model.encode(text, normalize_embeddings=True)
```

### R2: Faiss 索引

创建 `.state/vectors/` 目录存储 Faiss 索引：

```
.state/vectors/
├── index.faiss      # Faiss 索引文件
├── index.metadata   # 条目 ID 映射 {id: idx, ...}
└── config.json      # 索引配置
```

索引结构：
```python
import faiss

dimension = 384  # MiniLM-L12 输出维度
index = faiss.IndexFlatIP(dimension)  # 内积相似度
```

### R3: 索引构建与更新

- 全量构建：`python tools/vector_search.py --build`
- 增量更新：编译新条目时，检测 hash 变化后更新索引
- 删除处理：条目删除时，标记为无效（lazy deletion）
- 定期重建：防止索引漂移，每周日 05:00 自动重建

### R4: 混合检索融合

实现 Reciprocal Rank Fusion (RRF)：

```python
def rrf_fusion(results_list: list[list], weights: dict[str, float], k: int = 60) -> list:
    """
    RRF 融合，支持加权。

    weights: {"bm25": 0.4, "vector": 0.6, "graph": 0.3}
    results_list 顺序须与 weights 键顺序一致
    """
    scores = defaultdict(float)
    weight_values = list(weights.values())
    for results, weight in zip(results_list, weight_values):
        for rank, doc in enumerate(results, 1):
            scores[doc["id"]] += weight * (1 / (k + rank))
    return sorted(scores.items(), key=lambda x: -x[1])
```

### R5: CLI 工具

```bash
python tools/vector_search.py "心脏病" --top-k 10
python tools/vector_search.py "心脏病" --mode hybrid  # 混合搜索
python tools/vector_search.py --build                 # 构建索引
python tools/vector_search.py --stats                 # 索引统计
```

### R6: API 接口

| 端点 | 方法 | 描述 | 参数 | 成功响应 | 错误响应 |
|------|------|------|------|----------|----------|
| `/api/search` | GET | 搜索 | `q, mode=bm25\|vector\|hybrid, top_k=10` | 200: `[{id, score, snippet}]` | 400 |
| `/api/search/index/rebuild` | POST | 重建索引 | - | 202: `{task_id}` | 500 |

### R7: 配置项

```yaml
# config.yaml
search:
  vector:
    enabled: true
    model: "paraphrase-multilingual-MiniLM-L12-v2"
    dimension: 384
    cache_dir: ".state/vectors/model"  # 模型缓存目录
  hybrid:
    rrf_k: 60
    weights:
      bm25: 0.4
      vector: 0.6
      graph: 0.3
```

---

## Acceptance Criteria

### AC-VEC-001: 向量索引正确构建

```gherkin
GIVEN: wiki/ 目录包含 20 个条目
WHEN: 执行 `python tools/vector_search.py --build`
THEN: .state/vectors/index.faiss 文件创建成功
      AND index.metadata 包含 20 个条目的 ID 映射
      AND 向量维度 = 384
```

### AC-VEC-002: 向量搜索返回语义相关结果

```gherkin
GIVEN: 条目 "心肌梗死" 存在于 wiki/
WHEN: GET /api/search?q=心脏病&mode=vector&top_k=5
THEN: 返回结果包含 "心肌梗死"
      AND score > 0.5 (语义相似度较高)
```

### AC-VEC-003: RRF 融合正确合并结果

```gherkin
GIVEN: BM25 返回 [A, B, C], Vector 返回 [B, D, A]
       weights = [0.4, 0.6]
WHEN: 执行 RRF 融合
THEN: 结果包含 A, B, C, D
      AND B 排名最高（两路都出现）
```

### AC-VEC-004: 混合搜索 API 返回置信度加权结果

```gherkin
GIVEN: 条目 A 置信度 0.9, 条目 B 置信度 0.5
       RRF 原始分数 A=0.8, B=0.9
WHEN: GET /api/search?q=xxx&mode=hybrid
THEN: 最终分数 A = 0.8 * 0.9 = 0.72
      AND 最终分数 B = 0.9 * 0.5 = 0.45
      AND A 排名高于 B
```

### AC-VEC-005: 首次运行自动下载模型

```gherkin
GIVEN: .state/vectors/model/ 目录不存在
WHEN: 执行向量搜索
THEN: 自动下载模型到 cache_dir
      AND 后续运行使用缓存，不重复下载
```

---

## Error Handling

| 场景 | 处理方式 |
|------|----------|
| 模型下载失败（网络错误） | 返回 503，提示 "Model download failed, check network" |
| 模型缓存目录权限不足 | 返回 500，提示 "Permission denied: {cache_dir}" |
| Faiss 索引文件损坏 | 自动重建索引，记录警告 |
| 条目内容为空 | 跳过该条目，记录 info |
| q 参数为空 | 返回 400，提示 "Missing required parameter: q" |
| mode 参数无效 | 返回 400，提示 "Invalid mode: {mode}, expected bm25/vector/hybrid" |

---

## Dependencies

- 新增依赖：`sentence-transformers>=2.2.0`, `faiss-cpu>=1.7.4`
- 模型文件：~118MB，首次运行下载
- 依赖 P1a 置信度评分（用于最终排序加权）

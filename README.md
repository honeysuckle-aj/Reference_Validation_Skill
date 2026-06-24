# Reference Validation Skill

验证学术 PDF 中所有参考文献的真实性。两阶段流程：Python 提取 + Claude WebSearch 验证。

## 依赖

| 依赖 | 用途 | 安装 |
|------|------|------|
| `pymupdf` | PDF 文本提取 | `pip install pymupdf` |
| Claude Code | WebSearch 逐条验证 | — |

无其他外部 API 依赖（不需要 DeepSeek / OpenAI key）。

## 安装

```bash
# 唯一需要安装的 Python 包
pip install pymupdf
```

将 `reference_validation_skill/` 放在项目目录下即可，Claude Code 通过 `/reference-validation` 调用。

## 主要流程

```
Phase 1 (Python, 零 token)
  run_pipeline.py → 提取 PDF 参考文献区段文本
  输出: ref_validation/{name}_refs_text.txt + {name}_meta.json

Phase 2 (Claude + Python)
  读取参考文献文本 → 解析为结构化列表 ({name}_extracted_refs.json)
  WebSearch 逐条验证（每条一次搜索，不批量approve）
  附加完整性核对:
    - arXiv ID 核对 (WebFetch arxiv.org/abs/{id}，始终开启)
    - venue 一致性弱标注 (仅明显冲突时标红，始终开启)
    - evidence URL 可达性 (可选，启动时询问是否开启)
  输出: ref_validation/{name}_results.json
  report_generator.py → 生成颜色编码 MD 报告
  输出: ref_validation/{name}_VALIDATION_REPORT.md
```

> **启动时**会问一次是否开启 evidence URL 可达性核对（较慢、更费 token，默认关闭）。arXiv ID 核对与 venue 弱标注开销小，始终开启。

## 使用方式

```bash
# 通过 Claude Code skill 调用
/reference-validation path/to/paper.pdf

# 或手动运行 Phase 1
python reference_validation_skill/run_pipeline.py paper.pdf -o ref_validation/
```

## 输出

所有输出存放在 PDF 所在目录的 `ref_validation/` 子目录下：

```
paper_dir/
├── paper.pdf
└── ref_validation/
    ├── paper_refs_text.txt          # 参考文献原始文本
    ├── paper_meta.json              # PDF 元数据
    ├── paper_extracted_refs.json    # 结构化引用列表
    ├── paper_results.json           # 验证结果
    └── paper_VALIDATION_REPORT.md   # 最终报告（🟢/🔴/🟡）
```

## 报告示例

```markdown
## 📊 Summary

| Status | Count | Percentage |
|--------|-------|------------|
| ✅ REAL | 65 | 100.0% |
| ❌ HALLUCINATION | 0 | 0.0% |
| **Total** | **65** | **100%** |

### ✅ Reference #1 — REAL | 🎯 Directly Relevant
- **Title**: Document restoration using 3d shape...
- **Authors**: Brown M., Seales W.
- **Evidence**: https://doi.org/10.1109/ICCV.2001.937649
```

## 文件结构

```
reference_validation_skill/
├── README.md                     # 本文件
├── SKILL.md                      # Claude Code skill 指令
├── run_pipeline.py               # Phase 1: PDF 文本提取
└── tools/
    ├── pdf_extractor.py          # PyMuPDF 封装（文本提取 + 参考文献定位）
    └── report_generator.py       # MD 报告生成（双维度判定）
```

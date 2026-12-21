# 插件文本基础包候选 r4

状态：隔离候选，未激活到正式 `uit-packs`，未发布 GitHub Release。

- 提取目标：2,083 个可下载目标
- 已生成目录：2,032 个
- 有文本包：1,848 个
- 空提取目录：184 个
- 提取文本：464,078 条，分为 entries 235,774、resources 226,260、attributes 2,044
- 通过严格翻译门禁：78,148 条，覆盖 16.84%
- 保留原文：385,978 条
- 候选压缩包：`FireGaze-extracted-base-candidate-r4.zip`
- SHA-256：见同目录 `FireGaze-extracted-base-candidate-r4.zip.sha256`

门禁拒绝了坏 JSON、替换字符、占位符不一致、无中文和中英混译候选。详细计数见 `quality-report.json`。`index.json` 已按 `scripts/uit_index.py` 生成，包含 1,848 个插件。

该包仍需逐插件术语审校和显示层验收。没有把候选包写入正式词库，也没有把离线提取或翻译统计当作实机显示通过。

---
name: resume-builder
description: 帮助用户构建、编辑、导出单页 A4 中文简历。支持数据模块化编辑(YAML)、Web 可视化编辑器、Chrome headless 渲染成 PDF、以及 PDF 文本层修复(ATS 兼容)。Trigger 关键词:简历、CV、resume、编辑简历、生成简历、导出 PDF、单页简历、模板简历、投递简历。
---

# resume-builder — 单页 A4 简历构建 skill

## 什么时候用这个 skill

当用户请求以下任一场景时,应加载并使用本 skill:
- 「帮我做/做一份/生成一份简历」
- 「编辑我的简历」「改简历某一部分」
- 「把简历导出成 PDF」
- 「有没有简历模板」
- 「用 YAML 结构化管理我的简历数据」
- 提到「CV」「resume」「投递」「求职」等意图

## skill 提供了什么

一个完整的数据驱动简历系统,包含:
- **模块化 YAML 数据**(8 份文件,分头部 / 教育 / 工作 / 实习 / 项目 / 总结)
- **Chrome headless 渲染管线**(HTML+CSS → PDF)
- **PDF 文本层修复脚本**(修 Chrome macOS 的 CJK ToUnicode bug,让 ATS 能正确读取中文)
- **Web 可视化编辑器**(本地起 http.server,浏览器编辑 YAML + 一键渲染 + 预览)
- **成品单页 A4 PDF + ATS 友好 .txt 副本 + 预览 PNG**

## 视觉风格

- 深灰主色 + 金色强调色(#b08d57)
- 姓名 20pt / 主体 8.8pt / 行高 1.46
- 顶部 grid 布局:左侧姓名 / tagline / 联系方式 + 右侧独立列头像(不重叠)
- 5 大节:教育 / 工作 / 实习 / 项目 · AI / 个人总结
- 每节:金色左色条 + 标题;节内 4 个工作子模块用浅金色底纹标签区分
- Bullet:金色小菱形 ◆ + 加粗领头词 + 主体正文

## 目录结构

```
resume-builder/
├── SKILL.md                        # 本文件(skill 元数据)
├── README.md                       # 详细使用说明(给人看)
├── data/                           ⭐ 用户编辑这里
│   ├── profile.yaml                # 头部:姓名/tagline/联系方式/头像
│   ├── education.yaml              # 教育经历
│   ├── experience/
│   │   ├── _company.yaml           # 工作经历:公司行(下划线开头 = meta)
│   │   ├── 01-module-a.yaml        # 工作子模块 1(按文件名排序)
│   │   └── 02-module-b.yaml        # 工作子模块 2
│   ├── internships.yaml            # 实习经历
│   ├── ai_practice.yaml            # 项目 / AI 实操经历
│   └── summary.yaml                # 个人总结
├── avatar.png                      # 头像(默认为 PHOTO 占位图,替换为个人照片)
├── styles.css                      # 排版样式(改这个改布局/字号/配色)
├── build.py                        # 构建脚本(CLI)
├── server.py                       # Web 编辑器后端
├── editor.html                     # Web 编辑器前端
├── editor.js                       # Web 编辑器逻辑
├── fix_pdf_text.py                 # PDF 文本层修复(处理 Chrome ToUnicode bug)
└── out/                            # 构建输出(resume.pdf / resume.txt / resume-preview.png)
```

## 引导用户的流程

### 步骤 1:确认环境
1. 用户系统必须有 Chrome / Chromium / Edge(build.py 会自动探测)
2. 需要 Python 3.10+
3. 建议装 `pyyaml` 和 `pypdf`:`pip3 install --user --break-system-packages pyyaml pypdf`

### 步骤 2:让用户选交互方式
- **Web 编辑器**(推荐,零学习成本):`python3 server.py` → 浏览器打开 http://localhost:8765/
- **纯 CLI**:直接编辑 `data/*.yaml`,然后 `python3 build.py`

### 步骤 3:引导用户填内容

**顺序建议**:
1. `data/profile.yaml` — 先把姓名 / 联系方式改对
2. `data/education.yaml` — 教育经历
3. `data/experience/_company.yaml` — 当前公司 + 岗位 + 起止时间
4. `data/experience/01-module-a.yaml` 起 — 拆解你的工作到 N 个子模块(每个模块 2-4 条 bullet)
5. `data/internships.yaml` — 实习经历(可留空,或删除本节)
6. `data/ai_practice.yaml` — 项目 / AI 实操(可删除)
7. `data/summary.yaml` — 个人总结(20-80 字)

**bullet 写作原则**(帮助用户):
- STAR-R 结构:情境 + 你的动作 + **可量化结果**(数字最好)
- 每条 100-200 字为宜
- 用 `**加粗**` 让核心数字醒目
- 领头词 `label` 用动作名词(如「商业化产品策划」「跨团队谈判」),不是过程动作

**加更多工作子模块**:直接复制 `01-module-a.yaml` 为 `03-xxx.yaml` / `04-xxx.yaml`,build 时按文件名顺序自动拼入。

**替换头像**:把用户提供的头像图另存为 `avatar.png`,覆盖占位图。

### 步骤 4:构建

- Web 编辑器:点顶部「🚀 提交并渲染」或按 `Cmd/Ctrl + Enter`
- CLI:`python3 build.py`

输出到 `out/` 目录:
- `resume.pdf` — 主成品(单页 A4)
- `resume.txt` — ATS 友好文本副本(已做 NFKC + 繁简归一化)
- `resume-preview.png` — 200 DPI 预览图

### 步骤 5:检查 PDF

务必打开 PDF 视觉检查:
- 是否单页(如果溢出到 P2,让用户精简 bullet 数量或压缩措辞)
- 头像位置正确
- 加粗、金色分隔条正常显示

如果内容太多超出一页,常见操作:
- 减少 bullet 条数(优先删信息密度低的)
- 缩短 bullet 措辞
- 删除某个 section(如无实习经验,删 internships.yaml)
- 调整 `styles.css` 的 `font-size` / `padding`(高级用户)

## 常见问题排查

| 问题 | 原因 | 解决 |
|---|---|---|
| 找不到 Chrome | 路径不在探测列表 | 设置 `CHROME_PATH` 环境变量指向可执行文件 |
| YAML 报错 | 缩进 / 引号 / 冒号错误 | Web 编辑器点保存时会前置校验并提示错误行号 |
| PDF 超出一页 | 内容过多 | 减少 bullet 或缩短措辞;不推荐改样式 |
| 中文变繁体(pypdf 提取时) | Chrome macOS ToUnicode bug | 已由 `fix_pdf_text.py` 修复;`.txt` 副本再做 NFKC 兜底 |
| 预览 PNG 没生成 | 缺 sips/pdftoppm/pypdfium2 | 不影响 PDF,只是预览图;可用 `pip install pypdfium2` 补 |

## 关键设计决策(修改前请理解)

1. **YAML 作为唯一数据源**:所有内容分离到 `data/*.yaml`,`styles.css` 只管排版
2. **文件名前缀数字决定 experience 子模块顺序**(01-xxx.yaml < 02-xxx.yaml)
3. **`_` 下划线开头的 yaml 是 meta**(不作为工作子模块,如 `_company.yaml`)
4. **Chrome headless 是渲染引擎**,不是 wkhtmltopdf / weasyprint —— 保证 CSS Grid / Flex 现代特性支持
5. **PDF 文本层单独修复**:Chrome 生成的 PDF 在 macOS 上有 CJK glyph → KANGXI 部首字形的 bug,`fix_pdf_text.py` 通过重写 ToUnicode CMap 修复

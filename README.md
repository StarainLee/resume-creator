# resume-builder · 单页 A4 中文简历构建器

> **一句话**:改 YAML,一键出单页 A4 PDF。Web 编辑器 + 命令行两种模式。

---

## 特性

- ✅ 单页 A4 精排,视觉参考顶级投行 / 咨询简历
- ✅ 内容与样式分离(YAML 数据 / CSS 样式)
- ✅ Web 可视化编辑器(本地起服务,浏览器编辑 + 实时预览)
- ✅ Chrome headless 渲染,CSS Grid / Flex 完全支持
- ✅ **PDF 文本层修复** — 修复 Chrome macOS 的 CJK ToUnicode bug,ATS 可正确提取中文
- ✅ 同步输出 ATS 友好 `.txt` 副本 + 高 DPI 预览 PNG
- ✅ 跨平台(macOS 一等公民,Windows / Linux 兼容 Chrome / pdftoppm)

---

## 快速开始

### 1. 检查依赖

```bash
# Python 3.10+
python3 --version

# 需要 pyyaml + pypdf
pip3 install --user --break-system-packages pyyaml pypdf

# 需要 Chrome / Chromium / Edge 之一(build.py 会自动探测)
# 找不到时设置 CHROME_PATH 环境变量
```

### 2. 启动 Web 编辑器(推荐)

```bash
cd resume-builder
python3 server.py
# 浏览器打开 http://localhost:8765/
```

界面三栏布局:
- **左侧**:文件树(点击切换)
- **中间**:YAML 编辑器(改完 `Ctrl/Cmd + S` 保存)
- **右侧**:预览图 + 构建日志 + 下载链接

**快捷键**:
- `Cmd/Ctrl + S` 保存当前文件
- `Cmd/Ctrl + Enter` 保存 + 构建

### 3. 或用 CLI

```bash
# 直接编辑 data/*.yaml
# 然后运行
python3 build.py

# 输出在 out/ 目录:
#   out/resume.pdf
#   out/resume.txt
#   out/resume-preview.png
```

---

## 编辑指南

### 顺序建议

1. `data/profile.yaml` — 姓名 / tagline / 电话 / 邮箱
2. `data/education.yaml` — 教育经历
3. `data/experience/_company.yaml` — 当前公司行
4. `data/experience/01-module-a.yaml` 起 — 工作子模块(每模块 2-4 条 bullet)
5. `data/internships.yaml` — 实习经历
6. `data/ai_practice.yaml` — 项目 / AI 实操(顶部支持自定义节标题)
7. `data/summary.yaml` — 个人总结(一段话,50-100 字)

### 加更多工作子模块

复制 `01-module-a.yaml` 为 `03-xxx.yaml`、`04-xxx.yaml` 等,`build.py` 按文件名字母顺序自动拼入。

### 加粗关键词

任意 `text` / `honor` / `summary` 中用 `**加粗内容**` 包裹,build 时自动转 `<b>`。

### 替换头像

把你的头像另存为 `avatar.png`(推荐 200×260 或更高分辨率,竖向),覆盖占位图。

---

## 单页控制

内容超出 A4 一页时:
1. **优先**:删信息密度低的 bullet(如口号性、执行层动作)
2. **其次**:缩短 bullet 措辞(每条 100-200 字为宜)
3. **可选**:删除某个 section(如无实习,把 internships.yaml 里 companies 清空即可)
4. **不推荐**:改 `styles.css` 字号 / padding(会破坏视觉一致性)

---

## 目录结构

```
resume-builder/
├── SKILL.md                        # Claude Code skill 元数据
├── README.md                       # 本文件
├── data/                           ⭐ 编辑这里
│   ├── profile.yaml
│   ├── education.yaml
│   ├── experience/
│   │   ├── _company.yaml           # 下划线开头 = meta(公司行)
│   │   ├── 01-module-a.yaml
│   │   └── 02-module-b.yaml
│   ├── internships.yaml
│   ├── ai_practice.yaml
│   └── summary.yaml
├── avatar.png                      # 头像(默认占位图,替换成你的)
├── styles.css                      # 样式(改这个改布局 / 字号 / 配色)
├── build.py                        # CLI 构建脚本
├── server.py                       # Web 编辑器后端
├── editor.html                     # Web 编辑器前端
├── editor.js
├── fix_pdf_text.py                 # PDF 文本层修复
└── out/                            # 输出目录(build 后生成)
    ├── resume.pdf
    ├── resume.txt
    └── resume-preview.png
```

---

## 构建管线

```
data/*.yaml
    ↓  build.py 读取 + 渲染
resume.html                 (临时中间产物)
    ↓  Chrome --headless --print-to-pdf
resume.pdf                  (临时,含 CJK 部首字形 bug)
    ↓  fix_pdf_text.py 重写 ToUnicode CMap
out/resume.pdf              ⭐ 主成品
    ├──▶ pypdf 提取 + NFKC + 繁简归一化 ──▶ out/resume.txt
    └──▶ sips / pdftoppm / pypdfium2 ──▶ out/resume-preview.png
```

---

## 常见问题

**Q:找不到 Chrome?**  
设置 `CHROME_PATH` 环境变量:
```bash
export CHROME_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
python3 build.py
```

**Q:YAML 报错?**  
Web 编辑器保存时会前置校验并提示错误行号。若用 CLI,报错信息里有具体行号。

**Q:PDF 里中文变繁体?**  
Chrome headless 在 macOS 上有已知 bug,`fix_pdf_text.py` 已修复常见字符。若发现新的繁体残留,在 `fix_pdf_text.py` 的 `RADICAL_SUPPLEMENT_MAP` 中补一行映射。

**Q:内容超出一页?**  
先删 bullet,再考虑改样式。`styles.css` 里几个关键参数:`html/body font-size`(8.8pt)、`ul li font-size`(8.4pt)、`.page padding`。

**Q:换字体?**  
改 `styles.css` 中 `html, body` 的 `font-family`。macOS 默认用 PingFang SC,Windows 上可用 Microsoft YaHei。

---

## License

MIT — 随便用、随便改、随便分享。

---

## 致谢

灵感来自 Airbnb / Google / Stripe 等公司的官方设计规范。字体色号 `#b08d57` 取自 "Old Gold" 色卡。

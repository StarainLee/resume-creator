/* 简历编辑器前端逻辑 */

const $ = (s) => document.querySelector(s);
const sidebar = $("#sidebar");
const editor = $("#editor");
const filenameEl = $("#filename");
const statusEl = $("#status");
const buildLog = $("#build-log");
const previewWrap = $("#preview-wrap");
const overlay = $("#overlay");
const overlayText = $("#overlay-text");
const btnSave = $("#btn-save");
const btnBuild = $("#btn-build");

let currentPath = null;       // 当前编辑文件 rel path
let lastSaved = "";            // 上次保存时的内容(用于 dirty 判断)
let dirty = false;             // 当前编辑器是否有未保存修改
const dirtyFiles = new Set();  // 哪些文件未保存(用于侧栏点亮)

// ===========================================================
// 工具
// ===========================================================
function setStatus(text, cls = "") {
  statusEl.textContent = text;
  statusEl.className = `status ${cls}`;
}

function log(msg, cls = "") {
  const line = document.createElement("div");
  if (cls) line.className = cls;
  line.textContent = msg;
  buildLog.appendChild(line);
  buildLog.scrollTop = buildLog.scrollHeight;
}

function clearLog() {
  buildLog.innerHTML = "";
}

function markDirty(d) {
  dirty = d;
  if (currentPath) {
    if (d) dirtyFiles.add(currentPath);
    else dirtyFiles.delete(currentPath);
    refreshSidebar();
  }
  if (d) {
    setStatus("未保存修改", "dirty");
  }
}

// ===========================================================
// 文件树
// ===========================================================
async function loadFiles() {
  const r = await fetch("/api/files");
  const j = await r.json();
  renderSidebar(j.files);
}

let allFiles = [];

function renderSidebar(files) {
  allFiles = files;
  refreshSidebar();
}

function refreshSidebar() {
  // 按分组排版
  const groups = [
    { title: "头部 / 教育", items: [] },
    { title: "工作经历", items: [] },
    { title: "实习 / AI / 总结", items: [] },
  ];
  for (const f of allFiles) {
    if (f.path === "profile.yaml" || f.path === "education.yaml") groups[0].items.push(f);
    else if (f.path.startsWith("experience/")) groups[1].items.push(f);
    else groups[2].items.push(f);
  }

  sidebar.innerHTML = "";
  for (const g of groups) {
    if (g.items.length === 0) continue;
    const title = document.createElement("div");
    title.className = "group-title";
    title.textContent = g.title;
    sidebar.appendChild(title);
    for (const f of g.items) {
      const item = document.createElement("div");
      item.className = "file-item";
      if (f.path === currentPath) item.classList.add("active");
      if (dirtyFiles.has(f.path)) item.classList.add("dirty");
      item.textContent = f.display || f.path;
      item.title = f.path;
      item.onclick = () => switchFile(f.path);
      sidebar.appendChild(item);
    }
  }
}

// ===========================================================
// 打开 / 保存文件
// ===========================================================
async function switchFile(path) {
  if (dirty && currentPath && currentPath !== path) {
    if (!confirm(`当前文件「${currentPath}」未保存,是否丢弃修改并切换?`)) return;
    dirtyFiles.delete(currentPath);
  }
  currentPath = path;
  const r = await fetch(`/api/file?path=${encodeURIComponent(path)}`);
  const text = await r.text();
  editor.value = text;
  lastSaved = text;
  dirty = false;
  filenameEl.textContent = path;
  setStatus("已加载", "ok");
  refreshSidebar();
}

async function saveCurrent() {
  if (!currentPath) return false;
  if (!dirty) {
    setStatus("无变更", "ok");
    return true;
  }
  setStatus("保存中...");
  const r = await fetch(`/api/file?path=${encodeURIComponent(currentPath)}`, {
    method: "POST",
    headers: { "Content-Type": "text/plain; charset=utf-8" },
    body: editor.value,
  });
  if (r.ok) {
    lastSaved = editor.value;
    dirtyFiles.delete(currentPath);
    dirty = false;
    refreshSidebar();
    setStatus("已保存", "ok");
    return true;
  } else {
    const j = await r.json().catch(() => ({ error: "保存失败" }));
    setStatus(`保存失败: ${j.error}`, "err");
    log(`❌ ${j.error}`, "err");
    return false;
  }
}

// ===========================================================
// 构建
// ===========================================================
async function buildResume() {
  // 先保存当前
  if (dirty) {
    const ok = await saveCurrent();
    if (!ok) return;
  }

  // 检查是否还有别的脏文件
  if (dirtyFiles.size > 0) {
    if (!confirm(`还有 ${dirtyFiles.size} 个文件未保存,要继续构建吗?(未保存的修改不会生效)`)) return;
  }

  overlay.classList.add("show");
  overlayText.textContent = "构建中,约 5 秒...";
  btnBuild.disabled = true;
  btnSave.disabled = true;
  clearLog();
  log("🚀 触发构建...", "hint");

  try {
    const r = await fetch("/api/build", { method: "POST" });
    const j = await r.json();
    if (j.ok) {
      log(j.stdout.trim(), "ok");
      log("✅ 构建成功", "ok");
      refreshPreview();
    } else {
      log(j.stdout, "");
      log(j.stderr || "构建失败", "err");
      alert("构建失败,请查看右下日志");
    }
  } catch (e) {
    log(`❌ ${e.message}`, "err");
  } finally {
    overlay.classList.remove("show");
    btnBuild.disabled = false;
    btnSave.disabled = false;
  }
}

function refreshPreview() {
  const url = `/api/preview?t=${Date.now()}`;
  previewWrap.innerHTML = "";
  const img = document.createElement("img");
  img.src = url;
  img.alt = "简历预览";
  img.onerror = () => {
    previewWrap.innerHTML = '<div class="empty">预览加载失败</div>';
  };
  previewWrap.appendChild(img);
  // 触发下载链接也加 timestamp 避免浏览器缓存
  $("#dl-pdf").href = `/api/pdf?t=${Date.now()}`;
  $("#dl-txt").href = `/api/txt?t=${Date.now()}`;
}

// ===========================================================
// 事件
// ===========================================================
editor.addEventListener("input", () => {
  const changed = editor.value !== lastSaved;
  if (changed !== dirty) markDirty(changed);
  else if (changed) markDirty(true);
});

btnSave.onclick = saveCurrent;
btnBuild.onclick = buildResume;

document.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === "s") {
    e.preventDefault();
    saveCurrent();
  }
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
    e.preventDefault();
    buildResume();
  }
});

window.addEventListener("beforeunload", (e) => {
  if (dirtyFiles.size > 0) {
    e.preventDefault();
    e.returnValue = "";
  }
});

// ===========================================================
// 初始化
// ===========================================================
(async () => {
  await loadFiles();
  // 自动加载第一个文件 + 加载已有预览
  if (allFiles.length > 0) await switchFile(allFiles[0].path);
  refreshPreview();
})();

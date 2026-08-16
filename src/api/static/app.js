let currentConnectedNodeId = null;

document.addEventListener("DOMContentLoaded", () => {
  loadStats();
  loadNodes();
  loadSources();
  loadVPNStatus();
  // 定时刷新统计与 VPN 状态
  setInterval(loadStats, 10000);
  setInterval(loadVPNStatus, 3000);
});

let currentMode = "system_proxy";

async function loadVPNStatus() {
  try {
    const res = await fetch("/api/service/status");
    const data = await res.json();
    const isConnected = data.connected;
    const isProxyOn = data.system_proxy_enabled;
    currentMode = data.mode || "system_proxy";

    const dot = document.getElementById("vpn-indicator");
    const title = document.getElementById("vpn-status-title");
    const sub = document.getElementById("vpn-sub-info");
    const btnDisconnect = document.getElementById("btn-vpn-disconnect");
    const btnInstall = document.getElementById("btn-install-core");
    const btnToggle = document.getElementById("btn-toggle-proxy");
    const btnSysMode = document.getElementById("mode-btn-sys");
    const btnTunMode = document.getElementById("mode-btn-tun");

    if (btnSysMode && btnTunMode) {
      if (currentMode === "tun") {
        btnTunMode.style.background = "var(--primary)";
        btnTunMode.style.color = "#fff";
        btnSysMode.style.background = "transparent";
        btnSysMode.style.color = "var(--text-muted)";
      } else {
        btnSysMode.style.background = "var(--primary)";
        btnSysMode.style.color = "#fff";
        btnTunMode.style.background = "transparent";
        btnTunMode.style.color = "var(--text-muted)";
      }
    }

    if (btnInstall) {
      btnInstall.style.display = data.core_installed ? "none" : "inline-flex";
    }

    if (isConnected && data.active_node) {
      currentConnectedNodeId = data.active_node.id;
      dot.className = "vpn-dot dot-online";
      const modeText = currentMode === "tun" ? "🛡️ TUN 虚拟网卡模式 (全局真VPN)" : "🌐 系统代理模式";
      title.innerText = `🟢 已连接: ${data.active_node.name} [${modeText}]`;
      
      if (currentMode === "tun") {
        sub.innerText = `TUN 网卡: 已接管全局 IP 流量 (游戏/终端/所有软件全加速) · 本地端口: ${data.mixed_port}`;
        if (btnToggle) btnToggle.style.display = "none";
      } else {
        sub.innerText = `本地混合端口: ${data.mixed_port} · Windows 系统代理: ${isProxyOn ? '已开启 (全局加速中)' : '未开启 (仅本地端口监听)'}`;
        if (btnToggle) {
          btnToggle.style.display = "inline-flex";
          btnToggle.innerText = isProxyOn ? "🌐 关闭系统代理" : "🌐 开启系统代理";
          btnToggle.className = isProxyOn ? "btn btn-sm btn-outline" : "btn btn-sm btn-primary";
        }
      }

      if (btnDisconnect) btnDisconnect.style.display = "inline-flex";
    } else {
      currentConnectedNodeId = null;
      dot.className = "vpn-dot dot-offline";
      title.innerText = "⚪ 代理服务未连接";
      sub.innerText = `当前模式: ${currentMode === 'tun' ? '🛡️ TUN 虚拟网卡 (真VPN)' : '🌐 系统代理'} · 点击任意节点的【一键连接】或【智能优选连接】即可开启加速`;
      if (btnDisconnect) btnDisconnect.style.display = "none";
      if (btnToggle) btnToggle.style.display = "none";
    }
  } catch (e) {
    console.error("Failed to load VPN status:", e);
  }
}

async function switchMode(mode) {
  try {
    const res = await fetch(`/api/service/mode?mode=${mode}`, { method: "POST" });
    const data = await res.json();
    showToast(data.message || `已切换为 ${mode === 'tun' ? 'TUN 虚拟网卡模式' : '系统代理模式'}`);
    loadVPNStatus();
  } catch (e) {
    showToast("切换模式失败", true);
  }
}

async function testGoogleConnectivity() {
  const btn = document.getElementById("btn-test-google");
  const origText = btn ? btn.innerText : "🔍 测 Google";
  if (btn) {
    btn.disabled = true;
    btn.innerText = "⏳ 探测中...";
  }

  showToast("正在通过当前代理通道向 Google 发起真实连接探测...");
  try {
    const res = await fetch("/api/service/test_google", { method: "POST" });
    const data = await res.json();
    if (res.ok && data.success) {
      showToast(`🎉 ${data.message || '成功连接 Google！'}`);
    } else {
      showToast(data.message || data.detail || "❌ 无法连接 Google", true);
    }
  } catch (e) {
    showToast("测试请求失败，请确认后台服务已启动", true);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerText = origText;
    }
  }
}

async function toggleSystemProxy() {
  try {
    const res = await fetch("/api/service/toggle_proxy", { method: "POST" });
    const data = await res.json();
    showToast(data.message || "系统代理状态已切换");
    loadVPNStatus();
  } catch (e) {
    showToast("切换系统代理失败", true);
  }
}

async function autoConnectBestNode() {
  showToast("正在智能探测节点池，自动优选并连接第一个能正常上网的最佳节点...");
  try {
    const res = await fetch("/api/service/auto_connect", { method: "POST" });
    const data = await res.json();
    if (res.ok && data.success) {
      showToast(data.message || "🎉 成功智能优选并开启代理加速！");
      loadVPNStatus();
    } else {
      showToast(data.detail || data.message || "未能找到可通畅上网的节点", true);
    }
    loadNodes();
    loadStats();
  } catch (e) {
    showToast("智能优选请求失败，请检查服务状态", true);
    loadNodes();
    loadStats();
  }
}

async function connectVPN(id) {
  showToast(`正在启动代理内核并验证节点 #${id}...`);
  try {
    const res = await fetch(`/api/service/connect/${id}`, { method: "POST" });
    const data = await res.json();
    if (res.ok && data.success) {
      showToast(`🎉 已成功连接到: ${data.node_name}，系统代理已启用！`);
      loadVPNStatus();
      loadNodes();
    } else {
      showToast(`连接失败: ${data.detail || data.message || '未知错误'}`, true);
      // 失败后节点已被后端自动删除，立即刷新表格与统计
      loadNodes();
      loadStats();
    }
  } catch (e) {
    showToast("请求连接异常，请检查内核是否已就绪", true);
    loadNodes();
    loadStats();
  }
}

async function pruneFailedNodes() {
  if (!confirm("确定要一键清理并彻底删除所有连接异常、握手超时或失效的节点吗？")) {
    return;
  }
  showToast("正在清理异常与失效节点...");
  try {
    const res = await fetch("/api/nodes/prune_failed", { method: "DELETE" });
    const data = await res.json();
    showToast(`🧹 ${data.message || '清理完成'}`);
    loadStats();
    loadNodes();
  } catch (e) {
    showToast("清理失效节点失败", true);
  }
}

async function disconnectVPN() {
  showToast("正在断开代理并还原系统设置...");
  try {
    const res = await fetch("/api/service/disconnect", { method: "POST" });
    const data = await res.json();
    showToast("已成功断开代理");
    loadVPNStatus();
    loadNodes();
  } catch (e) {
    showToast("断开代理失败", true);
  }
}

async function installCore() {
  showToast("正在自动下载并安装官方 Sing-box 内核，请稍候...");
  try {
    const res = await fetch("/api/service/install_core", { method: "POST" });
    const data = await res.json();
    if (res.ok && data.success) {
      showToast("🎉 Sing-box 内核安装成功，现在可以一键连接节点！");
      loadVPNStatus();
    } else {
      showToast(`安装失败: ${data.detail || data.message}`, true);
    }
  } catch (e) {
    showToast("下载内核失败，请检查网络连接", true);
  }
}

function showToast(message, isError = false) {
  const toast = document.getElementById("toast");
  toast.innerText = message;
  toast.style.borderColor = isError ? "#ef4444" : "#3b82f6";
  toast.classList.add("show");
  setTimeout(() => {
    toast.classList.remove("show");
  }, 3500);
}

function openModal(id) {
  document.getElementById(id).classList.add("show");
}

function closeModal(id) {
  document.getElementById(id).classList.remove("show");
}

function switchTab(viewId) {
  document.querySelectorAll(".tab-btn").forEach(btn => btn.classList.remove("active"));
  document.querySelectorAll(".view-content").forEach(view => {
    view.style.display = "none";
    view.classList.remove("active");
  });

  if (viewId === "nodes-view") {
    document.querySelector(".tab-btn:nth-child(1)").classList.add("active");
    document.getElementById("nodes-view").style.display = "block";
  } else {
    document.querySelector(".tab-btn:nth-child(2)").classList.add("active");
    document.getElementById("sources-view").style.display = "block";
    loadSources();
  }
}

async function loadStats() {
  try {
    const res = await fetch("/api/stats");
    const data = await res.json();
    const total = data.total_nodes || 0;
    document.getElementById("stat-total").innerText = total;
    document.getElementById("stat-active").innerText = data.active_nodes || 0;
    document.getElementById("stat-degraded").innerText = data.degraded_nodes || 0;
    document.getElementById("stat-expired").innerText = data.expired_nodes || 0;
    document.getElementById("stat-latency").innerText = data.avg_active_latency_ms || "--";

    // 动态控制空状态指引横幅显示
    const banner = document.getElementById("empty-state-banner");
    if (banner) {
      banner.style.display = total === 0 ? "flex" : "none";
    }

    if (data.protocol_distribution) {
      const keys = Object.keys(data.protocol_distribution);
      const str = keys.map(k => `${k.toUpperCase()}: ${data.protocol_distribution[k]}`).join(" · ");
      document.getElementById("stat-proto-count").innerText = str || "暂无节点";
    }
  } catch (e) {
    console.error("Failed to load stats:", e);
  }
}

async function loadPresetSources() {
  showToast("正在载入预设优质订阅源并启动后台采集...");
  try {
    const res = await fetch("/api/sources/preset", { method: "POST" });
    const data = await res.json();
    showToast(data.message || "已载入预设源");
    setTimeout(() => {
      loadStats();
      loadNodes();
      loadSources();
    }, 1500);
    // 持续轮询 5 秒以展现采集结果
    setTimeout(loadStats, 4000);
    setTimeout(loadNodes, 4000);
  } catch (e) {
    showToast("载入预设源失败", true);
  }
}

let currentPage = 0;
const pageSize = 50;
let totalNodes = 0;

async function loadNodes() {
  const status = document.getElementById("filter-status").value;
  const protocol = document.getElementById("filter-protocol").value;
  const search = document.getElementById("search-input").value;
  const orderBy = document.getElementById("filter-order").value;

  const params = new URLSearchParams({
    limit: pageSize,
    offset: currentPage * pageSize,
    order_by: orderBy,
    desc: orderBy === "latency_ms" ? "false" : "true",
  });
  if (status) params.append("status", status);
  if (protocol) params.append("protocol", protocol);
  if (search) params.append("search", search);

  const tbody = document.getElementById("nodes-tbody");
  try {
    const res = await fetch(`/api/nodes?${params.toString()}`);
    const data = await res.json();
    totalNodes = data.total;

    if (!data.items || data.items.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="text-center py-8" style="color:var(--text-muted);">暂无匹配的节点数据</td></tr>`;
      updatePagination(0, 0, 0);
      return;
    }

    tbody.innerHTML = data.items.map(node => {
      let latClass = "latency-bad";
      let latText = "--";
      if (node.latency_ms !== null) {
        latText = `${node.latency_ms} ms`;
        if (node.latency_ms < 200) latClass = "latency-good";
        else if (node.latency_ms < 800) latClass = "latency-med";
      }

      const isConnected = currentConnectedNodeId === node.id;
      const statusBadge = `<span class="badge badge-status-${node.status}">${isConnected ? 'CONNECTED' : node.status}</span>`;
      const protoBadge = `<span class="badge badge-proto-${node.protocol}">${node.protocol}</span>`;
      
      const secInfo = [
        node.network,
        node.tls ? (node.reality ? "reality" : "tls") : null,
        node.sni ? `sni:${node.sni}` : null,
      ].filter(Boolean).join(" · ");

      const connectBtn = isConnected
        ? `<button class="btn btn-danger btn-sm" onclick="disconnectVPN()">⏹️ 断开</button>`
        : `<button class="btn btn-connect btn-sm" onclick="connectVPN(${node.id})">🚀 连接</button>`;

      const rowStyle = isConnected ? 'style="background-color: #1e3a8a33;"' : '';

      return `
        <tr ${rowStyle}>
          <td>${statusBadge}</td>
          <td>${protoBadge}</td>
          <td><strong>${escapeHtml(node.name)}</strong></td>
          <td><code>${escapeHtml(node.server)}:${node.port}</code></td>
          <td><small style="color:var(--text-muted);">${secInfo || 'direct'}</small></td>
          <td><span class="${latClass}">${latText}</span></td>
          <td><strong>${node.score}</strong></td>
          <td>
            <div style="display:flex; gap:4px;">
              ${connectBtn}
              <button class="btn btn-outline btn-sm" onclick="checkSingleNode(${node.id})">测速</button>
              <button class="btn btn-outline btn-sm" style="color:#ef4444;" onclick="deleteNode(${node.id})">删除</button>
            </div>
          </td>
        </tr>
      `;
    }).join("");

    updatePagination(currentPage * pageSize + 1, Math.min((currentPage + 1) * pageSize, totalNodes), totalNodes);
  } catch (e) {
    console.error("Failed to load nodes:", e);
  }
}

function updatePagination(from, to, total) {
  document.getElementById("page-info").innerText = `显示 ${from} - ${to} 共 ${total} 条`;
  document.getElementById("btn-prev-page").disabled = currentPage === 0;
  document.getElementById("btn-next-page").disabled = to >= total;
}

function changePage(delta) {
  currentPage += delta;
  if (currentPage < 0) currentPage = 0;
  loadNodes();
}

let searchTimer = null;
function onSearchChange() {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    currentPage = 0;
    loadNodes();
  }, 300);
}

async function loadSources() {
  try {
    const res = await fetch("/api/sources");
    const list = await res.json();
    const tbody = document.getElementById("sources-tbody");
    if (!list || list.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="text-center py-8" style="color:var(--text-muted);">暂无采集源配置</td></tr>`;
      return;
    }

    tbody.innerHTML = list.map(s => {
      const ratio = `${Math.round(s.health_ratio * 100)}%`;
      return `
        <tr>
          <td>${s.id}</td>
          <td><strong>${escapeHtml(s.name)}</strong></td>
          <td><span class="badge">${s.source_type}</span></td>
          <td><code style="max-width:300px; display:inline-block; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${escapeHtml(s.url_or_path)}</code></td>
          <td><strong style="color:var(--accent-success);">${ratio}</strong></td>
          <td>${s.valid_nodes_count} / ${s.total_nodes_found}</td>
          <td><span class="badge badge-status-${s.status}">${s.status}</span></td>
          <td>
            <button class="btn btn-outline btn-sm" style="color:#ef4444;" onclick="deleteSource(${s.id})">删除</button>
          </td>
        </tr>
      `;
    }).join("");
  } catch (e) {
    console.error("Failed to load sources:", e);
  }
}

async function triggerHarvest() {
  showToast("已启动全量采集流水线，后台正在抓取...");
  try {
    const res = await fetch("/api/harvest", { method: "POST" });
    const data = await res.json();
    showToast(data.message || "采集任务进行中");
    setTimeout(() => {
      loadStats();
      loadNodes();
      loadSources();
    }, 2000);
  } catch (e) {
    showToast("触发采集失败", true);
  }
}

async function triggerCheck() {
  showToast("开始对节点池进行并发测速...");
  try {
    const res = await fetch("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ all_nodes: true, do_speed: false })
    });
    const data = await res.json();
    showToast(`测速完成：${data.checked} 个节点检测完毕，${data.active} 个可用`);
    loadStats();
    loadNodes();
  } catch (e) {
    showToast("测速请求失败", true);
  }
}

async function checkSingleNode(id) {
  showToast(`正在测试节点 #${id}...`);
  try {
    const res = await fetch("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ node_ids: [id], do_speed: true })
    });
    showToast("节点测速完成");
    loadStats();
    loadNodes();
  } catch (e) {
    showToast("测速失败", true);
  }
}

async function deleteNode(id) {
  if (!confirm(`确定要删除节点 #${id} 吗？`)) return;
  try {
    await fetch(`/api/nodes/${id}`, { method: "DELETE" });
    showToast("节点已删除");
    loadStats();
    loadNodes();
  } catch (e) {
    showToast("删除失败", true);
  }
}

async function deleteSource(id) {
  if (!confirm(`确定要删除采集源 #${id} 吗？`)) return;
  try {
    await fetch(`/api/sources/${id}`, { method: "DELETE" });
    showToast("采集源已删除");
    loadSources();
  } catch (e) {
    showToast("删除采集源失败", true);
  }
}

async function clearExpired() {
  try {
    const res = await fetch("/api/nodes/clear_expired", { method: "POST" });
    const data = await res.json();
    showToast(data.message);
    loadStats();
    loadNodes();
  } catch (e) {
    showToast("清理失败", true);
  }
}

async function submitImport() {
  const content = document.getElementById("import-text-content").value.trim();
  const autoCheck = document.getElementById("import-auto-check").checked;
  if (!content) {
    showToast("请输入有效的内容", true);
    return;
  }
  showToast("正在解析与入库...");
  try {
    const res = await fetch("/api/import_text", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content, auto_check: autoCheck })
    });
    const data = await res.json();
    showToast(data.message);
    closeModal("modal-import");
    document.getElementById("import-text-content").value = "";
    loadStats();
    loadNodes();
  } catch (e) {
    showToast("导入失败", true);
  }
}

async function submitAddSource() {
  const name = document.getElementById("source-name").value.trim();
  const sourceType = document.getElementById("source-type").value;
  const urlOrPath = document.getElementById("source-url").value.trim();

  if (!name || !urlOrPath) {
    showToast("请填写源名称和有效 URL/路径", true);
    return;
  }

  try {
    const res = await fetch("/api/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, source_type: sourceType, url_or_path: urlOrPath })
    });
    const data = await res.json();
    showToast("采集源添加成功，正在触发抓取...");
    closeModal("modal-add-source");
    document.getElementById("source-name").value = "";
    document.getElementById("source-url").value = "";
    loadSources();
    triggerHarvest();
  } catch (e) {
    showToast("添加失败", true);
  }
}

async function saveExportFiles() {
  try {
    const res = await fetch("/api/export/save", { method: "POST" });
    const data = await res.json();
    showToast(`配置已写入: ${data.clash_file}`);
  } catch (e) {
    showToast("写入配置文件失败", true);
  }
}

function escapeHtml(str) {
  if (!str) return "";
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

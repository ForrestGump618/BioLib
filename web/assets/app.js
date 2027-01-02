"use strict";
// 静态页面读取带版本号的数据分片。显式配置的只读 API 必须整组成功才切换来源。
const $ = (s) => document.querySelector(s);
const view = $("#view"),
  dialog = $("#dialog"),
  panel = $("#panel"),
  network = $("#network");
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      })[c],
  );
const labels = {
  overview: "总览",
  bookmarks: "我的收藏",
  graph: "证据链",
  candidates: "模型推论",
  theorems: "定理库",
  authority: "专业数据库",
  evidence: "文献与观察",
  papers: "文献",
  claims: "观察记录",
  axioms: "知识分层",
  activity: "运行日志",
  illustrative_formalization: "已知关系复现",
  conditional_pattern_instance: "条件推论",
  unproved_conjecture: "未证猜想",
  Conditional: "条件成立",
  Proven: "已证明",
  Robust: "稳健",
  Counterexample: "存在反例",
  Inconsistent: "前提矛盾",
  Undetermined: "未判定",
  Untested: "尚未验证",
  Contradicted: "与证据冲突",
  "Retrospectively supported": "有回顾性支持",
  "Experimentally supported": "有实验支持",
  source: "源码定理",
  derived: "组合定理",
  reviewed: "已审阅",
  pending_verification: "摘要待全文核验",
  definitions: "定义",
  physical_laws: "物理规律",
  biological_principles: "生物学原理",
  empirical_observations: "经验观察",
  mechanistic_assumptions: "机制假设",
  formal_theorems: "组合定理",
  biological_predictions: "模型推论",
  signor: "SIGNOR",
  go_cam: "GO-CAM",
  reactome: "Reactome",
  rhea: "Rhea",
  pubmed: "PubMed",
  europepmc: "Europe PMC",
  causal_relation: "因果关系",
  causal_model: "因果模型",
  reaction: "反应",
  pathway: "通路",
  causal_subset: "关系集元数据",
  reaction_slice: "反应集元数据",
  pathway_batch: "通路集元数据",
  candidate: "模型推论",
  theorem: "定理",
  claim: "观察记录",
  curated: "人工整理",
  oncology: "肿瘤学",
  different_context:"跨物种观察，非直接反驳",paper:"文献",pmid:"外部文献",entity:"实体",benchmark:"回测",mentions:"提及实体",reported_in:"引用文献",model_input:"条件前提",template:"数学模板",conflict:"方向相反",null_difference:"与无变化记录不同",
  proof_step: "使用定理",
  supported_by: "引用观察",
  encoded_from_authority: "引用数据库",
  depends_on: "依赖定理",
};
const text = (key) => esc(Object.hasOwn(labels, key) ? labels[key] : key || "未标注");
const types = {
  paper: "papers",
  authority: "authority",
  claim: "claims",
  candidate: "candidates",
  theorem: "theorems",
};
const collections = [
  "candidates",
  "theorems",
  "authority",
  "papers",
  "claims",
  "axioms",
  "activity",
];
const batches = new Set(["causal_subset", "reaction_slice", "pathway_batch"]);
const id = (row) => String(row.id ?? row.lean_name ?? row.claim_id);
const isProof = (row) =>
  row.kernel_verified === true &&
  Boolean(row.verified_hash) &&
  row.source_hash === row.verified_hash;
const checks = [
  "proof_source_checked",
  "axioms_checked",
  "evidence_traceable",
  "scope_and_wording_checked",
];
function reviewed(row) {
  const r = row.structured_review;
  return (
    row.visibility === "public" &&
    row.review_status === "reviewed" &&
    r?.decision === "public" &&
    r.candidate_id === row.id &&
    r.reviewer &&
    checks.every((k) => r.checks?.[k] === true)
  );
}
function date(value) {
  return !value || isNaN(+new Date(value))
    ? "时间未记录"
    : new Date(value).toLocaleString("zh-CN", {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      });
}
function external(url, label) {
  try {
    const u = new URL(url);
    if (["https:", "http:"].includes(u.protocol) && !u.username && !u.password)
      return `<a class="out" href="${esc(u.href)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
  } catch {}
  return "";
}
function stored(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
  } catch {}
}
function apiBase(value) {
  if (!value) return "";
  const url = new URL(value);
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  if (
    (url.protocol !== "https:" && !(local && url.protocol === "http:")) ||
    url.username ||
    url.password ||
    url.search ||
    url.hash
  )
    throw Error("请输入 HTTPS 地址或本机 HTTP 地址，去掉用户名、密码、查询和片段。");
  return url.href.replace(/\/+$/, "");
}
async function get(url, live = false) {
  const res = await fetch(url, {
    signal: AbortSignal.timeout(12000),
    credentials: live ? "omit" : "same-origin",
    cache: live ? "no-store" : "default",
    referrerPolicy: "no-referrer",
  });
  if (!res.ok) throw Error("HTTP " + res.status);
  return res.json();
}
async function liveSnapshot(base) {
  const routes = {
    overview: "overview",
    graph: "graph",
    authority: "authority?limit=500",
    claims: "claims?limit=300",
    axioms: "axioms",
    theorems: "theorems?limit=500",
    papers: "papers?limit=200",
    activity: "activity?limit=80",
    candidates: "candidates?limit=500",
  };
  const data = { fetched_at: new Date().toISOString() };
  await Promise.all(
    Object.entries(routes).map(async ([k, url]) => {
      const endpoint = base + "/api/" + url;
      const page = await get(endpoint, true);
      const count = {
        authority: page.summary?.total,
        papers: page.total,
        theorems: page.verified_total,
      }[k];
      if (count != null) {
        if (!Number.isSafeInteger(count) || count < 0 || count > 100000)
          throw Error("记录总数超出读取范围");
        while (page.items.length < count) {
          const more = await get(endpoint + "&offset=" + page.items.length, true);
          if (!more.items?.length) throw Error("分页数据不完整");
          page.items.push(...more.items);
        }
        if (new Set(page.items.map(id)).size !== count || page.items.length !== count)
          throw Error("分页记录有重复，稍后重试");
      }
      data[k] = page;
    }),
  );
  return data;
}
let db,
  activeBase = "",
  request = 0,
  epoch = 0,
  index;
const apiKey = "biolib_api_url",
  scheme = "shokax-color-scheme";
function selectedBase() {
  return new URLSearchParams(location.search).get("api") ?? stored(apiKey) ?? "";
}
function validatePart(k, rows) {
  if (
    !Array.isArray(rows) ||
    rows.some((row) => !row || id(row) === "undefined") ||
    new Set(rows.map(id)).size !== rows.length
  )
    throw Error("公开数据缺失或存在重复");
  if (k === "candidates" && !rows.every(reviewed)) throw Error("公开审阅信息不完整");
  if (k === "theorems" && !rows.every(isProof)) throw Error("定理版本和核验记录不一致");
}
function prepare(data, live = false) {
  if (
    data.overview?.status !== "ok" ||
    !data.overview.generated_at ||
    !Array.isArray(data.graph?.nodes) ||
    !Array.isArray(data.graph?.edges)
  )
    throw Error("数据源未返回完整记录");
  if (live && data.parts) throw Error("只读接口返回了无效的分片");
  for (const k of collections) {
    if (!live && data.parts?.[k]) {
      if (k === "candidates") validatePart(k, data[k]?.items);
      if (!/^\.\/data\/[a-z]+-[a-f0-9]+\.json$/.test(data.parts[k])) throw Error("无效的数据分片");
    } else validatePart(k, data[k]?.items);
  }
  if (!data.parts) {
    data.sizes = Object.fromEntries(collections.map((k) => [k, data[k].items.length]));
    data.sizes.batch = data.authority.items.filter((r) => batches.has(r.record_type)).length;
    if (!Number.isSafeInteger(data.papers.total) || data.papers.total < data.sizes.papers)
      throw Error("文献总数与已载入记录不一致");
    data.sizes.papersTotal = data.papers.total;
  }
  data.pending = new Map();
  return data;
}
async function need(k) {
  const target = db;
  if (target[k] && !target[k].preview) return;
  if (!target.pending.has(k)) {
    target.pending.set(
      k,
      get(target.parts[k])
        .then((part) => {
          validatePart(k, part.items);
          if (part.items.length !== target.sizes[k]) throw Error("本页数据与索引版本不匹配");
          target[k] = part;
        })
        .finally(() => target.pending.delete(k)),
    );
  }
  await target.pending.get(k);
}
const list = (k) => db[k]?.items || [];
const find = (k, key) => list(k).find((r) => id(r) === String(key));
function modal(name, html) {
  $("#dialog-title").textContent = name;
  panel.innerHTML = html;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}
function errorCard(e) {
  return `<div class="error"><h1>数据未载入</h1><p>${esc(e.message)}</p><button class="solid" data-action="refresh">重新读取</button> <button data-action="source">查看来源</button></div>`;
}
let service = null, serviceError = false;
const feedURL = "https://raw.githubusercontent.com/ForrestGump618/BioLib/public-feed/feed.json";
let feedRequest = 0, lastFeedCheck = 0;
async function updateService() {
  if (!db || activeBase) return;
  lastFeedCheck = Date.now();
  const current = ++feedRequest;
  try {
    let value;
    // GitHub Raw caches responses for five minutes even when the browser revalidates.
    try { value = await get(feedURL + "?minute=" + Math.floor(Date.now() / 60000), true); }
    catch {
      const file = await get("https://api.github.com/repos/ForrestGump618/BioLib/contents/feed.json?ref=public-feed", true);
      value = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(file.content), c => c.charCodeAt(0))));
    }
    if (value.version !== 1 || !Array.isArray(value.papers) || !value.jobs || !value.sources ||
        !Date.parse(value.heartbeat) || !Date.parse(value.exported) ||
        value.papers.some(p => !p || !/^\d+$/.test(p.pmid) || typeof p.title !== "string"))
      throw Error("Invalid feed");
    if (current !== feedRequest || (service && Date.parse(value.exported) < Date.parse(service.exported))) return;
    service = value;
    serviceError = false;
  } catch {
    if (current !== feedRequest) return;
    serviceError = true;
  }
  if (activeBase || !db) return;
  for (const el of document.querySelectorAll("[data-service]")) {
    const open = el.querySelector("details")?.open;
    el.innerHTML = servicePart(el.dataset.service);
    if (open && el.querySelector("details")) el.querySelector("details").open = true;
  }
}
function servicePart(mode) {
  const f = service;
  if (!f) return serviceError ? "运行摘要暂缺，以下为归档数据" : "正在读取运行摘要…";
  const age = Date.now() - Date.parse(f.exported);
  const stale = age > 35 * 60000 || age < -300000;
  const quiet = f.state === "stopped" || Date.parse(f.exported) - Date.parse(f.heartbeat) > 120000;
  const label = stale || serviceError ? "摘要已过期或刷新失败" : quiet ? "心跳异常" : "采集时心跳正常";
  const failed = Object.entries(f.sources).filter(([,v]) => v?.status === "error").map(([k])=>text(k));
  const partial = Object.entries(f.sources).filter(([,v]) => v?.status === "partial").map(([k])=>text(k));
  if (mode === "brief") return `<a href="#/activity">${label} · ${date(f.heartbeat)}${failed.length ? " · " + failed.join("、") + " 异常" : partial.length ? " · " + partial.join("、") + " 部分核对" : ""} ↗</a>`;
  if (mode === "warning") return f.benchmark_active === false ? "相关前提已撤回或未公开，以下仅保留历史回测。" : "";
  if (mode === "papers") return `<details class="feed-papers"><summary>持续采集 · 最近 ${f.papers.length} 条公开文献索引</summary>
      <p class="note">${date(f.exported)} 更新，最多显示 200 条含 PMID 的记录。可能与归档重复，未计入下方检索。</p>
      ${f.papers.map(p=>`<p>${text(p.source)} · ${esc(p.year)} · ${external("https://pubmed.ncbi.nlm.nih.gov/"+p.pmid+"/",p.title)}</p>`).join("")}</details>`;
  return `<section class="runtime"><strong>${label} · ${date(f.heartbeat)}</strong>
    <p>完成 ${esc(f.jobs.done)} · 累计失败 ${esc(f.jobs.failed)} · 排队 ${esc(f.jobs.pending)} · 执行中 ${esc(f.jobs.running)}</p>
    <p>最近采集 ${date(f.crawl)} · 推理完成 ${date(f.theory)}</p>
    <p>定理核验 ${esc(f.verified)} 条 · 源码审计 ${date(f.audit)} · 最近证明通过 ${date(f.proof)}</p>
    <p>后台审计 · 待补条件 ${esc(f.blocked)} 条 · 可比冲突 ${esc(f.conflicts)} 组</p>
    <p>撤回观察 ${esc(f.withdrawn)} 条 · 最近依赖失效 ${f.invalidated ? date(f.invalidated) : "暂无记录"}</p>
    <p>公开站点构建 ${date(db.built)} · 运行摘要生成 ${date(f.exported)} · 每 15 分钟更新</p>
    <div class="sources">${Object.entries(f.sources).map(([k,v])=>`<div>${text(k)} · <b>${v.status === "ok" ? "正常" : v.status === "error" ? "异常" : v.status === "partial" ? `部分核对 · ${esc(v.checked)} 条主反应` : "待检查"}</b><br>${date(v.at)}${v.status !== "ok" && v.success ? "<br>沿用 " + date(v.success) : ""}</div>`).join("")}</div>
    <p class="note">${external(feedURL,"运行摘要")} 仅含汇总和文献索引。下方是独立保存的历史日志。</p></section>`;
}
function serviceBox(mode) {
  return activeBase ? "" : `<div data-service="${mode}">${servicePart(mode)}</div>`;
}
const zhTheorems = {
  positive_edge_increases:"正向调控的单调性", negative_edge_decreases:"负向调控的单调性",
  mass_action_positive_two_reactants:"双反应物的正向通量", steadyState_monotone_in_drive:"稳态随驱动单调变化",
  two_negative_edges_compose_increasing:"两次负向调控的组合",
  steadyState_unique:"稳态解的唯一性", steadyState_fixed:"稳态的不动点性质",
  medModel_totalEffect:"中介模型的总效应", medModel_naturalDirectEffect:"自然直接效应",
  medModel_naturalIndirectEffect:"自然间接效应", netModel_totalEffect:"并行网络的总效应",
  redundant_pathway_intervention:"冗余通路中的干预效应",
};
const theoremTitle = n => zhTheorems[n.split(".").pop()] || n;
const capsule = {
  signor: ["模型中 MDM2 活性增强，TP53 稳定性下降。","人类蛋白 · 细胞类型、剂量和时间未定","数据库记录涉及降解，线性响应为额外假设。"],
  rhea: ["两种反应物浓度与速率常数为正时，正向通量为正。","质量作用模型 · 仅正向反应","化学计量未给出体内浓度和逆反应速率。"],
  reactome: ["在指定反馈模型下，提高外部驱动时稳态不下降。","标量稳态 · 增益小于 1","通路名称未指定反馈形式和参数。"],
  go_cam: ["正向响应模型中，共受体相关活性随输入增加。","人类 IL-1 信号模型 · 局部路径","活动间的因果标注没有给出定量响应。"],
};
function assessment(r) {
  const a = capsule[r.ir?.source_record?.source];
  if (!a || r.result_kind !== "illustrative_formalization") return "";
  return block("依据与适用范围", facts({
    形式正确性: text(r.proof_status), 语义映射: a[2], 原始证据: "数据库收录，原始研究质量未独立评级",
    适用情境: a[1], 证据一致性: "尚未系统排查相反证据", 新颖性: "已知关系的模型复现",
    模型验证: "未见独立参数或模型验证", 新预测: "本例未提出新的实验预测",
  }));
}
function study(full=false) {
  const r = db.research;
  if (!r?.model) return "";
  const { wt, pko } = r.geo;
  const result = {supported:"方向一致",contradicted:"方向相反",inconclusive:"证据不足"}[r.result];
  if (!full) return `<section class="spot"><div class="row"><h2>预测回测</h2><a href="#/candidates?study=geo">查看样本与依据 →</a></div>
    <h3>MDM2 拮抗后，CDKN1A 转录会增加吗？</h3>
    <p>HCT116 · TP53 野生型 ${result}，缺失组不判定方向。两篇文献构建条件模型，另用 12 个样本回测。</p>
    <a class="ref" href="#/graph?mode=gaps">${r.blocked.length} 条路径待补条件 · ${r.conflicts.length} 组可比冲突 →</a></section>`;
  return `<article class="detail"><a class="ref" href="#/candidates">← 模型推论</a>
    <p class="tag">回顾性个案 · GSE211244 · 独立数据</p><h1>MDM2 拮抗与 CDKN1A 转录</h1>
    ${serviceBox("warning")}<p>对具有功能性 p53 的 HCT116 细胞，条件模型预测 CDKN1A 转录${r.model.wt>0?"增加":"减少"}。TP53 缺失时中介路径中断，其他路径的净效应方向未定。</p>
    ${block("两条前提",`<p>${link("claims","CLM-0004","MDM2 拮抗与 p53 激活 · 2004")} ${link("claims","CLM-0001","野生型 p53 与 WAF1 诱导 · 1993")}</p>
    <p>两个摘要涉及不同肿瘤模型，具体剂量、细胞背景和时间不齐，自动组合已被拦截。这里单独假定两个正向关系能转移到 HCT116，Nutlin-3A 可代表该拮抗作用，且没有更强的抵消路径。</p>
    <p>沿该路径两次应用 ${link("theorems","BioLib.PhaseIII.positive_edge_increases","正向调控的单调性")}。Lean 核验单步数学模板，生物学映射仍待审阅。</p>`)}
    ${block("独立样本回测",`<p>人结直肠癌细胞 HCT116 · 5 μM Nutlin-3A 对 DMSO · 6 小时 · 每组 3 个样本</p>
      ${[[wt,"TP53 野生型",result],[pko,"TP53 缺失","未给方向"]].map(([x,name,verdict])=>`<div class="readout"><b>${name} · ${verdict}</b>
        <p>作者 DESeq2　log₂FC ${x.log2FC.toFixed(3)}　校正 P ${x.padj.toPrecision(3)}</p>
        <p>样本 TPM 均值比　log₂ ${x.log2TPM.toFixed(3)}</p>
        <details><summary>逐样本 TPM</summary>${["dmso","nut"].map(k=>`<p>${k==="nut"?"Nutlin-3A":"DMSO"}</p>${facts(x[k])}`).join("")}</details></div>`).join("")}
      <p>野生型校正 P &lt; 0.05 且两种方向均与模型相同才记支持，显著反向记反驳，其余为证据不足。缺失组不计命中。未做基因型交互检验。</p>
      <p>只用两篇早期文献计算方向，再与后来的表达数据比较。案例为事后选取，未做全库历史冻结。单例不估计准确率、校准度或全球新颖性。</p>
      ${external("https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE211244","GEO 数据")} ${external("https://github.com/ForrestGump618/BioLib/blob/main/scripts/replay_geo.py","复算脚本")} ${external("https://github.com/ForrestGump618/BioLib/blob/main/docs/geo_replay.json","文件指纹与分组")}`)}
    <a class="solid" href="#/graph?node=benchmark:GSE211244&mode=tree">追溯依赖 →</a></article>`;
}

function refreshVisibleService() {
  if (!document.hidden && Date.now() - lastFeedCheck >= 60000) updateService();
}
setInterval(refreshVisibleService, 300000);
document.addEventListener("visibilitychange", refreshVisibleService);
async function load() {
  const token = ++request;
  const base = selectedBase();
  $("#refresh").disabled = true;
  $("#notice").textContent = "";
  let data,
    live = "";
  try {
    if (base) {
      try {
        const url = apiBase(base);
        data = prepare(await liveSnapshot(url), true);
        live = url;
      } catch {
        if (token !== request) return;
        $("#notice").textContent = "只读接口未返回完整记录，已转为读取站内快照。";
      }
    }
    if (!data)
      data = prepare(
        await get(document.documentElement.dataset.index || "./data/snapshot.json", token > 1),
      );
    if (token !== request) return;
    db = data;
    index = null;
    feedRequest++;
    activeBase = live;
    syncSaved();
    $("#origin").textContent = live ? "只读接口" : "数据快照";
    document.body.dataset.mode = live ? "live" : "snapshot";
    await draw();
    if (!live) updateService();
  } catch (e) {
    if (token !== request) return;

    db = null;
    activeBase = "";
    index = null;
    epoch++;
    document.body.dataset.mode = "error";
    $("#origin").textContent = "数据来源";
    view.innerHTML = errorCard(e);
  } finally {
    if (token === request) $("#refresh").disabled = false;
  }
}

// 记录和筛选条件均写入地址。关联只使用数据库标识或论文标识，不按标题猜测。
function route() {
  const [page, q = ""] = location.hash.slice(2).split("?");
  const params = new URLSearchParams(q);
  const key = page === "evidence" ? (params.get("tab") === "claims" ? "claims" : "papers") : page;
  const section = collections.includes(key) || key === "graph" || key === "bookmarks" ? key : "overview";
  return { key: section, params };
}
function href(key, params = {}) {
  const q = new URLSearchParams(params);
  if (key === "claims") q.set("tab", "claims");
  const page = ["claims", "papers"].includes(key) ? "evidence" : key;
  return "#/" + page + (q.size ? "?" + q : "");
}
const link = (k, key, label) =>
  `<a class="ref" href="${esc(href(k, { id: key }))}">${esc(label ?? key)} →</a>`;
const nodeKey = (n) => n.id.slice(n.id.indexOf(":") + 1);
function nodeLink(n, label) {
  if (n.type === "pmid") return external("https://pubmed.ncbi.nlm.nih.gov/"+nodeKey(n)+"/",label || n.label);
  if (n.type === "entity") return `<a class="ref" href="${esc(href("graph",{q:n.label,node:n.id}))}">${esc(label==="打开记录"?"查看关联":label||n.label)}</a>`;
  if (n.type === "benchmark") return '<a class="ref" href="#/candidates?study=geo">独立回测 ↗</a>';
  return link(types[n.type], nodeKey(n), label || n.label);
}
function chainLink(k, r) {
  const node = db.graph.nodes.find((n) => types[n.type] === k && nodeKey(n) === id(r));
  return node
    ? `<a class="solid" href="${esc(href("graph", { node: node.id }))}">在证据链中定位 →</a>`
    : "";
}
function compactTitle(c) {
  const ref = c.ir?.source_record;
  const desk = {
    "reactome:R-HSA-1640170": "细胞周期模型中的稳态与外部驱动",
    "rhea:10000": "RHEA:10000 反应的正向通量",
    "signor:SIGNOR-196116": "MDM2 与 TP53 蛋白稳定性",
    "go_cam:59cc772c00000000": "IL1R1 与 IL1RAP 共受体活性",
  };
  const raw = desk[ref?.source + ":" + ref?.source_record_id] || c.ir?.title;
  return raw && raw.length < 58
    ? raw
    : c.ir?.source_record?.source_record_id || c.pattern_id || c.id;
}
function title(k, r) {
  if (k === "theorems") return theoremTitle(r.lean_name);
  if (k === "candidates") return compactTitle(r);
  if (k === "claims") return [r.subject, r.relation, r.object].join(" ");
  return r.name || r.title || r.message || id(r);
}
function status(c) {
  return `<div class="signals"><span>形式证明 <b>${text(c.proof_status)}</b></span><span>模型实验验证 <b>${text(c.empirical_status)}</b></span></div>`;
}
function recordLabel(n) {
  if (n.type === "candidate") return compactTitle(find("candidates", nodeKey(n)) || n);
  if (n.type === "theorem") return theoremTitle(nodeKey(n)).split(".").pop();
  if (n.type === "paper") return n.pmid ? "PMID " + n.pmid : n.label;
  if (["claim","entity","pmid","benchmark"].includes(n.type)) return n.label;
  return n.source === "rhea" ? "RHEA:" + n.source_record_id : n.source_record_id || nodeKey(n);
}
function chain(c, selected = "", hero = false) {
  const key = "candidate:" + c.id;
  const edges = db.graph.edges.filter((e) => e.source === key);
  const nodes = edges.map((e) => db.graph.nodes.find((n) => n.id === e.target)).filter(Boolean);
  function step(k, items) {
    return `<div class="step">${
      items
        .map(
          (
            n,
          ) => `<a class="${selected === n.id ? "chosen" : ""}" href="${esc(href(types[n.type], { id: nodeKey(n) }))}" data-node="${esc(n.id)}">
      <small>${k}${n.type === "authority" ? " · " + text(n.source) : ""}</small>
      <strong>${esc(recordLabel(n))}</strong><span aria-hidden="true">↗</span>
    </a>`,
        )
        .join("") || "<small>未记录</small>"
    }</div>`;
  }
  const center = db.graph.nodes.filter((n) => n.id === key);
  return `<div class="chain ${hero ? "hero-chain" : ""}">
    ${step(
      "原始记录",
      nodes.filter((n) => ["authority", "claim"].includes(n.type)),
    )}
    <i aria-hidden="true"></i>${step("模型推论", center)}
    <i aria-hidden="true"></i>${step(
      "引用定理",
      nodes.filter((n) => n.type === "theorem"),
    )}
  </div>`;
}
function overview() {
  const s = db.sizes,
    c = list("candidates"),
    layers = db.overview.knowledge_layers;
  const selected =
    find("candidates", route().params.get("example")) ||
    c.find((r) => r.ir?.source_record?.source === "signor") ||
    c[0];
  const metrics = [
    ["authority", "数据库条目", s.authority - s.batch],
    ["theorems", "Lean 定理", s.theorems],
    ["papers", "可查文献", s.papers],
    ["claims", "观察记录", s.claims],
    ["candidates", "公开推论", c.length],
  ];
  return `<section class="hero">
    <div><h1>追溯一条<br><em>生物学推论</em></h1>
      <p>Lean 核验模型推理，实验结果单独标注。</p>
      <a class="solid" href="#/graph">查看证据链 →</a> <button class="outline" data-action="search">搜索知识库</button></div>
    ${
      selected
        ? `<div class="example">
      <div class="switch" aria-label="切换记录来源">${c
        .slice(0, 6)
        .map(
          (r) =>
            `<a href="${esc(href("overview", { example: r.id }))}" ${r === selected ? 'aria-current="true"' : ""}>${text(r.ir?.source_record?.source || r.id)}</a>`,
        )
        .join("")}</div>
      ${chain(selected, "", true)}${status(selected)}</div>`
        : ""
    }
    </section>
    <div class="row stamp">${serviceBox("brief")}<button data-action="source">${activeBase ? "只读接口" : "审阅快照"} · ${date(db.fetched_at)}</button></div>
    <nav class="metrics">${metrics.map(([k, n, count]) => `<a href="${href(k)}"><strong>${count}</strong> ${n}<span>↗</span></a>`).join("")}</nav>
    ${study()}<div class="columns">
    <section><div class="row"><h2>公开推论</h2><a href="#/candidates">全部 →</a></div>
    ${c
      .slice(0, 4)
      .map((r) => recordRow("candidates", r))
      .join("")}</section>
    <section><div class="row"><h2>知识分层</h2><a href="#/axioms">全部 →</a></div>
    ${Object.entries(layers || {})
      .map(
        ([k, n]) =>
          `<a class="tally" href="${href("axioms", { layer: k })}">${text(k)}<b>${esc(n)}</b></a>`,
      )
      .join("")}
    </section></div>`;
}

const definitions = {
  graph: ["证据链", "", ["type", "节点类型"]],
  authority: ["专业数据库", "", ["source", "数据库"], ["record_type", "记录类型"]],
  candidates: [
    "模型推论",
    "",
    ["result_kind", "类型"],
    ["proof_status", "形式证明"],
    ["empirical_status", "实验验证"],
  ],
  theorems: ["定理库", "", ["origin", "定理来源"], ["module", "模块"]],
  papers: ["文献与观察", "", ["area", "领域"], ["source", "来源"]],
  claims: ["文献与观察", "", ["review_status", "审阅状态"], ["species", "物种"]],
  axioms: ["知识分层", "经验观察不作为 Lean 全局公理。", ["layer", "知识类别"]],
  activity: ["系统状态", "", ["kind", "事件类型"]],
};
const value = (r, k) => (k === "area" ? r.classification?.area : r[k]);
const attr = (v) => `value="${esc(v)}"`;
function fields(k, rows, params) {
  return `<form id="filters" role="search">
    <input aria-label="筛选当前列表" type="search" name="q" placeholder="搜索编号或关键词" ${attr(params.get("q"))}>
    ${definitions[k]
      .slice(2)
      .map(([key, name]) => {
        const options = [...new Set(rows.map((r) => value(r, key)).filter(Boolean))].sort();
        const v = params.get(key);
        if (v && !options.includes(v)) options.push(v);
        return `<select name="${key}" aria-label="${name}"><option value="">全部${name}</option>${options.map((o) => `<option ${attr(o)} ${v === o ? "selected" : ""}>${text(o)}</option>`).join("")}</select>`;
      })
      .join("")}
    <a href="${href(k)}">重置</a></form>`;
}
const norm = (s) =>
  String(s || "")
    .normalize("NFKC")
    .toLowerCase()
    .trim();
const tokens = (s) => norm(s).split(/\s+/).filter(Boolean);
const corpus = new WeakMap();
function contains(row, q) {
  if (!q.length) return true;
  if (!corpus.has(row)) corpus.set(row, norm(JSON.stringify(row)));
  const s = corpus.get(row);
  return q.every((t) => s.includes(t));
}
function subtitle(k, r) {
  switch (k) {
    case "theorems":
      return [text(r.origin), text(r.module), "Lean 已核验", ...(theoremTitle(r.lean_name) !== r.lean_name ? [esc(r.lean_name)] : [])];
    case "candidates":
      return [text(r.result_kind), text(r.ir?.source_record?.source || r.id)];
    case "authority":
      return [
        text(r.source),
        text(r.source_record_id),
        text(r.record_type),
        "v" + esc(r.source_version),
      ];
    case "papers":
      return [text(r.journal), text(r.year), text(r.source)];
    case "claims":
      return [text(r.claim_id), text(r.species), text(r.review_status)];
    case "axioms":
      return [text(r.layer), text(r.status)];
    case "activity":
      return [date(r.ts), text(r.kind)];
  }
}
function translation(k, row) {
  return k === "papers" && row.title_zh
    ? `<span class="paper-translation"><small>AI 译名</small>${esc(row.title_zh)}</span>`
    : "";
}
function recordRow(k, r) {
  const description = {
    papers: r.abstract,
    theorems: r.statement,
    authority: r.normalized?.sentence || r.normalized?.definition || r.normalized?.summation,
    candidates: r.result_kind==="illustrative_formalization" ? capsule[r.ir?.source_record?.source]?.[0] || r.statement : r.statement,
    claims: r.measurement,
    axioms: r.statement,
  }[k];
  return `<a class="record" href="${esc(href(k, { id: id(r) }))}">
    <small>${subtitle(k, r).join(" · ")}</small>
    <h3>${esc(title(k, r))}</h3>${translation(k, r)}
    ${description && description !== title(k, r) ? `<p>${esc(description)}</p>` : ""}
    ${k === "candidates" ? status(r) : ""}</a>`;
}
function graphExtras(rows, params, chosen) {
  const mode = params.get("mode") || "network";
  const focus = chosen || rows.find(r => r.type === "benchmark") || rows[0];
  const nav = ["network","list","tree","gaps"].map((m,i) => {
    const query = new URLSearchParams(params);
    query.set("mode", m);
    return `<a href="${esc(href("graph",query))}" ${mode===m?'aria-current="page"':""}>${["网络","列表","证明树","待解问题"][i]}</a>`;
  }).join("");
  const head = `<div class="switch graph-switch">${nav}</div>`;
  const nodes = new Map(db.graph.nodes.map(n=>[n.id,n]));
  const jump = (n, m=mode) => `<a class="ref" href="${esc(href("graph",{mode:m,node:n.id}))}">${esc(recordLabel(n))}</a>`;
  if (mode==="list") return [head + rows.map(n=>`<div class="tally">${text(n.type)} · ${jump(n,"network")}</div>`).join(""),true];
  if (mode==="gaps") {
    const r = db.research;
    if (!r) return [head+"当前数据源没有情境审计。",true];
    const axes={cell_state:"细胞状态",tissue:"组织",cell_type:"细胞类型",disease:"疾病",dose:"剂量",time_window:"时间",species:"物种",experimental_model:"模型"};
    const join = keys => keys?.map(k=>axes[k]||k).join("、");
    return [head + `<section class="selection"><h2>情境不足 · ${r.blocked.length} 条</h2>
      <p>仅筛选方向与关系一致的实验记录。同名实体用于检索，跨模型的路径需额外论证。</p>
      ${r.blocked.map(b=>`<div class="readout">${b.ids.map(k=>link("claims",k)).join(" ")}
        <p>${esc([b.mismatch?.length?"不一致 · "+join(b.mismatch):"", b.missing?.length?"待补 · "+join(b.missing):""].filter(Boolean).join("。") || "需复核来源独立性和终点语义")}</p></div>`).join("")}
      <h2>跨情境差异</h2><p>${link("claims","CLM-0001","人肿瘤细胞中的 WAF1 诱导")} 与 ${link("claims","CLM-0015","小鼠胚胎鼻上皮中的表达")} 涉及不同物种和比较条件，不能直接判为相互反驳。</p>
      <h2>可比冲突 · ${r.conflicts.length} 组</h2>
      ${r.conflicts.map(([a,b,v])=>link("claims",a)+text(v)+link("claims",b)).join("")||"<p>现有快照中没有满足同一干预、对照、终点和完整情境条件的相反记录。证据一致性仍待核实。</p>"}</section>`, true];
  }
  const outgoing = n => db.graph.edges.filter(e=>e.source===n.id);
  if (mode==="tree") {
    function tree(n, seen=new Set()) {
      const deps = seen.has(n.id) ? [] : outgoing(n).filter(e=>!["mentions","conflict","null_difference","different_context"].includes(e.relation));
      return `<li>${nodeLink(n,recordLabel(n))}${deps.length ? "<ul>"+deps.map(e=>`<li><small>${text(e.relation)}</small><ul>${tree(nodes.get(e.target),new Set([...seen,n.id]))}</ul></li>`).join("")+"</ul>" : ""}</li>`;
    }
    const roots = chosen ? [chosen] : rows.filter(n=>["candidate","benchmark"].includes(n.type)||outgoing(n).some(e=>e.relation==="depends_on"));
    return [head+`<section class="selection"><h2>证明与证据依赖</h2><p>数学引用与经验前提分开列出。回测中的单步模板未覆盖情境转移。</p><ul class="proof-tree">${(roots.length?roots:rows).map(n=>tree(n)).join("")}</ul></section>`,true];
  }
  const neighbours = db.graph.edges.filter(e=>[e.source,e.target].includes(focus.id));
  return [head+`<section class="neighbour"><p class="note">点击关联节点继续探索。实体名称相同仅表示提及，未推定调控或支持。</p>
    <div class="hub"><strong>${esc(recordLabel(focus))}</strong> ${nodeLink(focus,"打开记录")}</div>
    <div class="spokes">${neighbours.map(e=>`<div><small>${focus.id===e.source?"→":"←"} ${text(e.relation)}</small><br>${jump(nodes.get(focus.id===e.source?e.target:e.source))}</div>`).join("")||"未记录直接连接"}</div></section>`,false];
}

function graph(rows, params) {
  const selection = params.get("node");
  const connected = new Set(rows.map((r) => r.id));
  const c = list("candidates").filter((r) => {
    const root = "candidate:" + r.id;
    return (
      connected.has(root) ||
      db.graph.edges.some((e) => e.source === root && connected.has(e.target))
    );
  });
  const chosen = db.graph.nodes.find((n) => selection === n.id);
  const [extras,only] = graphExtras(rows,params,chosen);
  if (only) return extras;
  const related = chosen
    ? db.graph.edges.filter((e) => e.source === selection || e.target === selection)
    : [];
  return extras + `${
    chosen
      ? `<section class="selection"><div class="row"><h2>${esc(recordLabel(chosen))}</h2>${nodeLink(chosen, "打开记录")}</div>
    <p>${esc(chosen.label)}</p>${related
      .map((e) => {
        const a = db.graph.nodes.find((n) => n.id === e.source),
          b = db.graph.nodes.find((n) => n.id === e.target);
        return `<p>${nodeLink(a, recordLabel(a))} ${text(e.relation)} ${nodeLink(b, recordLabel(b))}</p>`;
      })
      .join("")}</section>`
      : ""
  }
    ${c
      .map(
        (r) => `<section class="chain-block">${chain(r, selection)}${status(r)}
      <details><summary>模型前提与失效条件</summary>${bullets(r.assumptions)}<p>${esc(r.failure_condition || "未记录失效条件")}</p></details></section>`,
      )
      .join("")}
    <h2>全部匹配节点</h2><div class="chips">${rows.map((n) => `<a class="ref" href="${esc(href("graph", { node: n.id }))}">${text(n.type)} · ${esc(recordLabel(n))}</a>`).join("")}</div>`;
}
function results(k, params) {
  const q = tokens(params.get("q"));
  const rows = (k === "graph" ? db.graph.nodes : list(k)).filter(
    (r) =>
      definitions[k]
        .slice(2)
        .every(([key]) => !params.get(key) || value(r, key) === params.get(key)) && contains(r, q),
  );
  const limit = Math.min(rows.length, Math.max(12, Math.floor(Number(params.get("limit"))) || 12));
  const total = (k === "graph" ? db.graph.nodes : list(k)).length;
  const header =
    rows.length === total ? "" : `<p class="note" role="status">匹配 ${rows.length} / ${total}</p>`;
  if (!rows.length)
    return (
      header +
      `<div class="empty">没有符合条件的记录。<a class="ref" href="${href(k)}">清除筛选</a></div>`
    );
  if (k === "graph") return header + graph(rows, params);
  return (
    header +
    rows
      .slice(0, limit)
      .map((r) => recordRow(k, r))
      .join("") +
    (rows.length > limit
      ? `<button class="outline more" data-action="more">继续查看 · ${limit} / ${rows.length}</button>`
      : "")
  );
}
// 旧快照只携带最近 50 条文献。复原记录展示实际来源、导出时间与历史提交。
function exportNote(row) {
  const exports = db.papers?.public_exports;
  if (!Array.isArray(exports)) return "";
  const subset = row ? exports.filter((part) => part.ids.includes(row.id)) : exports;
  const links = subset.map((part) => {
    const rev = part.commit;
    return /^[a-f0-9]{40}$/.test(rev)
      ? external(
          "https://github.com/ForrestGump618/BioLib/blob/" + rev + "/web/data/snapshot.json",
          date(part.captured_at) + " · " + (row ? "v" + row.version : part.ids.length + " 篇"),
        )
      : "";
  });
  return row
    ? `<p class="note">公开导出来源 ${links.join(" ")}</p>`
    : `<details><summary>文献来源 · ${exports.length} 次公开导出</summary>
    <p class="note">最近一次导出只列出 ${exports[0].ids.length} 篇，余下 ${db.sizes.papers - exports[0].ids.length} 篇取自较早的公开记录。每篇保留可追溯的最新版本，已核对 PMID、DOI 与内容摘要值。</p>
    ${links.join(" ")}</details>`;
}

function collection(k, params) {
  const s = db.sizes;
  const summary = {
    theorems: () =>
      `${list(k).filter((r) => r.origin === "source").length} 条源码定理 · ${list(k).filter((r) => r.origin === "derived").length} 条组合定理`,
    authority: () => `${s.authority - s.batch} 条专业记录 · ${s.batch} 条批次信息`,
    candidates: () =>
      `${list(k).length} 条已审阅 · ${list(k).filter((r) => r.result_kind === "unproved_conjecture" && r.proof_status === "Undetermined").length} 条待证猜想`,
    graph: () => `${db.graph.nodes.length} 个节点 · ${db.graph.edges.length} 条引用`,
    activity: () => `${s.activity} 条公开事件`,
    axioms: () => `${s.axioms} 条记录`,
  };
  const info = ["claims", "papers"].includes(k)
    ? `<div class="switch"><a href="#/evidence" ${k === "papers" ? 'aria-current="page"' : ""}>文献 ${s.papers} / ${s.papersTotal}</a><a href="#/evidence?tab=claims" ${k === "claims" ? 'aria-current="page"' : ""}>观察 ${s.claims}</a></div>`
    : `<b>${summary[k]?.() || ""}</b>`;
  return `<header class="intro"><div class="row"><h1>${definitions[k][0]}</h1>${info}</div>${definitions[k][1] ? `<p>${definitions[k][1]}</p>` : ""}</header>
    ${k === "activity" ? serviceBox("status")+runtime() : ""}
    ${k === "papers" ? serviceBox("papers") : ""}
    ${k === "candidates" ? study() : ""}
    ${k === "papers" ? exportNote() : ""}


    ${k === "papers" && s.papers < s.papersTotal ? `<p class="note">来源共 ${s.papersTotal} 篇，本次载入 ${s.papers} 篇。搜索范围限于已载入的记录。</p>` : ""}
    ${fields(k, k === "graph" ? db.graph.nodes : list(k), params)}<section id="results">${results(k, params)}</section>`;
}
function runtime() {
  const { jobs = {}, worker, crawl = [] } = db.overview;
  return `<section class="runtime"><strong>采集时的服务状态 · ${date(db.fetched_at)}</strong>
    <p>任务完成 ${esc(jobs.done)} · 失败 ${esc(jobs.failed)} · 排队 ${esc(jobs.pending)} · 运行 ${esc(jobs.running)}</p>
    <p>最近心跳 ${date(worker?.last_seen)} · ${text(worker?.status)}${activeBase ? "" : "（历史记录）"}</p>
    ${crawl.map((r) => `<p>${text(r.source)} · ${date(r.last_run_at)} · ${text(r.last_status)}</p>`).join("")}</section>`;
}

function bullets(rows) {
  return rows?.length ? `<ul>${rows.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>` : "";
}
function block(name, html) {
  return html ? `<section><h2>${name}</h2>${html}</section>` : "";
}
function facts(items) {
  return `<dl>${Object.entries(items)
    .filter(([, v]) => v != null && v !== "")
    .map(
      ([k, v]) =>
        `<dt>${esc(k)}</dt><dd>${esc(typeof v === "object" ? JSON.stringify(v) : v)}</dd>`,
    )
    .join("")}</dl>`;
}
function code(source, name = "查看证明源码") {
  return source
    ? `<details><summary>${name}</summary><pre>${esc(typeof source === "string" ? source : JSON.stringify(source, null, 2))}</pre></details>`
    : "";
}
function paperLinks(r) {
  const { pmid, doi, pmcid } = r;
  return [
    /^\d+$/.test(pmid)
      ? external("https://pubmed.ncbi.nlm.nih.gov/" + pmid + "/", "PMID " + pmid)
      : "",
    doi
      ? external(
          "https://doi.org/" + String(doi).replace(/^https?:\/\/doi\.org\//i, ""),
          "DOI " + doi,
        )
      : "",
    /^PMC\d+$/.test(pmcid)
      ? external("https://pmc.ncbi.nlm.nih.gov/articles/" + pmcid + "/", pmcid)
      : "",
    !pmid && !doi ? external(r.url, "文献来源") : "",
  ].join(" ");
}
function reference(key) {
  if (key.startsWith("CLM-")) return link("claims", key);
  if (key.includes(":")) return link("authority", key);
  if (key.startsWith("BioLib.") || key.startsWith("biolib_")) return link("theorems", key);
  return esc(key);
}
function citations(r) {
  return (r.evidence || []).map(reference).join(" ");
}
function recordInfo(k, r) {
  if (k === "candidates") {
    const review = r.structured_review;
    const refs = r.ir?.source_record;
    const dependencies = (r.theorem_links || []).filter((t) => t.lean_name !== r.lean_theorem);
    return `${status(r)}<p>${esc(r.statement)}</p>${assessment(r)}
      ${block("记录与出处", citations(r) + (refs ? facts({ 数据库: refs.source, 记录版本: refs.source_version, 原始表述: r.ir.source_quote, 许可: refs.license_name }) : ""))}
      ${block("模型假设", bullets(r.assumptions))}
      ${block("边界与反例", esc(r.failure_condition) + code(r.countermodel, "查看反例") + bullets(r.notes))}
      ${block("证明依赖", dependencies.map((t) => link("theorems", t.lean_name)).join(" "))}
      ${block("形式命题", `<pre>${esc(r.formal_statement)}</pre>${code(r.proof_source)}${facts({ "Lean 声明": r.lean_theorem, 依赖公理: r.lean_axioms?.join(", "), 桥接假设: r.bridges?.join(", ") })}`)}
      ${block("公开审阅", facts({ 审阅人: review.reviewer, 审阅时间: date(review.reviewed_at), 审阅记录: review.note, 形式证明: r.proof_status, 实验验证: r.empirical_status }) + code(r.scores, "原始评分分量（非验证概率）"))}`;
  }
  if (k === "theorems") {
    const source =
      r.origin === "source" && /^BioLib\/\w+\/\w+\.lean$/.test(r.source_path)
        ? external(
            "https://github.com/ForrestGump618/BioLib/blob/main/" +
              r.source_path +
              "#L" +
              r.source_line,
            r.source_path + " · L" + r.source_line,
          )
        : "";
    return `<pre>${esc(r.statement)}</pre><p>${esc(r.biological_interpretation)}</p>
      ${block("前提", bullets(r.assumptions))}${block("示例", esc(r.example))}${block("适用边界", esc(r.failure_condition))}
      ${block("证明引用", r.dependencies?.map(reference).join(" "))}
      ${block("核验记录", source + code(r.proof_source) + facts({ 核验时间: date(r.verified_at), 依赖公理: r.axioms?.join(", "), 核验版本: r.verified_hash, 标签: r.tags?.join(" · ") }))}
      <p class="note">形式核验记录只覆盖所列模型与前提。最新源码位置可能随仓库版本变化。</p>`;
  }
  if (k === "authority") {
    const n = r.normalized || {};
    const source =
      r.source === "rhea" && /^\d+$/.test(r.source_record_id)
        ? "https://www.rhea-db.org/rhea/" + r.source_record_id
        : r.source_url;
    const refs = (r.original_literature || [])
      .map((ref) => (/^PMID:\d+$/.test(ref) ? paperLinks({ pmid: ref.slice(5) }) : esc(ref)))
      .join(" ");
    return `<p>${esc(n.sentence || n.summation || n.definition || n.equation)}</p>
      ${external(source, "原始记录")} ${external(r.license_url, r.license_name)}
      ${facts({ 记录编号: r.source_record_id, 版本: r.source_version, 物种: r.species, 证据类型: r.evidence_type, 采集时间: date(r.retrieved_at), 来源摘要值: r.payload_hash })}
      ${block("原始文献", refs || "这条导入记录未附直接文献标识，可打开原始记录核实。")}${code(n, "查看标准化记录")}`;
  }
  if (k === "axioms") {
    const ref = r.details?.candidate_id
      ? link("candidates", r.details.candidate_id)
      : r.layer === "formal_theorems"
        ? link("theorems", r.name)
        : "";
    return `${r.statement !== r.name ? `<p>${esc(r.statement)}</p>` : ""}${block("相关记录", [ref, citations(r)].filter(Boolean).join(" "))}
      ${block("假设", bullets(r.assumptions))}${block("适用范围", facts(r.scope || {}))}${block("不确定性", esc(r.uncertainty))}${code(r.details, "查看登记详情")}`;
  }
  if (k === "papers" || k === "claims") {
    const other = k === "papers" ? "claims" : "papers";
    const refs = list(other).filter(
      (p) => (r.pmid && p.pmid === r.pmid) || (r.doi && norm(p.doi) === norm(r.doi)),
    );
    return `${paperLinks(r)}${k === "papers" ? exportNote(r) : ""}${block("同一文献的关联记录", refs.map((p) => link(other, id(p), title(other, p))).join(" "))}
      ${
        k === "papers"
          ? facts({
              作者: r.authors?.join(", "),
              刊物: r.journal,
              发表: r.publication_date || r.year,
              索引来源: r.source,
              许可: r.license || "未记录",
            }) + block("摘要", esc(r.abstract || "暂无摘要"))
          : block("记录摘要", esc(r.measurement)) +
            block("核验限制", bullets(r.limitations) + esc(r.uncertainty)) +
            block(
              "研究背景",
              facts({
                物种: r.species,
                组织: r.tissue,
                模型: r.experimental_model,
                细胞类型: r.cell_type,
                来源: r.source_location,
                观察指标: r.outcome,
                比较条件: r.comparator,
                效应方向: r.effect_direction,
                效应值: r.effect_size,
              }),
            ) +
            block("假设", bullets(r.assumptions))
      }`;
  }
  return facts(r.data || {});
}
// 收藏只保留本站记录的分类和标识，切换数据源时分别显示。
function storageKey() {
  return "biolib-bookmarks-v1:" + (activeBase || "snapshot");
}
let saved = new Set(), noticeTimer;
function readSaved() {
  const raw = localStorage.getItem(storageKey());
  let rows;
  try { rows = JSON.parse(raw || "[]"); } catch { return new Set(); }
  return new Set(Array.isArray(rows) ? rows.filter(key => {
    if (typeof key !== "string") return false;
    const i = key.indexOf(":");
    return i > 0 && key.length > i + 1 && collections.includes(key.slice(0, i));
  }) : []);
}
function paintSaved() {
  $("#saved-count").textContent = saved.size ? " " + saved.size : "";
  for (const button of document.querySelectorAll('[data-action="save"]')) {
    const on = saved.has(button.dataset.record);
    button.setAttribute("aria-pressed", String(on));
    button.textContent = on ? "已收藏" : "收藏";
    button.title = on ? "取消收藏" : "加入收藏";
  }
}
function syncSaved() {
  try { saved = readSaved(); } catch { saved = new Set(); }
  paintSaved();
}
function inform(message) {
  const note = $("#saved-notice");
  note.textContent = message;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => { note.textContent = ""; }, 2400);
}
function splitKey(key) {
  const i = key.indexOf(":");
  return [key.slice(0, i), key.slice(i + 1)];
}
function savedList() {
  return `<h1>我的收藏</h1><p class="note">${saved.size} 条 · 仅保存在本机浏览器，按数据来源分开显示</p>${
    saved.size ? [...saved].map(key => {
      const [k, code] = splitKey(key);
      const record = find(k, code);
      const heading = `<small>${text(k)} · ${esc(code)}</small>`;
      const item = record
        ? `<a href="${esc(href(k, {id:code}))}">${heading}${esc(title(k, record))} →</a>`
        : `<span>${heading}当前数据未载入这条记录</span><button class="outline" data-action="retry-saved">重试</button>`;
      return `<div class="saved-row">${item}<button class="outline" data-action="remove" data-record="${esc(key)}" aria-label="移除 ${esc(code)}">移除</button></div>`;
    }).join("") : '<p>打开记录，点击「收藏」即可加入。</p><a class="ref" href="#/theorems">浏览定理库 →</a>'
  }`;
}
function toggleSaved(button) {
  const key = button.dataset.record;
  const adding = button.dataset.action === "save" && button.getAttribute("aria-pressed") !== "true";
  const position = [...saved].indexOf(key);
  try {
    const next = readSaved();
    next.delete(key);
    const rows = adding ? [key, ...next] : [...next];
    localStorage.setItem(storageKey(), JSON.stringify(rows));
    saved = new Set(rows);
  } catch {
    inform("本机存储不可用或空间不足，收藏未更改");
    return;
  }
  paintSaved();
  inform(adding ? "已加入收藏" : "已移出收藏");
  if (route().key === "bookmarks") {
    view.innerHTML = savedList();
    const buttons = view.querySelectorAll('[data-action="remove"]');
    (buttons[Math.min(position, buttons.length - 1)] || view.querySelector("a"))?.focus({preventScroll:true});
  }
}
function refreshSaved() {
  const previous = [...saved];
  syncSaved();
  if (route().key === "bookmarks" && (previous.length !== saved.size || previous.some(key => !saved.has(key)))) draw();
}
window.addEventListener("pageshow", e => { if (e.persisted) refreshSaved(); });

// 同一历史条目保留列表筛选、已加载数与当前位置，不影响真实链接的新标签打开。
function rememberEntry(event) {
  const anchor = event.target.closest('a[href^="#/"]');
  if (!anchor || anchor.hash === location.hash || event.defaultPrevented || event.button ||
      event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  const entry = { hash: location.hash || "#/overview", y: window.scrollY };
  history.replaceState({ ...history.state, bioEntry: entry }, "");
  const previous = route();
  const dest = new URLSearchParams(anchor.hash.split("?")[1]);
  if (dest.has("id") && !previous.params.has("id") && (previous.key === "bookmarks" ||
      previous.key === "graph" || collections.includes(previous.key))) nextOrigin = entry;
  else nextOrigin = null;
}
let nextOrigin = null;
function detail(k, r) {
  if (!r) return `<h1>本次数据未包含此记录</h1><a class="ref" href="${href(k)}">返回${text(k)}</a>`;
  const origin = history.state?.bioOrigin;
  const back = origin?.hash?.startsWith("#/") ? origin.hash : href(k);
  const key = k + ":" + id(r);
  return `<article class="detail"><div class="row"><a class="ref" data-list-back href="${esc(back)}">← ${origin ? "返回列表" : text(k)}</a>
    <div class="save-actions"><button class="outline" data-action="save" data-record="${esc(key)}" aria-pressed="${saved.has(key)}">${saved.has(key) ? "已收藏" : "收藏"}</button>
    <button class="outline" data-action="copy">复制记录链接</button></div></div>
    <p class="tag">${subtitle(k, r).join(" · ")} · ${esc(id(r))}</p>
    <h1>${esc(title(k, r))}</h1>${translation(k, r)}${chainLink(k, r)}${recordInfo(k, r)}</article>`;
}

async function draw() {
  const token = ++epoch;
  const { key: k, params } = route();
  if (nextOrigin && params.has("id") && !history.state?.bioOrigin) {
    history.replaceState({ ...history.state, bioOrigin: nextOrigin }, "");
  }
  nextOrigin = null;
  const entry = history.state?.bioEntry;
  const restore = entry?.hash === (location.hash || "#/overview") ? entry : null;
  const selected = $("#tabs a[aria-current]");
  selected?.removeAttribute("aria-current");
  const tab = $(`#tabs a[href="${href(k === "claims" ? "papers" : k)}"]`);
  tab?.setAttribute("aria-current", "page");
  if (!db) return;
  try {
    network.open = false;
    if (dialog.open) dialog.close();
    if (k === "bookmarks") {
      const groups = new Set([...saved].map(key => splitKey(key)[0]));
      await Promise.allSettled([...groups].map(need));
    } else if (k !== "overview" && k !== "graph") {
      if (!db[k]) view.innerHTML = '<div class="skeleton" role="status">正在读取记录…</div>';
      const keys = [k];
      if (params.has("id") && ["papers", "claims"].includes(k))
        keys.push(k === "papers" ? "claims" : "papers");
      await Promise.all(keys.map(need));
    }
    if (token !== epoch) return;
    const r = params.has("id") && collections.includes(k);
    const record = r && find(k, params.get("id"));
    document.title = (record ? title(k, record) : labels[k]) + " · BioLib";
    view.innerHTML = k === "bookmarks" ? savedList() : k === "overview" ? overview() : k==="candidates" && params.get("study")==="geo" && db.research?.model ? study(true) : r ? detail(k, record) : collection(k, params);
    if (restore) {
      window.scrollTo({top:restore.y,behavior:"instant"});
      requestAnimationFrame(() => { if (token === epoch) window.scrollTo({top:restore.y,behavior:"instant"}); });
    } else if (k === "overview" && params.has("example")) {
      view.querySelector(".switch [aria-current]")?.focus({ preventScroll: true });
    } else {
      window.scrollTo({top:0,behavior:"instant"});
      if (epoch > 1) view.focus({ preventScroll: true });
    }
    reveal();
  } catch (e) {
    if (token === epoch) view.innerHTML = errorCard(e);
  }
}
const watch =
  "IntersectionObserver" in window
    ? new IntersectionObserver(
        (entries) => {
          for (const entry of entries)
            if (entry.isIntersecting) {
              entry.target.classList.add("in");
              watch.unobserve(entry.target);
            }
        },
        { rootMargin: "0px 0px 30px" },
      )
    : null;
function reveal() {
  watch?.disconnect();
  view.querySelectorAll(".chain-block,.columns section,.record").forEach((el, i) => {
    el.style.setProperty("--delay", (i % 5) * 40 + "ms");
    watch?.observe(el);
  });
}
function changeResults(more = false) {
  const { key: k, params } = route();
  if (!$("#filters")) return;
  for (const [name, value] of new FormData($("#filters"))) {
    if (value) params.set(name, value);
    else params.delete(name);
  }
  params.delete("node");
  const oldLimit = Number(params.get("limit")) || 12;
  if (more) params.set("limit", String(oldLimit + 12));
  else params.delete("limit");
  history.replaceState(null, "", href(k, params));
  $("#results").innerHTML = results(k, params);
  if (more) $("#results").querySelectorAll(".record")[oldLimit]?.focus({ preventScroll: true });
  reveal();
}
function sourceDialog() {
  modal(
    "数据来源",
    `${
      db
        ? `<p>${activeBase ? "只读接口" : "站内快照"} · ${date(db.fetched_at)}</p>
    <p>本次载入 ${db.sizes.papers} / ${db.sizes.papersTotal} 篇文献、${db.sizes.claims} 条公开观察和 ${list("candidates").length} 条经审阅的推论。采集时间按本地时区显示。</p>
    <p>快照记录采集时的状态。刷新会重读已发布数据，站点本身不运行推理。</p>`
        : ""
    }
    <form id="api"><label for="base">可选的只读 API 地址</label><input id="base" type="url" placeholder="https://…" ${attr(selectedBase())}>
    <p class="note">只使用你信任的地址。配置保存在当前浏览器。接口不可用时读取站内快照。</p>
    <p id="api-error" role="alert"></p><button class="solid">保存并刷新</button> <button class="outline" type="button" data-action="clear">使用快照</button></form>`,
  );
}
function setSource(value) {
  try {
    const base = apiBase(value);
    stored(apiKey, base);
    const url = new URL(location.href);
    url.searchParams.delete("api");
    history.replaceState(null, "", url);
    dialog.close();
    load();
  } catch (e) {
    $("#api-error").textContent = e.message;
  }
}
let hits = [],
  cursor = -1;
async function search() {
  if (!db) return sourceDialog();
  modal(
    "搜索全部公开记录",
    `<input id="search" type="search" placeholder="名称、Lean 声明、DOI、PMID 或数据库编号" aria-label="全站搜索" autocomplete="off">
    <p id="total" class="note" role="status">正在读取索引…</p><div id="hits"></div>`,
  );
  const input = $("#search");
  hits = [];
  cursor = -1;
  input.focus();
  await matchRecords(input);
}
let matchRequest = 0, searchTimer;
async function matchRecords(input) {
  const requestId = ++matchRequest;
  const source = db;
  const groups = collections.filter(k => k !== "activity");
  const full = Boolean(input.value.trim());
  try {
    if (!index || (full && !index.complete)) {
      const keys = [];
      let count = 0;
      for (const key of groups) {
        keys.push(key);
        count += source.sizes[key];
        if (!full && count >= 40) break;
      }
      await Promise.all(keys.map(need));
      if (requestId !== matchRequest || source !== db || !dialog.open || !input.isConnected) return;
      const entries = keys.flatMap(k => list(k).map(r => ({
        k, r, name: norm(title(k, r)), key: norm(id(r)),
        refs: [r.pmid, r.doi, r.source_record_id, r.claim_id, r.lean_name].filter(Boolean).map(norm)
      })));
      index = { entries, complete:keys.length === groups.length, count:groups.reduce((n,k)=>n+source.sizes[k],0) };
    }
    renderHits();
  } catch {
    if (requestId === matchRequest && input.isConnected) $("#total").textContent = "部分索引未载入，请重试。";
  }
}
dialog.addEventListener("close", () => { clearTimeout(searchTimer); matchRequest++; });
function renderHits() {
  if (!index || !$("#search")) return;
  const query = norm($("#search").value);
  const q = tokens(query);
  const rows = index.entries.filter((r) => contains(r.r, q) || q.every((t) => r.name.includes(t)));
  const score = (e) =>
    e.key === query || e.refs.includes(query)
      ? 6
      : e.name === query
        ? 5
        : e.name.startsWith(query)
          ? 4
          : e.name.includes(query)
            ? 3
            : 1;
  if (query) rows.sort((a, b) => score(b) - score(a));
  hits = rows.slice(0, 40);
  cursor = hits.length ? 0 : -1;
  const total = query ? rows.length : index.count;
  $("#total").textContent =
    `${total} 条匹配${hits.length < total ? " · 仅显示前 40 条，可增加关键词" : ""} · 含文献 ${db.sizes.papers} / ${db.sizes.papersTotal} 篇`;
  $("#hits").innerHTML = hits
    .map(
      ({ k, r }, i) =>
        `<a href="${esc(href(k, { id: id(r) }))}" ${i === 0 ? 'aria-current="true"' : ""}><small>${text(k)} · ${esc(id(r))}</small>${esc(title(k, r))}</a>`,
    )
    .join("");
  dialog.scrollTop = 0;
}
function theme(next) {
  document.documentElement.dataset.theme = next;
  $('[data-action="theme"]').setAttribute("aria-pressed", String(next === "dark"));
}
theme(document.documentElement.dataset.theme || "light");
window.addEventListener("storage", (e) => {
  if (e.key === null || e.key === storageKey()) refreshSaved();
  if (e.key === scheme && ["dark", "light"].includes(e.newValue)) theme(e.newValue);
});
document.addEventListener("click", async (e) => {
  if (e.target.closest("[data-list-back]") && history.state?.bioOrigin && history.length > 1 &&
      !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey && !e.button) {
    e.preventDefault();
    history.back();
    return;
  }
  rememberEntry(e);
  const button = e.target.closest("[data-action]");
  if (!network.contains(e.target) || e.target.closest("a")) network.open = false;
  if (e.target === dialog || (e.target.closest("#hits a") && !e.metaKey && !e.ctrlKey && !e.shiftKey)) dialog.close();
  if (e.target.closest(".skip")) {
    e.preventDefault();
    view.focus();
  }
  if (!button) return;
  switch (button.dataset.action) {
    case "save":
    case "remove":
      toggleSaved(button);
      break;
    case "retry-saved":
      draw();
      break;
    case "theme": {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      theme(next);
      stored(scheme, next);
      break;
    }
    case "copy": {
      try {
        await navigator.clipboard.writeText(location.origin + location.pathname + location.hash);
        button.textContent = "已复制";
      } catch {
        modal(
          "复制记录链接",
          `<input readonly aria-label="记录链接" ${attr(location.origin + location.pathname + location.hash)}>`,
        );
        panel.querySelector("input").select();
      }
      break;
    }
    case "more":
      changeResults(true);
      break;
    case "source":
      sourceDialog();
      break;
    case "clear":
      setSource("");
      break;
    case "search":
      search();
      break;
    case "refresh":
      load();
      break;
    case "close":
      dialog.close();
      break;
  }
});
document.addEventListener("submit", (e) => {
  e.preventDefault();
  if (e.target.id === "api") setSource($("#base").value);
  if (e.target.id === "filters") changeResults();
});
function handleInput(e) {
  if (e.isComposing) return;
  if (e.target.id === "search") {
    clearTimeout(searchTimer);
    matchRequest++;
    if (index?.complete) renderHits();
    else {
      hits = []; cursor = -1;
      $("#hits").replaceChildren();
      $("#total").textContent = "正在读取索引…";
      const input = e.target;
      searchTimer = setTimeout(() => matchRecords(input), 110);
    }
  }
  if (e.target.closest("#filters")) changeResults();
}
document.addEventListener("input", handleInput);
document.addEventListener("compositionend", handleInput);
document.addEventListener("keydown", (e) => {
  if (e.isComposing || e.keyCode === 229) return;
  if (e.key === "Escape" && network.open) {
    network.open = false;
    network.querySelector("summary").focus();
  }
  if (
    e.target.id === "search" &&
    hits.length &&
    ["ArrowDown", "ArrowUp", "Enter"].includes(e.key)
  ) {
    e.preventDefault();
    const links = [...document.querySelectorAll("#hits a")];
    if (e.key === "Enter") {
      links[cursor]?.click();
      return;
    }
    links[cursor]?.removeAttribute("aria-current");
    cursor = (cursor + (e.key === "ArrowUp" ? -1 : 1) + hits.length) % hits.length;
    links[cursor]?.setAttribute("aria-current", "true");
    links[cursor]?.scrollIntoView({ block: "nearest" });
  }
  if (
    !dialog.open &&
    ((e.key === "/" && !e.target.closest("input,select,textarea")) ||
      ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k"))
  ) {
    e.preventDefault();
    search();
  }
});
window.addEventListener("hashchange", draw);
load();

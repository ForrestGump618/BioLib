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
  graph: "证据链",
  candidates: "模型推论",
  theorems: "定理库",
  authority: "专业数据库",
  evidence: "文献与观察",
  papers: "文献",
  claims: "观察记录",
  axioms: "知识分层",
  activity: "运行日志",
  illustrative_formalization: "模型示例",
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
  proof_step: "使用定理",
  supported_by: "引用观察",
  encoded_from_authority: "引用数据库",
  depends_on: "依赖定理",
};
const text = (key) => esc(Object.hasOwn(labels, key) ? labels[key] : key || "未标注");
const types = {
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
    credentials: "omit",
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
    if (!live && k !== "candidates" && data.parts?.[k]) {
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
  if (target[k]) return;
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
        await get(document.documentElement.dataset.index || "./data/snapshot.json", true),
      );
    if (token !== request) return;
    db = data;
    index = null;
    activeBase = live;
    $("#origin").textContent = live ? "只读接口" : "数据快照";
    document.body.dataset.mode = live ? "live" : "snapshot";
    await draw();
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
  const section = collections.includes(key) || key === "graph" ? key : "overview";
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
  if (k === "theorems") return r.lean_name;
  if (k === "candidates") return compactTitle(r);
  if (k === "claims") return [r.subject, r.relation, r.object].join(" ");
  return r.name || r.title || r.message || id(r);
}
function status(c) {
  return `<div class="signals"><span>形式证明 <b>${text(c.proof_status)}</b></span><span>实验验证 <b>${text(c.empirical_status)}</b></span></div>`;
}
function recordLabel(n) {
  if (n.type === "candidate") return compactTitle(find("candidates", nodeKey(n)) || n);
  if (n.type === "theorem") return nodeKey(n).split(".").pop();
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
      <p>从数据库记录出发，逐项核对模型的假设、证明和实验证据。Lean 检查的是给定前提下的推理。</p>
      <a class="solid" href="#/graph">查看证据链 →</a> <button class="outline" data-action="search">搜索知识库</button></div>
    ${
      selected
        ? `<div class="example">
      <div class="row"><strong>推论溯源</strong><div class="switch">${c
        .slice(0, 6)
        .map(
          (r) =>
            `<a href="${esc(href("overview", { example: r.id }))}" ${r === selected ? 'aria-current="true"' : ""}>${text(r.ir?.source_record?.source || r.id)}</a>`,
        )
        .join("")}</div></div>
      ${chain(selected, "", true)}${status(selected)}</div>`
        : ""
    }
    </section>
    <div class="row stamp"><button data-action="source">${activeBase ? "只读接口" : "数据快照"} · ${date(db.fetched_at)}</button><span>${s.papers} / ${esc(s.papersTotal)} 篇文献可查 · 数据库另有 ${s.batch} 条批次记录</span></div>
    <nav class="metrics">${metrics.map(([k, n, count]) => `<a href="${href(k)}"><strong>${count}</strong> ${n}<span>↗</span></a>`).join("")}</nav>
    <div class="columns">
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
    <p class="note">组合定理只统计由其他定理推导的条目。完整目录还收录源码定理。</p></section></div>`;
}

const definitions = {
  graph: [
    "证据链",
    "选择任一节点，核对推论引用的原始记录、前提以及 Lean 证明。",
    ["type", "节点类型"],
  ],
  authority: [
    "专业数据库",
    "逐项查看数据库版本、许可与原始出处。采集批次单独标注。",
    ["source", "数据库"],
    ["record_type", "记录类型"],
  ],
  candidates: [
    "模型推论",
    "审阅决定公开范围。模型示例沿用已有知识，实验状态单独列示。",
    ["result_kind", "类型"],
    ["proof_status", "形式证明"],
    ["empirical_status", "实验验证"],
  ],
  theorems: [
    "定理库",
    "查看定理的前提、适用边界和证明源码。核验状态来自已有审计记录。",
    ["origin", "定理来源"],
    ["module", "模块"],
  ],
  papers: [
    "文献与观察",
    "可检索的论文和摘自摘要的观察分开列示。文献收录本身不构成验证。",
    ["area", "领域"],
    ["source", "来源"],
  ],
  claims: [
    "文献与观察",
    "核对观察的对象、物种、测量、限制与论文出处。",
    ["review_status", "审阅状态"],
    ["species", "物种"],
  ],
  axioms: [
    "知识分层",
    "按定义、规律、假设和观察分类。经验观察不作为 Lean 全局公理。",
    ["layer", "知识类别"],
  ],
  activity: [
    "运行日志",
    "按抓取、核验与审阅事件查看记录。时间按浏览器时区显示。",
    ["kind", "事件类型"],
  ],
};
const value = (r, k) => (k === "area" ? r.classification?.area : r[k]);
const attr = (v) => `value="${esc(v)}"`;
function fields(k, rows, params) {
  return `<form id="filters" role="search">
    <input aria-label="筛选当前列表" type="search" name="q" placeholder="输入编号、名称或关键词" ${attr(params.get("q"))}>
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
      return [text(r.origin), text(r.module), "Lean 已核验"];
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
function recordRow(k, r) {
  const description = {
    papers: r.abstract,
    theorems: r.statement,
    authority: r.normalized?.sentence || r.normalized?.definition || r.normalized?.summation,
    candidates: r.statement,
    claims: r.measurement,
    axioms: r.statement,
  }[k];
  return `<a class="record" href="${esc(href(k, { id: id(r) }))}">
    <small>${subtitle(k, r).join(" · ")}</small>
    <h3>${esc(title(k, r))}</h3>
    ${description && description !== title(k, r) ? `<p>${esc(description)}</p>` : ""}
    ${k === "candidates" ? status(r) : ""}</a>`;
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
  const related = chosen
    ? db.graph.edges.filter((e) => e.source === selection || e.target === selection)
    : [];
  return `${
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
  const header = `<p class="note" role="status">匹配 ${rows.length} ${k === "graph" ? "个节点" : "条记录"}</p>`;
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
    : `<details><summary>文献数据来自同一项目的 ${exports.length} 次公开导出</summary>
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
    activity: () => `本次返回 ${s.activity} 条公开事件`,
  };
  const info = ["claims", "papers"].includes(k)
    ? `<div class="switch"><a href="#/evidence" ${k === "papers" ? 'aria-current="page"' : ""}>文献 ${s.papers} / ${s.papersTotal}</a><a href="#/evidence?tab=claims" ${k === "claims" ? 'aria-current="page"' : ""}>观察 ${s.claims}</a></div>`
    : `<b>${summary[k]?.() || ""}</b>`;
  return `<header class="intro"><div class="row"><h1>${definitions[k][0]}</h1>${info}</div><p>${definitions[k][1]}</p></header>
    ${k === "activity" ? runtime() : ""}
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
    return `${status(r)}<p>${esc(r.statement)}</p>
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
function detail(k, r) {
  if (!r) return `<h1>本次数据未包含此记录</h1><a class="ref" href="${href(k)}">返回${text(k)}</a>`;
  return `<article class="detail"><div class="row"><a class="ref" href="${href(k)}">← ${text(k)}</a>
    <button class="outline" data-action="copy">复制记录链接</button></div>
    <p class="tag">${subtitle(k, r).join(" · ")} · ${esc(id(r))}</p>
    <h1>${esc(title(k, r))}</h1>${chainLink(k, r)}${recordInfo(k, r)}</article>`;
}

async function draw() {
  const token = ++epoch;
  const { key: k, params } = route();
  const selected = $("#tabs a[aria-current]");
  selected?.removeAttribute("aria-current");
  const tab = $(`#tabs a[href="${href(k === "claims" ? "papers" : k)}"]`);
  tab?.setAttribute("aria-current", "page");
  if (tab) $("#tabs").scrollLeft = tab.offsetLeft - $("#tabs").offsetLeft - 20;
  if (!db) return;
  try {
    network.open = false;
    if (dialog.open) dialog.close();
    if (k !== "overview" && k !== "graph") {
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
    view.innerHTML = k === "overview" ? overview() : r ? detail(k, record) : collection(k, params);
    if (k === "overview" && params.has("example")) {
      view.querySelector(".switch [aria-current]")?.focus({ preventScroll: true });
    } else {
      window.scrollTo(0, 0);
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
  try {
    if (!index) {
      const groups = collections.filter((k) => k !== "activity");
      await Promise.all(groups.map(need));
      if (!input.isConnected) return;
      index = groups.flatMap((k) =>
        list(k).map((r) => ({
          k,
          r,
          name: norm(title(k, r)),
          key: norm(id(r)),
          refs: [r.pmid, r.doi, r.source_record_id, r.claim_id, r.lean_name]
            .filter(Boolean)
            .map(norm),
        })),
      );
    }
    renderHits();
  } catch {
    if (input.isConnected) $("#total").textContent = "部分索引未载入，请重试。";
  }
}
function renderHits() {
  if (!index || !$("#search")) return;
  const query = norm($("#search").value);
  const q = tokens(query);
  const rows = index.filter((r) => contains(r.r, q) || q.every((t) => r.name.includes(t)));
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
  $("#total").textContent =
    `${rows.length} 条匹配${hits.length < rows.length ? " · 仅显示前 40 条，可增加关键词" : ""} · 含文献 ${db.sizes.papers} / ${db.sizes.papersTotal} 篇`;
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
  if (e.key === scheme && ["dark", "light"].includes(e.newValue)) theme(e.newValue);
});
document.addEventListener("click", async (e) => {
  const button = e.target.closest("[data-action]");
  if (!network.contains(e.target) || e.target.closest("a")) network.open = false;
  if (e.target === dialog || e.target.closest("#hits a")) dialog.close();
  if (e.target.closest(".skip")) {
    e.preventDefault();
    view.focus();
  }
  if (!button) return;
  switch (button.dataset.action) {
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
  if (e.target.id === "search") renderHits();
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

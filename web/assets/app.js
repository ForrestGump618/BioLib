/*
 * BioExplorer — static, read-only research explorer for BioLib
 * ============================================================================
 * No framework, no build step, no external library or CDN.
 *
 * Data contract
 * -------------
 * By default the page fetches ./data/snapshot.json (captured from the real,
 * running public BioLib API). When a read-only API base is configured through
 * `?api=https://...` or localStorage["biolib_api_url"], the same nine GET
 * endpoints used by the snapshot command are requested. The "实时只读 API"
 * label is only shown after every request succeeds; otherwise the UI falls
 * back to the static snapshot and keeps the "后端快照" label.
 *
 * Important interpretation rules
 * ------------------------------
 * - Formal proof status and empirical status are independent. The UI never
 *   upgrades one from the other.
 * - "Approved candidate" is only rendered for public candidate records whose
 *   public API review_status is `reviewed` (or `approved`).
 * - A missing proof status renders a Pending / Unverified badge; a theorem is
 *   marked verified only when `kernel_verified === true`.
 * - There is no reasoning prompt, proof input, write action, or execution UI.
 * - All snapshot strings are escaped before insertion into HTML templates.
 */

(function () {
  "use strict";

  // ---------------------------------------------------------------------------
  // Constants and application state
  // ---------------------------------------------------------------------------

  const SNAPSHOT_URL = "./data/snapshot.json";
  const API_STORAGE_KEY = "biolib_api_url";
  const MAX_SVG_PER_TYPE = 8;

  const ROUTES = {
    overview: {
      label: "总览",
      docTitle: "总览",
      topbarSubtitle: "只读知识工作台",
      eyebrow: "RESEARCH OVERVIEW",
      lead: "",
    },
    axioms: {
      label: "公理体系",
      docTitle: "公理体系",
      topbarSubtitle: "定义 · 规律 · 原理 · 假设 · 预测",
      eyebrow: "AXIOMATIC KNOWLEDGE MAP",
      lead: "按七层结构阅读 BioAxioms：从定义、物理规律到机制假设与生物预测。这里展示的是分层知识目录，并不把每条记录都当作 Lean 全局公理。",
    },
    theorems: {
      label: "定理库",
      docTitle: "定理库",
      topbarSubtitle: "机器核验记录与证明档案",
      eyebrow: "VERIFIED FORMAL LIBRARY",
      lead: "逐条查看形式陈述、生物学解释、适用假设、失效条件与证明溯源。是否核验以只读 API 返回的 kernel_verified 字段为准；形式核验不等于经验验证。",
    },
    candidates: {
      label: "推论与猜想",
      docTitle: "推论与猜想",
      topbarSubtitle: "形式证明 × 经验验证的双轨视图",
      eyebrow: "DISCOVERY CANDIDATES",
      lead: "区分形式化推论、条件性预测与尚未证明的猜想。候选同时携带证明状态与经验状态；只有经结构化形式与科学审核的公开记录才显示通过徽章。模板实例化、说明性形式化与同义反复不计作新科学发现。",
    },
    evidence: {
      label: "文献证据",
      docTitle: "文献证据",
      topbarSubtitle: "公开文献与可追溯经验断言",
      eyebrow: "LITERATURE & CLAIMS",
      lead: "在文献记录与结构化经验断言之间切换，查看来源、研究背景、效应测量、审核状态和局限。待审核与待核验记录会保留明确的 Pending 标记。",
    },
    authority: {
      label: "权威知识",
      docTitle: "权威知识",
      topbarSubtitle: "外部策展数据库 · 版本 · 原始记录 · 许可",
      eyebrow: "CURATED AUTHORITATIVE SOURCES",
      lead: "独立展示 Reactome、SIGNOR、GO-CAM、Rhea 等外部数据库的策展记录。外部知识、BioLib 自主形式化成果、BioLib 自主发现成果分栏标识；外部记录数量不计作科学发现数量。",
    },
    graph: {
      label: "依赖图",
      docTitle: "依赖图",
      topbarSubtitle: "从经验证据到形式结论的可审计关联",
      eyebrow: "AUDITABLE DEPENDENCY GRAPH",
      lead: "观察公开候选、经验断言与核验定理之间的有向关系。交互式 SVG 概览之外，每条关系同时以可键盘操作的依赖卡片列出。",
    },
    activity: {
      label: "运行日志",
      docTitle: "运行日志",
      topbarSubtitle: "采集、发现、核验与审阅事件",
      eyebrow: "READ-ONLY ACTIVITY LOG",
      lead: "浏览公开 API 返回的活动事件，了解采集、候选发现、形式核验与审阅流程留下的记录。事件时间和数据载荷均来自当前快照。",
    },
  };
  const ROUTE_NAMES = Object.keys(ROUTES);

  const LAYERS = {
    definitions: {
      label: "定义",
      desc: "概念、对象与可计算表示",
      color: "#2c5fe0",
      soft: "#e3edff",
      icon: "layers",
    },
    physical_laws: {
      label: "物理规律",
      desc: "守恒、平衡等约束模型",
      color: "#3576d8",
      soft: "#e3f0ff",
      icon: "atom",
    },
    biological_principles: {
      label: "生物学原理",
      desc: "带明确适用域的原理",
      color: "#0f8f9a",
      soft: "#dcf6f3",
      icon: "dna",
    },
    empirical_observations: {
      label: "经验观察",
      desc: "公开经验记录，不等同公理",
      color: "#b47729",
      soft: "#fff0da",
      icon: "flask",
    },
    mechanistic_assumptions: {
      label: "机制假设",
      desc: "显式建模假设与桥接",
      color: "#7160d9",
      soft: "#eceaff",
      icon: "puzzle",
    },
    formal_theorems: {
      label: "形式定理",
      desc: "已核验的形式结论",
      color: "#1d70bd",
      soft: "#e2f1ff",
      icon: "shieldCheck",
    },
    biological_predictions: {
      label: "生物学预测",
      desc: "可由实验检验的预测",
      color: "#15876c",
      soft: "#dff6ed",
      icon: "spark",
    },
  };
  const LAYER_ORDER = Object.keys(LAYERS);
  const LAYER_FALLBACK_COLORS = ["#2c5fe0", "#0f8f9a", "#7160d9", "#b47729", "#1d70bd", "#15876c"];

  const PROOF_MAP = {
    proven: {
      zh: "已证",
      raw: "Proven",
      tone: "proof",
      note: "形式陈述经 Lean kernel 接受；仅表示在编码假设下成立。",
    },
    robust: {
      zh: "稳健成立",
      raw: "Robust",
      tone: "proof",
      note: "形式陈述获核验，且在编码模型族的两项精确搜索中均未发现反例；仍不等于经验验证。",
    },
    conditional: {
      zh: "条件成立",
      raw: "Conditional",
      tone: "conditional",
      note: "形式陈述获核验，且约束搜索显示显式假设不可省略；去掉假设可能失效。",
    },
    undetermined: {
      zh: "待定",
      raw: "Undetermined",
      tone: "pending",
      note: "尚未建立确定的形式证明状态，不应作为已证结论引用。",
    },
    counterexample: {
      zh: "存在反例",
      raw: "Counterexample",
      tone: "danger",
      note: "约束搜索发现反例；该陈述不应作为结论使用。",
    },
    inconsistent: {
      zh: "前提不一致",
      raw: "Inconsistent",
      tone: "danger",
      note: "前提集合无模型，任何证明都会失去实际意义。",
    },
    pending: {
      zh: "待验证",
      raw: "Pending",
      tone: "pending",
      note: "当前数据未提供可确认的证明状态。",
    },
    unverified: {
      zh: "未核验",
      raw: "Unverified",
      tone: "pending",
      note: "尚未提供可确认的核验状态，请勿视为已证。",
    },
  };

  const EMPIRICAL_MAP = {
    untested: {
      zh: "未测试",
      raw: "Untested",
      tone: "pending",
      note: "尚无实验验证；形式证明本身不会改变这一状态。",
    },
    "retrospectively supported": {
      zh: "回顾性支持",
      raw: "Retrospectively supported",
      tone: "empirical",
      note: "与已有观察或回顾性数据一致，仍需前瞻性实验检验。",
    },
    "experimentally supported": {
      zh: "实验支持",
      raw: "Experimentally supported",
      tone: "empirical",
      note: "已有实验证据支持；证据范围与局限仍以原始研究为准。",
    },
    contradicted: {
      zh: "实验矛盾",
      raw: "Contradicted",
      tone: "danger",
      note: "与实验证据相矛盾；需要检查模型假设或适用边界。",
    },
    pending: {
      zh: "待验证",
      raw: "Pending",
      tone: "pending",
      note: "经验验证状态尚未确定。",
    },
    unverified: {
      zh: "未核验",
      raw: "Unverified",
      tone: "pending",
      note: "经验证据尚未核验，不能视作实验支持。",
    },
  };

  const RELATION_LABELS = {
    depends_on: "依赖定理",
    supported_by: "证据支持",
    uses_theorem: "使用定理",
    proves: "证明",
    derived_from: "派生自",
    applied_to: "应用于",
    refines: "细化",
    challenges: "挑战",
    contradicts: "矛盾",
    equivalent_to: "等价",
    instantiated_by: "实例化",
  };

  const SCORE_LABELS = {
    evidence_support: "证据支持",
    formal_strength: "形式强度",
    novelty: "新颖性",
    testability: "可检验性",
    information_gain: "信息增益",
    assumption_burden: "假设负担",
    bridge_safety: "桥接安全性",
    experiment_feasibility: "实验可行性",
  };

  const LIMIT_DEFAULTS = {
    axioms: 24,
    theorems: 12,
    candidates: 12,
    papers: 12,
    claims: 24,
    activity: 30,
    graphCards: 18,
    authority: 12,
  };
  const LIMIT_STEPS = {
    axioms: 24,
    theorems: 12,
    candidates: 12,
    papers: 12,
    claims: 24,
    activity: 30,
    graphCards: 18,
  };

  function freshFilters() {
    return {
      axioms: { layer: "all", q: "" },
      theorems: { origin: "all", q: "" },
      candidates: { q: "", proof: "all", empirical: "all" },
      evidence: {
        tab: "papers",
        paperQ: "",
        paperArea: "all",
        claimQ: "",
        claimReview: "all",
      },
      graph: { type: "all", q: "" },
      authority: { source: "all", type: "all", q: "" },
      activity: { kind: "all", q: "" },
    };
  }

  const state = {
    data: null,
    summary: null,
    searchIndex: [],
    mode: "loading", // loading | snapshot | live | error
    route: "overview",
    loading: true,
    loadSeq: 0,
    loadError: null,
    liveError: null,
    refreshError: null,
    configWarning: null,
    configuredApi: null,
    configOrigin: null,
    fetchedAt: null,
    sourceApi: null,
    filters: freshFilters(),
    limits: { ...LIMIT_DEFAULTS },
    graphSelected: null,
    search: { q: "", items: [], total: 0, index: -1 },
    detail: null,
    detailReturnFocus: null,
    pendingFocus: null,
    pendingGraphScroll: false,
  };

  const prefersReducedMotion = () =>
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------------------------------------------------------------------------
  // Small DOM, escaping, formatting, and URL helpers
  // ---------------------------------------------------------------------------

  const byId = (id) => document.getElementById(id);
  const qs = (selector, root = document) => root.querySelector(selector);
  const qsa = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const ESCAPE_LOOKUP = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  };

  /** Escape a value for HTML text or a double-quoted attribute. */
  function esc(value) {
    if (value === null || value === undefined) return "";
    return String(value).replace(/[&<>"']/g, (ch) => ESCAPE_LOOKUP[ch]);
  }

  function asArray(value) {
    return Array.isArray(value) ? value : [];
  }

  function asObject(value) {
    return value && typeof value === "object" && !Array.isArray(value) ? value : {};
  }

  function numberOrNull(value) {
    if (typeof value === "number" && Number.isFinite(value)) return value;
    if (typeof value === "string" && value.trim() !== "") {
      const parsed = Number(value);
      if (Number.isFinite(parsed)) return parsed;
    }
    return null;
  }

  function firstFinite(...values) {
    for (const value of values) {
      const n = numberOrNull(value);
      if (n !== null) return n;
    }
    return null;
  }

  function sumFinite(values) {
    let found = false;
    let sum = 0;
    for (const value of values) {
      const n = numberOrNull(value);
      if (n !== null) {
        found = true;
        sum += n;
      }
    }
    return found ? sum : null;
  }

  function textOr(value, fallback = "—") {
    if (value === null || value === undefined) return fallback;
    const text = String(value).trim();
    return text === "" ? fallback : text;
  }

  function clamp01(value) {
    const n = numberOrNull(value);
    if (n === null) return 0;
    return Math.max(0, Math.min(1, n));
  }

  function ratioOf(numerator, denominator) {
    const a = numberOrNull(numerator);
    const b = numberOrNull(denominator);
    if (a === null || b === null || b <= 0) return null;
    return Math.max(0, Math.min(1, a / b));
  }

  const countFormatter = new Intl.NumberFormat("zh-CN");
  function formatCount(value) {
    const n = numberOrNull(value);
    return n === null ? "—" : countFormatter.format(n);
  }

  function formatScore(value) {
    const n = numberOrNull(value);
    return n === null ? "—" : n.toFixed(2);
  }

  function formatPercent(value, digits = 0) {
    const n = numberOrNull(value);
    if (n === null) return "—";
    return `${(n * 100).toFixed(digits)}%`;
  }

  function pad2(value) {
    return String(value).padStart(2, "0");
  }

  function parseDate(value) {
    if (value === null || value === undefined || value === "") return null;
    const date = value instanceof Date ? value : new Date(value);
    return Number.isNaN(date.getTime()) ? null : date;
  }

  function formatDateTime(value, includeSeconds = false) {
    if (value === null || value === undefined || value === "") return "—";
    const date = parseDate(value);
    if (!date) return String(value);
    const base = `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())} ${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
    return includeSeconds ? `${base}:${pad2(date.getSeconds())}` : base;
  }

  function formatShortDateTime(value) {
    if (value === null || value === undefined || value === "") return "—";
    const date = parseDate(value);
    if (!date) return String(value);
    return `${pad2(date.getMonth() + 1)}-${pad2(date.getDate())} ${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
  }

  function timeTag(value, { seconds = false, className = "" } = {}) {
    if (value === null || value === undefined || value === "") {
      return `<span class="${esc(className)}">—</span>`;
    }
    const raw = String(value);
    const valid = Boolean(parseDate(value));
    return `<time class="${esc(className)}"${valid ? ` datetime="${esc(raw)}"` : ""} title="${esc(raw)}">${esc(
      seconds ? formatDateTime(value, true) : formatDateTime(value),
    )}</time>`;
  }

  function shortTimeTag(value, className = "") {
    if (value === null || value === undefined || value === "") {
      return `<span class="${esc(className)}">—</span>`;
    }
    const raw = String(value);
    const valid = Boolean(parseDate(value));
    return `<time class="${esc(className)}"${valid ? ` datetime="${esc(raw)}"` : ""} title="${esc(raw)}">${esc(
      formatShortDateTime(value),
    )}</time>`;
  }

  function formatAge(seconds) {
    const n = numberOrNull(seconds);
    if (n === null) return "未提供";
    if (n < 60) return `${Math.max(0, Math.round(n))} 秒`;
    if (n < 3600) return `${(n / 60).toFixed(n < 600 ? 1 : 0)} 分钟`;
    if (n < 86400) return `${(n / 3600).toFixed(1)} 小时`;
    return `${(n / 86400).toFixed(1)} 天`;
  }

  function safeUrl(raw) {
    if (raw === null || raw === undefined) return "";
    try {
      const url = new URL(String(raw).trim(), window.location.href);
      return url.protocol === "http:" || url.protocol === "https:" ? url.href : "";
    } catch (_error) {
      return "";
    }
  }

  function externalLink(url, label, className = "detail-link") {
    const href = safeUrl(url);
    if (!href) return "";
    return `<a class="${esc(className)}" href="${esc(href)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>`;
  }

  function truncateMiddle(value, maxLength) {
    const text = String(value ?? "");
    if (text.length <= maxLength) return text;
    if (maxLength <= 3) return text.slice(0, maxLength);
    const side = Math.floor((maxLength - 1) / 2);
    return `${text.slice(0, side)}…${text.slice(-side)}`;
  }

  function truncateEnd(value, maxLength) {
    const text = String(value ?? "");
    return text.length > maxLength ? `${text.slice(0, Math.max(0, maxLength - 1))}…` : text;
  }

  /** Truncate for the fixed-width SVG node boxes (CJK glyphs count as two units). */
  function truncateForNode(value, maxUnits = 31) {
    const chars = Array.from(String(value ?? ""));
    let units = 0;
    let out = "";
    for (const ch of chars) {
      const weight = ch.codePointAt(0) > 0x2e80 ? 2 : 1;
      if (units + weight > maxUnits - 1) return `${out}…`;
      out += ch;
      units += weight;
    }
    return out;
  }

  function stringifyForDisplay(value) {
    if (value === null || value === undefined) return "—";
    if (typeof value === "string") return value;
    if (typeof value === "number" || typeof value === "boolean") return String(value);
    if (Array.isArray(value)) return value.map(stringifyForDisplay).join(", ");
    try {
      return JSON.stringify(value);
    } catch (_error) {
      return String(value);
    }
  }

  function prettyJson(value) {
    try {
      return JSON.stringify(value, null, 2);
    } catch (_error) {
      return String(value);
    }
  }

  function isObjectWithKeys(value) {
    return Boolean(value && typeof value === "object" && Object.keys(value).length > 0);
  }

  // ---------------------------------------------------------------------------
  // Inline icon set (local, no external icon font)
  // ---------------------------------------------------------------------------

  const ICONS = {
    grid: '<rect x="3.5" y="3.5" width="7" height="7" rx="2"/><rect x="13.5" y="3.5" width="7" height="7" rx="2"/><rect x="3.5" y="13.5" width="7" height="7" rx="2"/><rect x="13.5" y="13.5" width="7" height="7" rx="2"/>',
    layers: '<path d="m12 3.5 9 4.7-9 4.7-9-4.7 9-4.7Z"/><path d="m3.6 12.2 8.4 4.4 8.4-4.4"/><path d="m3.6 16.2 8.4 4.4 8.4-4.4"/>',
    bookCheck: '<path d="M6 3.8h9a2.4 2.4 0 0 1 2.4 2.4V20H8.4A2.4 2.4 0 0 1 6 17.6V3.8Z"/><path d="M6 17.6A2.4 2.4 0 0 1 8.4 15.2h9"/><path d="m9.2 9.5 1.8 1.8 3.7-3.8"/>',
    sparkles: '<path d="m11 3.8 1.7 4.9 4.9 1.7-4.9 1.7-1.7 4.9-1.7-4.9-4.9-1.7 4.9-1.7L11 3.8Z"/><path d="M5 3.5h.2M19.5 14.5h.2M4.5 16.5h.2"/>',
    book: '<path d="M4.2 5.2c2.8-.8 5.4-.4 7.8 1.2v13c-2.4-1.6-5-2-7.8-1.2v-13Z"/><path d="M19.8 5.2c-2.8-.8-5.4-.4-7.8 1.2v13c2.4-1.6 5-2 7.8-1.2v-13Z"/>',
    network: '<circle cx="6" cy="6" r="2.2"/><circle cx="18" cy="7" r="2.2"/><circle cx="12" cy="18" r="2.2"/><path d="m7.7 7.2 8.3-.2M6.9 8l4 7.9M17 9l-4 7"/>',
    terminal: '<rect x="3.5" y="4.2" width="17" height="15.6" rx="3"/><path d="m7.2 9.2 3 2.7-3 2.7M12.5 15h4.2"/>',
    search: '<circle cx="10.8" cy="10.8" r="6.6"/><path d="m15.8 15.8 4.4 4.4"/>',
    refresh: '<path d="M20 7v5h-5M4 17v-5h5"/><path d="M6.4 8.4A7.3 7.3 0 0 1 19.6 11M4.4 13a7.3 7.3 0 0 0 13.2 3.6"/>',
    close: '<path d="m6 6 12 12M18 6 6 18"/>',
    arrowRight: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    arrowUpRight: '<path d="M7 17 17 7M8 7h9v9"/>',
    shield: '<path d="M12 3.5 19 6v5.6c0 4.2-2.9 7.4-7 8.9-4.1-1.5-7-4.7-7-8.9V6l7-2.5Z"/>',
    shieldCheck: '<path d="M12 3.5 19 6v5.6c0 4.2-2.9 7.4-7 8.9-4.1-1.5-7-4.7-7-8.9V6l7-2.5Z"/><path d="m8.7 11.8 2.1 2.1 4.5-4.6"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.6v4.8l3.2 1.9"/>',
    alert: '<path d="M12 4 21 19.5H3L12 4Z"/><path d="M12 9.5v4.5M12 16.8v.2"/>',
    info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.2M12 7.6v.2"/>',
    flask: '<path d="M9 3.5h6M10 3.8v5.4l-5 8.2a1.8 1.8 0 0 0 1.6 2.7h10.8a1.8 1.8 0 0 0 1.6-2.7l-5-8.2V3.8"/><path d="M7.6 14.5h8.8"/>',
    leaf: '<path d="M19.5 4.5C11 4.4 5.2 7.4 5.2 13.2c0 2.4 1.8 4.4 4.2 4.4 5.8 0 9.7-5 10.1-13.1Z"/><path d="M4.5 20c2.8-4.2 6.2-7.3 10.5-9.4"/>',
    spark: '<path d="m11 3.8 1.7 4.9 4.9 1.7-4.9 1.7-1.7 4.9-1.7-4.9-4.9-1.7 4.9-1.7L11 3.8Z"/><path d="m18.5 14.2.9 2.4 2.4.9-2.4.9-.9 2.4-.9-2.4-2.4-.9 2.4-.9.9-2.4Z"/>',
    atom: '<circle cx="12" cy="12" r="1.9"/><ellipse cx="12" cy="12" rx="9" ry="3.7" transform="rotate(45 12 12)"/><ellipse cx="12" cy="12" rx="9" ry="3.7" transform="rotate(-45 12 12)"/>',
    dna: '<path d="M7.5 3.5c0 5 9 5 9 9s-9 4-9 8M16.5 3.5c0 5-9 5-9 9s9 4 9 8"/><path d="M8.7 6.5h6.6M7.8 11h8.4M8.7 17.5h6.6"/>',
    puzzle: '<path d="M9.5 4.5h4v2.2a1.8 1.8 0 1 0 3.4 0V4.5h2.6v4.2h-2a1.8 1.8 0 1 0 0 3.4h2v4.4h-4.2v2a1.8 1.8 0 1 1-3.4 0v-2H7.5v4H4.8V5h4.7V4.5Z"/>',
    fileText: '<path d="M6.5 3.2h7l4 4V20.8h-11z"/><path d="M13.5 3.2v4.2h4M9 12h6M9 15.5h6"/>',
    server: '<rect x="4" y="4" width="16" height="6" rx="2"/><rect x="4" y="14" width="16" height="6" rx="2"/><path d="M7.5 7h.2M7.5 17h.2M11 7h5M11 17h5"/>',
    database: '<ellipse cx="12" cy="5.5" rx="7.5" ry="3"/><path d="M4.5 5.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6M4.5 11.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6"/>',
    external: '<path d="M13 5h6v6M19 5l-8 8M10 6H5v13h13v-5"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    chevronDown: '<path d="m6 9 6 6 6-6"/>',
  };

  function icon(name, size = 18) {
    const body = ICONS[name] || ICONS.info;
    return `<svg viewBox="0 0 24 24" width="${Number(size) || 18}" height="${Number(size) || 18}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
  }

  function badge(kind, label, iconName = "", title = "") {
    const iconHtml = iconName ? icon(iconName, 12) : "";
    const titleAttr = title ? ` title="${esc(title)}"` : "";
    return `<span class="badge badge-${esc(kind)}"${titleAttr}>${iconHtml}${esc(label)}</span>`;
  }

  // ---------------------------------------------------------------------------
  // Status and label presentation
  // ---------------------------------------------------------------------------

  function proofInfo(status) {
    const raw =
      status === null || status === undefined || String(status).trim() === ""
        ? "Pending"
        : String(status).trim();
    const key = raw.toLowerCase();
    if (PROOF_MAP[key]) return { ...PROOF_MAP[key], key };
    return {
      key: key.replace(/[^a-z0-9]+/g, "-") || "neutral",
      zh: raw,
      raw,
      tone: "neutral",
      note: "状态以只读 API 原始值为准。",
    };
  }

  function empiricalInfo(status) {
    const raw =
      status === null || status === undefined || String(status).trim() === ""
        ? "Not reported"
        : String(status).trim();
    const key = raw.toLowerCase();
    if (EMPIRICAL_MAP[key]) return { ...EMPIRICAL_MAP[key], key };
    if (key === "not reported") {
      return {
        key: "not-reported",
        zh: "未报告",
        raw: "Not reported",
        tone: "neutral",
        note: "当前数据源未提供经验验证状态。",
      };
    }
    return {
      key: key.replace(/[^a-z0-9]+/g, "-") || "neutral",
      zh: raw,
      raw,
      tone: "neutral",
      note: "状态以只读 API 原始值为准。",
    };
  }

  function proofBadge(status) {
    const info = proofInfo(status);
    const kind =
      info.tone === "proof"
        ? "proof"
        : info.tone === "conditional"
          ? "conditional"
          : info.tone === "danger"
            ? "danger"
            : info.tone === "pending"
              ? "pending"
              : "neutral";
    const iconName =
      info.tone === "proof"
        ? "shieldCheck"
        : info.tone === "conditional"
          ? "shield"
          : info.tone === "danger"
            ? "alert"
            : info.tone === "pending"
              ? "clock"
              : "info";
    return badge(kind, `${info.zh} · ${info.raw}`, iconName, info.note);
  }

  function empiricalBadge(status) {
    const info = empiricalInfo(status);
    const kind =
      info.tone === "empirical"
        ? "empirical"
        : info.tone === "danger"
          ? "danger"
          : info.tone === "pending"
            ? "pending"
            : "neutral";
    const iconName =
      info.tone === "empirical"
        ? "flask"
        : info.tone === "danger"
          ? "alert"
          : info.tone === "pending"
            ? "clock"
            : "info";
    return badge(kind, `${info.zh} · ${info.raw}`, iconName, info.note);
  }

  function isApprovedCandidate(candidate) {
    const review = String(asObject(candidate).review_status || "").trim().toLowerCase();
    return review === "reviewed" || review === "approved";
  }

  function candidateReviewBadge(candidate) {
    const item = asObject(candidate);
    if (isApprovedCandidate(item)) {
      return badge("approved", "Approved candidate", "check", "公开只读 API 审阅通过的候选");
    }
    const raw = textOr(item.review_status, "pending_review");
    const key = raw.toLowerCase();
    if (key === "rejected") {
      return badge("danger", "Rejected · 已拒绝", "alert");
    }
    if (key === "reviewed" || key === "approved") {
      // Defensive branch: isApprovedCandidate would have caught these.
      return badge("approved", "Approved candidate", "check");
    }
    const label =
      key === "pending_verification" || key === "unverified"
        ? "Pending verification · 待核验"
        : key === "pending_review" || key === "pending"
          ? "Pending review · 待审核"
          : key === "unreviewed"
            ? "Pending · 待审核"
            : `Pending · ${raw}`;
    return badge("pending", label, "clock", "该候选尚未取得公开审阅通过状态");
  }

  function claimReviewBadge(status) {
    const raw = textOr(status, "unreviewed");
    const key = raw.toLowerCase();
    if (key === "reviewed") return badge("empirical", "Reviewed · 已审核", "check");
    if (key === "pending_review") return badge("pending", "Pending review · 待审核", "clock");
    if (key === "pending_verification") return badge("pending", "Pending verification · 待核验", "clock");
    if (key === "rejected") return badge("danger", "Rejected · 已拒绝", "alert");
    if (key === "unreviewed") return badge("pending", "Pending · 未审核", "clock");
    return badge("neutral", raw, "info");
  }

  function theoremVerifiedBadge(value) {
    return value === true
      ? badge("verified", "Kernel verified · 已核验", "shieldCheck")
      : badge("pending", "Unverified · 未核验", "clock");
  }

  function theoremOriginLabel(origin) {
    const key = String(origin || "").trim().toLowerCase();
    if (key === "source") return "源码定理";
    if (key === "derived") return "派生定理";
    return textOr(origin, "来源未标明");
  }

  function layerMeta(layer) {
    const key = String(layer || "");
    if (LAYERS[key]) return { key, ...LAYERS[key] };
    let hash = 0;
    for (let i = 0; i < key.length; i += 1) hash = (hash * 31 + key.charCodeAt(i)) >>> 0;
    return {
      key,
      label: key || "未分层",
      desc: "来自只读 API 的扩展知识层",
      color: LAYER_FALLBACK_COLORS[hash % LAYER_FALLBACK_COLORS.length],
      soft: "#e7effb",
      icon: "layers",
    };
  }

  function layerPill(layer) {
    const meta = layerMeta(layer);
    return `<span class="layer-badge" style="--layer-color:${meta.color}"><span class="layer-badge-dot" aria-hidden="true"></span>${esc(meta.label)}</span>`;
  }

  function relationLabel(relation) {
    const raw = textOr(relation, "关联");
    return RELATION_LABELS[raw] || raw;
  }

  function safeToken(value) {
    return String(value || "").toLowerCase().replace(/[^a-z0-9_-]+/g, "-");
  }

  function eventKindClass(kind) {
    const key = String(kind || "").toLowerCase();
    if (key.startsWith("crawl") || key.startsWith("paper") || key.startsWith("knowledge") || key.startsWith("extract")) {
      return "kind-crawl";
    }
    if (key.startsWith("theorem") || key.startsWith("proof") || key.startsWith("lean")) return "kind-theorem";
    if (key.startsWith("candidate") || key.startsWith("discover") || key.startsWith("theory")) return "kind-candidate";
    if (key.startsWith("review") || key.startsWith("worker") || key.startsWith("bootstrap")) return "kind-review";
    if (key.includes("fail") || key.includes("error")) return "kind-error";
    return "";
  }

  function normalizeTokens(value) {
    return String(value || "")
      .toLowerCase()
      .split(/\s+/)
      .map((token) => token.trim())
      .filter(Boolean);
  }

  function matchesAllTokens(haystack, tokens) {
    if (!tokens.length) return true;
    const lower = String(haystack || "").toLowerCase();
    return tokens.every((token) => lower.includes(token));
  }

  // ---------------------------------------------------------------------------
  // Snapshot validation and read-only data loading
  // ---------------------------------------------------------------------------

  function validateSnapshot(raw, label = "快照") {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
      throw new Error(`${label}不是有效的 JSON 对象`);
    }
    const knownKeys = [
      "overview",
      "theorems",
      "axioms",
      "candidates",
      "conjectures",
      "papers",
      "claims",
      "graph",
      "activity",
    ];
    if (!knownKeys.some((key) => key in raw)) {
      throw new Error(`${label}格式无效：未找到 BioLib 只读数据字段`);
    }
    return raw;
  }

  function friendlyError(error) {
    if (!error) return "未知错误";
    if (error.status === 404) return "资源不存在（HTTP 404）";
    if (error.name === "AbortError" || /请求超时/.test(String(error.message))) return "请求超时";
    if (error instanceof TypeError) {
      if (window.location.protocol === "file:") {
        return "本地文件方式无法读取 JSON，请通过 HTTP(S) 静态服务打开";
      }
      return "网络请求失败（可能为离线、CORS 限制或地址不可达）";
    }
    return textOr(error.message, "未知错误");
  }

  async function fetchJson(url, { timeoutMs = 15000 } = {}) {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(url, {
        method: "GET",
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal: controller.signal,
      });
      if (!response.ok) {
        const error = new Error(`HTTP ${response.status}`);
        error.status = response.status;
        throw error;
      }
      try {
        return await response.json();
      } catch (_error) {
        throw new Error("响应不是有效的 JSON");
      }
    } finally {
      window.clearTimeout(timer);
    }
  }

  async function fetchLocalSnapshot() {
    try {
      const raw = await fetchJson(SNAPSHOT_URL, { timeoutMs: 15000 });
      return validateSnapshot(raw, "后端快照");
    } catch (error) {
      if (error && error.status === 404) {
        throw new Error("未找到 data/snapshot.json（HTTP 404）");
      }
      throw error;
    }
  }

  /**
   * Live read-only mode mirrors the public CLI snapshot command:
   * every endpoint is fetched via GET and the mode only becomes "live" when
   * all requests resolve with valid JSON. Partial failures fall back cleanly.
   */
  async function fetchLiveSnapshot(base) {
    const endpoints = [
      ["overview", "/api/overview"],
      ["theorems", "/api/theorems?limit=500"],
      ["axioms", "/api/axioms"],
      ["candidates", "/api/candidates?limit=200"],
      ["conjectures", "/api/conjectures?limit=200"],
      ["papers", "/api/papers?limit=50"],
      ["claims", "/api/claims?limit=200"],
      ["graph", "/api/graph"],
      ["activity", "/api/activity?limit=80"],
      ["authority", "/api/authority?limit=200"],
    ];
    const pairs = await Promise.all(
      endpoints.map(async ([key, path]) => [key, await fetchJson(base + path, { timeoutMs: 14000 })]),
    );
    const snapshot = {
      snapshot_format: 1,
      source_api: base,
      fetched_at: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
    };
    for (const [key, value] of pairs) {
      if (!value || typeof value !== "object" || Array.isArray(value)) {
        throw new Error(`${key} 端点响应格式无效`);
      }
      snapshot[key] = value;
    }
    if (typeof snapshot.overview !== "object") throw new Error("overview 端点响应格式无效");
    return snapshot;
  }

  /**
   * Normalize an API base URL. Remote endpoints must use HTTPS. Plain HTTP is
   * accepted only for loopback debugging, matching the public API's local setup.
   */
  function normalizeApiBase(raw) {
    const value = String(raw ?? "").trim();
    if (!value) {
      return { base: null, error: "请输入只读 API 基址，例如 https://api.example.org。" };
    }
    let url;
    try {
      url = new URL(value);
    } catch (_error) {
      return { base: null, error: "请输入完整的 http(s) 地址，例如 https://api.example.org。" };
    }
    if (url.username || url.password) {
      return { base: null, error: "API 基址中不要包含用户名或密码。" };
    }
    if (url.search || url.hash) {
      return { base: null, error: "API 基址只包含协议、主机、端口和可选路径，不带查询参数或 # 片段。" };
    }
    const host = url.hostname.toLowerCase();
    const loopback = host === "localhost" || host === "127.0.0.1" || host === "[::1]" || host === "::1";
    if (url.protocol !== "https:" && !(url.protocol === "http:" && loopback)) {
      return {
        base: null,
        error: "只接受 HTTPS 地址；本地回环调试可使用 http://127.0.0.1 或 http://localhost。",
      };
    }
    const path = url.pathname.replace(/\/+$/, "");
    return { base: `${url.protocol}//${url.host}${path}`, error: null };
  }

  function readLocalApiValue() {
    try {
      return window.localStorage.getItem(API_STORAGE_KEY);
    } catch (_error) {
      return null;
    }
  }

  function getApiConfig() {
    const params = new URLSearchParams(window.location.search);
    if (params.has("api")) {
      const normalized = normalizeApiBase(params.get("api"));
      return {
        base: normalized.base,
        origin: "query",
        error: normalized.base ? null : `地址栏 ?api 参数无效：${normalized.error}`,
        queryPresent: true,
      };
    }
    const local = readLocalApiValue();
    if (local !== null && String(local).trim() !== "") {
      const normalized = normalizeApiBase(local);
      return {
        base: normalized.base,
        origin: "localStorage",
        error: normalized.base ? null : `本机保存的 API 地址无效：${normalized.error}`,
        queryPresent: false,
      };
    }
    return { base: null, origin: null, error: null, queryPresent: false };
  }

  let toastTimers = new Set();
  function toast(message, tone = "info") {
    const region = byId("toast-region");
    if (!region) return;
    const node = document.createElement("div");
    node.className = `toast${tone === "warning" ? " is-warning" : tone === "error" ? " is-error" : ""}`;
    const dot = document.createElement("span");
    dot.className = "toast-dot";
    dot.setAttribute("aria-hidden", "true");
    const copy = document.createElement("span");
    copy.textContent = String(message || "");
    node.append(dot, copy);
    while (region.children.length >= 3) region.removeChild(region.firstElementChild);
    region.appendChild(node);
    const timer = window.setTimeout(() => {
      node.classList.add("is-leaving");
      const removeTimer = window.setTimeout(() => {
        node.remove();
        toastTimers.delete(timer);
        toastTimers.delete(removeTimer);
      }, 240);
      toastTimers.add(removeTimer);
    }, 4400);
    toastTimers.add(timer);
  }

  function announce(message) {
    const region = byId("live-region");
    if (!region) return;
    region.textContent = "";
    window.setTimeout(() => {
      region.textContent = String(message || "");
    }, 30);
  }

  // ---------------------------------------------------------------------------
  // Derived summaries (all values trace back to the loaded snapshot/API)
  // ---------------------------------------------------------------------------

  function getCounts(data) {
    const overview = asObject(data.overview);
    const base = asObject(overview.counts);
    const theorems = asObject(data.theorems);
    const axioms = asObject(data.axioms);
    const candidates = asObject(data.candidates);
    const conjectures = asObject(data.conjectures);
    const papers = asObject(data.papers);
    const claims = asObject(data.claims);
    const activity = asObject(data.activity);
    const graph = asObject(data.graph);
    const theoremItems = asArray(theorems.items);
    const axiomItems = asArray(axioms.items);
    const candidateItems = asArray(candidates.items);
    const paperItems = asArray(papers.items);
    const claimItems = asArray(claims.items);
    const activityItems = asArray(activity.items);
    const verifiedFromItems = theoremItems.filter((item) => item && item.kernel_verified === true).length;
    const layerTotal = sumFinite(Object.values(asObject(axioms.counts)));

    return {
      papers: firstFinite(base.papers, papers.total, paperItems.length),
      claims: firstFinite(base.claims, claims.count, claimItems.length),
      publicClaims: firstFinite(claims.count, claimItems.length),
      candidates: firstFinite(base.candidates, candidateItems.length),
      approvedPublic: firstFinite(candidates.approved_public, base.public_candidates, base.approved_public),
      privateHeld: firstFinite(
        candidates.private_held,
        numberOrNull(base.candidates) !== null && numberOrNull(base.public_candidates) !== null
          ? numberOrNull(base.candidates) - numberOrNull(base.public_candidates)
          : null,
      ),
      theoremsTotal: firstFinite(base.theorems_total, theorems.registry_total, theoremItems.length),
      theoremsRegistry: firstFinite(theorems.registry_total, base.theorems_total, theoremItems.length),
      theoremsSource: firstFinite(base.theorems_source, theorems.source_total),
      theoremsDerived: firstFinite(base.theorems_derived, theorems.derived_total),
      theoremsVerified: firstFinite(
        base.theorems_verified,
        theorems.verified_total,
        theoremItems.length ? verifiedFromItems : null,
      ),
      axioms: firstFinite(base.axioms, layerTotal, axiomItems.length),
      proofRuns: firstFinite(base.proof_runs),
      events: firstFinite(base.events, activityItems.length),
      conjectures: firstFinite(conjectures.count, asArray(conjectures.items).length),
      graphNodes: asArray(graph.nodes).length,
      graphEdges: asArray(graph.edges).length,
      theoremItems: theoremItems.length,
      axiomItems: axiomItems.length,
      candidateItems: candidateItems.length,
      paperItems: paperItems.length,
      claimItems: claimItems.length,
    };
  }

  function getLayerSummaries(data) {
    const axioms = asObject(data.axioms);
    const explicitCounts = asObject(axioms.counts);
    const overviewCounts = asObject(asObject(data.overview).knowledge_layers);
    const items = asArray(axioms.items);
    const keys = [...LAYER_ORDER];
    [...asArray(axioms.layers), ...Object.keys(explicitCounts), ...Object.keys(overviewCounts), ...items.map((item) => item && item.layer)]
      .filter((key) => typeof key === "string" && key)
      .forEach((key) => {
        if (!keys.includes(key)) keys.push(key);
      });

    let anyCount = false;
    let totalKnown = 0;
    const summaries = keys.map((key) => {
      const meta = layerMeta(key);
      const explicit = numberOrNull(explicitCounts[key]);
      const fromOverview = numberOrNull(overviewCounts[key]);
      const fromItems = items.filter((item) => item && item.layer === key).length;
      let count = explicit !== null ? explicit : fromOverview !== null ? fromOverview : fromItems;
      if (explicit !== null || fromOverview !== null) {
        anyCount = true;
        totalKnown += count;
      } else if (items.some((item) => item && item.layer === key)) {
        anyCount = true;
        totalKnown += count;
      }
      return { ...meta, count };
    });
    const declaredTotal = firstFinite(asObject(data.overview).counts && asObject(data.overview).counts.axioms);
    const total = anyCount ? totalKnown : declaredTotal !== null ? declaredTotal : items.length;
    return { items: summaries, total };
  }

  function normalizeJobs(data) {
    const raw = asObject(asObject(data.overview).jobs);
    const values = {};
    for (const key of ["pending", "running", "done", "failed"]) values[key] = numberOrNull(raw[key]);
    const total = sumFinite(Object.values(values));
    return { ...values, total };
  }

  function normalizeWorker(data) {
    const raw = asObject(data.overview).worker;
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
      return { present: false, alive: false, raw: null };
    }
    return {
      present: true,
      alive: raw.alive === true,
      status: textOr(raw.status, "未提供"),
      workerId: textOr(raw.worker_id, "未提供"),
      ageSeconds: numberOrNull(raw.age_seconds),
      lastSeen: raw.last_seen || null,
      raw,
    };
  }

  function buildSummary(data) {
    const counts = getCounts(data);
    const layerSummary = getLayerSummaries(data);
    const jobs = normalizeJobs(data);
    const worker = normalizeWorker(data);
    const coverageTotal = counts.theoremsTotal;
    const coverageVerified = counts.theoremsVerified;
    return {
      counts,
      layers: layerSummary.items,
      layersTotal: layerSummary.total,
      jobs,
      worker,
      coverage: {
        verified: coverageVerified,
        total: coverageTotal,
        ratio: ratioOf(coverageVerified, coverageTotal),
      },
    };
  }

  // ---------------------------------------------------------------------------
  // Record lookup and global search index
  // ---------------------------------------------------------------------------

  function findTheorem(leanName) {
    return (
      asArray(asObject(state.data && state.data.theorems).items).find(
        (item) => item && String(item.lean_name) === String(leanName),
      ) || null
    );
  }

  function findAxiom(id) {
    return (
      asArray(asObject(state.data && state.data.axioms).items).find(
        (item) => item && String(item.id) === String(id),
      ) || null
    );
  }

  function findCandidate(id) {
    return (
      asArray(asObject(state.data && state.data.candidates).items).find(
        (item) => item && String(item.id) === String(id),
      ) || null
    );
  }

  function findPaper(id) {
    return (
      asArray(asObject(state.data && state.data.papers).items).find(
        (item) => item && String(item.id) === String(id),
      ) || null
    );
  }

  function findClaim(id) {
    return (
      asArray(asObject(state.data && state.data.claims).items).find(
        (item) => item && String(item.claim_id) === String(id),
      ) || null
    );
  }

  function findRecord(type, id) {
    if (!state.data) return null;
    if (type === "theorem") return findTheorem(id);
    if (type === "axiom") return findAxiom(id);
    if (type === "candidate") return findCandidate(id);
    if (type === "paper") return findPaper(id);
    if (type === "claim") return findClaim(id);
    return null;
  }

  function findPaperForClaim(claim) {
    if (!claim || !state.data) return null;
    const paperRef = asObject(claim.paper);
    const directId = paperRef.id ?? claim.paper_id;
    if (directId !== null && directId !== undefined) {
      const found = findPaper(directId);
      if (found) return found;
    }
    const papers = asArray(asObject(state.data.papers).items);
    if (claim.pmid && papers.some((p) => p && String(p.pmid) === String(claim.pmid))) {
      return papers.find((p) => p && String(p.pmid) === String(claim.pmid));
    }
    if (claim.doi && papers.some((p) => p && String(p.doi).toLowerCase() === String(claim.doi).toLowerCase())) {
      return papers.find((p) => p && String(p.doi).toLowerCase() === String(claim.doi).toLowerCase());
    }
    return null;
  }

  function buildSearchIndex(data) {
    const entries = [];
    const theorems = asArray(asObject(data.theorems).items);
    const axioms = asArray(asObject(data.axioms).items);
    const candidates = asArray(asObject(data.candidates).items);
    const papers = asArray(asObject(data.papers).items);
    const claims = asArray(asObject(data.claims).items);

    theorems.forEach((item) => {
      if (!item) return;
      entries.push({
        type: "theorem",
        id: String(item.lean_name || ""),
        typeLabel: "定理",
        icon: "bookCheck",
        title: textOr(item.lean_name, "未命名定理"),
        subtitle: `${theoremOriginLabel(item.origin)} · ${textOr(item.statement, "无形式陈述")}`,
        search: [
          item.lean_name,
          item.module,
          item.statement,
          item.biological_interpretation,
          item.failure_condition,
          item.origin,
          asArray(item.tags).join(" "),
          asArray(item.dependencies).join(" "),
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase(),
      });
    });
    axioms.forEach((item) => {
      if (!item) return;
      entries.push({
        type: "axiom",
        id: String(item.id || ""),
        typeLabel: "公理层",
        icon: "layers",
        title: `${layerMeta(item.layer).label} · ${textOr(item.name, item.id || "未命名条目")}`,
        subtitle: textOr(item.statement, "无陈述"),
        search: [
          item.id,
          item.name,
          item.statement,
          layerMeta(item.layer).label,
          item.uncertainty,
          asArray(item.assumptions).join(" "),
          asArray(item.evidence).join(" "),
          stringifyForDisplay(item.scope),
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase(),
      });
    });
    candidates.forEach((item) => {
      if (!item) return;
      const proof = proofInfo(item.proof_status);
      const empirical = empiricalInfo(item.empirical_status);
      entries.push({
        type: "candidate",
        id: String(item.id || ""),
        typeLabel: "候选",
        icon: "sparkles",
        title: textOr(item.statement, item.id || "未命名候选"),
        subtitle: `${item.id || "候选"} · ${proof.zh}/${empirical.zh}`,
        search: [
          item.id,
          item.pattern_id,
          item.statement,
          item.formal_statement,
          item.proof_status,
          item.empirical_status,
          item.evidence,
          item.bridges,
          item.assumptions,
          item.notes,
          item.failure_condition,
          item.lean_theorem,
          item.review_note,
        ]
          .flat()
          .filter(Boolean)
          .join(" ")
          .toLowerCase(),
      });
    });
    papers.forEach((item) => {
      if (!item) return;
      entries.push({
        type: "paper",
        id: String(item.id ?? ""),
        typeLabel: "文献",
        icon: "book",
        title: textOr(item.title, "未命名文献"),
        subtitle: `${textOr(item.journal, "期刊未提供")} · ${textOr(item.publication_date, "日期未提供")}`,
        search: [
          item.title,
          item.abstract,
          asArray(item.authors).join(" "),
          item.journal,
          item.pmid,
          item.doi,
          item.source,
          asObject(item.classification).area,
          asArray(asObject(item.classification).mechanism_hits).join(" "),
          asArray(asObject(item.classification).experimental_hits).join(" "),
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase(),
      });
    });
    claims.forEach((item) => {
      if (!item) return;
      entries.push({
        type: "claim",
        id: String(item.claim_id || ""),
        typeLabel: "经验断言",
        icon: "flask",
        title: `${textOr(item.subject, "—")} ${textOr(item.relation, "—")} ${textOr(item.object, "—")}`,
        subtitle: `${item.claim_id || "断言"} · ${textOr(item.species, "物种未提供")}`,
        search: [
          item.claim_id,
          item.subject,
          item.relation,
          item.object,
          item.species,
          item.tissue,
          item.measurement,
          item.intervention,
          item.comparator,
          item.outcome,
          item.review_status,
          asArray(item.limitations).join(" "),
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase(),
      });
    });
    return entries.filter((entry) => entry.id);
  }

  function applyLoadedData(data, mode, meta = {}) {
    state.data = data;
    state.summary = buildSummary(data);
    state.searchIndex = buildSearchIndex(data);
    state.mode = mode;
    state.fetchedAt = meta.fetchedAt || data.fetched_at || null;
    state.sourceApi = meta.apiBase || data.source_api || null;
    state.loadError = null;
    state.refreshError = null;
    if (mode === "live") state.liveError = null;
    document.body.dataset.mode = mode;

    const graphNodeIds = new Set(asArray(asObject(data.graph).nodes).map((node) => node && node.id).filter(Boolean));
    if (state.graphSelected && !graphNodeIds.has(state.graphSelected)) state.graphSelected = null;
  }

  async function loadData({ initial = false, manual = false } = {}) {
    if (state.loading && !initial && !manual) return;
    const seq = ++state.loadSeq;
    state.loading = true;
    state.refreshError = null;
    if (!state.data && !initial) {
      // Retry after an initial failure: return to an explicit loading state.
      state.mode = "loading";
      state.loadError = null;
      document.body.dataset.mode = "loading";
      updateShell();
      renderView();
    }
    updateRefreshUI();

    const config = getApiConfig();
    let liveError = null;

    if (config.base) {
      try {
        const live = await fetchLiveSnapshot(config.base);
        if (seq !== state.loadSeq) return;
        state.liveError = null;
        state.configWarning = null;
        state.configuredApi = config.base;
        state.configOrigin = config.origin;
        applyLoadedData(live, "live", { apiBase: config.base, fetchedAt: live.fetched_at });
        state.loading = false;
        updateShellForRoute();
        updateShell();
        renderView();
        updateSourceDialogIfOpen();
        if (manual) toast("已从只读 API 同步最新数据", "success");
        announce("已从实时只读 API 加载数据");
        return;
      } catch (error) {
        liveError = `实时只读 API 未连接（${friendlyError(error)}），当前显示后端快照。`;
      }
    }

    try {
      const snapshot = await fetchLocalSnapshot();
      if (seq !== state.loadSeq) return;
      state.liveError = liveError;
      state.configWarning = config.error || null;
      state.configuredApi = config.base || null;
      state.configOrigin = config.origin || null;
      applyLoadedData(snapshot, "snapshot", { fetchedAt: snapshot.fetched_at || null });
      state.loading = false;
      updateShellForRoute();
      updateShell();
      renderView();
      updateSourceDialogIfOpen();
      if (manual) {
        toast(liveError ? "实时 API 不可用，已重新载入后端快照" : "后端快照已刷新", liveError ? "warning" : "success");
      }
      announce("已加载后端快照");
    } catch (error) {
      if (seq !== state.loadSeq) return;
      const snapshotError = `读取后端快照失败（${friendlyError(error)}）`;
      if (state.data) {
        // Preserve the last good view and its mode label; surface the failure as a warning.
        state.refreshError = snapshotError + (liveError ? `；${liveError}` : "");
        state.loading = false;
        updateRefreshUI();
        renderView();
        updateSourceDialogIfOpen();
        toast("刷新失败，已保留上次成功加载的数据", "error");
      } else {
        state.loadError = {
          snapshot: snapshotError,
          live: liveError,
          config: config.error || null,
          configuredBase: config.base || null,
        };
        state.mode = "error";
        document.body.dataset.mode = "error";
        state.configWarning = config.error || null;
        state.loading = false;
        updateShell();
        renderView();
        toast("数据加载失败，请检查快照或数据源配置", "error");
        announce("数据加载失败");
      }
    }
  }

  // ---------------------------------------------------------------------------
  // Shell: mode label, fetched_at, navigation counts, refresh indicator
  // ---------------------------------------------------------------------------

  function updateModeLabels() {
    const full =
      state.mode === "live" ? "实时只读 API" : state.mode === "error" ? "后端快照" : "后端快照";
    const short = state.mode === "live" ? "实时 API" : "快照";
    qsa(".js-mode-full").forEach((node) => {
      node.textContent = full;
    });
    qsa(".js-mode-short").forEach((node) => {
      node.textContent = short;
    });
  }

  function updateSourceTime() {
    const node = byId("side-source-time");
    if (!node) return;
    node.removeAttribute("title");
    if (state.data) {
      const label = state.mode === "live" ? "同步时间" : "快照时间";
      if (state.fetchedAt) {
        node.textContent = `${label} ${formatDateTime(state.fetchedAt)}`;
        node.title = String(state.fetchedAt);
      } else {
        node.textContent = `${label} 未提供（fetched_at 缺失）`;
      }
    } else if (state.mode === "error") {
      node.textContent = state.loadError && state.loadError.snapshot ? "快照不可用，点击查看详情" : "快照不可用";
    } else {
      node.textContent = "正在读取后端快照…";
    }
  }

  function updateNavCounts() {
    if (!state.summary) {
      ["axioms", "theorems", "candidates", "evidence"].forEach((key) => {
        const node = byId(`nav-count-${key}`);
        if (node) node.hidden = true;
      });
      return;
    }
    const counts = state.summary.counts;
    const values = {
      axioms: state.summary.layersTotal,
      theorems: counts.theoremsVerified,
      candidates: counts.approvedPublic,
      evidence: counts.papers,
    };
    for (const [key, value] of Object.entries(values)) {
      const node = byId(`nav-count-${key}`);
      if (!node) continue;
      const n = numberOrNull(value);
      if (n === null) {
        node.hidden = true;
      } else {
        node.hidden = false;
        node.textContent = n > 9999 ? "9k+" : String(n);
        node.title =
          key === "axioms"
            ? "公开知识层条目总数"
            : key === "theorems"
              ? "已核验定理数"
              : key === "candidates"
                ? "公开审阅通过的候选数"
                : "去重文献总数";
      }
    }
  }

  function updateRefreshUI() {
    const button = byId("refresh-button");
    const line = byId("refresh-line");
    if (button) {
      button.disabled = state.loading;
      button.classList.toggle("is-loading", state.loading);
      button.setAttribute("aria-label", state.loading ? "正在刷新数据" : "刷新数据");
      button.title = state.loading ? "正在刷新数据…" : "刷新数据";
    }
    if (line) line.classList.toggle("is-active", state.loading);
  }

  function updateActiveNav() {
    qsa("[data-route-link]").forEach((link) => {
      const active = link.dataset.routeLink === state.route;
      link.classList.toggle("is-active", active);
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
    const mobileNav = qs(".mobile-tabs");
    const activeMobile = qs(".mobile-tab.is-active");
    if (mobileNav && activeMobile && mobileNav.offsetParent !== null) {
      // Keep the current section visible when the horizontal mobile tab strip
      // is narrower than its seven destinations. This only scrolls the strip.
      const targetLeft = activeMobile.offsetLeft - (mobileNav.clientWidth - activeMobile.offsetWidth) / 2;
      mobileNav.scrollLeft = Math.max(0, targetLeft);
    }
  }

  function updateShellForRoute() {
    const route = ROUTES[state.route] || ROUTES.overview;
    const titleNode = byId("topbar-title");
    const subtitleNode = byId("topbar-subtitle");
    if (titleNode) titleNode.textContent = route.label;
    if (subtitleNode) subtitleNode.textContent = route.topbarSubtitle;
    document.title =
      state.route === "overview"
        ? "BioExplorer · BioLib 形式生物发现台"
        : `${route.docTitle} · BioExplorer`;
    updateActiveNav();
  }

  function updateShell() {
    updateModeLabels();
    updateSourceTime();
    updateNavCounts();
    updateRefreshUI();
    updateActiveNav();
  }

  // ---------------------------------------------------------------------------
  // Overview rendering
  // ---------------------------------------------------------------------------

  function renderAlerts() {
    let html = "";
    if (state.liveError) {
      html += `<div class="alert" role="status"><span class="alert-icon" aria-hidden="true">!</span><div><strong>实时 API 未启用：</strong>${esc(
        state.liveError,
      )}</div></div>`;
    }
    if (state.configWarning) {
      html += `<div class="alert" role="status"><span class="alert-icon" aria-hidden="true">!</span><div><strong>API 配置已忽略：</strong>${esc(
        state.configWarning,
      )}</div></div>`;
    }
    if (state.refreshError) {
      html += `<div class="alert alert-danger" role="alert"><span class="alert-icon" aria-hidden="true">!</span><div><strong>本次刷新失败：</strong>${esc(
        state.refreshError,
      )}。页面保留上一次成功加载的数据。</div></div>`;
    }
    return html;
  }

  function pageHead(routeKey, stats = []) {
    const route = ROUTES[routeKey];
    const statsHtml = stats
      .filter(Boolean)
      .map((stat) => `<span class="head-stat">${esc(stat.label)} <strong>${esc(stat.value)}</strong></span>`)
      .join("");
    return `
      <header class="page-head">
        <div class="page-head-copy">
          <p class="eyebrow">${esc(route.eyebrow)}</p>
          <h1 class="page-title">${esc(route.label)}</h1>
          <p class="page-lead">${esc(route.lead)}</p>
        </div>
        ${statsHtml ? `<div class="page-head-stats">${statsHtml}</div>` : ""}
      </header>`;
  }

  function modeDisplayLabel() {
    return state.mode === "live" ? "实时只读 API" : "后端快照";
  }

  function fetchedTimeAttrs() {
    const raw = state.fetchedAt ? String(state.fetchedAt) : "";
    return raw && parseDate(raw) ? ` datetime="${esc(raw)}" title="${esc(raw)}"` : "";
  }

  function heroMarkup() {
    const summary = state.summary || buildSummary(state.data || {});
    const c = summary.counts;
    const proofCoverage = summary.coverage;
    const mode = modeDisplayLabel();
    const fetchedText = state.fetchedAt
      ? `${state.mode === "live" ? "同步于" : "采集于"} ${formatDateTime(state.fetchedAt)}${state.mode === "live" ? "" : " · 非实时"}`
      : "fetched_at 未提供";
    const registered = c.theoremsTotal;
    const totalVerified = c.theoremsVerified;
    const verifiedMain = totalVerified === null ? "—" : formatCount(totalVerified);
    const verifiedExtra = registered === null ? "" : `<small>/ ${esc(formatCount(registered))}</small>`;
    const approvedMain = c.approvedPublic === null ? "—" : formatCount(c.approvedPublic);
    const approvedSub =
      c.privateHeld !== null ? `公开审阅通过 · 私有保留 ${formatCount(c.privateHeld)}` : "公开只读 API 审阅通过";
    const claimsMain = c.claims === null ? "—" : formatCount(c.claims);
    const papersMain = c.papers === null ? "—" : formatCount(c.papers);

    return `
      <section class="hero" aria-labelledby="overview-hero-title">
        <div class="hero-inner">
          <div class="hero-copy">
            <p class="hero-kicker">BIOLIB · FORMAL BIOLOGY DISCOVERY</p>
            <h1 class="hero-title" id="overview-hero-title">从证据出发，<br><em>抵达可检验的形式结论。</em></h1>
            <p class="hero-lead">BioExplorer 把 BioLib 的分层知识、机器核验定理、公开候选与文献证据汇聚为一张只读研究地图。每条结论保留假设边界，形式状态与经验状态独立呈现。</p>
            <div class="hero-source">
              <span class="hero-mode-chip">${esc(mode)}</span>
              <time${fetchedTimeAttrs()}>${esc(fetchedText)}</time>
            </div>
          </div>
          <div class="hero-side">
            <div class="hero-proof-card">
              <div class="truth-equation" aria-label="形式证明不等于经验验证">
                <span>形式证明</span><span class="truth-symbol" aria-hidden="true">≠</span><span>经验验证</span>
              </div>
              <p class="truth-note">Lean kernel 接受的是「在编码假设下成立」，它不为现实生物模型背书；真实系统的适用性仍需独立实验与同行审阅。</p>
            </div>
            <svg class="hero-constellation" viewBox="0 0 268 188" fill="none" aria-hidden="true">
              <g stroke="#B5FFF7" stroke-opacity=".28" stroke-width="1">
                <path d="M28 134 92 92l67 22 48-62 37 26"/>
                <path d="M92 92 75 38M159 114l54 44M207 52 159 114"/>
                <ellipse cx="137" cy="110" rx="102" ry="43" stroke-opacity=".16" transform="rotate(-16 137 110)"/>
                <ellipse cx="137" cy="110" rx="79" ry="78" stroke-opacity=".12"/>
              </g>
              <g fill="#BAFFF7">
                <circle cx="28" cy="134" r="3"/><circle cx="92" cy="92" r="4.5"/><circle cx="159" cy="114" r="3.5"/>
                <circle cx="207" cy="52" r="4"/><circle cx="244" cy="78" r="2.5"/><circle cx="75" cy="38" r="2.5"/>
              </g>
              <circle cx="92" cy="92" r="11" stroke="#B4FFF8" stroke-opacity=".25"/>
            </svg>
          </div>
        </div>
        <div class="hero-stats" aria-label="关键研究计数">
          <div class="hero-stat">
            <span class="hero-stat-icon" aria-hidden="true">${icon("shieldCheck", 18)}</span>
            <div class="hero-stat-body">
              <span class="hero-stat-label">机器核验定理</span>
              <div class="hero-stat-value">${esc(verifiedMain)}${verifiedExtra}</div>
              <span class="hero-stat-sub">${proofCoverage.ratio === null ? "核验覆盖：—" : `登记覆盖 ${formatPercent(proofCoverage.ratio)}`}</span>
            </div>
          </div>
          <div class="hero-stat">
            <span class="hero-stat-icon" aria-hidden="true">${icon("sparkles", 18)}</span>
            <div class="hero-stat-body">
              <span class="hero-stat-label">Approved candidate</span>
              <div class="hero-stat-value">${esc(approvedMain)}</div>
              <span class="hero-stat-sub">${esc(approvedSub)}</span>
            </div>
          </div>
          <div class="hero-stat">
            <span class="hero-stat-icon" aria-hidden="true">${icon("flask", 18)}</span>
            <div class="hero-stat-body">
              <span class="hero-stat-label">经验断言</span>
              <div class="hero-stat-value">${esc(claimsMain)}</div>
              <span class="hero-stat-sub">总览 counts.claims · 公开返回见证据页</span>
            </div>
          </div>
          <div class="hero-stat">
            <span class="hero-stat-icon" aria-hidden="true">${icon("book", 18)}</span>
            <div class="hero-stat-body">
              <span class="hero-stat-label">文献记录</span>
              <div class="hero-stat-value">${esc(papersMain)}</div>
              <span class="hero-stat-sub">总览 counts.papers 去重文献计数</span>
            </div>
          </div>
        </div>
      </section>`;
  }

  function layerRowsHtml() {
    const summary = state.summary;
    const max = Math.max(1, ...summary.layers.map((layer) => numberOrNull(layer.count) || 0));
    return summary.layers
      .map((layer) => {
        const count = numberOrNull(layer.count) || 0;
        const width = Math.max(0, Math.min(100, (count / max) * 100));
        return `
          <button class="layer-row" type="button" data-action="goto-axioms-layer" data-layer="${esc(layer.key)}" style="--layer-color:${layer.color}" aria-label="查看${esc(layer.label)}层，共 ${esc(formatCount(layer.count))} 条">
            <span class="layer-dot" aria-hidden="true"></span>
            <span class="layer-name">${esc(layer.label)}</span>
            <span class="layer-count">${esc(formatCount(layer.count))}</span>
            <span class="layer-bar" aria-hidden="true"><span class="layer-fill" style="width:${width.toFixed(1)}%"></span></span>
          </button>`;
      })
      .join("");
  }

  function coverageRingHtml(verified, total, ratio) {
    const radius = 56;
    const circumference = 2 * Math.PI * radius;
    const progress = ratio === null ? 0 : ratio;
    const dash = circumference * progress;
    return `
      <div class="coverage-ring" role="img" aria-label="定理核验覆盖率 ${ratio === null ? "未计算" : formatPercent(ratio)}，已核验 ${esc(formatCount(verified))}，登记 ${esc(formatCount(total))}">
        <svg viewBox="0 0 144 144" aria-hidden="true">
          <defs>
            <linearGradient id="coverageGradient" x1="16" y1="16" x2="128" y2="128" gradientUnits="userSpaceOnUse">
              <stop stop-color="#2C5FE0"/><stop offset="1" stop-color="#16A6A1"/>
            </linearGradient>
          </defs>
          <circle class="ring-track" cx="72" cy="72" r="${radius}"></circle>
          <circle class="ring-value" cx="72" cy="72" r="${radius}" stroke-dasharray="${dash.toFixed(2)} ${circumference.toFixed(2)}"${progress > 0 ? "" : ' stroke-opacity="0"'}></circle>
        </svg>
        <div class="coverage-center"><strong>${ratio === null ? "—" : formatPercent(ratio)}</strong><span>核验覆盖</span></div>
      </div>`;
  }

  function workerLineHtml(worker) {
    if (!worker.present) {
      return `<span class="worker-chip">暂无 worker 心跳</span><span class="mono">worker 未报告</span>`;
    }
    const chip = worker.alive
      ? `<span class="worker-chip is-alive">${esc(worker.status)} · 活跃</span>`
      : `<span class="worker-chip is-stale">${esc(worker.status)} · 非活跃</span>`;
    return `${chip}<span class="mono">${esc(worker.workerId)}</span>`;
  }

  function jobsBarHtml(jobs) {
    const keys = ["done", "running", "pending", "failed"];
    const total = jobs.total === null ? 0 : jobs.total;
    const segments = keys
      .map((key) => {
        const value = jobs[key] === null ? 0 : jobs[key];
        if (total <= 0 || value <= 0) return "";
        const width = Math.max(0, Math.min(100, (value / total) * 100));
        return `<span class="job-seg ${key}" style="flex:0 0 ${width.toFixed(2)}%" title="${esc(key)}: ${esc(formatCount(value))}"></span>`;
      })
      .join("");
    const legend = [
      ["done", "完成"],
      ["running", "运行中"],
      ["pending", "等待中"],
      ["failed", "失败"],
    ]
      .map(
        ([key, label]) =>
          `<span class="job-key ${key}"><i aria-hidden="true"></i>${label}<b>${esc(formatCount(jobs[key]))}</b></span>`,
      )
      .join("");
    return `
      <div class="jobs-head"><strong>作业队列</strong><span>${total > 0 ? `共 ${esc(formatCount(total))}` : "快照未提供作业计数"}</span></div>
      <div class="jobs-bar" role="img" aria-label="作业状态：${keys.map((key) => `${key} ${formatCount(jobs[key])}`).join("，")}">${segments}</div>
      <div class="jobs-legend">${legend}</div>`;
  }

  function crawlDetailsHtml(overview) {
    const crawl = asArray(overview.crawl);
    if (!crawl.length) {
      return `<p class="panel-footnote">采集通道：当前快照未提供 crawl 状态。</p>`;
    }
    const rows = crawl
      .map((item) => {
        const row = asObject(item);
        const statusRaw = textOr(row.last_status, "未报告");
        const key = statusRaw.toLowerCase();
        const statusKind =
          key.includes("error") || key.includes("fail") ? "danger" : key.includes("ok") || key.includes("success") || key.includes("done") ? "empirical" : "neutral";
        const sourceText = textOr(row.source, "来源未标明");
        const queryText = row.query_key ? ` · ${row.query_key}` : "";
        const metaParts = [];
        if (numberOrNull(row.total_seen) !== null) metaParts.push(`seen ${formatCount(row.total_seen)}`);
        if (row.next_run_at) metaParts.push(`next ${formatDateTime(row.next_run_at)}`);
        const err = row.last_error ? `<span class="crawl-error">最近错误：${esc(row.last_error)}</span>` : "";
        return `
          <div class="crawl-row">
            <strong>${esc(sourceText)}${esc(queryText)}</strong>
            ${badge(statusKind, statusRaw, statusKind === "danger" ? "alert" : "info")}
            <span class="crawl-meta">${esc(metaParts.join(" · ") || "时间未报告")}</span>
            ${err}
          </div>`;
      })
      .join("");
    return `
      <details class="crawl-details">
        <summary>采集通道状态 · ${esc(formatCount(crawl.length))} 条</summary>
        <div class="crawl-list">${rows}</div>
      </details>`;
  }

  function recentCandidatesHtml(items) {
    if (!items.length) {
      return `<div class="mini-empty">当前公开 API 尚未返回已审阅候选。未公开的候选不会在此列出。</div>`;
    }
    return `<div class="recent-candidates">${items
      .map((item) => {
        const candidate = asObject(item);
        const proof = proofInfo(candidate.proof_status);
        const empirical = empiricalInfo(candidate.empirical_status);
        const proofPillClass =
          proof.tone === "danger"
            ? "mini-pill is-danger"
            : proof.tone === "pending"
              ? "mini-pill proof is-pending"
              : "mini-pill proof";
        const proofBadgeMini = `<span class="${proofPillClass}">${esc(proof.zh)} <span>${esc(proof.raw)}</span></span>`;
        const empClass =
          empirical.tone === "empirical"
            ? "empirical"
            : empirical.tone === "danger"
              ? "empirical is-danger"
              : empirical.tone === "pending"
                ? "empirical is-untested"
                : "empirical is-neutral";
        const stateBadge = isApprovedCandidate(candidate)
          ? badge("approved", "Approved candidate", "check")
          : badge("pending", "Pending", "clock");
        return `
          <button class="recent-candidate" type="button" data-action="open-detail" data-type="candidate" data-id="${esc(candidate.id)}">
            <span class="recent-candidate-top"><span class="id-chip">${esc(textOr(candidate.id, "candidate"))}</span>${stateBadge}</span>
            <strong>${esc(textOr(candidate.statement, "未提供候选陈述"))}</strong>
            <span class="dual-mini" aria-label="形式状态与经验状态">${proofBadgeMini}<span class="mini-pill ${empClass}">${esc(empirical.zh)} · ${esc(empirical.raw)}</span></span>
            <span class="recent-arrow" aria-hidden="true">→</span>
          </button>`;
      })
      .join("")}</div>`;
  }

  function eventRowHtml(item) {
    const event = asObject(item);
    const kindRaw = textOr(event.kind, "event");
    return `
      <div class="event-row">
        <div class="event-row-rail" aria-hidden="true"><span class="event-row-dot ${eventKindClass(kindRaw)}"></span></div>
        <div>
          <div class="event-row-top">
            <span class="event-kind">${esc(kindRaw)}</span>
            ${shortTimeTag(event.ts, "event-time")}
          </div>
          <p class="event-row-message">${esc(textOr(event.message, "事件没有消息字段"))}</p>
        </div>
      </div>`;
  }

  function recentPapersHtml(items) {
    if (!items.length) return `<div class="mini-empty">当前快照没有公开文献记录。</div>`;
    return `<div class="paper-mini-grid">${items
      .map((item) => {
        const paper = asObject(item);
        const cls = asObject(paper.classification);
        const area = textOr(cls.area, "");
        const mech = cls.mechanistic_candidate === true;
        const meta = [paper.journal, paper.publication_date].filter(Boolean).join(" · ");
        return `
          <button class="paper-mini" type="button" data-action="open-detail" data-type="paper" data-id="${esc(paper.id)}">
            <span class="paper-mini-top">
              <span class="id-chip">${esc(textOr(paper.source, "paper"))}</span>
              ${mech ? '<span class="class-chip is-mechanistic">机制候选</span>' : ""}
              ${area ? `<span class="class-chip">${esc(area)}</span>` : ""}
            </span>
            <strong>${esc(textOr(paper.title, "未命名文献"))}</strong>
            <span class="paper-mini-meta"><span>${esc(meta || "期刊与日期未提供")}</span></span>
          </button>`;
      })
      .join("")}</div>`;
  }

  function renderOverview() {
    const data = state.data;
    const summary = state.summary;
    const overview = asObject(data.overview);
    const candidates = asArray(asObject(data.candidates).items).slice(0, 3);
    const events = asArray(asObject(data.activity).items).slice(0, 5);
    const papers = asArray(asObject(data.papers).items).slice(0, 3);
    const worker = summary.worker;
    const jobs = summary.jobs;

    const workerState = !worker.present
      ? "当前快照没有 worker 记录"
      : worker.alive
        ? "快照记录为 alive；不代表此刻仍在线"
        : "快照记录为非活跃状态";
    const theoryTick = overview.last_theory_tick
      ? timeTag(overview.last_theory_tick, { className: "mono" })
      : `<span class="mono">未记录</span>`;

    return `
      <div class="view-page">
        ${renderAlerts()}
        ${heroMarkup()}
        <div class="bento">
          <section class="panel span-7" aria-labelledby="panel-layers-title">
            <div class="panel-head">
              <div class="panel-title-group">
                <p class="panel-kicker">KNOWLEDGE LAYERS</p>
                <h2 class="panel-title" id="panel-layers-title">从定义到预测的知识层</h2>
                <p class="panel-sub">点击任一层，查看相对应的公理体系条目。</p>
              </div>
              <a class="panel-link" href="#/axioms">查看公理体系 <span aria-hidden="true">→</span></a>
            </div>
            <div class="layer-list">${layerRowsHtml()}</div>
            <p class="panel-footnote">数量来自知识层计数；分层知识条目不等同于 Lean 全局公理。</p>
          </section>

          <section class="panel span-5" aria-labelledby="panel-pulse-title">
            <div class="panel-head">
              <div class="panel-title-group">
                <p class="panel-kicker">SYSTEM PULSE</p>
                <h2 class="panel-title" id="panel-pulse-title">快照里的系统脉搏</h2>
                <p class="panel-sub">心跳与作业均为快照记录，不代表此刻的实时状态。</p>
              </div>
              <a class="panel-link" href="#/activity">运行日志 <span aria-hidden="true">→</span></a>
            </div>
            <div class="pulse-grid">
              ${coverageRingHtml(summary.coverage.verified, summary.coverage.total, summary.coverage.ratio)}
              <div class="pulse-facts">
                <div class="pulse-fact">
                  <span class="pulse-fact-label">WORKER · 快照心跳</span>
                  <div class="pulse-fact-value">${workerLineHtml(worker)}</div>
                  <p class="pulse-fact-note">${esc(workerState)}${worker.present ? ` · 快照心跳 age ${esc(formatAge(worker.ageSeconds))}` : ""}</p>
                </div>
                <div class="pulse-fact">
                  <span class="pulse-fact-label">最近理论 tick</span>
                  <div class="pulse-fact-value">${theoryTick}</div>
                </div>
                <div class="pulse-fact">
                  <span class="pulse-fact-label">快照生成时间</span>
                  <div class="pulse-fact-value">${overview.generated_at ? timeTag(overview.generated_at, { className: "mono" }) : '<span class="mono">未记录</span>'}</div>
                </div>
              </div>
            </div>
            <div class="pulse-divider"></div>
            ${jobsBarHtml(jobs)}
            ${crawlDetailsHtml(overview)}
          </section>

          <section class="panel span-7" aria-labelledby="panel-candidates-title">
            <div class="panel-head">
              <div class="panel-title-group">
                <p class="panel-kicker">DISCOVERY QUEUE</p>
                <h2 class="panel-title" id="panel-candidates-title">最近公开候选</h2>
                <p class="panel-sub">双轨状态：形式证明与经验验证互不替代。</p>
              </div>
              <a class="panel-link" href="#/candidates">全部候选 <span aria-hidden="true">→</span></a>
            </div>
            ${recentCandidatesHtml(candidates)}
          </section>

          <section class="panel span-5" aria-labelledby="panel-events-title">
            <div class="panel-head">
              <div class="panel-title-group">
                <p class="panel-kicker">ACTIVITY FEED</p>
                <h2 class="panel-title" id="panel-events-title">最近运行事件</h2>
                <p class="panel-sub">来自公开活动记录，时间按浏览器本地时区显示。</p>
              </div>
              <a class="panel-link" href="#/activity">全部日志 <span aria-hidden="true">→</span></a>
            </div>
            ${
              events.length
                ? `<div class="recent-events">${events.map(eventRowHtml).join("")}</div>`
                : `<div class="mini-empty">当前快照没有公开活动事件。</div>`
            }
          </section>

          <section class="panel span-12" aria-labelledby="panel-papers-title">
            <div class="panel-head">
              <div class="panel-title-group">
                <p class="panel-kicker">LITERATURE SIGNALS</p>
                <h2 class="panel-title" id="panel-papers-title">最新文献信号</h2>
                <p class="panel-sub">来自快照中的公开文献记录，保留来源、刊名与分类字段。</p>
              </div>
              <a class="panel-link" href="#/evidence">文献证据 <span aria-hidden="true">→</span></a>
            </div>
            ${recentPapersHtml(papers)}
          </section>
        </div>
      </div>`;
  }

  // ---------------------------------------------------------------------------
  // Shared filter helpers
  // ---------------------------------------------------------------------------

  function isFilterActive(scope) {
    const current = { ...state.filters[scope] };
    const baseline = { ...freshFilters()[scope] };
    // The paper/claim tab is a view switch, not a filter criterion.
    if (scope === "evidence") {
      delete current.tab;
      delete baseline.tab;
    }
    return JSON.stringify(current) !== JSON.stringify(baseline);
  }

  function resetFiltersButton(scope) {
    if (!isFilterActive(scope)) return "";
    return `<button class="clear-filters" type="button" data-action="reset-filters" data-scope="${esc(scope)}">重置筛选</button>`;
  }

  function filterSearchField(id, filterKey, value, placeholder) {
    return `
      <label class="search-field" for="${esc(id)}">
        ${icon("search", 17)}
        <input id="${esc(id)}" type="search" data-filter="${esc(filterKey)}" value="${esc(value)}" placeholder="${esc(placeholder)}" autocomplete="off" spellcheck="false">
      </label>`;
  }

  function filterSelect(id, filterKey, value, label, options) {
    const opts = options
      .map(
        (option) =>
          `<option value="${esc(option.value)}"${String(option.value) === String(value) ? " selected" : ""}>${esc(option.label)}</option>`,
      )
      .join("");
    return `
      <div class="filter-select">
        <label for="${esc(id)}">${esc(label)}</label>
        <div class="select-wrap"><select id="${esc(id)}" data-filter="${esc(filterKey)}">${opts}</select></div>
      </div>`;
  }

  function uniqueFilterOptions(items, infoFn, preferredKeys = []) {
    const found = new Map();
    items.forEach((item) => {
      if (!item) return;
      const info = infoFn(item);
      if (!found.has(info.key)) found.set(info.key, { value: info.key, label: `${info.zh} · ${info.raw}` });
    });
    const keys = [...preferredKeys, ...found.keys()];
    return [...new Set(keys)].filter((key) => found.has(key)).map((key) => found.get(key));
  }

  function emptyStateHtml({ iconName = "search", title, description, resetScope = "" }) {
    return `
      <div class="empty-state">
        <span class="empty-icon" aria-hidden="true">${icon(iconName, 22)}</span>
        <h3>${esc(title)}</h3>
        <p>${esc(description)}</p>
        ${
          resetScope && isFilterActive(resetScope)
            ? `<button class="btn btn-secondary btn-sm" type="button" data-action="reset-filters" data-scope="${esc(resetScope)}">清除筛选条件</button>`
            : ""
        }
      </div>`;
  }

  function loadMoreHtml(scope, shown, total) {
    if (shown >= total) return "";
    const step = LIMIT_STEPS[scope] || 12;
    return `
      <div class="load-more-row">
        <button class="btn btn-secondary" type="button" data-action="load-more" data-scope="${esc(scope)}">再显示 ${esc(step)} 条 <span aria-hidden="true">↓</span></button>
      </div>`;
  }

  // ---------------------------------------------------------------------------
  // Axioms view
  // ---------------------------------------------------------------------------

  function axiomStatusBadge(status) {
    const raw = textOr(status, "未标明");
    const key = raw.toLowerCase();
    if (key === "curated") return badge("neutral", "Curated · 策展", "check");
    if (key === "reviewed" || key === "approved") return badge("empirical", "Reviewed · 已审核", "check");
    if (key === "pending_verification" || key === "pending_review" || key === "pending" || key === "unreviewed") {
      return badge("pending", `Pending · ${raw}`, "clock");
    }
    if (key === "rejected") return badge("danger", "Rejected · 已拒绝", "alert");
    return badge("neutral", raw, "info");
  }

  function layerCardHtml(key, name, desc, count, color, iconName, active) {
    return `
      <button class="layer-card${active ? " is-active" : ""}" type="button" data-action="goto-axioms-layer" data-layer="${esc(key)}" style="--layer-color:${color}" aria-pressed="${active ? "true" : "false"}">
        <span class="layer-card-top">
          <span class="layer-card-icon" aria-hidden="true">${icon(iconName, 15)}</span>
          <span class="layer-card-count">${esc(formatCount(count))}</span>
        </span>
        <span class="layer-card-name">${esc(name)}</span>
        <span class="layer-card-desc">${esc(desc)}</span>
      </button>`;
  }

  function layerCardsHtml(activeLayer) {
    const summary = state.summary;
    const all = layerCardHtml(
      "all",
      "全部条目",
      "查看所有公开知识层",
      summary.layersTotal,
      "#2c5fe0",
      "grid",
      activeLayer === "all",
    );
    const cards = summary.layers
      .map((layer) =>
        layerCardHtml(
          layer.key,
          layer.label,
          layer.desc,
          layer.count,
          layer.color,
          layer.icon,
          activeLayer === layer.key,
        ),
      )
      .join("");
    return all + cards;
  }

  function axiomCardHtml(item) {
    const a = asObject(item);
    const meta = layerMeta(a.layer);
    const scopeEntries = Object.entries(asObject(a.scope)).filter(
      ([, value]) => value !== null && value !== undefined && value !== "",
    );
    const scopeShown = scopeEntries
      .slice(0, 4)
      .map(
        ([key, value]) =>
          `<span class="scope-chip"><b>${esc(key)}</b> ${esc(truncateEnd(stringifyForDisplay(value), 78))}</span>`,
      )
      .join("");
    const moreScope = scopeEntries.length > 4 ? `<span class="scope-chip"><b>+${scopeEntries.length - 4}</b> 其他范围字段</span>` : "";
    const assumptions = asArray(a.assumptions);
    const evidence = asArray(a.evidence);
    const tags = asArray(a.tags).slice(0, 4);
    const uncertainty = textOr(a.uncertainty, "");
    return `
      <article class="glass-card axiom-card">
        <div class="card-topline">
          ${layerPill(a.layer)}
          <span class="id-chip">${esc(textOr(a.id, "axiom"))}</span>
          ${axiomStatusBadge(a.status)}
        </div>
        <h2 class="card-title">${esc(textOr(a.name, "未命名条目"))}</h2>
        <p class="card-statement">${esc(textOr(a.statement, "当前记录未提供陈述。"))}</p>
        ${scopeEntries.length ? `<div class="axiom-scope" aria-label="适用范围">${scopeShown}${moreScope}</div>` : ""}
        ${uncertainty ? `<div class="uncertainty-line">${esc(uncertainty)}</div>` : ""}
        ${
          tags.length
            ? `<div class="tags">${tags.map((tag) => `<span class="tag">${esc(tag)}</span>`).join("")}</div>`
            : ""
        }
        <div class="card-meta-row">
          <span>${esc(textOr(a.origin, "来源未标明"))}</span>
          <span class="dot-sep">假设 ${assumptions.length}</span>
          <span class="dot-sep">依据 ${evidence.length}</span>
          ${a.details && a.details.is_lean_axiom === false ? '<span class="dot-sep">非 Lean 公理条目</span>' : ""}
        </div>
        <footer class="card-footer">
          <span class="card-footer-note">${esc(meta.label)} · 查看范围与原始细节</span>
          <button class="btn btn-secondary btn-sm card-open" type="button" data-action="open-detail" data-type="axiom" data-id="${esc(a.id)}">查看条目 ${icon("arrowRight", 13)}</button>
        </footer>
      </article>`;
  }

  function renderAxiomsView() {
    const data = state.data;
    const summary = state.summary;
    const axioms = asObject(data.axioms);
    const items = asArray(axioms.items);
    const filters = state.filters.axioms;
    const tokens = normalizeTokens(filters.q);
    const activeMeta = filters.layer === "all" ? { label: "全部条目" } : layerMeta(filters.layer);
    const filtered = items.filter((item) => {
      if (!item) return false;
      if (filters.layer !== "all" && item.layer !== filters.layer) return false;
      const haystack = [
        item.id,
        item.name,
        item.statement,
        item.uncertainty,
        item.origin,
        item.status,
        layerMeta(item.layer).label,
        asArray(item.assumptions).join(" "),
        asArray(item.evidence).join(" "),
        asArray(item.tags).join(" "),
        stringifyForDisplay(item.scope),
        stringifyForDisplay(item.details),
      ]
        .filter(Boolean)
        .join(" ");
      return matchesAllTokens(haystack, tokens);
    });
    const visible = filtered.slice(0, state.limits.axioms);

    return `
      <div class="view-page">
        ${pageHead("axioms", [
          { label: "知识层条目", value: formatCount(summary.layersTotal) },
          { label: "知识层", value: `${summary.layers.length}` },
        ])}
        ${renderAlerts()}
        <div class="policy-note">
          ${icon("info", 15)}
          <span>BioAxioms 是分层知识目录：定义、规律、观察、机制假设与生物预测不会自动成为 Lean 全局公理；请以每条记录的范围、假设和不确定性为准。</span>
        </div>
        <div class="layer-cards" role="group" aria-label="按知识层筛选">${layerCardsHtml(filters.layer)}</div>
        <div class="filter-bar">
          ${filterSearchField("axioms-query", "axioms.q", filters.q, "检索名称、ID、陈述、范围、假设或依据…")}
          ${resetFiltersButton("axioms")}
        </div>
        <div class="result-summary">
          <span><strong>${esc(activeMeta.label)}</strong> · 匹配 <strong>${esc(formatCount(filtered.length))}</strong> 条 · 数据源载入 <strong>${esc(formatCount(items.length))}</strong> 条</span>
          <span class="result-summary-right">层计数来自快照，列表以当前载入条目为限</span>
        </div>
        ${
          filtered.length
            ? `<div class="card-grid">${visible.map(axiomCardHtml).join("")}</div>${loadMoreHtml("axioms", visible.length, filtered.length)}`
            : items.length === 0
              ? emptyStateHtml({
                  iconName: "layers",
                  title: "公理体系暂无条目",
                  description: "当前只读数据源没有返回任何公开知识层条目。",
                })
              : emptyStateHtml({
                  iconName: "search",
                  title: "没有匹配的知识条目",
                  description: `当前筛选（${activeMeta.label}）下没有结果。可更换关键词、切换知识层或重置筛选。`,
                  resetScope: "axioms",
                })
        }
      </div>`;
  }

  // ---------------------------------------------------------------------------
  // Theorems view
  // ---------------------------------------------------------------------------

  function theoremCardHtml(item) {
    const t = asObject(item);
    const verified = t.kernel_verified === true;
    const tags = asArray(t.tags);
    const deps = asArray(t.dependencies);
    const interpretation = textOr(t.biological_interpretation, "");
    return `
      <article class="glass-card theorem-card">
        <div class="card-topline">
          ${theoremVerifiedBadge(t.kernel_verified)}
          <span class="badge badge-neutral">${esc(theoremOriginLabel(t.origin))}</span>
          ${tags.slice(0, 2).map((tag) => `<span class="tag">${esc(tag)}</span>`).join("")}
        </div>
        <h2 class="card-title code-title">${esc(textOr(t.lean_name, "未命名定理"))}</h2>
        <p class="card-statement">${esc(textOr(t.statement, "当前记录未提供形式陈述。"))}</p>
        ${
          interpretation
            ? `<div class="interpretation-box"><span class="micro-label">生物学解释</span><p>${esc(interpretation)}</p></div>`
            : ""
        }
        <div class="card-meta-row">
          <span class="mono">${esc(textOr(t.module, "module 未提供"))}</span>
          <span class="dot-sep">假设 ${asArray(t.assumptions).length}</span>
          <span class="dot-sep">依赖定理 ${deps.length}</span>
          <span class="dot-sep">公理/基础 ${asArray(t.axioms).length}</span>
        </div>
        <footer class="card-footer">
          <span class="card-footer-note">${verified ? "来源：kernel_verified = true" : "未标记为已核验，请勿视为已证"}</span>
          <button class="btn btn-secondary btn-sm card-open" type="button" data-action="open-detail" data-type="theorem" data-id="${esc(t.lean_name)}">查看证明档案 ${icon("arrowRight", 13)}</button>
        </footer>
      </article>`;
  }

  function renderTheoremsView() {
    const data = state.data;
    const summary = state.summary;
    const theorems = asObject(data.theorems);
    const counts = summary.counts;
    const items = asArray(theorems.items);
    const filters = state.filters.theorems;
    const tokens = normalizeTokens(filters.q);
    const origins = [...new Set(items.map((item) => item && item.origin).filter((value) => typeof value === "string" && value))];
    const originOptions = [
      { value: "all", label: "全部来源" },
      ...[...new Set(["source", "derived", ...origins])].map((origin) => ({
        value: origin,
        label: theoremOriginLabel(origin),
      })),
    ];

    const filtered = items.filter((item) => {
      if (!item) return false;
      if (filters.origin !== "all" && String(item.origin || "") !== filters.origin) return false;
      const haystack = [
        item.lean_name,
        item.module,
        item.source_path,
        item.statement,
        item.biological_interpretation,
        item.example,
        item.failure_condition,
        item.origin,
        item.proof_source,
        asArray(item.tags).join(" "),
        asArray(item.assumptions).join(" "),
        asArray(item.axioms).join(" "),
        asArray(item.dependencies).join(" "),
      ]
        .filter(Boolean)
        .join(" ");
      return matchesAllTokens(haystack, tokens);
    });
    const visible = filtered.slice(0, state.limits.theorems);
    const policy = textOr(theorems.verification_policy, "");
    const sourceDerivedText = `${formatCount(counts.theoremsSource)} / ${formatCount(counts.theoremsDerived)}`;

    return `
      <div class="view-page">
        ${pageHead("theorems", [
          { label: "已核验", value: formatCount(counts.theoremsVerified) },
          { label: "登记", value: formatCount(counts.theoremsTotal) },
          { label: "源码 / 派生", value: sourceDerivedText },
        ])}
        ${renderAlerts()}
        ${
          policy
            ? `<div class="policy-note">${icon("shieldCheck", 15)}<span><strong>核验策略：</strong>${esc(policy)}</span></div>`
            : ""
        }
        <div class="filter-bar">
          ${filterSearchField("theorems-query", "theorems.q", filters.q, "检索 Lean 名称、模块、陈述、假设、标签或失效条件…")}
          ${filterSelect("theorems-origin", "theorems.origin", filters.origin, "定理来源", originOptions)}
          ${resetFiltersButton("theorems")}
        </div>
        <div class="result-summary">
          <span>匹配 <strong>${esc(formatCount(filtered.length))}</strong> 条 · 快照载入 <strong>${esc(formatCount(items.length))}</strong> 条${counts.theoremsTotal !== null && counts.theoremsTotal > items.length ? ` · 登记总数 ${esc(formatCount(counts.theoremsTotal))}` : ""}</span>
          <span class="result-summary-right">是否核验以每条记录的 kernel_verified 字段为准</span>
        </div>
        ${
          filtered.length
            ? `<div class="card-grid">${visible.map(theoremCardHtml).join("")}</div>${loadMoreHtml("theorems", visible.length, filtered.length)}`
            : items.length === 0
              ? emptyStateHtml({
                  iconName: "bookCheck",
                  title: "定理库暂无条目",
                  description: "当前只读数据源没有返回任何公开定理记录。",
                })
              : emptyStateHtml({
                  iconName: "search",
                  title: "没有匹配的定理",
                  description: "当前关键词或来源筛选下没有结果。可尝试模块名、Lean 名称或重置筛选。",
                  resetScope: "theorems",
                })
        }
      </div>`;
  }

  // ---------------------------------------------------------------------------
  // Candidates view
  // ---------------------------------------------------------------------------

  function trackProofHtml(candidate) {
    const c = asObject(candidate);
    const info = proofInfo(c.proof_status);
    const toneClass =
      info.tone === "conditional"
        ? " is-conditional"
        : info.tone === "pending"
          ? " is-pending"
          : info.tone === "danger"
            ? " is-danger"
            : "";
    return `
      <div class="track-box track-proof${toneClass}">
        <div class="track-head">
          <span class="track-label">${icon("shield", 13)}形式证明</span>
          <span class="track-help">Proof status</span>
        </div>
        <div class="track-value"><span>${esc(info.zh)}</span><span class="status-raw">${esc(info.raw)}</span></div>
        <p class="track-note">${esc(info.note)}</p>
      </div>`;
  }

  function trackEmpiricalHtml(candidate) {
    const c = asObject(candidate);
    const info = empiricalInfo(c.empirical_status);
    const untestedClass = info.tone === "pending" ? " is-untested" : "";
    return `
      <div class="track-box track-empirical${untestedClass}">
        <div class="track-head">
          <span class="track-label">${icon("flask", 13)}经验验证</span>
          <span class="track-help">Empirical status</span>
        </div>
        <div class="track-value"><span>${esc(info.zh)}</span><span class="status-raw">${esc(info.raw)}</span></div>
        <p class="track-note">${esc(info.note)}</p>
      </div>`;
  }

  function dualTrackHtml(candidate) {
    return `
      <div class="dual-track" role="group" aria-label="形式证明与经验验证双轨状态">
        ${trackProofHtml(candidate)}
        <div class="track-divider" aria-hidden="true"><span>≠</span></div>
        ${trackEmpiricalHtml(candidate)}
      </div>`;
  }

  function candidateCardHtml(item) {
    const c = asObject(item);
    const evidence = asArray(c.evidence);
    const bridges = asArray(c.bridges);
    const assumptions = asArray(c.assumptions);
    const theoremLinks = asArray(c.theorem_links);
    const detailText = textOr(c.detail, "");
    const kind = textOr(c.result_kind, "conditional_pattern_instance");
    const kindLabel = kind === "illustrative_formalization" ? "说明性形式化 · 非新发现" : "条件模式实例 · 新颖性未确立";
    return `
      <article class="glass-card candidate-card">
        <div class="card-topline">
          ${candidateReviewBadge(c)}
          <span class="id-chip">${esc(textOr(c.id, "candidate"))}</span>
          ${c.pattern_id ? `<span class="tag">${esc(c.pattern_id)}</span>` : ""}
          <span class="tag">${esc(kindLabel)}</span>
          ${c.lean_theorem ? `<span class="id-chip">${esc(c.lean_theorem)}</span>` : ""}
        </div>
        <h2 class="card-title">${esc(textOr(c.statement, "当前候选没有陈述字段"))}</h2>
        ${dualTrackHtml(c)}
        ${detailText ? `<p class="card-text clamp-3">${esc(detailText)}</p>` : ""}
        <div class="card-meta-row">
          <span>证据 ${evidence.length}</span>
          <span class="dot-sep">桥接 ${bridges.length}</span>
          <span class="dot-sep">定理链接 ${theoremLinks.length}</span>
          <span class="dot-sep">假设 ${assumptions.length}</span>
          ${c.updated_at ? `<span class="dot-sep">更新 ${timeTag(c.updated_at)}</span>` : ""}
        </div>
        <footer class="card-footer">
          <span class="card-footer-note">Proof status 与 Empirical status 独立解释</span>
          <button class="btn btn-secondary btn-sm card-open" type="button" data-action="open-detail" data-type="candidate" data-id="${esc(c.id)}">查看双轨详情 ${icon("arrowRight", 13)}</button>
        </footer>
      </article>`;
  }

  function candidateHaystack(c) {
    return [
      c.id,
      c.pattern_id,
      c.statement,
      c.formal_statement,
      c.proof_status,
      c.empirical_status,
      c.proof_source,
      c.lean_theorem,
      c.detail,
      c.artifact,
      c.failure_condition,
      c.countermodel,
      c.review_status,
      c.review_note,
      c.result_kind,
      asArray(c.evidence).join(" "),
      asArray(c.bridges).join(" "),
      asArray(c.assumptions).join(" "),
      asArray(c.notes).join(" "),
      asArray(c.lean_axioms).join(" "),
    ]
      .filter(Boolean)
      .join(" ");
  }

  function renderCandidatesView() {
    const data = state.data;
    const counts = state.summary.counts;
    const candidates = asObject(data.candidates);
    const items = asArray(candidates.items);
    const filters = state.filters.candidates;
    const tokens = normalizeTokens(filters.q);

    const proofOptions = uniqueFilterOptions(
      items,
      (item) => proofInfo(item.proof_status),
      ["proven", "robust", "conditional", "undetermined", "counterexample", "inconsistent", "pending", "unverified"],
    );
    const empiricalOptions = uniqueFilterOptions(
      items,
      (item) => empiricalInfo(item.empirical_status),
      ["untested", "retrospectively supported", "experimentally supported", "contradicted", "pending", "not-reported"],
    );
    const proofSelectOptions = [{ value: "all", label: "全部形式状态" }, ...proofOptions];
    const empiricalSelectOptions = [{ value: "all", label: "全部经验状态" }, ...empiricalOptions];

    const filtered = items.filter((item) => {
      if (!item) return false;
      if (filters.proof !== "all" && proofInfo(item.proof_status).key !== filters.proof) return false;
      if (filters.empirical !== "all" && empiricalInfo(item.empirical_status).key !== filters.empirical) return false;
      return matchesAllTokens(candidateHaystack(item), tokens);
    });
    const visible = filtered.slice(0, state.limits.candidates);
    const policy = textOr(candidates.policy, "");
    const returned = firstFinite(candidates.returned, items.length);

    return `
      <div class="view-page">
        ${pageHead("candidates", [
          { label: "Approved candidate", value: formatCount(counts.approvedPublic) },
          { label: "公开返回", value: formatCount(returned) },
          { label: "私有保留", value: formatCount(counts.privateHeld) },
        ])}
        ${renderAlerts()}
        <div class="policy-note">
          ${icon("info", 15)}
          <span><strong>公开候选策略：</strong>${esc(
            policy || "候选默认私有；只有来自公开只读 API 且审阅通过的记录才会显示为 Approved candidate。",
          )}</span>
        </div>
        <div class="filter-bar">
          ${filterSearchField("candidates-query", "candidates.q", filters.q, "检索候选 ID、陈述、结构、假设、证据 ID 或审阅备注…")}
          ${filterSelect("candidates-proof", "candidates.proof", filters.proof, "形式证明状态", proofSelectOptions)}
          ${filterSelect("candidates-empirical", "candidates.empirical", filters.empirical, "经验验证状态", empiricalSelectOptions)}
          ${resetFiltersButton("candidates")}
        </div>
        <div class="result-summary">
          <span>匹配 <strong>${esc(formatCount(filtered.length))}</strong> 条 · 公开 API 返回 <strong>${esc(formatCount(items.length))}</strong> 条</span>
          <span class="result-summary-right">${badge("approved", "Approved candidate", "check")}<span>仅用于已公开审阅通过的候选</span></span>
        </div>
        ${
          filtered.length
            ? `<div class="candidate-grid">${visible.map(candidateCardHtml).join("")}</div>${loadMoreHtml("candidates", visible.length, filtered.length)}`
            : items.length === 0
              ? emptyStateHtml({
                  iconName: "sparkles",
                  title: "暂无公开候选",
                  description:
                    "工作区候选默认保持私有；只有经过独立审阅并公开的候选才会出现在只读公开 API 中。",
                })
              : emptyStateHtml({
                  iconName: "search",
                  title: "没有匹配的候选",
                  description: "当前关键词、形式证明状态或经验验证状态下没有公开候选。可分别调整两组状态筛选。",
                  resetScope: "candidates",
                })
        }
      </div>`;
  }

  // ---------------------------------------------------------------------------
  // Evidence view: papers + structured claims
  // ---------------------------------------------------------------------------

  function authorsText(authors, limit = 5) {
    const list = asArray(authors).map((author) => String(author || "").trim()).filter(Boolean);
    if (!list.length) return "作者未提供";
    if (list.length <= limit) return list.join(" · ");
    return `${list.slice(0, limit).join(" · ")} 等 ${list.length} 位作者`;
  }

  function paperLinks(paper) {
    const p = asObject(paper);
    const links = [];
    const pushUnique = (url, label) => {
      const safe = safeUrl(url);
      if (safe && !links.some((item) => item.url === safe)) links.push({ url: safe, label });
    };
    if (p.url) pushUnique(p.url, "原文 / 来源页面");
    if (p.doi) pushUnique(`https://doi.org/${encodeURIComponent(String(p.doi))}`, `DOI · ${p.doi}`);
    if (p.pmid) pushUnique(`https://pubmed.ncbi.nlm.nih.gov/${encodeURIComponent(String(p.pmid))}/`, `PubMed · ${p.pmid}`);
    return links;
  }

  function paperCardHtml(item) {
    const p = asObject(item);
    const cls = asObject(p.classification);
    const links = paperLinks(p);
    const abstract = textOr(p.abstract, "");
    const mechHits = asArray(cls.mechanism_hits);
    const expHits = asArray(cls.experimental_hits);
    const score = numberOrNull(cls.mechanism_score);
    const source = textOr(p.source, "source");
    return `
      <article class="glass-card paper-card">
        <div class="card-topline">
          <span class="id-chip">${esc(source)}</span>
          ${cls.mechanistic_candidate === true ? badge("empirical", "机制候选", "spark") : !("mechanistic_candidate" in cls) ? "" : badge("neutral", "非机制候选", "info")}
          ${cls.review_or_commentary === true ? badge("neutral", "综述 / 评论", "fileText") : ""}
          ${p.publication_date ? `<span class="event-time">${esc(p.publication_date)}</span>` : ""}
          ${p.journal ? `<span class="tag">${esc(p.journal)}</span>` : ""}
          ${p.version !== undefined && p.version !== null ? `<span class="id-chip push">v${esc(p.version)}</span>` : ""}
        </div>
        <h2 class="paper-card-title">${esc(textOr(p.title, "未命名文献"))}</h2>
        <p class="paper-authors">${esc(authorsText(p.authors))}</p>
        ${
          cls.area || mechHits.length || expHits.length || score !== null
            ? `<div class="classification-row">
                ${cls.area ? `<span class="class-chip">方向 · ${esc(cls.area)}</span>` : ""}
                ${score !== null ? `<span class="class-chip is-score">机制评分 ${esc(formatScore(score))}</span>` : ""}
                ${mechHits.slice(0, 3).map((hit) => `<span class="class-chip is-mechanistic">机制 · ${esc(hit)}</span>`).join("")}
                ${mechHits.length > 3 ? `<span class="class-chip">+${mechHits.length - 3} 机制命中</span>` : ""}
                ${expHits.slice(0, 3).map((hit) => `<span class="class-chip">实验 · ${esc(hit)}</span>`).join("")}
                ${expHits.length > 3 ? `<span class="class-chip">+${expHits.length - 3} 实验命中</span>` : ""}
                ${cls.method ? `<span class="class-chip">方法 · ${esc(cls.method)}</span>` : ""}
              </div>`
            : ""
        }
        ${
          abstract
            ? `<details class="paper-details"><summary>展开摘要</summary><p class="paper-abstract">${esc(abstract)}</p></details>`
            : `<p class="paper-authors">当前快照未提供摘要文本。</p>`
        }
        <div class="card-meta-row">
          ${p.pmid ? `<span class="mono">PMID ${esc(p.pmid)}</span>` : ""}
          ${p.doi ? `<span class="${p.pmid ? "dot-sep " : ""}mono">DOI ${esc(p.doi)}</span>` : ""}
          ${p.license ? `<span class="dot-sep">许可 ${esc(p.license)}</span>` : ""}
          ${p.fetched_at ? `<span class="dot-sep">抓取 ${timeTag(p.fetched_at)}</span>` : ""}
        </div>
        <footer class="card-footer">
          <span class="card-footer-note">${links.length ? `${links.length} 个外部来源链接可在详情中打开` : "未提供外部链接"}</span>
          <button class="btn btn-secondary btn-sm card-open" type="button" data-action="open-detail" data-type="paper" data-id="${esc(p.id)}">查看文献详情 ${icon("arrowRight", 13)}</button>
        </footer>
      </article>`;
  }

  function effectDirectionLabel(value) {
    const key = String(value || "").toLowerCase();
    if (key === "increase") return "↑ 增加";
    if (key === "decrease") return "↓ 降低";
    if (key === "no_change") return "→ 无变化";
    if (key === "undetermined") return "？未定";
    return textOr(value, "未提供");
  }

  function claimHaystack(claim) {
    const paper = asObject(claim.paper);
    return [
      claim.claim_id,
      claim.subject,
      claim.relation,
      claim.object,
      claim.species,
      claim.tissue,
      claim.cell_type,
      claim.cell_state,
      claim.disease,
      claim.experimental_model,
      claim.dose,
      claim.time_window,
      claim.measurement,
      claim.intervention,
      claim.comparator,
      claim.outcome,
      claim.evidence_type,
      claim.effect_direction,
      claim.uncertainty,
      claim.review_status,
      claim.source_location,
      claim.doi,
      claim.pmid,
      paper.title,
      asArray(claim.limitations).join(" "),
      asArray(claim.assumptions).join(" "),
    ]
      .filter(Boolean)
      .join(" ");
  }

  function claimCardHtml(item) {
    const c = asObject(item);
    const limitations = asArray(c.limitations).filter(Boolean);
    const contextParts = [
      c.species,
      c.tissue,
      c.cell_type,
      c.cell_state,
      c.disease,
      c.experimental_model,
      c.dose,
      c.time_window,
    ]
      .filter((value) => value !== null && value !== undefined && String(value).trim() !== "")
      .map(String);
    const paper = asObject(c.paper);
    const review = textOr(c.review_status, "unreviewed").toLowerCase();
    return `
      <article class="glass-card claim-card">
        <div class="card-topline">
          ${claimReviewBadge(c.review_status)}
          <span class="id-chip">${esc(textOr(c.claim_id, "claim"))}</span>
          ${c.evidence_type ? `<span class="badge badge-neutral">${esc(c.evidence_type)}</span>` : ""}
          ${c.effect_direction ? `<span class="tag">${esc(effectDirectionLabel(c.effect_direction))}</span>` : ""}
        </div>
        <div class="claim-triple">
          <div class="claim-triple-main">${esc(textOr(c.subject, "—"))}<span class="relation">${esc(textOr(c.relation, "—"))}</span>${esc(textOr(c.object, "—"))}</div>
          ${
            contextParts.length
              ? `<div class="claim-context">${contextParts.slice(0, 5).map((part) => `<span>${esc(part)}</span>`).join("")}${contextParts.length > 5 ? `<span>+${contextParts.length - 5}</span>` : ""}</div>`
              : ""
          }
        </div>
        <p class="claim-measurement"><strong>测量：</strong>${esc(textOr(c.measurement, "当前记录未提供测量字段。"))}</p>
        ${limitations.length ? `<div class="claim-limitations"><strong>局限：</strong>${esc(limitations.slice(0, 2).join("；"))}${limitations.length > 2 ? `；… 另有 ${limitations.length - 2} 项` : ""}</div>` : ""}
        <div class="card-meta-row">
          ${paper.title ? `<span>${esc(truncateEnd(paper.title, 62))}</span>` : ""}
          ${c.source_location ? `<span class="${paper.title ? "dot-sep " : ""}">${esc(truncateEnd(c.source_location, 50))}</span>` : ""}
          ${review === "pending_verification" ? '<span class="dot-sep">来源待核验</span>' : review === "pending_review" ? '<span class="dot-sep">待审核</span>' : ""}
        </div>
        <footer class="card-footer">
          <span class="card-footer-note">经验观察记录 · 不等同于形式定理</span>
          <button class="btn btn-secondary btn-sm card-open" type="button" data-action="open-detail" data-type="claim" data-id="${esc(c.claim_id)}">查看断言详情 ${icon("arrowRight", 13)}</button>
        </footer>
      </article>`;
  }

  function renderEvidencePapersPanel() {
    const data = state.data;
    const counts = state.summary.counts;
    const papers = asObject(data.papers);
    const items = asArray(papers.items);
    const filters = state.filters.evidence;
    const tokens = normalizeTokens(filters.paperQ);
    const areas = [...new Set(items.map((item) => item && asObject(item.classification).area).filter((area) => typeof area === "string" && area))].sort(
      (a, b) => a.localeCompare(b, "zh-CN"),
    );
    const areaOptions = [{ value: "all", label: "全部方向" }, ...areas.map((area) => ({ value: area, label: area }))];

    const filtered = items.filter((item) => {
      if (!item) return false;
      const cls = asObject(item.classification);
      if (filters.paperArea !== "all" && cls.area !== filters.paperArea) return false;
      const haystack = [
        item.title,
        item.abstract,
        asArray(item.authors).join(" "),
        item.journal,
        item.publication_date,
        item.doi,
        item.pmid,
        item.source,
        cls.area,
        cls.method,
        asArray(cls.mechanism_hits).join(" "),
        asArray(cls.experimental_hits).join(" "),
      ]
        .filter(Boolean)
        .join(" ");
      return matchesAllTokens(haystack, tokens);
    });
    const visible = filtered.slice(0, state.limits.papers);
    const total = firstFinite(papers.total, counts.papers, items.length);
    return `
      <div id="evidence-panel" role="tabpanel" aria-labelledby="evidence-tab-papers">
        <div class="filter-bar">
          ${filterSearchField("paper-query", "evidence.paperQ", filters.paperQ, "检索标题、作者、期刊、摘要、机制或实验命中…")}
          ${filterSelect("paper-area", "evidence.paperArea", filters.paperArea, "研究方向", areaOptions)}
          ${resetFiltersButton("evidence")}
        </div>
        <div class="result-summary">
          <span>匹配 <strong>${esc(formatCount(filtered.length))}</strong> 篇 · 快照携带 <strong>${esc(formatCount(items.length))}</strong> 篇 · API 文献计数 <strong>${esc(formatCount(total))}</strong></span>
          <span class="result-summary-right">分类与机制评分来自只读 API 的 classification 字段</span>
        </div>
        ${
          filtered.length
            ? `<div class="card-grid single">${visible.map(paperCardHtml).join("")}</div>${loadMoreHtml("papers", visible.length, filtered.length)}`
            : items.length === 0
              ? emptyStateHtml({
                  iconName: "book",
                  title: "暂无公开文献",
                  description: "当前只读数据源没有返回任何公开文献记录。",
                })
              : emptyStateHtml({
                  iconName: "search",
                  title: "没有匹配的文献",
                  description: "当前关键词或研究方向下没有文献。可尝试作者、疾病名、机制关键词或重置筛选。",
                  resetScope: "evidence",
                })
        }
      </div>`;
  }

  function renderEvidenceClaimsPanel() {
    const data = state.data;
    const claims = asObject(data.claims);
    const items = asArray(claims.items);
    const filters = state.filters.evidence;
    const tokens = normalizeTokens(filters.claimQ);
    const reviews = [...new Set(items.map((item) => item && item.review_status).filter((value) => typeof value === "string" && value))];
    const order = ["reviewed", "pending_review", "pending_verification", "unreviewed", "rejected"];
    const reviewValues = [...new Set([...order.filter((key) => reviews.includes(key)), ...reviews])];
    const reviewLabels = {
      reviewed: "Reviewed · 已审核",
      pending_review: "Pending review · 待审核",
      pending_verification: "Pending verification · 待核验",
      unreviewed: "Unreviewed · 未审核",
      rejected: "Rejected · 已拒绝",
    };
    const reviewOptions = [
      { value: "all", label: "全部审核状态" },
      ...reviewValues.map((value) => ({ value, label: reviewLabels[value] || value })),
    ];

    const filtered = items.filter((item) => {
      if (!item) return false;
      if (filters.claimReview !== "all" && String(item.review_status || "") !== filters.claimReview) return false;
      return matchesAllTokens(claimHaystack(item), tokens);
    });
    const visible = filtered.slice(0, state.limits.claims);
    const total = firstFinite(claims.count, items.length);
    return `
      <div id="evidence-panel" role="tabpanel" aria-labelledby="evidence-tab-claims">
        <div class="filter-bar">
          ${filterSearchField("claim-query", "evidence.claimQ", filters.claimQ, "检索主体、关系、对象、物种、测量、局限或来源…")}
          ${filterSelect("claim-review", "evidence.claimReview", filters.claimReview, "经验断言审核状态", reviewOptions)}
          ${resetFiltersButton("evidence")}
        </div>
        <div class="result-summary">
          <span>匹配 <strong>${esc(formatCount(filtered.length))}</strong> 条 · 公开返回 <strong>${esc(formatCount(items.length))}</strong> 条 · API 计数 <strong>${esc(formatCount(total))}</strong></span>
          <span class="result-summary-right">经验断言是观察记录，不等同于公理或定理</span>
        </div>
        ${
          filtered.length
            ? `<div class="card-grid">${visible.map(claimCardHtml).join("")}</div>${loadMoreHtml("claims", visible.length, filtered.length)}`
            : items.length === 0
              ? emptyStateHtml({
                  iconName: "flask",
                  title: "暂无公开经验断言",
                  description: "公开只读 API 当前没有返回审核可见或公开整理的结构化断言。",
                })
              : emptyStateHtml({
                  iconName: "search",
                  title: "没有匹配的经验断言",
                  description: "当前关键词或审核状态下没有结果。可尝试物种、测量指标或切换审核状态。",
                  resetScope: "evidence",
                })
        }
      </div>`;
  }

  function renderEvidenceView() {
    const data = state.data;
    const counts = state.summary.counts;
    const papers = asObject(data.papers);
    const claims = asObject(data.claims);
    const paperItems = asArray(papers.items);
    const claimItems = asArray(claims.items);
    const tab = state.filters.evidence.tab === "claims" ? "claims" : "papers";
    const reviewedClaimCount = claimItems.filter((item) => item && String(item.review_status || "").toLowerCase() === "reviewed").length;
    const paperTotal = firstFinite(papers.total, counts.papers, paperItems.length);
    const claimTotal = firstFinite(claims.count, claimItems.length);

    return `
      <div class="view-page">
        ${pageHead("evidence", [
          { label: "文献计数", value: formatCount(paperTotal) },
          { label: "公开断言", value: formatCount(claimTotal) },
          { label: "已审核（载入）", value: formatCount(reviewedClaimCount) },
        ])}
        ${renderAlerts()}
        <div class="evidence-tabs-row">
          <div class="segmented" role="tablist" aria-label="文献证据类型">
            <button class="seg-btn${tab === "papers" ? " is-active" : ""}" type="button" role="tab" id="evidence-tab-papers" aria-selected="${tab === "papers" ? "true" : "false"}" aria-controls="evidence-panel" data-action="evidence-tab" data-tab="papers">
              ${icon("book", 15)}文献记录 <span class="seg-count">${esc(formatCount(paperItems.length))}</span>
            </button>
            <button class="seg-btn${tab === "claims" ? " is-active" : ""}" type="button" role="tab" id="evidence-tab-claims" aria-selected="${tab === "claims" ? "true" : "false"}" aria-controls="evidence-panel" data-action="evidence-tab" data-tab="claims">
              ${icon("flask", 15)}经验断言 <span class="seg-count">${esc(formatCount(claimItems.length))}</span>
            </button>
          </div>
          <span class="evidence-tabs-note">两项内容均来自同一只读数据源</span>
        </div>
        ${tab === "papers" ? renderEvidencePapersPanel() : renderEvidenceClaimsPanel()}
      </div>`;
  }

  // ---------------------------------------------------------------------------
  // Activity view
  // ---------------------------------------------------------------------------

  function eventHaystack(event) {
    return [event.id, event.ts, event.kind, event.message, prettyJson(event.data)].filter(Boolean).join(" ");
  }

  function activityItemHtml(item) {
    const event = asObject(item);
    const kind = textOr(event.kind, "event");
    const data = event.data;
    const hasData =
      data !== null &&
      data !== undefined &&
      !(typeof data === "object" && !Array.isArray(data) && Object.keys(data).length === 0);
    return `
      <article class="log-item">
        <div class="log-rail" aria-hidden="true"><span class="log-dot ${eventKindClass(kind)}"></span></div>
        <div class="log-card">
          <div class="log-head">
            <span class="event-kind">${esc(kind)}</span>
            ${event.id !== null && event.id !== undefined ? `<span class="log-id">#${esc(event.id)}</span>` : ""}
            ${timeTag(event.ts, { className: "log-time", seconds: true })}
          </div>
          <p class="log-message">${esc(textOr(event.message, "事件没有消息字段"))}</p>
          ${
            hasData
              ? `<details class="log-data"><summary>查看事件数据</summary><pre class="json-pre">${esc(prettyJson(data))}</pre></details>`
              : ""
          }
        </div>
      </article>`;
  }

  function renderAuthorityView() {
    const authority = asObject(state.data.authority);
    const summary = asObject(authority.summary);
    const items = asArray(authority.items);
    const filters = state.filters.authority;
    const tokens = normalizeTokens(filters.q);
    const sources = [...new Set(items.map((item) => item && item.source).filter(Boolean))];
    const types = [...new Set(items.map((item) => item && item.record_type).filter(Boolean))];
    const sourceOptions = [{ value: "all", label: "全部数据库" }, ...sources.map((value) => ({ value, label: value }))];
    const typeOptions = [{ value: "all", label: "全部记录类型" }, ...types.map((value) => ({ value, label: value }))];
    const filtered = items.filter((item) => {
      if (!item) return false;
      if (filters.source !== "all" && item.source !== filters.source) return false;
      if (filters.type !== "all" && item.record_type !== filters.type) return false;
      const n = asObject(item.normalized);
      return matchesAllTokens([item.name, item.id, item.source_record_id, item.source_version, item.evidence_type, item.license_name, item.species, asArray(item.original_literature).join(" "), JSON.stringify(n)].filter(Boolean).join(" "), tokens);
    });
    const visible = filtered.slice(0, state.limits.authority);
    const sourceCounts = asObject(summary.by_source);
    const imports = asArray(authority.imports);
    const cards = visible.map((item) => {
      const n = asObject(item.normalized);
      const detail = textOr(n.summation || n.sentence || n.definition || n.effect || "", "");
      const extra = item.record_type === "reaction" && n.equation ? n.equation : item.record_type === "causal_model" ? `${asArray(n.activities).length} activities · ${asArray(n.causal_edges).length} causal edges` : "";
      const refs = asArray(item.original_literature);
      return `<article class="glass-card paper-card">
        <div class="card-topline"><span class="id-chip">${esc(item.source)}</span><span class="tag">${esc(item.record_type)}</span>${item.species ? `<span class="tag">${esc(item.species)}</span>` : ""}<span class="id-chip push">v${esc(item.source_version)}</span></div>
        <h2 class="paper-card-title">${esc(textOr(item.name, item.source_record_id))}</h2>
        <div class="card-meta-row"><span class="mono">${esc(item.id)}</span><span class="dot-sep">${esc(item.evidence_type)}</span><span class="dot-sep">许可 ${esc(item.license_name)}</span></div>
        ${extra ? `<p class="card-text"><strong>${esc(extra)}</strong></p>` : ""}
        ${detail ? `<p class="card-text clamp-3">${esc(detail)}</p>` : ""}
        <div class="card-meta-row">${refs.length ? `<span>${esc(refs.join(" · "))}</span>` : `<span>该原始记录未提供直接文献标识</span>`}<span class="dot-sep">检索 ${esc(item.retrieved_at)}</span></div>
        <footer class="card-footer"><a class="btn btn-secondary btn-sm" href="${esc(item.source_url)}" target="_blank" rel="noopener noreferrer">打开原始数据库记录 ${icon("arrowRight", 13)}</a><a class="card-footer-note" href="${esc(item.license_url)}" target="_blank" rel="noopener noreferrer">许可原文</a></footer>
      </article>`;
    }).join("");
    return `<section class="view view--authority">
      ${pageHead("authority", [
        { label: "外部策展记录", value: formatCount(summary.total) },
        { label: "已登记来源", value: formatCount(sources.length) },
        { label: "外部记录不等同新发现", value: "0 计入" },
      ])}
      <div class="panel"><p class="panel-lead"><strong>来源边界：</strong>这些是外部权威数据库的策展知识，不是 BioLib 自主发现。每条保留原始记录 ID、数据库版本、证据类型、原始文献（如由数据库提供）、许可与直达链接。当前展示 bootstrap 的真实记录子集；未公开原始批量载荷。</p>
        <div class="card-meta-row">${sources.map((s) => `<span class="class-chip">${esc(s)} · ${esc(sourceCounts[s] || 0)} 条</span>`).join("")}${imports.slice(0,4).map((x) => `<span class="tag">${esc(x.source)} v${esc(x.version)} ${esc(x.status)}</span>`).join("")}</div></div>
      <div class="filter-bar">
        ${filterSearchField("authority-query", "authority.q", filters.q, "检索原始 ID、名称、版本、证据或许可…")}
        ${filterSelect("authority-source", "authority.source", filters.source, "数据库", sourceOptions)}
        ${filterSelect("authority-type", "authority.type", filters.type, "记录类型", typeOptions)}
        ${resetFiltersButton("authority")}
      </div>
      <div class="result-summary"><span>匹配 <strong>${esc(formatCount(filtered.length))}</strong> 条 · 快照携带 <strong>${esc(formatCount(items.length))}</strong> 条</span><span class="result-summary-right">来源、版本和许可以只读 API 返回值为准</span></div>
      ${filtered.length ? `<div class="card-grid single">${cards}</div>${loadMoreHtml("authority", visible.length, filtered.length)}` : emptyStateHtml({ iconName: "search", title: "没有匹配的权威记录", description: "当前关键词、数据库或记录类型下没有外部策展记录。", resetScope: "authority" })}
    </section>`;
  }

  function renderActivityView() {
    const data = state.data;
    const counts = state.summary.counts;
    const activity = asObject(data.activity);
    const items = asArray(activity.items);
    const filters = state.filters.activity;
    const tokens = normalizeTokens(filters.q);
    const kinds = [...new Set(items.map((item) => item && item.kind).filter((kind) => typeof kind === "string" && kind))];
    const kindOptions = [
      { value: "all", label: "全部事件类型" },
      ...kinds.map((kind) => ({ value: kind, label: kind })),
    ];
    const filtered = items.filter((item) => {
      if (!item) return false;
      if (filters.kind !== "all" && String(item.kind || "") !== filters.kind) return false;
      return matchesAllTokens(eventHaystack(item), tokens);
    });
    const visible = filtered.slice(0, state.limits.activity);

    return `
      <div class="view-page">
        ${pageHead("activity", [
          { label: "事件总数", value: formatCount(counts.events) },
          { label: "快照返回", value: formatCount(items.length) },
          { label: "事件类型", value: formatCount(kinds.length) },
        ])}
        ${renderAlerts()}
        <div class="policy-note">
          ${icon("terminal", 15)}
          <span>日志按只读 API 返回顺序展示；时间按浏览器本地时区换算，原始 ISO 时间保留在时间元素的 title 中。事件数据默认折叠。</span>
        </div>
        <div class="filter-bar">
          ${filterSearchField("activity-query", "activity.q", filters.q, "检索事件类型、消息或 JSON 数据载荷…")}
          ${filterSelect("activity-kind", "activity.kind", filters.kind, "事件类型", kindOptions)}
          ${resetFiltersButton("activity")}
        </div>
        <div class="result-summary">
          <span>匹配 <strong>${esc(formatCount(filtered.length))}</strong> 条 · 快照返回 <strong>${esc(formatCount(items.length))}</strong> 条</span>
          <span class="result-summary-right">只读事件视图 · 不提供写入或重放操作</span>
        </div>
        ${
          filtered.length
            ? `<div class="panel"><div class="log-list">${visible.map(activityItemHtml).join("")}</div></div>${loadMoreHtml("activity", visible.length, filtered.length)}`
            : items.length === 0
              ? emptyStateHtml({
                  iconName: "terminal",
                  title: "暂无公开活动事件",
                  description: "当前只读数据源没有返回任何公开活动记录。",
                })
              : emptyStateHtml({
                  iconName: "search",
                  title: "没有匹配的日志事件",
                  description: "当前关键词或事件类型下没有结果。可尝试事件 kind、candidate、theorem 或重置筛选。",
                  resetScope: "activity",
                })
        }
      </div>`;
  }

  // ---------------------------------------------------------------------------
  // Dependency graph: accessible cards + supplemental interactive SVG
  // ---------------------------------------------------------------------------

  const SVG_NS = "http://www.w3.org/2000/svg";

  function svgEl(tag, attrs = {}) {
    const el = document.createElementNS(SVG_NS, tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined) continue;
      el.setAttribute(key, String(value));
    }
    return el;
  }

  function getGraphModel() {
    const graph = asObject(state.data && state.data.graph);
    const nodes = asArray(graph.nodes)
      .filter((node) => node && node.id !== null && node.id !== undefined)
      .map((node) => ({
        ...node,
        id: String(node.id),
        type: String(node.type || "unknown").toLowerCase(),
      }));
    const ids = new Set(nodes.map((node) => node.id));
    const edges = asArray(graph.edges)
      .filter((edge) => edge && ids.has(String(edge.source)) && ids.has(String(edge.target)))
      .map((edge) => ({
        ...edge,
        source: String(edge.source),
        target: String(edge.target),
        relation: String(edge.relation || ""),
      }));
    const nodeById = new Map(nodes.map((node) => [node.id, node]));
    const degrees = new Map(nodes.map((node) => [node.id, 0]));
    edges.forEach((edge) => {
      degrees.set(edge.source, (degrees.get(edge.source) || 0) + 1);
      degrees.set(edge.target, (degrees.get(edge.target) || 0) + 1);
    });
    return { nodes, edges, nodeById, degrees };
  }

  function filterGraphModel(model) {
    const filters = state.filters.graph;
    const tokens = normalizeTokens(filters.q);
    const nodes = model.nodes.filter((node) => {
      if (filters.type !== "all" && node.type !== filters.type) return false;
      return matchesAllTokens(
        [
          node.id,
          node.type,
          nodeTypeLabel(node.type),
          node.label,
          node.lean_name,
          node.claim_id,
          node.status,
          node.empirical_status,
          node.review_status,
          node.origin,
          node.pattern,
        ]
          .filter(Boolean)
          .join(" "),
        tokens,
      );
    });
    const ids = new Set(nodes.map((node) => node.id));
    const edges = model.edges.filter((edge) => ids.has(edge.source) && ids.has(edge.target));
    return { nodes, edges };
  }

  function nodeTypeLabel(type) {
    if (type === "theorem") return "定理";
    if (type === "candidate") return "候选";
    if (type === "claim") return "经验断言";
    return textOr(type, "节点");
  }

  function nodeTypeEnglish(type) {
    if (type === "theorem") return "THEOREM · 定理";
    if (type === "candidate") return "CANDIDATE · 候选";
    if (type === "claim") return "CLAIM · 断言";
    return String(type || "NODE").toUpperCase();
  }

  function nodeTypeRank(type) {
    if (type === "theorem") return 0;
    if (type === "candidate") return 1;
    if (type === "claim") return 2;
    return 3;
  }

  function stripNodePrefix(id, type) {
    const stringId = String(id || "");
    const prefix = `${type}:`;
    return stringId.startsWith(prefix) ? stringId.slice(prefix.length) : stringId;
  }

  function graphNodeDetailIds(node) {
    const n = asObject(node);
    if (n.type === "theorem") {
      return { type: "theorem", id: String(n.lean_name || stripNodePrefix(n.id, "theorem")) };
    }
    if (n.type === "candidate") {
      return { type: "candidate", id: String(n.candidate_id || stripNodePrefix(n.id, "candidate")) };
    }
    if (n.type === "claim") {
      return { type: "claim", id: String(n.claim_id || stripNodePrefix(n.id, "claim")) };
    }
    return { type: "", id: "" };
  }

  function recordForGraphNode(node) {
    const key = graphNodeDetailIds(node);
    return key.type ? findRecord(key.type, key.id) : null;
  }

  function graphNodeLabel(node) {
    return textOr(node.label, node.lean_name || node.claim_id || node.id);
  }

  function graphNodeBadges(node) {
    const record = recordForGraphNode(node);
    if (node.type === "theorem") {
      const verified = typeof node.verified === "boolean" ? node.verified : record ? record.kernel_verified === true : false;
      return [
        verified
          ? badge("proof", "Kernel verified", "shieldCheck")
          : badge("pending", "Unverified · 未核验", "clock"),
        node.origin ? badge("neutral", theoremOriginLabel(node.origin)) : "",
      ].join("");
    }
    if (node.type === "candidate") {
      const source = record || node;
      return [
        proofBadge(source.proof_status || node.status),
        empiricalBadge(source.empirical_status || node.empirical_status),
        record && isApprovedCandidate(record) ? candidateReviewBadge(record) : "",
      ].join("");
    }
    if (node.type === "claim") {
      const source = record || node;
      return claimReviewBadge(source.review_status);
    }
    return badge("neutral", textOr(node.type, "node"), "info");
  }

  function graphRelationsFor(nodeId, edges, nodeById) {
    const outgoing = [];
    const incoming = [];
    edges.forEach((edge) => {
      if (edge.source === nodeId && nodeById.has(edge.target)) {
        outgoing.push({ edge, other: nodeById.get(edge.target), direction: "out" });
      }
      if (edge.target === nodeId && nodeById.has(edge.source)) {
        incoming.push({ edge, other: nodeById.get(edge.source), direction: "in" });
      }
    });
    return { outgoing, incoming };
  }

  function graphNeighborId(relation) {
    return relation && relation.other ? relation.other.id : "";
  }

  function graphRelationButtonHtml(relation) {
    const other = relation.other;
    const relationText = textOr(relation.edge.relation, "related");
    const arrow = relation.direction === "out" ? "→" : "←";
    return `
      <button class="relation-chip" type="button" data-action="select-graph-node" data-node-id="${esc(other.id)}" data-source="inspector" title="${esc(`${relationLabel(relationText)} · ${graphNodeLabel(other)}`)}">
        <span class="relation-chip-dir" aria-hidden="true">${arrow}</span>
        <span class="relation-chip-rel">${esc(relationLabel(relationText))}</span>
        <span class="relation-chip-name">${esc(graphNodeLabel(other))}</span>
      </button>`;
  }

  function ensureGraphSelection(visibleNodes, model) {
    // Keep the graph at full contrast on first load. A selection is created by
    // clicking/focusing a node or arriving from a detail modal's locate action.
    if (state.graphSelected && !visibleNodes.some((node) => node.id === state.graphSelected)) {
      state.graphSelected = null;
    }
  }

  function graphSummaryHtml(model) {
    const countType = (type) => model.nodes.filter((node) => node.type === type).length;
    const cards = [
      { type: "theorem", label: "定理节点", value: countType("theorem"), iconName: "bookCheck" },
      { type: "candidate", label: "候选节点", value: countType("candidate"), iconName: "sparkles" },
      { type: "claim", label: "经验断言节点", value: countType("claim"), iconName: "flask" },
      { type: "edge", label: "有向关系", value: model.edges.length, iconName: "network" },
    ];
    return `<div class="graph-summary">${cards
      .map(
        (card) => `
          <div class="graph-summary-card type-${card.type}">
            <span class="graph-summary-icon" aria-hidden="true">${icon(card.iconName, 16)}</span>
            <div class="graph-summary-copy"><span>${esc(card.label)}</span><strong>${esc(formatCount(card.value))}</strong></div>
          </div>`,
      )
      .join("")}</div>`;
  }

  function graphInspectorHtml(model, visibleById, visibleEdges) {
    const node = state.graphSelected ? visibleById.get(state.graphSelected) : null;
    if (!node) {
      return `
        <aside class="graph-inspector" aria-label="节点检查器">
          <div class="inspector-empty">
            <span class="eyebrow">NODE INSPECTOR</span>
            <strong>选择一个节点</strong>
            <span>点击左侧 SVG 节点或下方依赖卡片的标题，即可高亮直接关系，并在此查看形式状态、经验状态与条目入口。</span>
            <div class="inspector-tips">
              <span>当前显示 <b>${esc(formatCount(visibleById.size))}</b> 个节点</span>
              <span>Tab 聚焦 · Enter / Space 选中</span>
              <span>完整关系始终保留在下方依赖卡片中</span>
            </div>
          </div>
        </aside>`;
    }
    const detailIds = graphNodeDetailIds(node);
    const record = recordForGraphNode(node);
    const relations = graphRelationsFor(node.id, visibleEdges, visibleById);
    const type = node.type;
    const subParts = [node.id];
    if (node.pattern) subParts.push(`pattern ${node.pattern}`);
    if (node.lean_name) subParts.push(`Lean ${node.lean_name}`);
    if (node.claim_id) subParts.push(`claim ${node.claim_id}`);
    return `
      <aside class="graph-inspector type-${esc(type)}" aria-label="选中节点详情">
        <span class="inspector-type">${icon(type === "theorem" ? "bookCheck" : type === "candidate" ? "sparkles" : "flask", 12)}${esc(nodeTypeLabel(type))}节点</span>
        <h3 class="inspector-title">${esc(graphNodeLabel(node))}</h3>
        <p class="inspector-sub mono">${esc(subParts.join(" · "))}</p>
        <div class="inspector-statuses">${graphNodeBadges(node)}</div>
        ${
          relations.outgoing.length
            ? `<div class="inspector-section"><h4>指向 · ${relations.outgoing.length}</h4><div class="relation-list">${relations.outgoing.map(graphRelationButtonHtml).join("")}</div></div>`
            : ""
        }
        ${
          relations.incoming.length
            ? `<div class="inspector-section"><h4>被指向 · ${relations.incoming.length}</h4><div class="relation-list">${relations.incoming.map(graphRelationButtonHtml).join("")}</div></div>`
            : ""
        }
        ${
          !relations.outgoing.length && !relations.incoming.length
            ? `<div class="inspector-section"><h4>直接关系</h4><span class="dep-card-empty">当前筛选范围内暂无直接关系。</span></div>`
            : ""
        }
        <div class="inspector-actions">
          ${
            record && detailIds.type
              ? `<button class="btn btn-primary btn-sm" type="button" data-action="open-detail" data-type="${esc(detailIds.type)}" data-id="${esc(detailIds.id)}">查看条目详情 ${icon("arrowRight", 13)}</button>`
              : `<span class="dep-card-empty">该节点暂无可打开的条目详情。</span>`
          }
        </div>
        <p class="detail-footnote">关系列表与 SVG 均采用当前筛选范围内的节点与边。</p>
      </aside>`;
  }

  function graphCardHtml(node, model, visibleById, visibleEdges) {
    const relations = graphRelationsFor(node.id, visibleEdges, visibleById);
    const legendLabel = nodeTypeLabel(node.type);
    const relationPills = (list) =>
      list
        .slice(0, 4)
        .map(
          (relation) =>
            `<button class="rel-pill" type="button" data-action="select-graph-node" data-node-id="${esc(graphNeighborId(relation))}" data-source="card" title="选择相关节点：${esc(graphNodeLabel(relation.other))}"><b>${esc(relationLabel(relation.edge.relation))}</b>${esc(truncateEnd(graphNodeLabel(relation.other), 28))}</button>`,
        )
        .join("") +
      (list.length > 4 ? `<span class="rel-pill" aria-label="另有 ${list.length - 4} 条关系"><b>+${list.length - 4}</b>在检查器中查看</span>` : "");
    const outHtml = relations.outgoing.length
      ? `<div class="dep-rel-group"><span class="dep-rel-label">指向</span>${relationPills(relations.outgoing)}</div>`
      : "";
    const inHtml = relations.incoming.length
      ? `<div class="dep-rel-group"><span class="dep-rel-label">被指向</span>${relationPills(relations.incoming)}</div>`
      : "";
    return `
      <article class="dep-card${state.graphSelected === node.id ? " is-selected" : ""}" data-graph-card="${esc(node.id)}">
        <div class="dep-card-top">
          ${badge("neutral", legendLabel, node.type === "theorem" ? "bookCheck" : node.type === "candidate" ? "sparkles" : "flask")}
          <span class="id-chip">${esc(truncateMiddle(node.id, 34))}</span>
          <span class="id-chip push" title="直接关系数">↔ ${esc(formatCount(model.degrees.get(node.id) || 0))}</span>
        </div>
        <button class="dep-card-title" type="button" data-action="select-graph-node" data-node-id="${esc(node.id)}" data-source="card">${esc(graphNodeLabel(node))}</button>
        <div class="inspector-statuses">${graphNodeBadges(node)}</div>
        <div class="dep-card-relations">
          ${outHtml}${inHtml}
          ${!outHtml && !inHtml ? '<span class="dep-card-empty">当前筛选范围内暂无连接。</span>' : ""}
        </div>
      </article>`;
  }

  function graphSvgPositions(visibleNodes, model, selectedId) {
    const types = ["theorem", "candidate", "claim"];
    const columnX = { theorem: 150, candidate: 470, claim: 790 };
    const boxWidth = 250;
    const boxHeight = 58;
    const rowHeight = 74;
    const startY = 100;
    const shownByType = {};
    types.forEach((type) => {
      const list = visibleNodes
        .filter((node) => node.type === type)
        .sort((a, b) => {
          const degreeDiff = (model.degrees.get(b.id) || 0) - (model.degrees.get(a.id) || 0);
          if (degreeDiff !== 0) return degreeDiff;
          return graphNodeLabel(a).localeCompare(graphNodeLabel(b), "zh-CN");
        });
      let shown = list.slice(0, MAX_SVG_PER_TYPE);
      if (selectedId && list.length > MAX_SVG_PER_TYPE && !shown.some((node) => node.id === selectedId)) {
        const selectedNode = list.find((node) => node.id === selectedId);
        if (selectedNode) shown = [...shown.slice(0, MAX_SVG_PER_TYPE - 1), selectedNode];
      }
      shownByType[type] = shown;
    });
    const maxRows = Math.max(1, ...types.map((type) => shownByType[type].length));
    const positions = new Map();
    types.forEach((type) => {
      shownByType[type].forEach((node, index) => {
        positions.set(node.id, {
          node,
          x: columnX[type],
          y: startY + index * rowHeight,
          w: boxWidth,
          h: boxHeight,
          type,
        });
      });
    });
    return { positions, shownByType, maxRows, boxWidth, boxHeight };
  }

  function buildGraphSvg(visibleNodes, visibleEdges, model, selectedId) {
    const width = 960;
    const layout = graphSvgPositions(visibleNodes, model, selectedId);
    const height = Math.max(286, 100 + (layout.maxRows - 1) * 74 + 29 + 28);
    const svg = svgEl("svg", {
      class: "graph-svg",
      viewBox: `0 0 ${width} ${height}`,
      role: "group",
      "aria-label": `依赖关系概览：显示 ${layout.positions.size} 个节点；可聚焦节点并按 Enter 选择，下方依赖卡片列出全部匹配节点与关系。`,
      preserveAspectRatio: "xMidYMin meet",
    });

    const defs = svgEl("defs");
    const marker = svgEl("marker", {
      id: "graphArrow",
      viewBox: "0 0 10 10",
      refX: 8.4,
      refY: 5,
      markerWidth: 6,
      markerHeight: 6,
      orient: "auto-start-reverse",
    });
    marker.appendChild(svgEl("path", { d: "M1 1 L8.8 5 L1 9", class: "edge-arrow" }));
    defs.appendChild(marker);
    svg.appendChild(defs);

    const types = ["theorem", "candidate", "claim"];
    const totalByType = {
      theorem: visibleNodes.filter((node) => node.type === "theorem").length,
      candidate: visibleNodes.filter((node) => node.type === "candidate").length,
      claim: visibleNodes.filter((node) => node.type === "claim").length,
    };
    const dotColors = { theorem: "#2c5fe0", candidate: "#0e9a9a", claim: "#c38a37" };
    types.forEach((type) => {
      const total = totalByType[type];
      const shownCount = layout.shownByType[type].length;
      const label =
        shownCount < total
          ? `${nodeTypeLabel(type)} · 显示 ${shownCount} / ${total}`
          : `${nodeTypeLabel(type)} · ${total}`;
      const cx = type === "theorem" ? 150 : type === "candidate" ? 470 : 790;
      const captionWidth = Array.from(label).reduce(
        (sum, ch) => sum + (ch.codePointAt(0) > 0x2e80 ? 11.5 : 6.2),
        0,
      );
      const caption = svgEl("text", { x: cx, y: 34, class: "column-caption" });
      caption.textContent = label;
      svg.appendChild(caption);
      const dot = svgEl("circle", {
        cx: cx - captionWidth / 2 - 11,
        cy: 30.5,
        r: 3.5,
        fill: dotColors[type],
      });
      svg.appendChild(dot);
    });

    const edgeLayer = svgEl("g", { class: "graph-edge-layer", "aria-hidden": "true" });
    const nodeLayer = svgEl("g", { class: "graph-node-layer" });
    svg.appendChild(edgeLayer);
    svg.appendChild(nodeLayer);

    visibleEdges.forEach((edge) => {
      const sourcePos = layout.positions.get(edge.source);
      const targetPos = layout.positions.get(edge.target);
      if (!sourcePos || !targetPos) return;
      let pathData;
      if (Math.abs(sourcePos.x - targetPos.x) < 10) {
        const sx = sourcePos.x + sourcePos.w / 2 + 1;
        const ex = targetPos.x + targetPos.w / 2 + 7;
        const bulge = sourcePos.x + sourcePos.w / 2 + 34;
        pathData = `M ${sx} ${sourcePos.y} C ${bulge} ${sourcePos.y}, ${bulge} ${targetPos.y}, ${ex} ${targetPos.y}`;
      } else {
        const movingRight = targetPos.x > sourcePos.x;
        const sx = movingRight ? sourcePos.x + sourcePos.w / 2 + 2 : sourcePos.x - sourcePos.w / 2 - 2;
        const ex = movingRight ? targetPos.x - targetPos.w / 2 - 7 : targetPos.x + targetPos.w / 2 + 7;
        const midX = (sx + ex) / 2;
        pathData = `M ${sx} ${sourcePos.y} C ${midX} ${sourcePos.y}, ${midX} ${targetPos.y}, ${ex} ${targetPos.y}`;
      }
      const relationClass = safeToken(edge.relation) || "related";
      const path = svgEl("path", {
        d: pathData,
        class: `edge-line relation-${relationClass}`,
        "marker-end": "url(#graphArrow)",
        "data-source": edge.source,
        "data-target": edge.target,
      });
      const title = svgEl("title");
      title.textContent = `${graphNodeLabel(sourcePos.node)} → ${graphNodeLabel(targetPos.node)} · ${relationLabel(edge.relation)}`;
      path.appendChild(title);
      edgeLayer.appendChild(path);
    });

    layout.positions.forEach((pos) => {
      const node = pos.node;
      const group = svgEl("g", {
        class: `graph-node type-${safeToken(node.type)}`,
        transform: `translate(${pos.x - pos.w / 2}, ${pos.y - pos.h / 2})`,
        tabindex: "0",
        role: "button",
        focusable: "true",
        "aria-label": `${nodeTypeLabel(node.type)}：${graphNodeLabel(node)}。直接关系 ${model.degrees.get(node.id) || 0} 条。按 Enter 或空格选中。`,
        "data-node-id": node.id,
        "data-action": "select-graph-node",
        "data-source": "svg",
      });
      const title = svgEl("title");
      title.textContent = graphNodeLabel(node);
      group.appendChild(title);
      group.appendChild(svgEl("rect", { class: "node-shell", x: 0, y: 0, width: pos.w, height: pos.h, rx: 13 }));
      group.appendChild(svgEl("rect", { class: "node-accent", x: 0, y: 10, width: 4, height: pos.h - 20, rx: 2 }));
      const typeText = svgEl("text", { x: 14, y: 18, class: "node-type" });
      typeText.textContent = nodeTypeEnglish(node.type);
      group.appendChild(typeText);
      const degreeText = svgEl("text", { x: pos.w - 11, y: 18, class: "node-count" });
      degreeText.textContent = `↔ ${model.degrees.get(node.id) || 0}`;
      group.appendChild(degreeText);
      const labelText = svgEl("text", { x: 14, y: 40, class: "node-label" });
      labelText.textContent = truncateForNode(graphNodeLabel(node), 30);
      group.appendChild(labelText);
      nodeLayer.appendChild(group);
    });

    // Dim unrelated nodes and emphasize selected edges once, after all nodes exist.
    const related = new Set();
    if (selectedId) {
      related.add(selectedId);
      visibleEdges.forEach((edge) => {
        if (edge.source === selectedId) related.add(edge.target);
        if (edge.target === selectedId) related.add(edge.source);
      });
    }
    qsa(".graph-node", nodeLayer).forEach((group) => {
      const id = group.dataset.nodeId;
      group.classList.toggle("is-selected", Boolean(selectedId) && id === selectedId);
      group.classList.toggle("is-related", Boolean(selectedId) && id !== selectedId && related.has(id));
      group.classList.toggle("is-dimmed", Boolean(selectedId) && !related.has(id));
    });
    qsa(".edge-line", edgeLayer).forEach((path) => {
      const active = Boolean(selectedId) && (path.dataset.source === selectedId || path.dataset.target === selectedId);
      path.classList.toggle("is-active", active);
      path.classList.toggle("is-dimmed", Boolean(selectedId) && !active);
    });
    return svg;
  }

  function mountGraphSvg() {
    const host = byId("graph-svg-host");
    if (!host || !state.data) return;
    const model = getGraphModel();
    const filtered = filterGraphModel(model);
    if (!filtered.nodes.length) return;
    ensureGraphSelection(filtered.nodes, model);
    // SVG only receives nodes of the three documented column types.
    const svgNodes = filtered.nodes.filter((node) => ["theorem", "candidate", "claim"].includes(node.type));
    const svgIds = new Set(svgNodes.map((node) => node.id));
    const svgEdges = filtered.edges.filter((edge) => svgIds.has(edge.source) && svgIds.has(edge.target));
    const svg = buildGraphSvg(svgNodes, svgEdges, model, state.graphSelected);
    host.replaceChildren(svg);
  }

  function renderGraphView() {
    const model = getGraphModel();
    const filtered = filterGraphModel(model);
    ensureGraphSelection(filtered.nodes, model);
    const filteredIds = new Set(filtered.nodes.map((node) => node.id));
    const visibleById = new Map(filtered.nodes.map((node) => [node.id, node]));
    const visibleEdges = filtered.edges.filter((edge) => filteredIds.has(edge.source) && filteredIds.has(edge.target));
    const filters = state.filters.graph;
    const typeOptions = [
      { value: "all", label: "全部节点类型" },
      { value: "theorem", label: "定理" },
      { value: "candidate", label: "候选" },
      { value: "claim", label: "经验断言" },
    ];
    const sortedNodes = [...filtered.nodes].sort((a, b) => {
      const typeDiff = nodeTypeRank(a.type) - nodeTypeRank(b.type);
      if (typeDiff !== 0) return typeDiff;
      const degreeDiff = (model.degrees.get(b.id) || 0) - (model.degrees.get(a.id) || 0);
      if (degreeDiff !== 0) return degreeDiff;
      return graphNodeLabel(a).localeCompare(graphNodeLabel(b), "zh-CN");
    });
    const visibleCards = sortedNodes.slice(0, state.limits.graphCards);
    const hiddenByCap = Math.max(0, filtered.nodes.length - [...visibleById.values()].filter((node) => ["theorem", "candidate", "claim"].includes(node.type)).length);
    const hasData = model.nodes.length > 0;

    let mainContent = "";
    if (!hasData) {
      mainContent = emptyStateHtml({
        iconName: "network",
        title: "公开依赖图暂无节点",
        description: "公开只读 API 当前没有返回可展示的候选、经验断言或定理节点。下方不会以推测内容填充图谱。",
      });
    } else if (!filtered.nodes.length) {
      mainContent = emptyStateHtml({
        iconName: "search",
        title: "没有匹配的图节点",
        description: "当前关键词或节点类型下没有结果。可清除筛选后重新选择节点。",
        resetScope: "graph",
      });
    } else {
      mainContent = `
        <div class="graph-layout">
          <section class="graph-panel" aria-labelledby="graph-overview-title">
            <div class="graph-top">
              <div>
                <h2 class="graph-top-title" id="graph-overview-title">有向关系概览</h2>
                <span class="graph-top-note">每列最多显示前 ${MAX_SVG_PER_TYPE} 个高连接节点${hiddenByCap > 0 ? "（其余见下方依赖卡片）" : ""}；选择节点可高亮关联。</span>
              </div>
              <span class="id-chip">SVG · 无外部库</span>
            </div>
            <div class="graph-canvas" id="graph-svg-host" aria-label="交互式依赖关系图"></div>
            <div class="graph-legend">
              <span class="legend-item"><i class="legend-dot"></i>定理节点</span>
              <span class="legend-item"><i class="legend-dot candidate"></i>候选节点</span>
              <span class="legend-item"><i class="legend-dot claim"></i>经验断言</span>
              <span class="legend-item"><i class="legend-dot edge"></i>有向关系</span>
              <span class="legend-item"><i class="legend-dot dashed"></i>证据支持</span>
              <span class="graph-legend-note">Tab 聚焦节点 · Enter / Space 选中 · 详细关系见右侧检查器与下方卡片</span>
            </div>
          </section>
          ${graphInspectorHtml(model, visibleById, visibleEdges)}
        </div>
        <div class="graph-cards-head">
          <div>
            <h2>可访问依赖卡片</h2>
            <p>按类型、连接度排序，完整列出当前筛选命中的节点与关系。</p>
          </div>
          <span class="id-chip">${esc(formatCount(sortedNodes.length))} 个节点 · ${esc(formatCount(visibleEdges.length))} 条关系</span>
        </div>
        <div class="graph-cards">${visibleCards.map((node) => graphCardHtml(node, model, visibleById, visibleEdges)).join("")}</div>
        ${loadMoreHtml("graphCards", visibleCards.length, sortedNodes.length)}`;
    }

    return `
      <div class="view-page">
        ${pageHead("graph", [
          { label: "节点", value: formatCount(model.nodes.length) },
          { label: "有向关系", value: formatCount(model.edges.length) },
        ])}
        ${renderAlerts()}
        ${hasData ? graphSummaryHtml(model) : ""}
        ${
          hasData
            ? `<div class="filter-bar">
                ${filterSearchField("graph-query", "graph.q", filters.q, "检索节点 ID、陈述、类型、状态或 pattern…")}
                ${filterSelect("graph-type", "graph.type", filters.type, "节点类型", typeOptions)}
                ${resetFiltersButton("graph")}
              </div>
              <div class="result-summary">
                <span>命中 <strong>${esc(formatCount(filtered.nodes.length))}</strong> 个节点 · <strong>${esc(formatCount(visibleEdges.length))}</strong> 条有向关系 · 全图 <strong>${esc(formatCount(model.nodes.length))}</strong> 个节点 / <strong>${esc(formatCount(model.edges.length))}</strong> 条关系</span>
                <span class="result-summary-right">SVG 为可读性做数量收敛；卡片与检查器不丢失匹配记录</span>
              </div>`
            : ""
        }
        ${mainContent}
      </div>`;
  }

  // ---------------------------------------------------------------------------
  // Detail dialog renderers
  // ---------------------------------------------------------------------------

  function detailTopHtml(badgesHtml) {
    return `
      <div class="detail-top">
        <div class="detail-top-badges">${badgesHtml}</div>
        <button class="modal-close" type="button" data-action="close-detail" aria-label="关闭详情">
          ${icon("close", 18)}
        </button>
      </div>`;
  }

  function detailSectionHtml(title, body) {
    if (!body) return "";
    return `<section class="detail-section"><h3>${esc(title)}</h3>${body}</section>`;
  }

  function kvHtml(label, valueHtml, mono = false) {
    return `<div class="kv"><dt>${esc(label)}</dt><dd${mono ? ' class="mono"' : ""}>${valueHtml}</dd></div>`;
  }

  function kvText(label, value, { mono = false, fallback = "未提供" } = {}) {
    return kvHtml(label, esc(textOr(value, fallback)), mono);
  }

  function bulletListHtml(items) {
    const list = asArray(items).filter((item) => item !== null && item !== undefined && String(item).trim() !== "");
    if (!list.length) return "";
    return `<ul>${list.map((item) => `<li>${esc(stringifyForDisplay(item))}</li>`).join("")}</ul>`;
  }

  function refChipHtml(type, id, label, className = "ref-chip") {
    const rawId = id === null || id === undefined ? "" : String(id);
    const record = rawId ? findRecord(type, rawId) : null;
    const display = label || rawId || "未命名";
    if (record) {
      return `<button class="${className}" type="button" data-action="open-detail" data-type="${esc(type)}" data-id="${esc(rawId)}">${esc(display)}</button>`;
    }
    return `<span class="${className} static" title="当前快照未包含该条目详情">${esc(display)}</span>`;
  }

  function anyEvidenceRefChip(id) {
    const rawId = String(id ?? "");
    if (findClaim(rawId)) return refChipHtml("claim", rawId, rawId);
    if (findTheorem(rawId)) return refChipHtml("theorem", rawId, rawId);
    return `<span class="ref-chip static">${esc(rawId)}</span>`;
  }

  function graphNodeExists(nodeId) {
    return getGraphModel().nodes.some((node) => node.id === nodeId);
  }

  function locateGraphButtonHtml(nodeId) {
    if (!graphNodeExists(nodeId)) return "";
    return `<button class="btn btn-secondary btn-sm" type="button" data-action="locate-graph" data-node-id="${esc(nodeId)}">${icon("network", 14)}在依赖图中定位</button>`;
  }

  function theoremDetailHtml(t) {
    const theorem = asObject(t);
    const verified = theorem.kernel_verified === true;
    const assumptions = asArray(theorem.assumptions);
    const axioms = asArray(theorem.axioms);
    const dependencies = asArray(theorem.dependencies);
    const tags = asArray(theorem.tags);
    const interpretation = textOr(theorem.biological_interpretation, "");
    const example = textOr(theorem.example, "");
    const failure = textOr(theorem.failure_condition, "");
    const proofSource = textOr(theorem.proof_source, "");
    const sourceLine =
      theorem.source_line !== null && theorem.source_line !== undefined && theorem.source_line !== ""
        ? `:${theorem.source_line}`
        : "";
    const location = `${textOr(theorem.source_path, "路径未提供")}${sourceLine}`;
    const dependenciesHtml = dependencies.length
      ? dependencies.map((name) => refChipHtml("theorem", name, name)).join("")
      : `<span class="dep-card-empty">当前记录未列出显式定理依赖。</span>`;
    const axiomsHtml = axioms.length
      ? axioms.map((name) => anyEvidenceRefChip(name)).join("")
      : `<span class="dep-card-empty">当前记录未列出公理或 Lean 基础常量。</span>`;
    const tagsHtml = tags.length ? tags.map((tag) => `<span class="tag">${esc(tag)}</span>`).join("") : "";

    return `
      ${detailTopHtml(
        [
          theoremVerifiedBadge(theorem.kernel_verified),
          badge("neutral", theoremOriginLabel(theorem.origin), "layers"),
          tags.slice(0, 3).map((tag) => `<span class="tag">${esc(tag)}</span>`).join(""),
        ].join(""),
      )}
      <h2 class="detail-title code" id="detail-title">${esc(textOr(theorem.lean_name, "未命名定理"))}</h2>
      <p class="detail-lead">${esc(textOr(theorem.statement, "当前记录未提供形式陈述。"))}</p>
      ${detailSectionHtml("生物学解释", interpretation ? `<p>${esc(interpretation)}</p>` : "")}
      ${detailSectionHtml(
        "形式陈述",
        `<pre class="code-block">${esc(textOr(theorem.statement, "未提供"))}</pre>`,
      )}
      ${detailSectionHtml("假设条件", bulletListHtml(assumptions) || `<p class="muted">当前记录未列出假设条件。</p>`)}
      ${detailSectionHtml(
        "失效条件",
        failure ? `<div class="callout-warning">${esc(failure)}</div>` : "",
      )}
      ${detailSectionHtml("示例", example ? `<div class="quote-box preserve">${esc(example)}</div>` : "")}
      ${detailSectionHtml(
        "核验与溯源",
        `<dl class="kv-grid">
          ${kvHtml("Kernel verified", verified ? badge("verified", "true · 已核验", "shieldCheck") : badge("pending", "未标记为已核验", "clock"))}
          ${kvText("来源类型", theoremOriginLabel(theorem.origin))}
          ${kvText("Module", theorem.module || "未提供", { mono: true })}
          ${kvHtml("源码位置", `<span class="mono">${esc(location)}</span>`)}
          ${theorem.verified_at ? kvHtml("核验时间", timeTag(theorem.verified_at)) : ""}
          ${proofSource ? kvText("Proof source", proofSource, { mono: true }) : ""}
        </dl>`,
      )}
      ${detailSectionHtml("依赖定理", `<div class="ref-list">${dependenciesHtml}</div>`)}
      ${detailSectionHtml("依赖公理 / Lean 基础", `<div class="ref-list">${axiomsHtml}</div>`)}
      ${detailSectionHtml("标签", tagsHtml ? `<div class="tags">${tagsHtml}</div>` : "")}
      ${detailSectionHtml(
        "证明源码",
        proofSource
          ? `<details class="paper-details"><summary>展开 proof_source / 证明记录</summary><pre class="code-block">${esc(proofSource)}</pre></details>`
          : `<p class="muted">当前记录没有 proof_source 字段。</p>`,
      )}
      <div class="detail-footnote">形式核验只说明定理在显式编码的假设下通过检查。${verified ? "当前记录在只读数据中标记为 kernel_verified = true。" : "当前记录未标记为已核验，请勿将其视为已证结论。"}</div>
      <div class="inspector-actions">
        ${locateGraphButtonHtml(`theorem:${theorem.lean_name || ""}`)}
      </div>`;
  }

  function axiomDetailHtml(a) {
    const axiom = asObject(a);
    const meta = layerMeta(axiom.layer);
    const scopeEntries = Object.entries(asObject(axiom.scope)).filter(
      ([, value]) => value !== null && value !== undefined && value !== "",
    );
    const scopeHtml = scopeEntries.length
      ? scopeEntries.map(([key, value]) => kvHtml(key, esc(stringifyForDisplay(value)))).join("")
      : kvHtml("scope", "未提供范围字段");
    const evidence = asArray(axiom.evidence);
    const assumptions = asArray(axiom.assumptions);
    const details = Object.entries(asObject(axiom.details)).filter(([, value]) => value !== undefined);
    const detailsHtml = details.length
      ? details.map(([key, value]) => kvHtml(key, esc(stringifyForDisplay(value)), typeof value !== "object")).join("")
      : "";
    const uncertainty = textOr(axiom.uncertainty, "");
    const isNotLeanAxiom = asObject(axiom.details).is_lean_axiom === false;

    return `
      ${detailTopHtml(
        [
          layerPill(axiom.layer),
          axiomStatusBadge(axiom.status),
          `<span class="id-chip">${esc(textOr(axiom.id, "axiom"))}</span>`,
        ].join(""),
      )}
      <h2 class="detail-title" id="detail-title">${esc(textOr(axiom.name, "未命名条目"))}</h2>
      <p class="detail-lead">${esc(textOr(axiom.statement, "当前记录未提供陈述。"))}</p>
      ${
        isNotLeanAxiom
          ? `<div class="callout-neutral">该条目在 details 中标记为 <span class="code-inline">is_lean_axiom: false</span>：它是 BioAxioms 的分层知识记录，不应被当作 Lean 全局公理使用。</div>`
          : ""
      }
      ${detailSectionHtml("适用范围", `<dl class="kv-grid">${scopeHtml}</dl>`)}
      ${detailSectionHtml("假设", bulletListHtml(assumptions) || `<p class="muted">当前记录未列出假设。</p>`)}
      ${detailSectionHtml(
        "依据与证据引用",
        evidence.length ? `<div class="ref-list">${evidence.map((id) => anyEvidenceRefChip(id)).join("")}</div>` : `<p class="muted">当前记录未列出证据引用。</p>`,
      )}
      ${detailSectionHtml(
        "不确定性与边界",
        uncertainty
          ? `<div class="callout-warning">${esc(uncertainty)}</div>`
          : `<div class="callout-neutral">当前记录未提供额外的不确定性说明。</div>`,
      )}
      ${detailSectionHtml(
        "目录元数据",
        `<dl class="kv-grid">
          ${kvText("知识层", meta.label)}
          ${kvText("层标识", meta.key, { mono: true })}
          ${axiom.status ? kvText("状态", axiom.status) : ""}
          ${axiom.origin ? kvText("来源", axiom.origin) : ""}
        </dl>`,
      )}
      ${detailSectionHtml("原始 details", detailsHtml ? `<dl class="kv-grid">${detailsHtml}</dl>` : "")}
      <div class="detail-footnote">公理体系条目带有各自的适用范围与不确定性；分层标签、定理证据引用或经验观察引用都不自动构成 Lean 全局公理。</div>`;
  }

  function candidateDetailHtml(c) {
    const candidate = asObject(c);
    const approved = isApprovedCandidate(candidate);
    const evidence = asArray(candidate.evidence);
    const bridges = asArray(candidate.bridges);
    const assumptions = asArray(candidate.assumptions);
    const notes = asArray(candidate.notes);
    const leanAxioms = asArray(candidate.lean_axioms);
    const theoremLinks = asArray(candidate.theorem_links);
    const scores = asObject(candidate.scores);
    const ir = asObject(candidate.ir);
    const evidenceHtml = evidence.length
      ? evidence.map((id) => refChipHtml("claim", id, id)).join("")
      : `<span class="dep-card-empty">未列出证据断言 ID。</span>`;
    const bridgesHtml = bridges.length
      ? `<div class="tags">${bridges.map((bridge) => `<span class="tag">${esc(stringifyForDisplay(bridge))}</span>`).join("")}</div>`
      : `<p class="muted">未使用跨背景桥接假设。</p>`;
    const theoremLinksHtml = theoremLinks.length
      ? theoremLinks
          .map((link) => {
            const l = asObject(link);
            return refChipHtml("theorem", l.lean_name, `${textOr(l.lean_name, "未命名定理")} · ${relationLabel(l.relation)}`);
          })
          .join("")
      : `<span class="dep-card-empty">未列出定理链接。</span>`;
    const leanAxiomsHtml = leanAxioms.length
      ? leanAxioms.map((name) => anyEvidenceRefChip(name)).join("")
      : `<span class="dep-card-empty">未列出 lean_axioms。</span>`;
    const scoreEntries = Object.entries(scores).filter(([, value]) => numberOrNull(value) !== null);
    const scoreHtml = scoreEntries.length
      ? `<div class="score-list">${scoreEntries
          .map(([key, value]) => {
            const pct = clamp01(value) * 100;
            return `<div class="score-item"><div class="score-head"><span title="${esc(key)}">${esc(SCORE_LABELS[key] || key)}</span><b>${esc(formatScore(value))}</b></div><div class="score-bar" aria-hidden="true"><span class="score-fill" style="width:${pct.toFixed(1)}%"></span></div></div>`;
          })
          .join("")}</div>`
      : "";
    const proofSource = textOr(candidate.proof_source, "");
    const reviewNote = textOr(candidate.review_note, "");
    const detailText = textOr(candidate.detail, "");
    const artifact = textOr(candidate.artifact, "");
    const failure = textOr(candidate.failure_condition, "");
    const countermodel = textOr(candidate.countermodel, "");
    const formal = textOr(candidate.formal_statement, "");
    const notesHtml = notes.length ? `<ul>${notes.map((note) => `<li>${esc(stringifyForDisplay(note))}</li>`).join("")}</ul>` : "";
    const graphButton = locateGraphButtonHtml(`candidate:${candidate.id}`);

    return `
      ${detailTopHtml(
        [
          candidateReviewBadge(candidate),
          `<span class="id-chip">${esc(textOr(candidate.id, "candidate"))}</span>`,
          candidate.pattern_id ? `<span class="tag">${esc(candidate.pattern_id)}</span>` : "",
          approved ? `<span class="tag">公开审阅通过</span>` : "",
        ].join(""),
      )}
      <h2 class="detail-title" id="detail-title">${esc(textOr(candidate.statement, "当前候选没有陈述字段"))}</h2>
      <div class="detail-dual-track" role="group" aria-label="形式证明与经验验证双轨状态">
        ${trackProofHtml(candidate)}
        <div class="track-divider" aria-hidden="true"><span>≠</span></div>
        ${trackEmpiricalHtml(candidate)}
      </div>
      ${detailSectionHtml("形式陈述", formal ? `<pre class="code-block">${esc(formal)}</pre>` : "")}
      ${detailSectionHtml(
        "候选说明与审阅记录",
        `${detailText ? `<p>${esc(detailText)}</p>` : ""}
         ${reviewNote ? `<div class="quote-box"><strong>审阅备注：</strong>${esc(reviewNote)}</div>` : ""}
         ${notesHtml}
         ${!detailText && !reviewNote && !notes.length ? `<p class="muted">当前记录未提供额外交代。</p>` : ""}`,
      )}
      ${detailSectionHtml(
        "经验证据、桥接与假设",
        `<span class="micro-label">证据断言 ID</span><div class="ref-list">${evidenceHtml}</div>
         <span class="micro-label detail-spacer">桥接假设</span>${bridgesHtml}
         <span class="micro-label detail-spacer">假设条件</span>${assumptions.length ? bulletListHtml(assumptions) : `<p class="muted">未列出显式假设。</p>`}`,
      )}
      ${detailSectionHtml(
        "可检验边界",
        `${failure ? `<div class="callout-warning"><strong>失效条件：</strong>${esc(failure)}</div>` : ""}
         ${countermodel ? `<div class="callout-danger detail-spacer"><strong>反例 / 反模型记录：</strong>${esc(countermodel)}</div>` : ""}
         ${!failure && !countermodel ? `<p class="muted">当前记录未提供失效条件或反模型文本。</p>` : ""}`,
      )}
      ${detailSectionHtml("评分分量（原始分数）", scoreHtml)}
      ${detailSectionHtml(
        "形式核验记录",
        `<dl class="kv-grid">
          ${candidate.lean_theorem ? kvHtml("Lean theorem", refChipHtml("theorem", candidate.lean_theorem, candidate.lean_theorem)) : kvText("Lean theorem", "未提供")}
          ${proofSource ? kvText("Proof source", proofSource, { mono: true }) : kvText("Proof source", "未提供")}
          ${kvText("审阅状态", textOr(candidate.review_status, "未提供"), { mono: true })}
          ${kvText("Pattern ID", candidate.pattern_id || "未提供", { mono: true })}
          ${candidate.created_at ? kvHtml("创建时间", timeTag(candidate.created_at, { seconds: true })) : ""}
          ${candidate.updated_at ? kvHtml("更新时间", timeTag(candidate.updated_at, { seconds: true })) : ""}
        </dl>
        <span class="micro-label detail-spacer">Lean 公理 / 基础常量</span>
        <div class="ref-list">${leanAxiomsHtml}</div>
        <span class="micro-label detail-spacer">定理链接</span>
        <div class="ref-list">${theoremLinksHtml}</div>`,
      )}
      ${detailSectionHtml("产物与 IR", `${artifact ? `<pre class="code-block">${esc(artifact)}</pre>` : ""}${isObjectWithKeys(ir) ? `<details class="paper-details detail-spacer"><summary>展开 IR JSON</summary><pre class="json-pre">${esc(prettyJson(ir))}</pre></details>` : ""}${!artifact && !isObjectWithKeys(ir) ? `<p class="muted">当前记录未提供 artifact 或 IR。</p>` : ""}`)}
      <div class="detail-footnote">Approved candidate 仅由公开只读 API 的审阅状态推出；形式证明与经验验证独立解释，任一状态都不会自动升级另一状态。</div>
      ${graphButton ? `<div class="inspector-actions">${graphButton}</div>` : ""}`;
  }

  function paperDetailHtml(p) {
    const paper = asObject(p);
    const cls = asObject(paper.classification);
    const links = paperLinks(paper);
    const abstract = textOr(paper.abstract, "");
    const mechHits = asArray(cls.mechanism_hits);
    const expHits = asArray(cls.experimental_hits);
    const score = numberOrNull(cls.mechanism_score);
    const linkButtons = links
      .map(
        (link) =>
          `<a class="btn btn-secondary btn-sm" href="${esc(link.url)}" target="_blank" rel="noopener noreferrer">${esc(link.label)} ${icon("external", 13)}</a>`,
      )
      .join("");
    return `
      ${detailTopHtml(
        [
          badge("neutral", textOr(paper.source, "source"), "book"),
          cls.mechanistic_candidate === true ? badge("empirical", "机制候选", "spark") : "",
          cls.review_or_commentary === true ? badge("neutral", "综述 / 评论", "fileText") : "",
          paper.publication_date ? `<span class="event-time">${esc(paper.publication_date)}</span>` : "",
          paper.journal ? `<span class="tag">${esc(paper.journal)}</span>` : "",
        ].join(""),
      )}
      <h2 class="detail-title" id="detail-title">${esc(textOr(paper.title, "未命名文献"))}</h2>
      <p class="detail-lead">${esc(authorsText(paper.authors, 14))}</p>
      ${linkButtons ? `<div class="ref-list detail-links-row">${linkButtons}</div>` : ""}
      ${detailSectionHtml("摘要", abstract ? `<div class="quote-box preserve">${esc(abstract)}</div>` : `<p class="muted">当前快照未提供摘要文本。</p>`)}
      ${detailSectionHtml(
        "分类与机制信号",
        `<dl class="kv-grid">
          ${kvText("研究方向", cls.area || "未提供")}
          ${kvHtml("机制候选", cls.mechanistic_candidate === true ? badge("empirical", "true", "spark") : cls.mechanistic_candidate === false ? badge("neutral", "false", "info") : esc("未提供"))}
          ${kvText("机制评分", score === null ? "未提供" : formatScore(score), { mono: score !== null })}
          ${kvText("综述 / 评论", cls.review_or_commentary === true ? "是" : cls.review_or_commentary === false ? "否" : "未提供")}
          ${cls.method ? kvText("方法", cls.method) : ""}
        </dl>
        ${mechHits.length ? `<span class="micro-label detail-spacer">机制命中</span><div class="tags">${mechHits.map((hit) => `<span class="class-chip is-mechanistic">${esc(hit)}</span>`).join("")}</div>` : ""}
        ${expHits.length ? `<span class="micro-label detail-spacer">实验命中</span><div class="tags">${expHits.map((hit) => `<span class="class-chip">${esc(hit)}</span>`).join("")}</div>` : ""}`,
      )}
      ${detailSectionHtml(
        "来源与元数据",
        `<dl class="kv-grid">
          ${kvText("期刊", paper.journal || "未提供")}
          ${kvText("发表日期", paper.publication_date || "未提供")}
          ${kvText("来源", paper.source || "未提供", { mono: true })}
          ${kvText("版本", paper.version ?? "未提供", { mono: true })}
          ${paper.pmid ? kvHtml("PMID", `<span class="mono">${esc(paper.pmid)}</span>`) : ""}
          ${paper.doi ? kvHtml("DOI", `<span class="mono break">${esc(paper.doi)}</span>`) : ""}
          ${paper.fetched_at ? kvHtml("抓取时间", timeTag(paper.fetched_at, { seconds: true })) : ""}
          ${kvText("许可", stringifyForDisplay(paper.license ?? "未提供"))}
          ${kvText("记录 ID", paper.id ?? "未提供", { mono: true })}
        </dl>`,
      )}
      <div class="detail-footnote">文献记录与分类信号来自只读 API；机制候选与评分是检索/分类字段，不构成对研究结论的独立验证。</div>`;
  }

  function claimDetailHtml(c) {
    const claim = asObject(c);
    const paperRef = asObject(claim.paper);
    const linkedPaper = findPaperForClaim(claim);
    const paperLinksList = [];
    const pushLink = (url, label) => {
      const safe = safeUrl(url);
      if (safe && !paperLinksList.some((item) => item.url === safe)) paperLinksList.push({ url: safe, label });
    };
    paperLinks(paperRef).forEach((link) => pushLink(link.url, link.label));
    if (claim.doi) pushLink(`https://doi.org/${encodeURIComponent(String(claim.doi))}`, `DOI · ${claim.doi}`);
    if (claim.pmid) pushLink(`https://pubmed.ncbi.nlm.nih.gov/${encodeURIComponent(String(claim.pmid))}/`, `PubMed · ${claim.pmid}`);
    if (linkedPaper) paperLinks(linkedPaper).forEach((link) => pushLink(link.url, link.label));
    const externalButtons = paperLinksList
      .map(
        (link) =>
          `<a class="btn btn-secondary btn-sm" href="${esc(link.url)}" target="_blank" rel="noopener noreferrer">${esc(link.label)} ${icon("external", 13)}</a>`,
      )
      .join("");
    const linkedPaperButton = linkedPaper
      ? `<button class="btn btn-primary btn-sm" type="button" data-action="open-detail" data-type="paper" data-id="${esc(linkedPaper.id)}">查看文献详情 ${icon("arrowRight", 13)}</button>`
      : "";
    const limitations = asArray(claim.limitations);
    const assumptions = asArray(claim.assumptions);
    return `
      ${detailTopHtml(
        [
          claimReviewBadge(claim.review_status),
          `<span class="id-chip">${esc(textOr(claim.claim_id, "claim"))}</span>`,
          claim.evidence_type ? badge("neutral", claim.evidence_type, "fileText") : "",
          claim.effect_direction ? `<span class="tag">${esc(effectDirectionLabel(claim.effect_direction))}</span>` : "",
        ].join(""),
      )}
      <h2 class="detail-title" id="detail-title">${esc(textOr(claim.subject, "—"))} ${esc(textOr(claim.relation, "—"))} ${esc(textOr(claim.object, "—"))}</h2>
      <p class="detail-lead">${esc(textOr(claim.measurement, "当前记录未提供测量字段。"))}</p>
      ${linkedPaperButton || externalButtons ? `<div class="inspector-actions detail-links-row">${linkedPaperButton}${externalButtons}</div>` : ""}
      ${detailSectionHtml(
        "断言结构与研究背景",
        `<dl class="kv-grid">
          ${kvText("主体 Subject", claim.subject || "未提供")}
          ${kvText("关系 Relation", claim.relation || "未提供", { mono: true })}
          ${kvText("对象 Object", claim.object || "未提供")}
          ${kvText("物种 Species", claim.species || "未提供")}
          ${claim.tissue ? kvText("组织", claim.tissue) : ""}
          ${claim.cell_type ? kvText("细胞类型", claim.cell_type) : ""}
          ${claim.cell_state ? kvText("细胞状态", claim.cell_state) : ""}
          ${claim.disease ? kvText("疾病", claim.disease) : ""}
          ${claim.experimental_model ? kvText("实验模型", claim.experimental_model) : ""}
          ${claim.dose ? kvText("剂量", claim.dose) : ""}
          ${claim.time_window ? kvText("时间窗", claim.time_window) : ""}
        </dl>`,
      )}
      ${detailSectionHtml(
        "干预、对照与测量",
        `<dl class="kv-grid">
          ${kvText("干预 Intervention", claim.intervention || "未提供")}
          ${kvText("对照 Comparator", claim.comparator || "未提供")}
          ${kvText("结局 Outcome", claim.outcome || "未提供")}
          ${kvText("效应方向", effectDirectionLabel(claim.effect_direction))}
          ${claim.effect_size !== undefined && claim.effect_size !== null ? kvText("效应量", String(claim.effect_size), { mono: true }) : kvText("效应量", "未提供")}
          ${claim.uncertainty ? kvText("不确定性", claim.uncertainty) : ""}
        </dl>`,
      )}
      ${detailSectionHtml(
        "可追溯来源",
        `<dl class="kv-grid">
          ${kvText("证据类型", claim.evidence_type || "未提供")}
          ${kvText("审核状态", claim.review_status || "未提供", { mono: true })}
          ${kvText("来源位置", claim.source_location || "未提供")}
          ${claim.figure_panel ? kvText("图表 panel", claim.figure_panel) : ""}
          ${claim.doi || paperRef.doi ? kvHtml("DOI", `<span class="mono break">${esc(claim.doi || paperRef.doi)}</span>`) : ""}
          ${claim.pmid || paperRef.pmid ? kvHtml("PMID", `<span class="mono">${esc(claim.pmid || paperRef.pmid)}</span>`) : ""}
          ${paperRef.title || (linkedPaper && linkedPaper.title) ? kvHtml("来源文献", esc(paperRef.title || linkedPaper.title)) : ""}
        </dl>`,
      )}
      ${detailSectionHtml(
        "局限与假设",
        `${limitations.length ? `<span class="micro-label">局限</span>${bulletListHtml(limitations)}` : `<p class="muted">当前记录未列出局限。</p>`}
         ${assumptions.length ? `<span class="micro-label detail-spacer">假设</span>${bulletListHtml(assumptions)}` : ""}`,
      )}
      ${textOr(claim.review_status, "").toLowerCase() === "pending_verification" || textOr(claim.review_status, "").toLowerCase() === "pending_review" ? `<div class="callout-warning detail-spacer">该断言仍处于待审核 / 待核验状态，引用前请回到原始论文与全文图表核对。</div>` : ""}
      <div class="detail-footnote">经验断言记录观察到的关系与背景，不等同于公理或形式定理；只有一个公开候选的经验证据清单也并不意味着该候选已被实验验证。</div>`;
  }

  // ---------------------------------------------------------------------------
  // Network popover
  // ---------------------------------------------------------------------------

  let networkRoot = null;
  let networkToggle = null;
  let networkMenu = null;
  let networkCloseTimer = 0;

  function openNetworkMenu({ focusFirst = false } = {}) {
    if (!networkRoot || !networkToggle || !networkMenu) return;
    window.clearTimeout(networkCloseTimer);
    networkMenu.hidden = false;
    window.requestAnimationFrame(() => {
      networkMenu.classList.add("is-open");
      networkToggle.setAttribute("aria-expanded", "true");
      if (focusFirst) {
        const first = qs("a[href]", networkMenu);
        if (first) first.focus();
      }
    });
  }

  function closeNetworkMenu({ focusToggle = false } = {}) {
    if (!networkRoot || !networkToggle || !networkMenu) return;
    networkMenu.classList.remove("is-open");
    networkToggle.setAttribute("aria-expanded", "false");
    window.clearTimeout(networkCloseTimer);
    const hide = () => {
      if (!networkMenu.classList.contains("is-open")) networkMenu.hidden = true;
    };
    if (prefersReducedMotion()) hide();
    else networkCloseTimer = window.setTimeout(hide, 220);
    if (focusToggle) networkToggle.focus();
  }

  function initNetworkMenu() {
    networkRoot = qs("[data-network]");
    if (!networkRoot) return;
    networkToggle = qs(".network-toggle", networkRoot);
    networkMenu = qs(".network-menu", networkRoot);
    if (!networkToggle || !networkMenu) return;
    networkToggle.addEventListener("click", (event) => {
      event.stopPropagation();
      if (networkToggle.getAttribute("aria-expanded") === "true") closeNetworkMenu();
      else openNetworkMenu();
    });
    networkToggle.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        openNetworkMenu({ focusFirst: true });
      }
    });
    networkMenu.addEventListener("keydown", (event) => {
      const items = qsa("a[href]", networkMenu);
      if (!items.length) return;
      const current = items.indexOf(document.activeElement);
      if (event.key === "ArrowDown") {
        event.preventDefault();
        items[(current + 1 + items.length) % items.length].focus();
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        items[(current - 1 + items.length) % items.length].focus();
      } else if (event.key === "Home") {
        event.preventDefault();
        items[0].focus();
      } else if (event.key === "End") {
        event.preventDefault();
        items[items.length - 1].focus();
      }
    });
    qsa("a", networkMenu).forEach((link) => link.addEventListener("click", () => closeNetworkMenu()));
    window.addEventListener("pageshow", () => {
      window.clearTimeout(networkCloseTimer);
      networkMenu.classList.remove("is-open");
      networkToggle.setAttribute("aria-expanded", "false");
      networkMenu.hidden = true;
    });
  }

  // ---------------------------------------------------------------------------
  // Global search modal
  // ---------------------------------------------------------------------------

  let searchDialog = null;
  let searchInput = null;
  let searchResults = null;
  let searchMeta = null;

  function syncSearchActive() {
    if (!searchResults || !searchInput) return;
    const buttons = qsa(".search-result", searchResults);
    buttons.forEach((button, index) => {
      const active = index === state.search.index;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
      if (active) button.scrollIntoView({ block: "nearest" });
    });
    if (state.search.index >= 0 && buttons[state.search.index]) {
      searchInput.setAttribute("aria-activedescendant", buttons[state.search.index].id);
    } else {
      searchInput.removeAttribute("aria-activedescendant");
    }
  }

  function updateSearchResults() {
    if (!searchResults || !searchMeta || !searchInput) return;
    const query = state.search.q.trim();
    const tokens = normalizeTokens(query);
    if (!tokens.length) {
      state.search.items = [];
      state.search.total = 0;
      state.search.index = -1;
      const byType = {};
      state.searchIndex.forEach((entry) => {
        byType[entry.typeLabel] = (byType[entry.typeLabel] || 0) + 1;
      });
      const summary = Object.entries(byType)
        .map(([label, count]) => `${label} ${count}`)
        .join(" · ");
      searchMeta.textContent = state.searchIndex.length
        ? `可检索：${summary}。输入关键词开始检索。`
        : "当前尚无已载入的研究条目。";
      searchResults.innerHTML = `
        <div class="search-empty">
          <strong>检索当前只读数据</strong>
          可按标题、ID、Lean 名称、物种、期刊或关键词查找。这里只筛选已载入的只读数据，不会发送推理请求。
        </div>`;
      syncSearchActive();
      return;
    }

    const lowerQuery = query.toLowerCase();
    const matches = state.searchIndex.filter((entry) => matchesAllTokens(entry.search, tokens));
    const score = (entry) => {
      const title = entry.title.toLowerCase();
      const id = entry.id.toLowerCase();
      if (id === lowerQuery || title === lowerQuery) return 0;
      if (title.startsWith(lowerQuery) || id.startsWith(lowerQuery)) return 1;
      if (title.includes(lowerQuery) || id.includes(lowerQuery)) return 2;
      return 3;
    };
    matches.sort((a, b) => score(a) - score(b));
    const maxItems = 40;
    state.search.items = matches.slice(0, maxItems);
    state.search.total = matches.length;
    state.search.index = state.search.items.length ? 0 : -1;
    searchMeta.textContent = matches.length
      ? `${matches.length} 条匹配${matches.length > maxItems ? ` · 显示前 ${maxItems} 条` : ""}`
      : `没有找到与「${query}」匹配的条目`;
    if (!state.search.items.length) {
      searchResults.innerHTML = `
        <div class="search-empty">
          <strong>没有匹配结果</strong>
          可尝试完整 ID、更短的关键词，或检查数据源是否已载入相应部分。
        </div>`;
      syncSearchActive();
      return;
    }
    searchResults.innerHTML = state.search.items
      .map(
        (entry, index) => `
          <button class="search-result" type="button" role="option" id="search-option-${index}" tabindex="-1" aria-selected="false" data-action="search-hit" data-type="${esc(entry.type)}" data-id="${esc(entry.id)}" data-index="${index}">
            <span class="result-icon" aria-hidden="true">${icon(entry.icon, 16)}</span>
            <span class="result-copy"><strong>${esc(entry.title)}</strong><small>${esc(entry.subtitle)}</small></span>
            <span class="result-type">${esc(entry.typeLabel)}</span>
          </button>`,
      )
      .join("");
    syncSearchActive();
  }

  function moveSearchSelection(delta) {
    if (!state.search.items.length) return;
    const length = state.search.items.length;
    state.search.index = (state.search.index + delta + length) % length;
    syncSearchActive();
  }

  function openSearch() {
    if (!searchDialog || !searchInput) return;
    if (detailDialog && detailDialog.open) closeDetail(false);
    if (sourceDialog && sourceDialog.open) closeSourceDialog();
    closeNetworkMenu();
    state.search.q = "";
    searchInput.value = "";
    if (!searchDialog.open) searchDialog.showModal();
    updateSearchResults();
    window.setTimeout(() => {
      if (searchDialog && searchDialog.open) {
        searchInput.focus();
        searchInput.select();
      }
    }, 20);
  }

  function closeSearch() {
    if (searchDialog && searchDialog.open) searchDialog.close();
    state.search.q = "";
    state.search.items = [];
    state.search.total = 0;
    state.search.index = -1;
    if (searchInput) searchInput.value = "";
  }

  function chooseSearchResult(index = state.search.index) {
    const entry = state.search.items[index] || state.search.items[0];
    if (!entry) return;
    focusRecord(entry.type, entry.id);
  }

  // ---------------------------------------------------------------------------
  // Details modal and graph focus
  // ---------------------------------------------------------------------------

  let detailDialog = null;
  let detailContent = null;

  function openDetail(type, id) {
    if (!state.data) return;
    const record = findRecord(type, id);
    if (!record) {
      toast("当前只读数据中没有找到该条目的详情", "warning");
      return;
    }
    let html = "";
    if (type === "theorem") html = theoremDetailHtml(record);
    else if (type === "axiom") html = axiomDetailHtml(record);
    else if (type === "candidate") html = candidateDetailHtml(record);
    else if (type === "paper") html = paperDetailHtml(record);
    else if (type === "claim") html = claimDetailHtml(record);
    else return;
    detailContent.innerHTML = html;
    state.detail = { type, id: String(id) };
    if (!detailDialog.open) {
      state.detailReturnFocus =
        document.activeElement instanceof HTMLElement && document.activeElement !== document.body
          ? document.activeElement
          : null;
      detailDialog.showModal();
    }
    detailContent.scrollTop = 0;
  }

  function closeDetail(restoreFocus = true) {
    if (!restoreFocus) state.detailReturnFocus = null;
    if (detailDialog && detailDialog.open) detailDialog.close();
    else state.detail = null;
  }

  function focusGraphSelectionNode(nodeId, source) {
    let target = null;
    if (source === "card") {
      const card = qsa(".dep-card").find((node) => node.dataset.graphCard === nodeId);
      if (card) target = qs(".dep-card-title", card);
    }
    if (!target) target = qsa(".graph-node").find((node) => node.dataset.nodeId === nodeId) || null;
    if (!target) return;
    try {
      target.focus({ preventScroll: true });
    } catch (_error) {
      // Older browsers may not accept the options object.
    }
    if (target.classList.contains("graph-node")) {
      target.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  }

  function selectGraphNode(nodeId, source = "card") {
    if (state.route !== "graph") return;
    const model = getGraphModel();
    const node = model.nodeById.get(nodeId);
    if (!node) return;
    const filtered = filterGraphModel(model);
    if (!filtered.nodes.some((item) => item.id === nodeId)) return;
    state.graphSelected = nodeId;
    renderView();
    focusGraphSelectionNode(nodeId, source);
    announce(`已选中${nodeTypeLabel(node.type)}：${graphNodeLabel(node)}`);
  }

  function locateGraphNode(nodeId) {
    if (!state.data) return;
    const model = getGraphModel();
    if (!model.nodeById.has(nodeId)) {
      toast("该条目未出现在当前公开依赖图中", "warning");
      return;
    }
    state.filters.graph.type = "all";
    state.filters.graph.q = "";
    state.limits.graphCards = Math.max(state.limits.graphCards, LIMIT_DEFAULTS.graphCards);
    state.graphSelected = nodeId;
    closeSearch();
    closeNetworkMenu();
    closeDetail(false);
    if (state.route === "graph") {
      renderView();
      window.scrollTo({ top: 0, behavior: prefersReducedMotion() ? "auto" : "smooth" });
      window.setTimeout(() => {
        const canvas = qs(".graph-canvas");
        if (canvas) canvas.scrollIntoView({ block: "center", behavior: prefersReducedMotion() ? "auto" : "smooth" });
        focusGraphSelectionNode(state.graphSelected, "svg");
      }, 120);
    } else {
      state.pendingGraphScroll = true;
      state.pendingFocus = null;
      const targetHash = "#/graph";
      if (window.location.hash === targetHash) onHashChange();
      else window.location.hash = targetHash;
    }
  }

  // ---------------------------------------------------------------------------
  // Source dialog and optional API configuration
  // ---------------------------------------------------------------------------

  let sourceDialog = null;
  let apiInput = null;
  let apiError = null;
  let sourceSummary = null;

  function sourceFactHtml(label, value) {
    return `<div class="source-fact"><span>${esc(label)}</span><strong>${esc(value)}</strong></div>`;
  }

  function updateSourceSummary() {
    if (!sourceSummary) return;
    const cfg = getApiConfig();
    const localRaw = readLocalApiValue();
    const modeText =
      state.mode === "live"
        ? "实时只读 API"
        : state.mode === "snapshot"
          ? "后端快照"
          : state.mode === "error"
            ? "后端快照（不可用）"
            : "正在读取后端快照…";
    const modeNote =
      state.mode === "live"
        ? "所有只读端点请求成功"
        : state.mode === "snapshot"
          ? "默认只读展示"
          : state.mode === "error"
            ? "数据源读取失败"
            : "加载中";
    const dataFetched = state.data ? state.data.fetched_at : null;
    const dataSource = state.data ? state.data.source_api : null;
    const facts = [
      sourceFactHtml("当前展示", modeText),
      sourceFactHtml("当前数据时间", state.fetchedAt ? formatDateTime(state.fetchedAt, true) : "未提供"),
      sourceFactHtml("本机保存的 API 基址", localRaw && localRaw.trim() ? localRaw : "未设置"),
      sourceFactHtml("已生效的 API 基址", cfg.base || "未配置"),
      sourceFactHtml("数据记录采集源", dataSource ? String(dataSource) : "未记录"),
      sourceFactHtml("fetched_at（原始）", dataFetched ? String(dataFetched) : "未提供"),
    ].join("");

    const warnings = [];
    if (cfg.error) warnings.push(cfg.error);
    if (state.liveError) warnings.push(state.liveError);
    if (state.refreshError) warnings.push(state.refreshError);
    if (cfg.origin === "query" && cfg.base) {
      warnings.push("地址栏 ?api= 参数优先于 localStorage；仅本机保存值不会覆盖它。");
    }
    const warningHtml = warnings
      .map((message) => `<p class="source-warning" role="status">${esc(message)}</p>`)
      .join("");
    sourceSummary.innerHTML = `
      <div class="source-mode-card">
        <div class="source-mode-line"><span class="status-dot" aria-hidden="true"></span><span>${esc(modeText)}</span><small>${esc(modeNote)}</small></div>
        <div class="source-facts">${facts}</div>
        ${warningHtml}
      </div>`;
  }

  function updateSourceDialogIfOpen() {
    if (sourceDialog && sourceDialog.open) updateSourceSummary();
  }

  function openSourceDialog() {
    if (!sourceDialog) return;
    if (searchDialog && searchDialog.open) closeSearch();
    if (detailDialog && detailDialog.open) closeDetail(false);
    closeNetworkMenu();
    const cfg = getApiConfig();
    const localRaw = readLocalApiValue();
    apiInput.value = localRaw !== null ? localRaw : cfg.origin === "query" && cfg.base ? cfg.base : "";
    apiError.hidden = true;
    apiError.textContent = "";
    updateSourceSummary();
    if (!sourceDialog.open) sourceDialog.showModal();
  }

  function closeSourceDialog() {
    if (sourceDialog && sourceDialog.open) sourceDialog.close();
  }

  function showApiError(message) {
    if (!apiError) return;
    apiError.textContent = message;
    apiError.hidden = false;
  }

  function handleApiSubmit(event) {
    event.preventDefault();
    if (!apiInput) return;
    const value = apiInput.value.trim();
    const normalized = normalizeApiBase(value);
    if (!normalized.base) {
      showApiError(normalized.error || "API 基址无效。");
      apiInput.focus();
      return;
    }
    try {
      window.localStorage.setItem(API_STORAGE_KEY, normalized.base);
    } catch (_error) {
      showApiError("当前浏览器不允许写入 localStorage，API 地址未能保存。");
      return;
    }
    apiError.hidden = true;
    const queryActive = new URLSearchParams(window.location.search).has("api");
    closeSourceDialog();
    toast(
      queryActive ? "已保存本机 API 地址；地址栏 ?api 仍优先" : "已保存只读 API 基址，正在连接并验证所有只读端点…",
      "info",
    );
    loadData({ manual: true });
  }

  function clearSavedApi() {
    try {
      window.localStorage.removeItem(API_STORAGE_KEY);
    } catch (_error) {
      showApiError("当前浏览器不允许修改 localStorage，未能清除本机 API 地址。");
      return;
    }
    if (apiInput) apiInput.value = "";
    apiError.hidden = true;
    const queryActive = new URLSearchParams(window.location.search).has("api");
    if (queryActive) {
      showApiError("本机保存值已清除，但地址栏 ?api= 参数仍然生效；刷新页面或移除该参数后才会恢复默认快照。");
      updateSourceSummary();
      loadData({ manual: true });
      return;
    }
    closeSourceDialog();
    toast("已清除本机 API 地址，恢复为后端快照数据源", "info");
    loadData({ manual: true });
  }

  // ---------------------------------------------------------------------------
  // Route handling, filters, and rendering dispatcher
  // ---------------------------------------------------------------------------

  function routeFromHash() {
    const hash = window.location.hash || "";
    if (!hash.startsWith("#/")) return state.route || "overview";
    const key = hash.slice(2).split(/[/?]/)[0].toLowerCase();
    return ROUTES[key] ? key : "overview";
  }

  function navigate(route) {
    const target = ROUTES[route] ? route : "overview";
    closeNetworkMenu();
    closeSearch();
    const targetHash = `#/${target}`;
    if (window.location.hash === targetHash) {
      closeDetail(false);
      state.route = target;
      updateShellForRoute();
      if (state.data || state.mode === "error") renderView();
      window.scrollTo({ top: 0, behavior: prefersReducedMotion() ? "auto" : "smooth" });
      return;
    }
    state.route = target;
    window.location.hash = targetHash;
  }

  function onHashChange() {
    // Skip-link or other plain fragments are not application routes.
    if (!window.location.hash || !window.location.hash.startsWith("#/")) return;
    const next = routeFromHash();
    closeSearch();
    closeNetworkMenu();
    closeDetail(false);
    state.route = next;
    updateShellForRoute();
    renderView();
    window.scrollTo({ top: 0, behavior: prefersReducedMotion() ? "auto" : "smooth" });
    if (state.pendingFocus) {
      const pending = state.pendingFocus;
      state.pendingFocus = null;
      window.setTimeout(() => openDetail(pending.type, pending.id), 40);
    }
    if (state.pendingGraphScroll) {
      state.pendingGraphScroll = false;
      window.setTimeout(() => {
        const canvas = qs(".graph-canvas");
        if (canvas) canvas.scrollIntoView({ block: "center", behavior: prefersReducedMotion() ? "auto" : "smooth" });
        if (state.graphSelected) focusGraphSelectionNode(state.graphSelected, "svg");
      }, 150);
    }
    announce(`已进入${ROUTES[next].label}`);
  }

  function resetLimit(scope) {
    if (scope in LIMIT_DEFAULTS) state.limits[scope] = LIMIT_DEFAULTS[scope];
  }

  function resetFilters(scope) {
    if (!(scope in state.filters)) return;
    const keepTab = scope === "evidence" ? state.filters.evidence.tab : null;
    state.filters[scope] = freshFilters()[scope];
    if (keepTab) state.filters.evidence.tab = keepTab;
    resetLimit(scope);
    if (scope === "graph") state.graphSelected = null;
    renderView();
    announce("已重置筛选");
  }

  function restoreFilterFocus(snapshot) {
    if (!snapshot) return;
    const next = qsa("[data-filter]").find((element) => element.dataset.filter === snapshot.filter);
    if (!next) return;
    try {
      next.focus({ preventScroll: true });
      if (snapshot.type === "search" && typeof next.setSelectionRange === "function") {
        next.setSelectionRange(snapshot.start, snapshot.end);
      }
    } catch (_error) {
      // Focus persistence is a convenience; rendering already succeeded.
    }
  }

  function applyFilterControl(element) {
    const filterPath = String(element.dataset.filter || "").split(".");
    const scope = filterPath[0];
    const key = filterPath[1];
    if (!state.filters[scope] || !(key in state.filters[scope])) return;
    const snapshot = {
      filter: element.dataset.filter,
      value: element.value,
      type: element.type,
      start: typeof element.selectionStart === "number" ? element.selectionStart : element.value.length,
      end: typeof element.selectionEnd === "number" ? element.selectionEnd : element.value.length,
    };
    state.filters[scope][key] = element.value;
    resetLimit(scope);
    if (scope === "graph") state.graphSelected = null;
    renderView();
    restoreFilterFocus(snapshot);
  }

  function setEvidenceTab(tab) {
    if (tab !== "papers" && tab !== "claims") return;
    state.filters.evidence.tab = tab;
    resetLimit("evidence");
    renderView();
    const activeTab = qs(`.seg-btn[data-action="evidence-tab"][data-tab="${tab}"]`);
    if (activeTab) activeTab.focus({ preventScroll: true });
    announce(tab === "papers" ? "已切换到文献记录" : "已切换到经验断言");
  }

  function loadMore(scope) {
    if (!(scope in state.limits)) return;
    state.limits[scope] += LIMIT_STEPS[scope] || 12;
    renderView();
    const more = qsa('[data-action="load-more"]').find((button) => button.dataset.scope === scope);
    if (more) {
      try {
        more.focus({ preventScroll: true });
      } catch (_error) {
        // Focus preservation is optional.
      }
    }
  }

  function focusRecord(type, id) {
    if (!state.data) return;
    if (!findRecord(type, id)) {
      toast("当前快照未包含该条目的详情", "warning");
      return;
    }
    closeSearch();
    closeNetworkMenu();
    let targetView = "overview";
    if (type === "theorem") targetView = "theorems";
    else if (type === "axiom") targetView = "axioms";
    else if (type === "candidate") targetView = "candidates";
    else if (type === "paper" || type === "claim") {
      targetView = "evidence";
      state.filters.evidence.tab = type === "paper" ? "papers" : "claims";
    }
    if (state.route === targetView) {
      closeDetail(false);
      renderView();
      window.scrollTo({ top: 0, behavior: prefersReducedMotion() ? "auto" : "smooth" });
      openDetail(type, id);
    } else {
      state.pendingFocus = { type, id: String(id) };
      state.pendingGraphScroll = false;
      closeDetail(false);
      const targetHash = `#/${targetView}`;
      if (window.location.hash === targetHash) onHashChange();
      else window.location.hash = targetHash;
    }
  }

  function loadingTemplate() {
    return `
      <div class="loading-page" aria-label="正在加载 BioExplorer 数据">
        <div class="skeleton skeleton-hero"></div>
        <div class="skeleton-row">
          <div class="skeleton skeleton-card"></div>
          <div class="skeleton skeleton-card"></div>
          <div class="skeleton skeleton-card"></div>
        </div>
        <div class="skeleton skeleton-line"></div>
        <div class="skeleton skeleton-line short"></div>
      </div>`;
  }

  function errorTemplate() {
    const error = asObject(state.loadError);
    const lines = [];
    if (error.snapshot) lines.push(error.snapshot);
    if (error.live) lines.push(error.live);
    if (error.config) lines.push(error.config);
    const isFile = window.location.protocol === "file:";
    return `
      <div class="view-page">
        <div class="error-wrap">
          <div class="error-card">
            <div class="error-icon" aria-hidden="true">!</div>
            <h1>数据暂时没有抵达</h1>
            <p>BioExplorer 只展示真实的只读数据。当前未能读取默认快照或已配置的只读 API，因此不会以示例内容填充页面。</p>
            ${lines.length ? `<div class="error-detail">${lines.map((line) => `<div>${esc(line)}</div>`).join("")}</div>` : ""}
            <div class="inspector-actions center-actions">
              <button class="btn btn-primary" type="button" data-action="refresh">${icon("refresh", 15)}重新读取数据源</button>
              <button class="btn btn-secondary" type="button" data-action="open-source">${icon("server", 15)}检查数据源配置</button>
            </div>
            <ul class="error-hints">
              <li>默认读取同目录下的 <code>data/snapshot.json</code>；请确认该文件由公开只读 API 的真实快照生成。</li>
              ${
                isFile
                  ? "<li>当前以本地文件方式打开。请改用 HTTP(S) 静态服务器访问，例如在仓库根目录运行静态文件服务后打开对应路径。</li>"
                  : "<li>若使用可选只读 API，请检查地址栏 <code>?api=</code> 或本机保存的 <code>biolib_api_url</code>，并确认 API 允许当前页面的只读 CORS 请求。</li>"
              }
              <li>API 模式需要全部只读端点请求成功才会标记为「实时只读 API」；任何失败都会回退到后端快照。</li>
            </ul>
          </div>
        </div>
      </div>`;
  }

  function renderView() {
    const view = byId("view");
    if (!view) return;
    view.setAttribute("aria-busy", state.loading && !state.data ? "true" : "false");
    if (!state.data) {
      view.innerHTML = state.mode === "error" ? errorTemplate() : loadingTemplate();
      return;
    }
    let html = "";
    if (state.route === "overview") html = renderOverview();
    else if (state.route === "axioms") html = renderAxiomsView();
    else if (state.route === "theorems") html = renderTheoremsView();
    else if (state.route === "candidates") html = renderCandidatesView();
    else if (state.route === "evidence") html = renderEvidenceView();
    else if (state.route === "authority") html = renderAuthorityView();
    else if (state.route === "graph") html = renderGraphView();
    else if (state.route === "activity") html = renderActivityView();
    view.innerHTML = html;
    if (state.route === "graph") mountGraphSvg();
  }

  // ---------------------------------------------------------------------------
  // Event wiring
  // ---------------------------------------------------------------------------

  function isEditableTarget(target) {
    if (!(target instanceof Element)) return false;
    if (target.isContentEditable) return true;
    const tag = target.tagName;
    return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
  }

  function onDocumentClick(event) {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;
    if (networkRoot && !networkRoot.contains(target)) closeNetworkMenu();

    const skip = target.closest("a.skip-link");
    if (skip) {
      event.preventDefault();
      const view = byId("view");
      if (view) {
        view.focus({ preventScroll: true });
        view.scrollIntoView({ block: "start" });
      }
      return;
    }

    const actionEl = target.closest("[data-action]");
    if (!actionEl) return;
    const action = actionEl.dataset.action;
    if (action === "refresh") {
      if (!state.loading) loadData({ manual: true });
    } else if (action === "open-search") {
      openSearch();
    } else if (action === "close-search") {
      closeSearch();
    } else if (action === "open-source") {
      openSourceDialog();
    } else if (action === "close-source") {
      closeSourceDialog();
    } else if (action === "clear-api") {
      clearSavedApi();
    } else if (action === "open-detail") {
      openDetail(actionEl.dataset.type, actionEl.dataset.id);
    } else if (action === "close-detail") {
      closeDetail();
    } else if (action === "select-graph-node") {
      selectGraphNode(actionEl.dataset.nodeId, actionEl.dataset.source || "card");
    } else if (action === "locate-graph") {
      locateGraphNode(actionEl.dataset.nodeId);
    } else if (action === "goto-axioms-layer") {
      state.filters.axioms.layer = actionEl.dataset.layer || "all";
      state.filters.axioms.q = "";
      resetLimit("axioms");
      navigate("axioms");
    } else if (action === "reset-filters") {
      resetFilters(actionEl.dataset.scope || state.route);
    } else if (action === "load-more") {
      loadMore(actionEl.dataset.scope);
    } else if (action === "evidence-tab") {
      setEvidenceTab(actionEl.dataset.tab);
    } else if (action === "search-hit") {
      const index = Number(actionEl.dataset.index);
      const entry = state.search.items[Number.isFinite(index) ? index : state.search.index];
      if (entry) focusRecord(entry.type, entry.id);
      else focusRecord(actionEl.dataset.type, actionEl.dataset.id);
    }
  }

  function onDocumentInput(event) {
    const target = event.target;
    if (!(target instanceof Element)) return;
    if (target.matches("input[data-filter]")) {
      if (event.isComposing) return;
      applyFilterControl(target);
    }
  }

  function onDocumentChange(event) {
    const target = event.target;
    if (target instanceof Element && target.matches("select[data-filter]")) applyFilterControl(target);
  }

  function onCompositionEnd(event) {
    const target = event.target;
    if (!(target instanceof Element)) return;
    if (target.id === "search-input") {
      state.search.q = target.value;
      updateSearchResults();
    } else if (target.matches("input[data-filter]")) {
      applyFilterControl(target);
    }
  }

  function onSearchKeydown(event) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      moveSearchSelection(1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      moveSearchSelection(-1);
    } else if (event.key === "Enter") {
      event.preventDefault();
      chooseSearchResult();
    } else if (event.key === "Escape") {
      event.preventDefault();
      closeSearch();
    }
  }

  function onGlobalKeydown(event) {
    const key = String(event.key || "").toLowerCase();
    if ((event.ctrlKey || event.metaKey) && !event.altKey && key === "k") {
      event.preventDefault();
      if (searchDialog && searchDialog.open) {
        searchInput.focus();
        searchInput.select();
      } else {
        openSearch();
      }
      return;
    }
    if (event.key === "/" && !event.ctrlKey && !event.metaKey && !event.altKey) {
      if (!isEditableTarget(event.target) && !(searchDialog && searchDialog.open) && !(detailDialog && detailDialog.open) && !(sourceDialog && sourceDialog.open)) {
        event.preventDefault();
        openSearch();
      }
      return;
    }
    if (event.key === "Escape" && networkToggle && networkToggle.getAttribute("aria-expanded") === "true") {
      closeNetworkMenu({ focusToggle: true });
      return;
    }
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;
    const graphNode = target.closest('.graph-node[data-action="select-graph-node"]');
    if (graphNode && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      selectGraphNode(graphNode.dataset.nodeId, "svg");
    }
  }

  function bindDialogs() {
    searchDialog = byId("search-dialog");
    searchInput = byId("search-input");
    searchResults = byId("search-results");
    searchMeta = byId("search-meta");
    detailDialog = byId("detail-dialog");
    detailContent = byId("detail-content");
    sourceDialog = byId("source-dialog");
    apiInput = byId("api-url-input");
    apiError = byId("api-error");
    sourceSummary = byId("source-summary");

    if (searchInput) {
      searchInput.addEventListener("input", (event) => {
        if (event.isComposing) return;
        state.search.q = searchInput.value;
        updateSearchResults();
      });
      searchInput.addEventListener("keydown", onSearchKeydown);
    }
    if (searchDialog) {
      searchDialog.addEventListener("click", (event) => {
        if (event.target === searchDialog) closeSearch();
      });
      searchDialog.addEventListener("close", () => {
        state.search.q = "";
        state.search.items = [];
        state.search.total = 0;
        state.search.index = -1;
        if (searchInput) searchInput.value = "";
      });
    }
    if (detailDialog) {
      detailDialog.addEventListener("click", (event) => {
        if (event.target === detailDialog) closeDetail();
      });
      detailDialog.addEventListener("close", () => {
        state.detail = null;
        const target = state.detailReturnFocus;
        state.detailReturnFocus = null;
        if (target && document.contains(target) && typeof target.focus === "function") {
          try {
            target.focus({ preventScroll: true });
          } catch (_error) {
            // Ignore stale focus targets after route changes.
          }
        }
      });
    }
    if (sourceDialog) {
      sourceDialog.addEventListener("click", (event) => {
        if (event.target === sourceDialog) closeSourceDialog();
      });
      sourceDialog.addEventListener("close", () => {
        if (apiError) {
          apiError.hidden = true;
          apiError.textContent = "";
        }
      });
    }
    const apiForm = byId("api-form");
    if (apiForm) apiForm.addEventListener("submit", handleApiSubmit);
  }

  function bindEvents() {
    document.addEventListener("click", onDocumentClick);
    document.addEventListener("input", onDocumentInput);
    document.addEventListener("change", onDocumentChange);
    document.addEventListener("compositionend", onCompositionEnd);
    document.addEventListener("keydown", onGlobalKeydown);
    window.addEventListener("hashchange", onHashChange);
  }

  function init() {
    // Normalize an unknown deep link while keeping any query string such as ?api=.
    if (window.location.hash && window.location.hash.startsWith("#/")) {
      const rawKey = window.location.hash.slice(2).split(/[/?]/)[0].toLowerCase();
      if (!ROUTES[rawKey]) {
        try {
          window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}#/overview`);
        } catch (_error) {
          // History replacement is best-effort for restricted file:// contexts.
        }
      }
    }
    state.route = routeFromHash();
    initNetworkMenu();
    bindDialogs();
    bindEvents();
    if (byId("search-kbd") && /Mac|iPhone|iPad|iPod/i.test(navigator.platform || navigator.userAgent || "")) {
      byId("search-kbd").textContent = "⌘ K";
    }
    updateShellForRoute();
    updateShell();
    loadData({ initial: true });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();

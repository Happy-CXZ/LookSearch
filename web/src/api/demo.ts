import { ApiError } from "./client";

type DemoTable = {
  columns_meta: { name: string; comment?: string; column_key?: string }[];
  searchable: string[];
  copyable: string[];
  rows: Record<string, unknown>[];
};

const DEMO_TABLES: Record<string, DemoTable> = {};
let demoSession: { username: string; role: string } = { username: "demo", role: "admin" };

const LONG_ADDR = [
  "浙江省金华市东阳市吴宁街道西厢路168号阳光花园3幢2单元501室，靠近人民路公交站",
  "浙江省金华市东阳市白云街道世贸大道899号金华义乌交界物流园职工宿舍B区12号",
  "浙江省金华市东阳市南市街道南马大道东段126号老街区自建房二层，门牌较旧请电话联系",
  "浙江省金华市东阳市歌山镇歌山大道北侧工业园区职工之家6号楼308",
  "浙江省金华市东阳市横店镇华夏大道影视配套服务小区7栋1单元102，剧组临时居住证",
];

const LONG_WORK = [
  "东阳市某某电子科技有限公司（城南工业区）质检部，常日班，可电话至前台转接",
  "义乌国际商贸城三区二街某摊位个体经营，节假日较忙，下午以后联系较方便",
  "在家务农，农忙季节（春耕秋收）可能无法及时接听，请短信或联系家属",
  "东阳市某建筑安装工程队，目前在外地项目施工，预计月底回东阳",
];

const LONG_ALLERGY = [
  "青霉素类过敏（曾出现皮疹）；海鲜不明，自述吃虾后轻微瘙痒，未正式确诊",
  "无已知药物过敏史；花粉季节有过敏性鼻炎，不影响常规用药",
  "磺胺类药物过敏，就诊时请主动告知医师；无食物过敏记录",
  "自诉芒果过敏（口唇肿胀一次）；其余未详，建议皮试后用药",
];

const LONG_HISTORY = [
  "高血压病史5年，规律口服降压药物，血压控制尚可；2020年阑尾切除术；无糖尿病史",
  "2型糖尿病病史8年，二甲双胍治疗；2018年胆囊结石行腹腔镜胆囊切除；否认心脑血管事件",
  "慢性浅表性胃炎10余年，偶发反酸；无重大外伤史；否认肝炎结核",
  "支气管哮喘 childhood 起，吸入激素维持；无手术史；对烟雾敏感",
];

const LONG_REMARK = [
  "演示数据：该行为合成记录，不代表真实患者。用于测试表格冻结列、列宽、全显示换行与分页。",
  "重点关注：长期随访对象（演示）。下次复查建议完善血脂、肝肾功能。联系方式变更请及时更新。",
  "家庭签约服务对象（演示标记）。老年人，行动不便，上门随访优先联系家属电话。",
  "慢病管理在管（演示）。用药依从性一般，需加强健康教育，避免自行停药。",
];

const LONG_CHIEF = [
  "反复咳嗽咳痰伴活动后气促1周，加重2天，无高热，无胸痛，自服感冒药物效果不佳",
  "上腹部隐痛不适3天，进食后明显，伴反酸嗳气，无黑便，无体重明显下降",
  "头晕头痛反复发作半月，与体位变化关系不大，测血压偏高，否认肢体麻木",
  "腰部酸痛劳累后加重1月，向下肢放射不明显，无大小便障碍，外院贴膏无效",
  "发热1天，最高38.5℃，伴咽痛乏力，无呼吸困难，流行病学史阴性（演示）",
];

const LONG_DIAG = [
  "初步诊断：急性上呼吸道感染；医嘱：对症处理，多饮水休息，3日无好转复诊",
  "初步诊断：慢性胃炎急性发作？；建议胃镜进一步检查；暂予抑酸护胃治疗（演示）",
  "初步诊断：原发性高血压 2级；建议家庭血压监测；生活方式干预（演示数据）",
];

function initDemo() {
  if (Object.keys(DEMO_TABLES).length) return;

  const patients: Record<string, unknown>[] = [];
  const nations = ["汉族", "畲族", "回族", "苗族"];
  const bloods = ["A", "B", "O", "AB"];
  const marital = ["未婚", "已婚", "离异", "丧偶"];

  for (let i = 1; i <= 262; i++) {
    const idx = i % LONG_ADDR.length;
    patients.push({
      编号: i,
      姓名: `演示患者${String(i).padStart(3, "0")}`,
      身份证: `3307241990${String((i % 900) + 100).padStart(3, "0")}${String(i % 10000).padStart(4, "0")}`,
      电话: `138${String(i % 100000000).padStart(8, "0")}`,
      性别: i % 2 ? "男" : "女",
      年龄: 20 + (i % 60),
      婚姻状况: marital[i % marital.length],
      民族: nations[i % nations.length],
      血型: bloods[i % bloods.length],
      户籍地址: `浙江省金华市东阳市${["吴宁", "白云", "南市", "歌山", "横店"][i % 5]}街道户籍${i % 50}号`,
      现居地址: LONG_ADDR[idx],
      工作单位: LONG_WORK[i % LONG_WORK.length],
      联系人: `家属${String.fromCharCode(65 + (i % 5))}${i % 10}`,
      联系人电话: `139${String((i * 7) % 100000000).padStart(8, "0")}`,
      过敏史: LONG_ALLERGY[i % LONG_ALLERGY.length],
      既往史: LONG_HISTORY[i % LONG_HISTORY.length],
      建档日期: `2024-${String((i % 12) + 1).padStart(2, "0")}-${String((i % 28) + 1).padStart(2, "0")}`,
      责任医生: `演示医生${String.fromCharCode(65 + (i % 8))}`,
      备注: LONG_REMARK[i % LONG_REMARK.length],
    });
  }
  DEMO_TABLES["demo_患者信息"] = {
    columns_meta: [
      { name: "编号", column_key: "PRI" },
      { name: "姓名" },
      { name: "身份证" },
      { name: "电话" },
      { name: "性别" },
      { name: "年龄" },
      { name: "婚姻状况" },
      { name: "民族" },
      { name: "血型" },
      { name: "户籍地址" },
      { name: "现居地址" },
      { name: "工作单位" },
      { name: "联系人" },
      { name: "联系人电话" },
      { name: "过敏史" },
      { name: "既往史" },
      { name: "建档日期" },
      { name: "责任医生" },
      { name: "备注" },
    ],
    searchable: ["姓名", "身份证", "电话", "现居地址", "户籍地址", "工作单位", "过敏史", "既往史", "责任医生"],
    copyable: ["姓名", "电话", "年龄", "现居地址", "联系人", "联系人电话"],
    rows: patients,
  };

  const visits: Record<string, unknown>[] = [];
  const depts = ["内科", "外科", "儿科", "全科", "中医科", "妇产科", "急诊科"];
  for (let i = 1; i <= 187; i++) {
    visits.push({
      就诊号: i,
      患者编号: 1 + (i % 80),
      科室: depts[i % depts.length],
      就诊日期: `2025-${String((i % 12) + 1).padStart(2, "0")}-${String((i % 28) + 1).padStart(2, "0")}`,
      主诉: LONG_CHIEF[i % LONG_CHIEF.length],
      现病史摘要: `患者${i}，起病缓急如主诉，精神食眠一般，二便正常（演示合成病历摘要，用于测试长文本换行显示）。`,
      初步诊断: LONG_DIAG[i % LONG_DIAG.length],
      医师: `演示医生${String.fromCharCode(65 + (i % 10))}`,
      处方摘要: i % 3 ? "阿莫西林胶囊 0.5g tid × 5天；布洛芬 必要时" : "暂无处方，建议检查后再定（演示）",
      随访建议: "注意休息，多饮水，症状加重或出现高热、胸痛、呼吸困难等请及时复诊（演示数据）。",
    });
  }
  DEMO_TABLES["demo_就诊记录"] = {
    columns_meta: [
      { name: "就诊号", column_key: "PRI" },
      { name: "患者编号" },
      { name: "科室" },
      { name: "就诊日期" },
      { name: "主诉" },
      { name: "现病史摘要" },
      { name: "初步诊断" },
      { name: "医师" },
      { name: "处方摘要" },
      { name: "随访建议" },
    ],
    searchable: ["科室", "主诉", "现病史摘要", "初步诊断", "医师", "就诊日期"],
    copyable: ["科室", "就诊日期", "医师", "主诉"],
    rows: visits,
  };

  const drugs: Record<string, unknown>[] = [];
  const drugNames = ["阿莫西林胶囊", "布洛芬缓释胶囊", "氯化钠注射液", "葡萄糖注射液", "奥美拉唑肠溶胶囊"];
  for (let i = 1; i <= 94; i++) {
    drugs.push({
      编码: `D${String(i).padStart(5, "0")}`,
      通用名: drugNames[i % drugNames.length],
      商品名: `演示牌${drugNames[i % drugNames.length].slice(0, 2)}${i}`,
      规格: ["0.25g×24粒", "0.3g×20粒", "100ml", "250ml", "20mg×14粒"][i % 5],
      生产厂家: "某某制药股份有限公司（演示）浙江东阳物流园仓储直发",
      单价: (5 + (i % 50) * 1.2).toFixed(2),
      库存: (i * 13) % 500,
      备注: i % 4 ? "常温阴凉干燥保存，近效期6个月内优先出库（演示）" : "冷链药品，2-8℃保存，配送需保温箱",
    });
  }
  DEMO_TABLES["demo_药品目录"] = {
    columns_meta: [
      { name: "编码", column_key: "PRI" },
      { name: "通用名" },
      { name: "商品名" },
      { name: "规格" },
      { name: "生产厂家" },
      { name: "单价" },
      { name: "库存" },
      { name: "备注" },
    ],
    searchable: ["通用名", "商品名", "编码", "规格", "生产厂家"],
    copyable: ["通用名", "规格", "单价"],
    rows: drugs,
  };

  const labs: Record<string, unknown>[] = [];
  const items = ["血常规", "肝功能", "肾功能", "血糖", "血脂四项", "甲功三项"];
  for (let i = 1; i <= 121; i++) {
    labs.push({
      报告号: `L2026${String(i).padStart(6, "0")}`,
      检验项目: items[i % items.length],
      结果: `${((i % 200) / 10).toFixed(1)}`,
      单位: ["10^9/L", "U/L", "mmol/L", "μmol/L"][i % 4],
      参考范围: "详见化验单说明；不同实验室参考区间可能略有差异，请以本报告为准（演示）",
      检验结论: i % 2 ? "未见明显异常（演示）" : "部分指标偏高，建议结合临床复查，必要时专科会诊",
      状态: ["已出", "审核中", "已打印"][i % 3],
    });
  }
  DEMO_TABLES["demo_检验结果"] = {
    columns_meta: [
      { name: "报告号", column_key: "PRI" },
      { name: "检验项目" },
      { name: "结果" },
      { name: "单位" },
      { name: "参考范围" },
      { name: "检验结论" },
      { name: "状态" },
    ],
    searchable: ["检验项目", "报告号", "状态", "检验结论"],
    copyable: ["检验项目", "结果", "状态"],
    rows: labs,
  };
}

function matchRow(row: Record<string, unknown>, col: string, q: string): boolean {
  const v = row[col];
  if (v == null) return false;
  return String(v).toLowerCase().includes(q.toLowerCase());
}

function filterRows(
  table: string,
  body: Record<string, unknown>
): { rows: Record<string, unknown>[]; total: number } {
  initDemo();
  const spec = DEMO_TABLES[table];
  if (!spec) throw new ApiError("表不存在");
  let rows = [...spec.rows];
  const globalQ = body.global_search as string | null;
  if (globalQ) {
    const cols = spec.searchable;
    rows = rows.filter((r) => cols.some((c) => matchRow(r, c, globalQ)));
  }
  const colSearch = body.column_search as Record<string, string> | null;
  if (colSearch) {
    for (const [k, v] of Object.entries(colSearch)) {
      if (v) rows = rows.filter((r) => matchRow(r, k, v));
    }
  }
  const filters = body.column_filters as { column: string; values?: string[] }[] | null;
  if (filters?.length) {
    for (const f of filters) {
      const set = new Set((f.values || []).map(String));
      if (set.size) rows = rows.filter((r) => set.has(String(r[f.column] ?? "")));
    }
  }
  const sortCol = body.sort_column as string | null;
  const sortDir = (body.sort_direction as string) || "asc";
  if (sortCol) {
    rows.sort((a, b) => {
      const av = a[sortCol];
      const bv = b[sortCol];
      const cmp = String(av ?? "").localeCompare(String(bv ?? ""), "zh-CN", { numeric: true });
      return sortDir === "desc" ? -cmp : cmp;
    });
  }
  const total = rows.length;
  const page = Math.max(1, Number(body.page) || 1);
  const pageSize = Math.max(1, Number(body.page_size) || 100);
  const start = (page - 1) * pageSize;
  return { rows: rows.slice(start, start + pageSize), total };
}

function columnNames(table: string): Set<string> {
  initDemo();
  const spec = DEMO_TABLES[table];
  if (!spec) throw new ApiError("表不存在");
  return new Set(spec.columns_meta.map((c) => c.name));
}

export async function demoRequest<T>(
  method: string,
  path: string,
  body?: unknown,
  token?: string | null
): Promise<T> {
  initDemo();
  const isDataRead =
    path.includes("/column_values") ||
    path.includes("/query") ||
    path.includes("/meta/tables");
  if (!isDataRead) {
    await new Promise((r) => setTimeout(r, 80));
  }

  if (path === "/api/v1/auth/bootstrap" && method === "GET") {
    return {
      ok: true,
      client_ip: "127.0.0.1（演示）",
      bind_type: "hospital",
      bind_label: "演示卫生院（静态数据）",
      tenant: {
        tenant_id: 0,
        hospital_name: "演示卫生院（静态数据）",
        hospital_short_name: "演示",
        schema_name: "demo_schema",
      },
    } as T;
  }

  if (path === "/api/v1/auth/login" && method === "POST") {
    const b = body as { username?: string; password?: string };
    if (!b?.username?.trim() || !b?.password) {
      throw new ApiError("演示模式：请输入任意非空用户名和密码。");
    }
    demoSession = { username: b.username.trim(), role: "admin" };
    return {
      access_token: "demo-token",
      token_type: "bearer",
      expires_in_minutes: 9999,
      tenant_id: 0,
      schema_name: "demo_schema",
      hospital_name: "演示卫生院（静态数据）",
      hospital_short_name: "演示",
      username: b.username.trim(),
      role: "admin",
      is_bureau: false,
    } as T;
  }

  if (!token) throw new ApiError("未登录", 401);

  if (path === "/api/v1/auth/me" && method === "GET") {
    return {
      tenant_id: 0,
      schema_name: "demo_schema",
      hospital_name: "演示卫生院（静态数据）",
      hospital_short_name: "演示",
      username: demoSession.username,
      role: demoSession.role,
      is_bureau: false,
    } as T;
  }

  if (path === "/api/v1/meta/tables") {
    return {
      tables: Object.keys(DEMO_TABLES).map((name) => ({ name, comment: name })),
    } as T;
  }

  const colMatch = path.match(/^\/api\/v1\/meta\/tables\/([^/]+)\/columns$/);
  if (colMatch && method === "GET") {
    const t = decodeURIComponent(colMatch[1]);
    const spec = DEMO_TABLES[t];
    if (!spec) throw new ApiError("表不存在");
    return {
      columns: spec.columns_meta.map((c) => ({ ...c, comment: c.name })),
      pk_columns: spec.columns_meta.filter((c) => c.column_key === "PRI").map((c) => c.name),
    } as T;
  }

  const polMatch = path.match(/^\/api\/v1\/meta\/tables\/([^/]+)\/policies$/);
  if (polMatch && method === "GET") {
    const t = decodeURIComponent(polMatch[1]);
    const spec = DEMO_TABLES[t];
    if (!spec) throw new ApiError("表不存在");
    return {
      searchable_columns: spec.searchable,
      copyable_columns: spec.copyable,
      is_admin: demoSession.role === "admin",
    } as T;
  }

  const searchPut = path.match(/^\/api\/v1\/admin\/tables\/([^/]+)\/policies\/searchable$/);
  if (searchPut && method === "PUT") {
    const t = decodeURIComponent(searchPut[1]);
    const spec = DEMO_TABLES[t];
    if (!spec) throw new ApiError("表不存在");
    const cols = (body as { columns?: string[] }).columns || [];
    const allowed = columnNames(t);
    for (const c of cols) {
      if (!allowed.has(c)) throw new ApiError(`列「${c}」不存在`);
    }
    spec.searchable = [...cols];
    return { ok: true, searchable_columns: spec.searchable } as T;
  }

  const copyPut = path.match(/^\/api\/v1\/admin\/tables\/([^/]+)\/policies\/copyable$/);
  if (copyPut && method === "PUT") {
    const t = decodeURIComponent(copyPut[1]);
    const spec = DEMO_TABLES[t];
    if (!spec) throw new ApiError("表不存在");
    const cols = (body as { columns?: string[] }).columns || [];
    const allowed = columnNames(t);
    for (const c of cols) {
      if (!allowed.has(c)) throw new ApiError(`列「${c}」不存在`);
    }
    spec.copyable = [...cols];
    return { ok: true, copyable_columns: spec.copyable } as T;
  }

  const batchMatch = path.match(/^\/api\/v1\/data\/tables\/([^/]+)\/batch_options$/);
  if (batchMatch && method === "GET") {
    return { enabled: false, column: "title", values: [] } as T;
  }

  const cvMatch = path.match(/^\/api\/v1\/data\/tables\/([^/]+)\/column_values/);
  if (cvMatch && method === "GET") {
    const t = decodeURIComponent(cvMatch[1]);
    const u = new URL(path, "http://local");
    const col = u.searchParams.get("column") || "";
    const q = (u.searchParams.get("q") || "").trim().toLowerCase();
    const spec = DEMO_TABLES[t];
    if (!spec) throw new ApiError("表不存在");
    const counts = new Map<string, number>();
    for (const r of spec.rows) {
      const v = String(r[col] ?? "");
      if (q && !v.toLowerCase().includes(q)) continue;
      counts.set(v, (counts.get(v) || 0) + 1);
    }
    const items = [...counts.entries()]
      .map(([value, count]) => ({ value, count }))
      .sort((a, b) => b.count - a.count);
    return { column: col, total: items.length, items, values: items.map((i) => i.value) } as T;
  }

  const markMatch = path.match(/^\/api\/v1\/data\/tables\/([^/]+)\/mark_keys\/validate$/);
  if (markMatch && method === "POST") {
    const t = decodeURIComponent(markMatch[1]);
    const spec = DEMO_TABLES[t];
    const reqKeys = new Set(((body as { row_keys?: string[] })?.row_keys || []).map(String));
    const pk = spec?.columns_meta.filter((c) => c.column_key === "PRI").map((c) => c.name) || [];
    const cols = spec?.columns_meta.map((c) => c.name) || [];
    const valid: string[] = [];
    if (spec) {
      for (const row of spec.rows) {
        const parts = (pk.length ? pk : cols).map((c) => String(row[c] ?? "").trim());
        if (parts.some((p) => !p)) continue;
        const key = parts.join("\x1f");
        if (reqKeys.has(key)) valid.push(key);
      }
    }
    return { valid_keys: valid } as T;
  }

  const queryMatch = path.match(/^\/api\/v1\/data\/tables\/([^/]+)\/query$/);
  if (queryMatch && method === "POST") {
    const t = decodeURIComponent(queryMatch[1]);
    const { rows, total } = filterRows(t, (body || {}) as Record<string, unknown>);
    const b = body as { page?: number; page_size?: number };
    return {
      rows,
      total,
      page: b.page || 1,
      page_size: b.page_size || 100,
    } as T;
  }

  if (path === "/api/v1/auth/logout") return undefined as T;

  if (path === "/api/v1/auth/switch-tenant" && method === "POST") {
    return {
      tenant_id: 0,
      schema_name: "demo_schema",
      hospital_name: "演示卫生院（静态数据）",
      hospital_short_name: "演示",
    } as T;
  }

  throw new ApiError(`演示模式未实现: ${method} ${path}`);
}

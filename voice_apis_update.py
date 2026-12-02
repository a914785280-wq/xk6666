#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""voice_apis_update.py — 采集站自动探测与更新（v15）
从影视仓源 json + 内置候选池提取所有采集站 API，并发探测可用性
（API 能返回 JSON 且 search 有结果），生成 ~/.voice_apis.json 供
voice_director_fn.py 热加载。由 systemd user timer 每天 randomness 触发。

设计要点：
- 只验证 API 层可用性（元数据可访问），不逐个验证播放 CDN（区域封锁是播放层的事，脚本选源时会预检兜底）
- 白名单核心站永远保留（360zy/hongniu 等已知电视友好），新增站排后面
- 至少保留 3 个站，防止探测全失败时配置过短
"""
import json, urllib.request, urllib.parse, concurrent.futures, os, re, glob, time

HOME = os.path.expanduser("~")
OUT = os.path.join(HOME, ".voice_apis.json")
SRC_DIR = os.getenv("VD_M3U_DIR", "/vol1/1000/影视仓源")
UA = {"User-Agent": "Mozilla/5.0"}
PROBE_WORD = "西游记"  # 用热门片测搜索，几乎每个站都有

# 核心白名单（已知电视友好，永远排前且保留）
CORE = [
    ("360zy",   "https://360zy.com/api.php/provide/vod/at/json"),
    ("360zyzz", "https://360zyzz.com/api.php/provide/vod/at/json"),
    ("hongniu", "https://www.hongniuzy2.com/api.php/provide/vod/at/json"),
    ("maoyan",  "https://api.maoyanapi.top/api.php/provide/vod/at/json"),
]
# 扩展候选池（探测可用才纳入）
EXTRA = [
    ("量子", "https://lzizy1.com/api.php/provide/vod/at/json"),
    ("暴风", "https://app.bfzyapi.com/api.php/provide/vod/at/json"),
    ("ffzy", "https://api.ffzyapi.com/api.php/provide/vod/at/json"),
    ("光速", "https://api.guangsuapi.com/api.php/provide/vod"),
    ("hhzy", "https://hhzyapi.com/api.php/provide/vod"),
    ("ikun", "https://ikunzyapi.com/api.php/provide/vod"),
    ("jszy", "https://jszyapi.com/api.php/provide/vod"),
    ("dytt", "https://caiji.dyttzyapi.com/api.php/provide/vod"),
    ("lzi",  "https://cj.lziapi.com/api.php/provide/vod"),
    ("ffzy2", "https://ffzy.tv/api.php/provide/vod"),
    ("bfzy2", "https://bfzyapi.com/api.php/provide/vod"),
]

def normalize_api(u):
    """统一成 /provide/vod/at/json（多数 CMS 支持，保证返回 JSON）。
    剔除 /from/xxx 特殊路径（返回HTML非JSON，对脚本无用）。"""
    u = u.strip().rstrip("/")
    u = re.sub(r"\?ac=list.*$", "", u)
    if "/from/" in u:  # 特殊数据路径，跳过
        return ""
    m = re.match(r"(https?://[^/]+/api\.php/provide/vod)(/at/(?:json|xml))?.*$", u)
    if m:
        return m.group(1) + "/at/json"
    return ""

def collect_from_sources():
    """从影视仓源 json 里挖采集站 API（扩充候选池）。"""
    found = set()
    for f in glob.glob(os.path.join(SRC_DIR, "*.json")):
        try:
            txt = open(f, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        for m in re.findall(r"https?://[^\s\"'\\[\]{},]+api\.php/provide/vod[^\s\"'\\[\]{},]*", txt):
            found.add(normalize_api(m))
    return found

def probe(item):
    name, api = item
    sep = "&" if "?" in api else "?"
    url = api + sep + "ac=search&wd=" + urllib.parse.quote(PROBE_WORD)
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=8)
        d = json.loads(r.read(1_000_000).decode("utf-8", "ignore"))
        n = len(d.get("list") or [])
        return (name, api, n > 0, n)
    except Exception:
        return (name, api, False, 0)

def main():
    t0 = time.time()
    # 候选 = 白名单 + 扩展池 + 影视仓源挖出的（按域名去重，同域名只留一个）
    candidates = {api: name for name, api in CORE + EXTRA}
    seen_hosts = {}
    for name, api in CORE + EXTRA:
        host = re.sub(r"^https?://", "", api).split("/")[0]
        seen_hosts[host] = api
    for u in collect_from_sources():
        if not u:
            continue
        host = re.sub(r"^https?://", "", u).split("/")[0]
        if host in seen_hosts:  # 同域名已收录，跳过（不管 http/https 或路径差异）
            continue
        seen_hosts[host] = u
        candidates[u] = "src_" + re.sub(r"\W+", "", host.split(".")[0])[:8]
    # 探测全部
    items = list((n, a) for a, n in candidates.items())
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        results = list(ex.map(probe, items))
    core_names = {n for n, _ in CORE}
    ok_apis = []
    # 核心站永远在（即便本次探测失败，可能是临时抖动）；扩展站按探测结果
    for name, api, ok, n in results:
        if name in core_names or ok:
            ok_apis.append({"name": name, "api": api, "ok": True,
                            "probed": "Y" if ok else "CORE-KEEP", "hits": n})
    # 核心站排前，其余按命中数降序
    ok_apis.sort(key=lambda x: (0 if x["name"] in core_names else 1, -x["hits"]))
    if len(ok_apis) < 3:
        # 探测异常，回退默认保证服务可用
        ok_apis = [{"name": n, "api": a, "ok": True, "probed": "FALLBACK", "hits": 0}
                   for n, a in CORE]
    d = {"updated": time.strftime("%Y-%m-%d %H:%M:%S"),
         "probe_word": PROBE_WORD, "count": len(ok_apis), "apis": ok_apis}
    tmp = OUT + ".tmp"
    json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, OUT)  # 原子替换，避免脚本读到半截文件
    print(f"采集站更新完成: {len(ok_apis)}个可用 / 候选{len(candidates)}个 / 耗时{time.time()-t0:.1f}s")
    for x in ok_apis:
        print(f"  [{x['probed']:10}] {x['name']:10} {x['api']}")

if __name__ == "__main__":
    main()

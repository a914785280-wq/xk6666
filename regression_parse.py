#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析层回归测试：固定 12 条语音的正确解析预期。
用法: python3 regression_parse.py <模块文件路径>
在 v15 上跑会 FAIL（证明测试有效），改完的 v16 上必须全 PASS。"""
import sys, importlib.util, re

modpath = sys.argv[1] if len(sys.argv) > 1 else "voice_director_fn_v16.py"
spec = importlib.util.spec_from_file_location("vd", modpath)
vd = importlib.util.module_from_spec(spec); spec.loader.exec_module(vd)
# 兼容层：v15 还没有的新函数，用旧逻辑近似，便于在 v15 上暴露真实失败
if not hasattr(vd, "wanted_order"):
    vd.wanted_order = lambda v, hints: next((vd.order_num(h) for h in hints if vd.order_num(h)), None)
if not hasattr(vd, "is_incomplete"):
    vd.is_incomplete = lambda v: False

PASS = FAIL = 0
def chk(name, cond, detail=""):
    global PASS, FAIL
    if cond: PASS += 1; print(f"  PASS  {name}")
    else: FAIL += 1; print(f"  FAIL  {name}  <<< {detail}")

def terms_of(v): return [t for t, _ in vd.build_search_terms(v)]
def full_terms(v):
    t, _ = vd.build_corrected_terms(v); return [x for x, _ in t]
def actor_of(v): return vd.strip_actor_version(v)[1]
def cleaned_of(v): return vd.strip_actor_version(v)[0]

print("=" * 60); print("解析层回归测试 ·", modpath); print("=" * 60)

# 1 电影单播：纯片名，无演员/品类误伤
t = full_terms("我想看肖申克的救赎")
chk("肖申克-纯片名在搜索词", any("肖申克" in x for x in t), t)
chk("肖申克-不误判演员", actor_of("肖申克的救赎") == "", actor_of("肖申克的救赎"))
chk("肖申克-品类自动", vd.extract_category("我想看肖申克的救赎") is None)

# 2 天若有情电影版：品类=movie，搜索词含纯片名
v = "我想看天若有情电影版"
chk("天若有情-品类movie", vd.extract_category(v) == "movie", vd.extract_category(v))
chk("天若有情-纯片名在搜索词", any("天若有情" in x for x in full_terms(v)), full_terms(v))

# 3 庆余年第一部：序数=1，搜索词纯片名
v = "我想看庆余年第一部"
chk("庆余年第一部-序数1", vd.wanted_order(v, vd.extract_hints(v)) == 1, vd.wanted_order(v, vd.extract_hints(v)))
chk("庆余年第一部-纯片名", any("庆余年" in x for x in full_terms(v)), full_terms(v))

# 4 庆余年二：口语序数=2
v = "我想看庆余年二"
chk("庆余年二-序数2", vd.wanted_order(v, vd.extract_hints(v)) == 2, vd.wanted_order(v, vd.extract_hints(v)))

# 5 陈建斌版三国（修饰在前）：演员=陈建斌，搜索词=三国/三国演义
v = "播放陈建斌版三国"
chk("陈建斌三国-演员识别", actor_of(v) == "陈建斌", actor_of(v))
cl = cleaned_of(v)
chk("陈建斌三国-剥离后纯片名", "三国" in cl and "陈建斌" not in cl, cl)
chk("陈建斌三国-别名三国演义", any("三国演义" in x for x in full_terms(v)), full_terms(v))

# 6 三国演义陈建斌版本（修饰在后）：演员=陈建斌，搜索词=三国演义
v = "我想看三国演义陈建斌版本"
chk("三国陈建斌-演员识别", actor_of(v) == "陈建斌", actor_of(v))
cl = cleaned_of(v)
chk("三国陈建斌-剥离后纯片名", "三国演义" in cl and "陈建斌" not in cl, cl)

# 7 济公游本昌版本（名单外演员）：演员=游本昌，搜索词=济公
v = "我想看济公游本昌版本"
chk("济公游本昌-名单外演员识别", actor_of(v) == "游本昌", actor_of(v))
cl = cleaned_of(v)
chk("济公游本昌-剥离后纯片名", "济公" in cl and "游本昌" not in cl, cl)
chk("济公游本昌-搜索词不含演员名", not any("游本昌" in x for x in full_terms(v)), full_terms(v))

# 8/9 八六/八七年红楼梦：更正为1987，搜索词含红楼梦1987
for v in ("我想看八六版的红楼梦", "我想看八七年红楼梦"):
    t2, yinfo = vd.build_corrected_terms(v)
    chk(f"{v[-6:]}-年份更正1987", bool(yinfo) and yinfo["final"] == 1987, yinfo)
    chk(f"{v[-6:]}-搜索词含红楼梦1987", any("红楼梦1987" in x for x, _ in t2), [x for x,_ in t2][:3])

# 10 八五年的（语义不完整）：应识别为残缺，不硬搜
v = "我想看八五年的"
chk("八五年的-识别残缺", vd.is_incomplete(v) is True, vd.is_incomplete(v))

# 11/12 普通电影：搜索词正常
for v in ("我想看逃学威龙", "我想看监狱风云"):
    core = re.sub(r"^我想看", "", v)
    chk(f"{core}-纯片名在搜索词", any(core in x for x in full_terms(v)), full_terms(v))

print("=" * 60); print(f"结果: PASS={PASS}  FAIL={FAIL}")
sys.exit(1 if FAIL else 0)

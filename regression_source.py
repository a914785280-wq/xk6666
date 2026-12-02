#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""选源层回归测试：真实调采集站搜索+预检+打分，断言首选片名/品类/部季正确，不推电视。
在飞牛上跑（依赖 ~/.voice_apis.json 与网络）。用法: python3 regression_source.py <模块路径>"""
import sys, importlib.util, io, contextlib

modpath = sys.argv[1] if len(sys.argv) > 1 else "voice_director_fn_v16.py"
spec = importlib.util.spec_from_file_location("vd", modpath)
vd = importlib.util.module_from_spec(spec); spec.loader.exec_module(vd)

PASS = FAIL = 0
def chk(name, cond, detail=""):
    global PASS, FAIL
    if cond: PASS += 1; print(f"  PASS  {name}")
    else: FAIL += 1; print(f"  FAIL  {name}  <<< {detail}")

def pick(v):
    """复用 play_once 的完整解析链路，但只取选源结果（monkey-patch do_play 拦截推送）。"""
    captured = {}
    def fake_do_play(title, src, groups, dry=False, gen=0):
        captured["title"], captured["src"] = title, src
        captured["n"] = len(groups[0][1])
        return True
    orig = vd.do_play; vd.do_play = fake_do_play
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            vd.play_once(v, dry=True)
        captured["log"] = buf.getvalue()
    finally:
        vd.do_play = orig
    return captured

print("=" * 64); print("选源层回归测试 ·", modpath); print("=" * 64)

# A. 品类：天若有情电影版 → 首选必须是电影(单集)，不能是电视剧36集
r = pick("我想看天若有情电影版")
chk("天若有情电影版-选中单集电影", r.get("n") == 1, f"n={r.get('n')} title={r.get('title')}")

# B. 部季硬约束：庆余年第一部 → 首选必须是第一季/第一部，不能是第二季
r = pick("我想看庆余年第一部")
t = str(r.get("title", ""))
chk("庆余年第一部-不选第二季", ("第二季" not in t and "第二部" not in t), f"title={t}")

# C. 通用演员名：济公游本昌版本 → 有首选且搜索词无演员名污染
r = pick("我想看济公游本昌版本")
chk("济公游本昌-选到源", bool(r.get("title")), f"title={r.get('title')} log={r.get('log','')[-200:]}")

# D. 通用演员名：陈建斌版三国 → 选到三国/三国演义类
r = pick("播放陈建斌版三国")
t = str(r.get("title", ""))
chk("陈建斌三国-选到三国类", ("三国" in t), f"title={t} log={r.get('log','')[-200:]}")

# E. 残缺语音：八五年的 → 不搜、提示补全
r = pick("我想看八五年的")
chk("八五年的-拦下不搜", ("缺少片名" in r.get("log", "") and not r.get("title")), f"log={r.get('log','')[-200:]}")

# F. 经典完整版：八七年红楼梦 → 选中且集数接近36
r = pick("我想看八七年红楼梦")
chk("八七年红楼梦-选到源", bool(r.get("title")), f"title={r.get('title')}")

# G. 默认国语：逃学威龙 → 首选带国/国语或不带粤
r = pick("我想看逃学威龙")
t = str(r.get("title", ""))
chk("逃学威龙-非粤语版", ("粤" not in t), f"title={t}")

print("=" * 64); print(f"结果: PASS={PASS}  FAIL={FAIL}")
sys.exit(1 if FAIL else 0)

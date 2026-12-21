from __future__ import annotations
import argparse, glob, json, os, re

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "base-extracted-r2")
MEM_ROOT = r"E:\firegaze\data\merged-packs"

PHRASES = {
    "Settings":"设置", "Configuration":"配置", "Enable":"启用", "Disable":"停用",
    "Enabled":"已启用", "Disabled":"已停用", "Open":"打开", "Close":"关闭",
    "Cancel":"取消", "Confirm":"确认", "Apply":"应用", "Save":"保存",
    "Reload":"重新加载", "Reset":"重置", "Search":"搜索", "Clear":"清除",
    "Refresh":"刷新", "Update":"更新", "Delete":"删除", "Remove":"移除",
    "Add":"添加", "Edit":"编辑", "Import":"导入", "Export":"导出",
    "Options":"选项", "General":"常规", "Interface":"界面", "Language":"语言",
    "Help":"帮助", "Error":"错误", "Warning":"警告", "Unknown":"未知",
    "None":"无", "Yes":"是", "No":"否", "On":"开", "Off":"关",
    "Start":"开始", "Stop":"停止", "Play":"播放", "Pause":"暂停",
    "Back":"返回", "Forward":"前进", "Next":"下一个", "Previous":"上一个",
    "Title":"标题", "Name":"名称", "Description":"描述", "Status":"状态",
    "Version":"版本", "Current":"当前", "Default":"默认", "Selected":"已选择",
    "Active":"启用", "Inactive":"未启用", "Required":"必需", "Optional":"可选",
    "Loading":"加载中", "Available":"可用", "Details":"详情", "Page":"页面",
    "Home":"首页", "Actions":"动作", "Character":"角色", "Group":"小组",
    "Member":"成员", "Owner":"所有者", "Item":"物品", "Items":"物品",
    "Equipment":"装备", "Weapon":"武器", "Armor":"防具", "Level":"等级",
    "Time":"时间", "Date":"日期", "Count":"数量", "Total":"总计",
    "Minimum":"最小值", "Maximum":"最大值", "Value":"数值", "Amount":"金额",
    "Drag to a screen edge to dock, or away to float.":"拖到屏幕边缘停靠，拖开即可浮动。",
    "Click to pin.":"点击固定。", "Right-click for options.":"右键打开选项。",
    "No announcements yet.":"暂无公告。", "No recipes yet.":"暂无配方。",
    "Select an item.":"请选择物品。", "No class selected.":"未选择职业。",
    "Not enough AP.":"AP 不足。", "Save changes":"保存更改",
    "Discard changes":"放弃更改", "Loading item details":"正在加载物品详情",
    "Search designs or artist":"搜索设计或作者", "You can change this later in Settings.":"之后可在设置中更改。",
}
PHRASES = dict(sorted(PHRASES.items(), key=lambda kv: len(kv[0]), reverse=True))

def load_memory():
    mem = {}
    for p in glob.glob(os.path.join(MEM_ROOT, "*.json")):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        for x in d.get("entries", []) + d.get("resources", []) + d.get("attributes", []):
            o, t = x.get("Original", ""), (x.get("Translated") or "").strip()
            if o and t and o != t:
                mem.setdefault(o, t)
    return mem

def translate(s, mem):
    if not s or ("\ufffd" in s): return s
    if s in mem: return mem[s]
    if re.search(r"[\u3400-\u9fff]", s) and not re.search(r"[A-Za-z]{3,}", s): return s
    base, suffix = s, ""
    if "###" in s:
        base, tail = s.split("###", 1); suffix = "###" + tail
    if re.fullmatch(r"\s*(?:https?://\S+|/\S+|[A-Za-z_][A-Za-z0-9_.-]{1,}|[0-9%+_=.,:;()\[\]{}\s-]+)\s*", base): return s
    out = base
    for en, zh in PHRASES.items():
        # Avoid corrupting identifiers and words such as "Cannot" when a
        # short UI token ("No", "On", "Open") is present as a substring.
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 '&/.-]*[A-Za-z0-9]", en):
            pat = r"(?<![A-Za-z0-9_])" + re.escape(en) + r"(?![A-Za-z0-9_])"
        else:
            pat = re.escape(en)
        out = re.sub(pat, zh, out, flags=re.IGNORECASE)
    out = re.sub(r"\s{2,}", " ", out)
    return (out + suffix) if out != base else s

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, required=True)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--out", default="agent-translations-r2")
    args = ap.parse_args()
    mem = load_memory()
    outdir = os.path.join(ROOT, args.out, f"shard-{args.shard:02d}"); os.makedirs(outdir, exist_ok=True)
    stats = {"shard": args.shard, "packs": 0, "items": 0, "translated": 0, "errors": []}
    # Every extracted pack is a JSON file under one plugin directory.  The
    # filename is globally unique in the current extraction and is the key
    # used by merge_agent_translations.py.
    candidates = []
    for src in sorted(glob.glob(os.path.join(SRC, "*", "*.json"))):
        if os.path.basename(src) == "index.json": continue
        candidates.append((os.path.splitext(os.path.basename(src))[0], src))
    for i, (name, src) in enumerate(candidates):
        if i % args.workers != args.shard: continue
        try: d = json.load(open(src, encoding="utf-8"))
        except Exception as e: stats["errors"].append(f"{name}:source:{e}"); continue
        for sec in ("entries", "resources", "attributes"):
            for item in d.get(sec, []):
                o = item.get("Original") or item.get("Value") or ""
                stats["items"] += 1
                if not (item.get("Translated") or "").strip():
                    t = translate(o, mem)
                    if t != o:
                        item["Translated"] = t; item["Source"] = "agent-generic"; stats["translated"] += 1
        json.dump(d, open(os.path.join(outdir, name + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2); open(os.path.join(outdir, name + ".json"), "a", encoding="utf-8").write("\n")
        stats["packs"] += 1
    json.dump(stats, open(os.path.join(outdir, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(stats, ensure_ascii=False))

if __name__ == "__main__": main()

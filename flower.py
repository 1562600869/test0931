#!/usr/bin/env python3
import argparse
import json
import os
import uuid
from datetime import datetime, timedelta

DATA_PATH = os.path.expanduser("~/.pressed_flowers.json")

VALID_TYPES = ("叶片", "花朵", "果实", "种子", "蕨类")
VALID_STATUSES = ("新鲜", "压制中", "已完成")
STATUS_FLOW = {
    "新鲜": ("压制中",),
    "压制中": ("已完成",),
    "已完成": (),
}


def _load():
    if not os.path.exists(DATA_PATH):
        return []
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(records):
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


def cmd_add(args):
    if args.type not in VALID_TYPES:
        print(f"无效类型: {args.type}，可选: {', '.join(VALID_TYPES)}")
        return
    if args.status not in VALID_STATUSES:
        print(f"无效状态: {args.status}，可选: {', '.join(VALID_STATUSES)}")
        return
    try:
        datetime.strptime(args.collect_date, "%Y-%m-%d")
    except ValueError:
        print(f"无效日期格式: {args.collect_date}，需要 YYYY-MM-DD")
        return

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    records = _load()
    record = {
        "id": uuid.uuid4().hex[:8],
        "name": args.name,
        "type": args.type,
        "color": args.color,
        "collect_date": args.collect_date,
        "location": args.location,
        "status": args.status,
        "created_at": now_str,
        "status_updated_at": now_str,
    }
    records.append(record)
    _save(records)
    print(f"已添加标本: {record['name']} (ID: {record['id']})")


def cmd_update_status(args):
    if args.status not in VALID_STATUSES:
        print(f"无效状态: {args.status}，可选: {', '.join(VALID_STATUSES)}")
        return
    records = _load()
    found = False
    for r in records:
        if r["id"] == args.id:
            old = r["status"]
            if old == args.status:
                print(f"{r['name']} (ID: {r['id']}) 已是「{old}」状态，无需更新")
                return
            if args.status not in STATUS_FLOW[old]:
                allowed = "、".join(STATUS_FLOW[old]) if STATUS_FLOW[old] else "无（已完成状态不可更改）"
                print(f"状态流转不允许: {old} -> {args.status}。当前状态允许流转到: {allowed}")
                return
            r["status"] = args.status
            r["status_updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            found = True
            print(f"已更新 {r['name']} (ID: {r['id']}): {old} -> {args.status}")
            break
    if not found:
        print(f"未找到 ID: {args.id}")
        return
    _save(records)


def cmd_list(args):
    records = _load()
    if args.type:
        records = [r for r in records if r["type"] == args.type]
    if args.status:
        records = [r for r in records if r["status"] == args.status]
    if not records:
        print("没有匹配的记录")
        return
    print(f"{'ID':<10} {'名称':<12} {'类型':<6} {'颜色':<10} {'采集日期':<12} {'地点':<16} {'状态':<6} {'状态更新':<19}")
    print("-" * 97)
    for r in records:
        updated_at = r.get("status_updated_at", "-")
        print(
            f"{r['id']:<10} {r['name']:<12} {r['type']:<6} {r['color']:<10} "
            f"{r['collect_date']:<12} {r['location']:<16} {r['status']:<6} {updated_at:<19}"
        )
    print(f"\n共 {len(records)} 条记录")


def cmd_stats(args):
    records = _load()
    if not records:
        print("暂无记录")
        return

    type_counts = {}
    status_counts = {}
    month_counts = {}
    for r in records:
        t = r["type"]
        type_counts[t] = type_counts.get(t, 0) + 1
        s = r["status"]
        status_counts[s] = status_counts.get(s, 0) + 1
        m = r["collect_date"][:7]
        month_counts[m] = month_counts.get(m, 0) + 1

    print("=== 各类型数量 ===")
    for t in VALID_TYPES:
        if t in type_counts:
            print(f"  {t}: {type_counts[t]}")

    print("\n=== 各状态分布 ===")
    for s in VALID_STATUSES:
        if s in status_counts:
            print(f"  {s}: {status_counts[s]}")

    print("\n=== 按月份收集数量 ===")
    for m in sorted(month_counts):
        bar = "█" * month_counts[m]
        print(f"  {m}: {bar} {month_counts[m]}")


def cmd_remind(args):
    records = _load()
    pressing = [r for r in records if r["status"] == "压制中"]
    if not pressing:
        print("当前没有「压制中」的标本")
        return

    now = datetime.now()
    reminded = []
    for r in pressing:
        updated_at = r.get("status_updated_at") or r.get("created_at")
        try:
            update_dt = datetime.strptime(updated_at, "%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            continue
        days = (now - update_dt).days
        if days > 30:
            r["_days"] = days
            r["_updated_at"] = updated_at
            reminded.append(r)

    if not reminded:
        print("没有超过30天未更新的「压制中」标本，继续保持！")
        return

    print("⚠️  以下标本处于「压制中」超过30天未更新，可能已经干燥完成：\n")
    print(f"{'ID':<10} {'名称':<12} {'类型':<6} {'状态更新时间':<22} {'已压制天数':<10} {'地点':<16}")
    print("-" * 82)
    for r in sorted(reminded, key=lambda x: -x["_days"]):
        print(
            f"{r['id']:<10} {r['name']:<12} {r['type']:<6} {r['_updated_at']:<22} "
            f"{r['_days']:<10} {r['location']:<16}"
        )
    print(f"\n共 {len(reminded)} 条提醒")


def main():
    parser = argparse.ArgumentParser(description="标本制作管理工具")
    sub = parser.add_subparsers(dest="command")

    p_add = sub.add_parser("add", help="添加标本记录")
    p_add.add_argument("name", help="标本名称")
    p_add.add_argument("--type", required=True, help="类型：叶片/花朵/果实/种子/蕨类")
    p_add.add_argument("--color", required=True, help="颜色")
    p_add.add_argument("--collect-date", required=True, help="采集日期 YYYY-MM-DD")
    p_add.add_argument("--location", required=True, help="采集地点")
    p_add.add_argument("--status", required=True, help="状态：新鲜/压制中/已完成")

    p_upd = sub.add_parser("update-status", help="更新标本制作状态")
    p_upd.add_argument("id", help="标本 ID")
    p_upd.add_argument("--status", required=True, help="新状态：新鲜/压制中/已完成")

    p_list = sub.add_parser("list", help="按条件筛选标本")
    p_list.add_argument("--type", default=None, help="按类型筛选")
    p_list.add_argument("--status", default=None, help="按状态筛选")

    sub.add_parser("stats", help="统计各类型数量、状态分布、月度收集量")
    sub.add_parser("remind", help="提醒压制超过30天的标本")

    args = parser.parse_args()
    if args.command == "add":
        cmd_add(args)
    elif args.command == "update-status":
        cmd_update_status(args)
    elif args.command == "list":
        cmd_list(args)
    elif args.command == "stats":
        cmd_stats(args)
    elif args.command == "remind":
        cmd_remind(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

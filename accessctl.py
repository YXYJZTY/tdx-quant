"""管理谁能用数据源、随时关停。改完立即生效，不用重启服务。

用法（在仓库根目录跑）：
    python accessctl.py new <名字>       # 新建一个访问令牌，把 token 发给对方
    python accessctl.py list             # 列出所有令牌及启用状态
    python accessctl.py disable <名字>    # 掐掉某人（随时可 enable 恢复）
    python accessctl.py enable <名字>     # 恢复某人
    python accessctl.py revoke <名字>     # 彻底删除某人
    python accessctl.py rotate <名字>     # 换令牌（怀疑泄露时用，旧令牌立即失效）
    python accessctl.py off              # 一键全局关停（所有人立刻断）
    python accessctl.py on               # 恢复全局开放
"""

from __future__ import annotations

import argparse

import access_store


def cmd_new(name: str) -> None:
    token = access_store.add_client(name)
    print("已创建访问令牌：")
    print(f"  名字 : {name}")
    print(f"  token: {token}")
    print("把 token 发给对方。对方在 header 带 X-API-Key: <token> 即可调用。")


def cmd_list() -> None:
    state = access_store.load()
    print(f"全局开关: {'开放 (ON)' if state['enabled'] else '关停 (OFF)'}")
    clients = state["clients"]
    if not clients:
        print("（还没有任何访问令牌。用 new 创建。）")
        return
    print(f"{'名字':<20} {'状态':<10} token(前缀)")
    for name, c in clients.items():
        status = "启用" if c.get("enabled", True) else "已停用"
        print(f"{name:<20} {status:<10} {c.get('token', '')[:12]}…")


def _require_exists(name: str):
    state = access_store.load()
    if name not in state["clients"]:
        raise SystemExit(f"找不到名字：{name}（用 list 看现有令牌）")


def cmd_disable(name: str) -> None:
    _require_exists(name)
    access_store.set_client_enabled(name, False)
    print(f"已停用 {name}，对方下一次请求就会被拒。用 enable 可随时恢复。")


def cmd_enable(name: str) -> None:
    _require_exists(name)
    access_store.set_client_enabled(name, True)
    print(f"已恢复 {name}，下一次请求即生效。")


def cmd_revoke(name: str) -> None:
    _require_exists(name)
    access_store.remove_client(name)
    print(f"已彻底删除 {name}，该 token 永久失效。")


def cmd_rotate(name: str) -> None:
    _require_exists(name)
    token = access_store.rotate_token(name)
    print(f"已轮换 {name} 的令牌，新 token：{token}")
    print("旧 token 立即失效，记得把新的发给对方。")


def cmd_off() -> None:
    access_store.set_global(False)
    print("已全局关停：所有人的下一次请求都会被拒（含探活）。用 on 恢复。")


def cmd_on() -> None:
    access_store.set_global(True)
    print("已恢复全局开放，下一次请求即生效。")


def main() -> None:
    parser = argparse.ArgumentParser(description="管理数据源访问令牌")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_new = sub.add_parser("new", help="新建访问令牌")
    p_new.add_argument("name")
    sub.add_parser("list", help="列出令牌")
    for action in ("disable", "enable", "revoke", "rotate"):
        p = sub.add_parser(action, help=f"{action} 某令牌")
        p.add_argument("name")
    sub.add_parser("off", help="全局关停")
    sub.add_parser("on", help="恢复全局开放")

    args = parser.parse_args()
    access_store.init_if_missing()

    if args.cmd == "new":
        cmd_new(args.name)
    elif args.cmd == "list":
        cmd_list()
    elif args.cmd == "disable":
        cmd_disable(args.name)
    elif args.cmd == "enable":
        cmd_enable(args.name)
    elif args.cmd == "revoke":
        cmd_revoke(args.name)
    elif args.cmd == "rotate":
        cmd_rotate(args.name)
    elif args.cmd == "off":
        cmd_off()
    elif args.cmd == "on":
        cmd_on()


if __name__ == "__main__":
    main()

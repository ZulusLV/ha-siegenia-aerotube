#!/usr/bin/env python3
"""Test the AEROTUBE WebSocket API from any computer (needs: pip install aiohttp).

Examples:
  python aerotube_cli.py 192.168.1.50 -p PASSWORD dump
  python aerotube_cli.py 192.168.1.50 -p PASSWORD set '{"fanpower": 40, "automode": false}'
  python aerotube_cli.py 192.168.1.50 -p PASSWORD set '{"fanmode": "OUT"}'
  python aerotube_cli.py 192.168.1.50 -p PASSWORD off
  python aerotube_cli.py 192.168.1.50 -p PASSWORD watch      # print pushes/changes
  python aerotube_cli.py 192.168.1.50 -p PASSWORD raw getDeviceDetails
"""
import argparse
import asyncio
import importlib.util
import json
import logging
import pathlib

import aiohttp

_API = pathlib.Path(__file__).resolve().parent.parent / "custom_components" / "siegenia_aerotube" / "api.py"
_spec = importlib.util.spec_from_file_location("siegenia_api", _API)
api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(api)


def show(title, data):
    print(f"== {title}")
    print(json.dumps(data, indent=2, ensure_ascii=False))


async def main(args):
    async with aiohttp.ClientSession() as session:
        c = api.SiegeniaClient(args.host, args.user, args.password, session)
        try:
            if args.cmd == "dump":
                for name in ("getDevice", "getDeviceState", "getDeviceParams", "getDeviceDetails"):
                    show(name, await c.request(name))
            elif args.cmd == "set":
                show("setDeviceParams", await c.set_params(json.loads(args.arg)))
                await asyncio.sleep(1)
                show("getDeviceParams", await c.get_params())
            elif args.cmd in ("on", "off"):
                show(args.cmd, await c.set_active(args.cmd == "on"))
                show("getDeviceState", await c.get_state())
            elif args.cmd == "raw":
                params = json.loads(args.arg2) if args.arg2 else None
                show(args.arg, await c.request(args.arg, params))
            elif args.cmd == "watch":
                c.add_push_listener(lambda d: show("PUSH deviceParams", d))
                last = None
                print("Watching. Change something in the web UI or app; Ctrl+C to stop.")
                while True:
                    cur = await c.get_params()
                    cur.pop("clock", None)
                    if last is not None and cur != last:
                        diff = {k: cur.get(k) for k in set(cur) | set(last) if cur.get(k) != last.get(k)}
                        show("CHANGED", diff)
                    last = cur
                    await asyncio.sleep(3)
        finally:
            await c.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("host")
    p.add_argument("-u", "--user", default="admin")
    p.add_argument("-p", "--password", required=True)
    p.add_argument("-v", "--verbose", action="store_true", help="log every frame")
    p.add_argument("cmd", choices=["dump", "set", "on", "off", "raw", "watch"])
    p.add_argument("arg", nargs="?")
    p.add_argument("arg2", nargs="?")
    a = p.parse_args()
    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.WARNING)
    try:
        asyncio.run(main(a))
    except KeyboardInterrupt:
        pass

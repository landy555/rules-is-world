"""素材下载脚本（全项目唯一允许联网的代码，游戏运行路径零网络依赖）。

用法：
    ./.venv/bin/python -m tools.fetch_assets particle-pack

流程：抓取 kenney.nl 素材页 → 解析 data-download-id → 调 download-link 接口拿
签名直链 → 限时下载 zip → 解压挑选 PNG 到 assets/particles/ → 追加 docs/ASSETS.md。

任何一步失败立即报错退出（调用方降级为程序化生成，游戏本身不受影响）。
"""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSET_DIR = ROOT / "assets" / "particles"
ASSETS_MD = ROOT / "docs" / "ASSETS.md"

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
TIMEOUT = 30
MAX_ZIP_BYTES = 20 * 1024 * 1024

# 每个素材包挑选哪些文件（zip 内相对路径子串匹配）
PACKS: dict[str, dict] = {
    "particle-pack": {
        "license": "CC0 1.0 Universal (Public Domain)",
        "pick": [
            "PNG (Transparent)/star_08.png",
            "PNG (Transparent)/star_09.png",
            "PNG (Transparent)/circle_05.png",
            "PNG (Transparent)/light_01.png",
            "PNG (Transparent)/twirl_02.png",
            "PNG (Transparent)/spark_05.png",
        ],
    },
}


def _fetch(url: str, referer: str | None = None) -> bytes:
    # 用 curl 而非 urllib：本机代理对 Python TLS 握手不兼容，curl 能正常走代理
    cmd = ["curl", "-sL", "--fail", "--max-time", str(TIMEOUT), "-A", UA]
    if referer:
        cmd += ["-H", f"Referer: {referer}"]
    cmd.append(url)
    proc = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT + 10)
    if proc.returncode != 0:
        raise RuntimeError(f"curl 失败（exit {proc.returncode}）: {url}\n{proc.stderr.decode(errors='replace')}")
    return proc.stdout


def fetch_pack(slug: str) -> int:
    cfg = PACKS.get(slug)
    if cfg is None:
        print(f"未知素材包: {slug}（支持: {', '.join(PACKS)}）")
        return 2
    page_url = f"https://kenney.nl/assets/{slug}"
    print(f"[1/4] 抓取素材页 {page_url}")
    html = _fetch(page_url).decode("utf-8", errors="replace")
    m = re.search(r"data-download-id='([0-9a-f]+)'", html)
    if not m:
        print("失败：页面里找不到 data-download-id")
        return 1
    dl_id = m.group(1)
    print(f"[2/4] 取签名直链 download-link/{dl_id}")
    info = json.loads(_fetch(f"https://kenney.nl/download-link/{dl_id}", referer=page_url))
    zip_url = info["url"]
    print(f"[3/4] 下载 zip（上限 {MAX_ZIP_BYTES // (1024 * 1024)}MB，超时 {TIMEOUT}s）")
    data = _fetch(zip_url, referer=page_url)
    if len(data) > MAX_ZIP_BYTES or not data.startswith(b"PK"):
        print(f"失败：下载内容不是 zip 或超限（{len(data)} bytes）")
        return 1
    if not ASSET_DIR.exists():
        ASSET_DIR.mkdir(parents=True)
    saved: list[str] = []
    print("[4/4] 解压挑选文件")
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        for want in cfg["pick"]:
            hits = [n for n in names if n.endswith(want)]
            if not hits:
                print(f"  跳过（zip 内不存在）: {want}")
                continue
            src = hits[0]
            dest = ASSET_DIR / Path(src).name
            dest.write_bytes(zf.read(src))
            saved.append(dest.name)
            print(f"  {dest.relative_to(ROOT)}  ({dest.stat().st_size} bytes)")
    if not saved:
        print("失败：一个文件都没解出来")
        return 1
    _record_assets_md(slug, page_url, cfg["license"], saved)
    print(f"完成：{len(saved)} 个文件，来源与许可已写入 docs/ASSETS.md")
    return 0


def _record_assets_md(slug: str, page_url: str, license_: str, saved: list[str]) -> None:
    lines = []
    if not ASSETS_MD.exists():
        lines.append("# ASSETS.md — 外部素材来源与许可登记\n")
    lines.append(f"\n## {slug}（{__import__('datetime').date.today().isoformat()}）\n")
    lines.append(f"- 来源页面: {page_url}\n")
    lines.append(f"- 许可: {license_} — https://creativecommons.org/publicdomain/zero/1.0/\n")
    lines.append("- 文件（存于 assets/particles/）:\n")
    for name in saved:
        lines.append(f"  - `{name}` ← {page_url}（{license_}）\n")
    with ASSETS_MD.open("a", encoding="utf-8") as f:
        f.writelines(lines)


if __name__ == "__main__":
    sys.exit(fetch_pack(sys.argv[1] if len(sys.argv) > 1 else "particle-pack"))
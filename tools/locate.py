"""Match a local script to the WA2 Chinese text catalog. Python 3.9+."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unicodedata


ROOT = Path(__file__).resolve().parents[1]
EDITIONS = ("main", "mini", "special")


def fingerprint(text):
    text = unicodedata.normalize("NFKC", text).replace("\\n", "")
    text = "".join(text.split())
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sequence_digest(texts):
    encoded = json.dumps(texts, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def is_slot(text):
    """Strip only known resource slots in the supported comma-separated script format."""
    if not text.strip("\0 \r\n\t\u3000"):
        return False
    return not re.fullmatch(
        r"(?:\d{4}(?:_\d+)*|mv\d+|bak|grp|catch[23]?|lf3|[^\s]+\.(?:tga|amp|ani|bmp))",
        text, re.IGNORECASE | re.ASCII,
    )


def read_scene(edition, scene):
    if not re.fullmatch(r"[A-Za-z0-9_]+", scene):
        raise ValueError("无效的脚本名")
    path = ROOT / "scripts" / edition / (scene + ".jsonl")
    return [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines()]


def read_local(path, language, encoding):
    if path.suffix.lower() == ".txt":
        data = path.read_text(encoding=encoding).split(",")
    elif path.suffix.lower() == ".jsonl":
        data = [json.loads(s) for s in path.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    else:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            data = data[language]
    if not isinstance(data, list):
        raise ValueError("输入应包含一个文本数组或若干 JSONL 记录")
    rows = []
    for pos, value in enumerate(data):
        if isinstance(value, str):
            rows.append((pos, value))
        else:
            rows.append((value.get("i", pos), value[language]))
    if any(not isinstance(i, (int, str)) or not isinstance(text, str) for i, text in rows):
        raise ValueError("输入行的编号须为整数或字符串，台词须为字符串")
    if len({i for i, _ in rows}) != len(rows):
        raise ValueError("输入中有重复的目标编号")
    return rows


def match(rows, local, language, meta):
    key = "ja_key" if language == "ja" else "old_zh_key"
    original_order = (language == "ja" and sequence_digest([text for _, text in local]) == meta["ja_slots_sha256"])
    if original_order:
        return [dict(target=local[row["i"]][0], source=row["i"], status="exact", zh=row["zh"]) for row in rows]

    groups = defaultdict(list)
    ref = [row.get(key) for row in rows]
    for pos, value in enumerate(ref):
        if value:
            groups[value].append(pos)
    local = [(i, fingerprint(text)) for i, text in local if is_slot(text)]
    target = [value for _, value in local]
    results = []
    for pos, (identifier, value) in enumerate(local):
        choices = groups.get(value, [])
        result = {"target": identifier}
        if not choices:
            result["status"] = "unmatched"
        elif len(choices) == 1:
            row = rows[choices[0]]
            result.update(source=row["i"], status="unique", zh=row["zh"])
        else:
            # Compare nearest available lines on either side. Never pick an occurrence by ordinal.
            available = [step for step in (-1, 1) if 0 <= pos + step < len(target)]
            candidates = [c for c in choices if available and all(
                0 <= c + step < len(ref) and ref[c + step] == target[pos + step] for step in available)]
            if len(candidates) > 1:
                for radius in (2, 3):
                    neighbors = [s for s in (-radius, radius) if 0 <= pos + s < len(target)]
                    deeper = [c for c in candidates if all(
                        0 <= c+s < len(ref) and ref[c+s] == target[pos+s] for s in neighbors)]
                    if not deeper:
                        break
                    candidates = deeper
            if len(candidates) == 1:
                row = rows[candidates[0]]
                result.update(source=row["i"], status="context", zh=row["zh"])
            elif len({rows[c]["zh"] for c in choices}) == 1:
                result.update(status="same_translation", zh=rows[choices[0]]["zh"])
            else:
                result.update(status="ambiguous", candidates=[rows[c]["i"] for c in candidates or choices])
        results.append(result)
    return results


def overlay(args, info):
    from kcap import Archive
    archive = Archive(args.archive)
    if args.output.exists():
        raise ValueError("输出目录已存在，请指定一个新目录")
    if not args.output.parent.is_dir():
        raise ValueError("输出目录的上级目录不存在")
    scenes = {s: v for s, v in info[args.edition].items() if v["rows"]}
    with tempfile.TemporaryDirectory(dir=args.output.parent) as staging:
        out = Path(staging) / "generated"
        out.mkdir()
        for scene, meta in scenes.items():
            code = hashlib.sha256(archive.read(scene + ".bnr")).hexdigest()
            raw = archive.read(scene + ".txt")
            if code != meta["bnr_sha256"] or hashlib.sha256(raw).hexdigest() != meta["txt_sha256"]:
                raise ValueError(f"{scene} 的脚本版本不同，可用 match 按句匹配")
            ja = raw.decode("cp932").split(",")
            zh = ja.copy()
            for row in read_scene(args.edition, scene):
                if fingerprint(ja[row["i"]]) != row["ja_key"]:
                    raise ValueError(f"{scene}/{row['i']} 的日文指纹不符")
                zh[row["i"]] = row["zh"]
            result = {"bytecode": code, "aligned": True, "zh": zh, "ja": ja}
            (out / (scene + ".json")).write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        out.rename(args.output)
    print(f"已生成 {len(scenes)} 份 {args.edition} 剧本")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    overlay_parser = commands.add_parser("overlay", help="从匹配版本的日文 script.pak 生成双语引擎可读的文本")
    match_parser = commands.add_parser("match", help="给本地导出的日文或旧中文按句匹配新译")
    find_parser = commands.add_parser("find", help="不知道脚本名时，用完整的一句日文或旧译查出场景")
    find_parser.add_argument("--edition", choices=EDITIONS)
    find_parser.add_argument("--language", choices=("ja", "zh"), default="ja")
    find_parser.add_argument("--text", required=True)
    for sub in (overlay_parser, match_parser):
        sub.add_argument("--edition", choices=EDITIONS, required=True)
        sub.add_argument("--output", type=Path, required=True)
    overlay_parser.add_argument("--archive", type=Path, required=True)
    match_parser.add_argument("--scene", required=True)
    match_parser.add_argument("--input", type=Path, required=True)
    match_parser.add_argument("--language", choices=("ja", "zh"), default="ja")
    match_parser.add_argument("--encoding", default="cp932", help="逗号分槽 .txt 的编码")
    args = parser.parse_args()
    info = json.loads((ROOT / "index.json").read_text(encoding="utf-8"))
    if args.command == "find":
        if not args.text.strip():
            raise ValueError("请输入一条完整台词")
        target = fingerprint(args.text)
        key = "ja_key" if args.language == "ja" else "old_zh_key"
        found = 0
        for edition in (args.edition,) if args.edition else EDITIONS:
            for scene, meta in info[edition].items():
                if not meta["rows"]:
                    continue
                for row in read_scene(edition, scene):
                    if row.get(key) == target:
                        print(json.dumps(dict(edition=edition, scene=scene, i=row["i"], zh=row["zh"]), ensure_ascii=False))
                        found += 1
        if not found:
            sys.exit("未找到这条完整台词")
        return
    if args.command == "overlay":
        overlay(args, info)
        return
    rows = read_scene(args.edition, args.scene)
    local = read_local(args.input, args.language, args.encoding)
    result = match(rows, local, args.language, info[args.edition][args.scene])
    with args.output.open("x", encoding="utf-8", newline="\n") as fp:
        for row in result:
            fp.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(dict(Counter(x["status"] for x in result)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        sys.exit(str(error))

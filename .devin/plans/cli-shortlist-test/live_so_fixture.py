#!/usr/bin/env python3
"""Контролируемое расхождение in-memory/disk для FU1.

setup: выставляет sentinel в serialized-поле Comment GameConfig только в
памяти живого Editor, без сохранения ассета на диск.
reset: возвращает исходное значение и снимает dirty-флаг.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

PROJECT_PATH = "/Users/andrey.sachuk/BattleCity"
ASSET_PATH = "Assets/Configs/GameConfig.asset"
SENTINEL = "FU1_SENTINEL_LIVE_ONLY"
ORIGINAL_COMMENT = (
    "Общие правила Classic-режима: мир, движение, клетки, пули и правила боя.\n"
    "Значения — стартовый GameConfig.Default; тюнинг — в Debug Playground.\n"
    "Контекстное меню заголовка: Validate / Bake."
)
EXPECTED_DISK_SHA256 = "7a8334a83cebd9986c8c86ebf9802cbce3f3a98147e7f46a0103451ba6f8810e"

EXPECTED_DATA = {
    "WorldConfig": {
        "TickRate": 60,
        "MaxMapSize": 256,
        "TankSize": 2,
        "Epsilon": 0.0010000000474974513,
    },
    "MovementConfig": {
        "TankSpeed": 4.0,
        "WaterSpeedMultiplier": 0.5,
        "IceAcceleration": 8.0,
        "IceDeceleration": 6.0,
        "SnapDistance": 0.5,
    },
    "CellRulesConfig": {
        "BlockTank": "Brick, Stone",
        "BlockBullet": "Brick, Stone",
        "BulletDestroys": "Brick",
    },
    "ProjectileConfig": {
        "BulletSpeed": 12.0,
        "MaxBulletsPerTank": 1,
        "BulletSize": 1.0,
        "SubstepSize": 0.5,
        "MaxRange": 0.0,
    },
    "BattleRulesConfig": {
        "PlayerSlots": 2,
        "PlayerLives": 3,
        "EnemyTotal": 20,
        "MaxAliveEnemies": 4,
        "FriendlyFire": True,
        "ResultDelay": 1.0,
        "SpawningDuration": 2.0,
        "ClassicFinishPriority": {
            "Reasons": ["BaseDestroyed", "LivesExhausted", "AllEnemiesDestroyed"],
        },
    },
}


class FixtureError(RuntimeError):
    pass


def run_cli(*args):
    cmd = [
        "unity", "command", "--project-path", PROJECT_PATH,
        *args, "--format", "json",
    ]
    proc = subprocess.run(cmd, text=True, capture_output=True)
    if proc.returncode != 0:
        raise FixtureError(
            "unity command failed (%s): %s%s" % (
                proc.returncode, proc.stdout, proc.stderr))
    return proc.stdout.strip()


def json_lines(text):
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def live_comment():
    out = run_cli(
        "component", "get_fields", "--target", ASSET_PATH,
        "--field", "Comment", "--detail", "value")
    return json.loads(out)


def live_fields():
    out = run_cli(
        "component", "get_fields", "--target", ASSET_PATH)
    return {item["name"]: item.get("value") for item in json_lines(out)}


def validate_baseline_data(fields):
    problems = []
    if fields.get("key") != "config/game":
        problems.append("key")
    if fields.get("data") != EXPECTED_DATA:
        problems.append("data")
    if problems:
        raise FixtureError(
            "in-memory поля не совпадают с baseline: " + ", ".join(problems))


def set_comment(value):
    run_cli(
        "component", "set_field", "--target", ASSET_PATH,
        "--field", "Comment", "--value", value)


def eval_asset(code):
    out = run_cli("script", "eval", "--code", code)
    return json.loads(out)


def asset_dirty():
    code = (
        'using UnityEditor; using UnityEngine;'
        'var obj = AssetDatabase.LoadAssetAtPath<ScriptableObject>'
        f'("{ASSET_PATH}");'
        'return new { dirty = EditorUtility.IsDirty(obj) };'
    )
    return bool(eval_asset(code)["dirty"])


def clear_asset_dirty():
    code = (
        'using UnityEditor; using UnityEngine;'
        'var obj = AssetDatabase.LoadAssetAtPath<ScriptableObject>'
        f'("{ASSET_PATH}");'
        'EditorUtility.ClearDirty(obj);'
        'return new { dirty = EditorUtility.IsDirty(obj) };'
    )
    result = eval_asset(code)
    if result["dirty"]:
        raise FixtureError("EditorUtility.ClearDirty не снял dirty-флаг GameConfig")


def scene_states():
    return json_lines(run_cli("scene", "list_open"))


def dirty_scenes():
    return [s.get("path") or s.get("name") for s in scene_states() if s.get("isDirty")]


def disk_sha256():
    path = Path(PROJECT_PATH) / ASSET_PATH
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_disk_baseline():
    actual = disk_sha256()
    if actual != EXPECTED_DISK_SHA256:
        raise FixtureError(
            "disk GameConfig отличается от baseline: sha256 "
            f"{actual}, expected {EXPECTED_DISK_SHA256}")


def status():
    fields = live_fields()
    return {
        "project": PROJECT_PATH,
        "asset": ASSET_PATH,
        "sentinel": SENTINEL,
        "live_comment": fields.get("Comment"),
        "sentinel_active": fields.get("Comment") == SENTINEL,
        "asset_dirty": asset_dirty(),
        "dirty_scenes": dirty_scenes(),
        "disk_sha256": disk_sha256(),
        "disk_matches_baseline": disk_sha256() == EXPECTED_DISK_SHA256,
    }


def setup():
    validate_disk_baseline()
    if dirty_scenes():
        raise FixtureError("есть dirty scene, setup отменён")
    fields = live_fields()
    validate_baseline_data(fields)
    comment = fields.get("Comment")
    if comment == SENTINEL:
        print(json.dumps(status(), ensure_ascii=False, indent=1))
        return
    if asset_dirty():
        raise FixtureError("GameConfig уже dirty, setup отменён")
    if comment != ORIGINAL_COMMENT:
        raise FixtureError("Comment до setup не совпадает с baseline")
    set_comment(SENTINEL)
    fields = live_fields()
    if fields.get("Comment") != SENTINEL:
        raise FixtureError("sentinel не установлен во live-значении")
    validate_disk_baseline()
    validate_baseline_data(fields)
    print(json.dumps(status(), ensure_ascii=False, indent=1))


def reset():
    validate_disk_baseline()
    fields = live_fields()
    comment = fields.get("Comment")
    if comment not in (SENTINEL, ORIGINAL_COMMENT):
        raise FixtureError(
            "Comment не sentinel и не baseline; автоматический reset отменён")
    if comment == SENTINEL:
        set_comment(ORIGINAL_COMMENT)
    fields = live_fields()
    if fields.get("Comment") != ORIGINAL_COMMENT:
        raise FixtureError("baseline Comment не восстановлен во live-значении")
    validate_baseline_data(fields)
    clear_asset_dirty()
    validate_disk_baseline()
    result = status()
    if result["asset_dirty"]:
        raise FixtureError("GameConfig остался dirty после reset")
    if result["dirty_scenes"]:
        raise FixtureError(
            "после reset есть dirty scene: " + ", ".join(result["dirty_scenes"]))
    print(json.dumps(result, ensure_ascii=False, indent=1))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["setup", "reset", "status"])
    args = parser.parse_args()
    try:
        if args.action == "setup":
            setup()
        elif args.action == "reset":
            reset()
        else:
            print(json.dumps(status(), ensure_ascii=False, indent=1))
    except (FixtureError, KeyError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

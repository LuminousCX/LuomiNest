"""AvatarManifestManager 单元测试。

验证（对应 P1/P2 修复）：
1. Electron 端 imported-models.json（userData/live2d/，经 LUOMINEST_AVATAR_IMPORT_DIR
   注入）的兼容解析：legacy 格式 URL → path={type}/{host}/{file}，
   新格式 URL（host == type）→ path 原样；非法 type 记录跳过不炸；
2. 与原 imported-manifest.json 的聚合兼容：Electron 条目按 name 优先，旧条目保留；
3. builtin binding override 持久化（imported-manifest.json 的 binding_overrides
   扩展字段）：set override → 重建 manager 实例（重新 load）→ override 仍在；
4. 旧版 imported-manifest.json（无扩展字段）兼容读取。
"""
from __future__ import annotations

import json
from pathlib import Path

from app.schemas.avatar import AvatarBindingUpdate
from app.services.avatar_manifest import AvatarManifestManager, _electron_record_to_manifest


def _write_builtin_manifest(path: Path) -> None:
    """写一个最小 builtin manifest（一个带 binding 的 live2d 模型）。"""
    path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "models": [
                    {
                        "id": "builtin-live2d-llny",
                        "name": "Llny",
                        "type": "live2d",
                        "version": "cubism4",
                        "source": "builtin",
                        "path": "live2d/llny/llny.model3.json",
                        "thumbnail": None,
                        "tags": ["Default"],
                        "capabilities": {},
                        "binding": {
                            "voice": "zh-CN-XiaoxiaoNeural",
                            "voice_lang": "zh",
                            "expression_map": {"happy": "smile"},
                            "default_expression": "neutral",
                        },
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def _write_electron_imported(path: Path, records: list[dict]) -> None:
    """按 Electron desktop-pet.ts::saveImportedModels 的结构写 imported-models.json。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")


def _make_manager(tmp_path: Path) -> AvatarManifestManager:
    builtin_path = tmp_path / "avatar-manifest.json"
    _write_builtin_manifest(builtin_path)
    return AvatarManifestManager(
        builtin_path=builtin_path,
        imported_path=tmp_path / "imported-manifest.json",
        electron_imported_path=tmp_path / "live2d" / "imported-models.json",
    )


async def _imported_models(manager: AvatarManifestManager) -> list[str]:
    """取 manifest 中 imported 来源的模型 id 列表。"""
    models = await manager.list_models(source_filter="imported")
    return [m.id for m in models]


# ── Electron imported-models.json 解析 ─────────────────────────────────────


def test_electron_record_legacy_url_path_mapping():
    """live2d 导入的 legacy 格式 URL：模型名在 host 位 → path 前缀 {type}/。

    映射后渲染层 manifestPathToAvatarUrl 把 live2d/ 前缀剥掉还原为
    luominest-avatar://MyModel/... 协议 URL，协议在 imported base 命中磁盘文件。
    """
    record = {
        "id": "imported-1730000000000",
        "name": "MyModel",
        "url": "luominest-avatar://MyModel/MyModel.model3.json",
        "scale": 0.25,
        "type": "live2d",
        "tags": ["Imported"],
    }
    model = _electron_record_to_manifest(record)
    assert model.id == "imported-1730000000000"
    assert model.name == "MyModel"
    assert model.type == "live2d"
    assert model.source == "imported"
    assert model.path == "live2d/MyModel/MyModel.model3.json"
    assert model.tags == ["Imported"]
    assert model.binding is None


def test_electron_record_standard_url_path_mapping():
    """新格式 URL（host == type）：path 原样保留标准形态。"""
    record = {
        "id": "imported-png-foo",
        "name": "foo",
        "url": "luominest-avatar://png/foo/manifest.json",
        "scale": 1.0,
        "type": "png",
        "tags": [],
    }
    model = _electron_record_to_manifest(record)
    assert model.path == "png/foo/manifest.json"


def test_electron_record_encoded_url_keeps_raw():
    """percent-encode 过的 URL（导入端 encodeURIComponent 后的空格等）：
    path 保留原始编码形态，不做二次解码——协议层 decodeURIComponent 已按
    编码语义取 host/path，两层各自解码一次即全链路自洽。"""
    record = {
        "id": "imported-1730000000001",
        "name": "My Model",
        "url": "luominest-avatar://My%20Model/My%20Model.model3.json",
        "scale": 0.25,
        "type": "live2d",
        "tags": ["Imported"],
    }
    model = _electron_record_to_manifest(record)
    assert model.name == "My Model"
    assert model.path == "live2d/My%20Model/My%20Model.model3.json"


async def test_electron_imported_models_end_to_end(tmp_path):
    """imported-models.json → init → list_models 可列出该模型且 path 正确。"""
    manager = _make_manager(tmp_path)
    _write_electron_imported(
        tmp_path / "live2d" / "imported-models.json",
        [
            {
                "id": "imported-1730000000000",
                "name": "MyModel",
                "url": "luominest-avatar://MyModel/MyModel.model3.json",
                "scale": 0.25,
                "type": "live2d",
                "tags": ["Imported"],
            }
        ],
    )
    await manager.init()

    models = await manager.list_models(source_filter="imported")
    assert len(models) == 1
    assert models[0].name == "MyModel"
    assert models[0].path == "live2d/MyModel/MyModel.model3.json"


async def test_electron_imported_invalid_type_skipped(tmp_path):
    """非法 type 的记录只跳过该条，不影响其余条目加载。"""
    manager = _make_manager(tmp_path)
    _write_electron_imported(
        tmp_path / "live2d" / "imported-models.json",
        [
            {"id": "bad-1", "name": "bad", "url": "luominest-avatar://bad/x.json", "type": "not-a-type", "tags": []},
            {"id": "good-1", "name": "MyModel", "url": "luominest-avatar://MyModel/MyModel.model3.json", "type": "live2d", "tags": []},
        ],
    )
    await manager.init()
    assert await _imported_models(manager) == ["good-1"]


async def test_electron_imported_malformed_entries_tolerated(tmp_path):
    """非 dict 记录 / 非 list 文件 / JSON 损坏均降级为空，不抛异常。"""
    manager = _make_manager(tmp_path)
    electron_path = tmp_path / "live2d" / "imported-models.json"
    _write_electron_imported(electron_path, ["not-a-dict", 42])
    await manager.init()
    assert await _imported_models(manager) == []

    _write_electron_imported(electron_path, [])
    electron_path.write_text("{broken json", encoding="utf-8")
    await manager.init()
    assert await _imported_models(manager) == []


async def test_electron_imported_merges_with_legacy_manifest(tmp_path):
    """原 imported-manifest.json 条目保留；同名时 Electron 条目优先（去重）。"""
    manager = _make_manager(tmp_path)
    electron_path = tmp_path / "live2d" / "imported-models.json"
    imported_path = tmp_path / "imported-manifest.json"
    _write_electron_imported(
        electron_path,
        [
            {"id": "imported-1", "name": "MyModel", "url": "luominest-avatar://MyModel/MyModel.model3.json", "type": "live2d", "tags": []},
        ],
    )
    # 旧 manifest：一条与 Electron 同名（应被去重），一条独立（应保留）
    imported_path.parent.mkdir(parents=True, exist_ok=True)
    imported_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "models": [
                    {
                        "id": "imported-legacy-same-name",
                        "name": "MyModel",
                        "type": "live2d",
                        "source": "imported",
                        "path": "live2d/MyModel/old.model3.json",
                    },
                    {
                        "id": "imported-legacy-only",
                        "name": "LegacyOnly",
                        "type": "live2d",
                        "source": "imported",
                        "path": "live2d/LegacyOnly/LegacyOnly.model3.json",
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    await manager.init()
    ids = await _imported_models(manager)
    assert ids == ["imported-1", "imported-legacy-only"]


async def test_electron_imported_runtime_refresh(tmp_path):
    """运行时新导入可感知：init 时无 electron 文件，导入后 list_models 即列出。

    Electron 导入不经 HTTP 上报，工坊导入后 fetchManifest() → list_models 的
    mtime 惰性刷新是 /avatar/manifest 及时出现新条目的通路。
    """
    manager = _make_manager(tmp_path)
    await manager.init()
    assert await _imported_models(manager) == []

    # 模拟 Electron 运行时导入（主进程写 imported-models.json）
    _write_electron_imported(
        tmp_path / "live2d" / "imported-models.json",
        [
            {
                "id": "imported-runtime",
                "name": "RuntimeModel",
                "url": "luominest-avatar://RuntimeModel/RuntimeModel.model3.json",
                "scale": 0.25,
                "type": "live2d",
                "tags": [],
            }
        ],
    )
    ids = await _imported_models(manager)
    assert ids == ["imported-runtime"]


# ── builtin binding override 持久化（重启保持） ────────────────────────────


async def test_binding_override_persists_across_reload(tmp_path):
    """set binding override → 重建 service 实例（重新 load）→ override 仍在。"""
    manager = _make_manager(tmp_path)
    await manager.init()

    updated = await manager.update_binding(
        "builtin-live2d-llny",
        AvatarBindingUpdate(
            voice="zh-CN-YunxiNeural",
            expression_map={"happy": "laugh", "sad": "cry"},
        ),
    )
    assert updated is not None
    assert updated.voice == "zh-CN-YunxiNeural"
    assert updated.expression_map == {"happy": "laugh", "sad": "cry"}

    # override 已落盘到 imported-manifest.json 扩展字段
    raw = json.loads((tmp_path / "imported-manifest.json").read_text(encoding="utf-8"))
    assert raw["binding_overrides"]["builtin-live2d-llny"]["voice"] == "zh-CN-YunxiNeural"

    # 重建实例（模拟重启后重新 load）：override 从磁盘回读合并
    manager2 = _make_manager(tmp_path)
    await manager2.init()
    binding = await manager2.get_binding("builtin-live2d-llny")
    assert binding is not None
    assert binding.voice == "zh-CN-YunxiNeural"
    assert binding.expression_map == {"happy": "laugh", "sad": "cry"}
    # 未覆盖字段保留 manifest 原值
    assert binding.default_expression == "neutral"


async def test_binding_override_file_without_extension_field(tmp_path):
    """旧版 imported-manifest.json（无 binding_overrides 扩展字段）兼容读取。"""
    manager = _make_manager(tmp_path)
    imported_path = tmp_path / "imported-manifest.json"
    imported_path.parent.mkdir(parents=True, exist_ok=True)
    imported_path.write_text(
        json.dumps({"schema_version": "1.0", "models": []}, ensure_ascii=False),
        encoding="utf-8",
    )
    await manager.init()
    binding = await manager.get_binding("builtin-live2d-llny")
    assert binding is not None
    assert binding.voice == "zh-CN-XiaoxiaoNeural"


async def test_binding_override_invalid_entry_skipped(tmp_path):
    """扩展字段中的非法条目跳过，不影响其余 override 与 manifest 加载。"""
    manager = _make_manager(tmp_path)
    imported_path = tmp_path / "imported-manifest.json"
    imported_path.parent.mkdir(parents=True, exist_ok=True)
    imported_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "models": [],
                "binding_overrides": {
                    "builtin-live2d-llny": {"voice": "zh-CN-YunxiNeural"},
                    "builtin-broken": {"voice": 12345, "expression_map": "not-a-dict"},
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    await manager.init()
    binding = await manager.get_binding("builtin-live2d-llny")
    assert binding is not None
    assert binding.voice == "zh-CN-YunxiNeural"


async def test_delete_model_clears_persisted_override(tmp_path):
    """删除 imported 模型时其 override 一并清除并持久化。"""
    manager = _make_manager(tmp_path)
    await manager.init()
    model = _electron_record_to_manifest(
        {"id": "imported-1", "name": "MyModel", "url": "luominest-avatar://MyModel/MyModel.model3.json", "type": "live2d", "tags": []}
    )
    assert await manager.add_imported_model(model) is True
    await manager.update_binding("imported-1", AvatarBindingUpdate(voice="zh-CN-YunxiNeural"))
    assert await manager.delete_model("imported-1") is True

    manager2 = _make_manager(tmp_path)
    await manager2.init()
    raw = json.loads((tmp_path / "imported-manifest.json").read_text(encoding="utf-8"))
    assert "imported-1" not in raw.get("binding_overrides", {})
    assert await _imported_models(manager2) == []

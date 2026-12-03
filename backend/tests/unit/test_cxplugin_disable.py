"""CxPlugin 禁用真实语义回归测试（B2）。

此前 disable_plugin 仅改状态字段：事件照发、插件工具仍留在全局
tool_registry 可被 LLM 调用。现在：
- registry.dispatch_event 对非活跃（DISABLED/ERROR）插件跳过；
- 禁用时插件工具从 tool_registry 摘除并暂存对象，启用时原样回装。
"""

import pytest

from app.models.plugin import (
    CxEventType,
    CxPluginManifest,
    CxPluginMetadata,
    CxPluginStatus,
)
from app.runtime.plugin.cxplugin.lifecycle import CxPluginLifecycle
from app.runtime.plugin.cxplugin.registry import (
    CxHandlerEntry,
    CxPluginRegistry,
    luominest_plugin_registry,
)


def _make_registry_with(status: CxPluginStatus) -> tuple[CxPluginRegistry, list[dict]]:
    """构建带单个处理器的测试注册表，返回 (registry, 调用记录)。"""
    registry = CxPluginRegistry()
    calls: list[dict] = []

    async def handler(instance, event_data):
        calls.append(event_data)

    manifest = CxPluginManifest(id="fake_plugin", name="Fake")
    registry._plugins["fake_plugin"] = CxPluginMetadata(
        manifest=manifest,
        module_path="cx_plugins.fake_plugin.main",
        plugin_dir="/tmp/fake_plugin",
        status=status,
    )
    registry._instances["fake_plugin"] = object()
    registry.register_handler(
        CxHandlerEntry(
            plugin_id="fake_plugin",
            event_type=CxEventType.ON_PLUGIN_LOADED,
            handler=handler,
        )
    )
    return registry, calls


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,called",
    [
        (CxPluginStatus.ENABLED, True),
        (CxPluginStatus.LOADED, True),
        (CxPluginStatus.DISABLED, False),
        (CxPluginStatus.ERROR, False),
    ],
)
async def test_dispatch_event_skips_inactive_plugin(status, called):
    """禁用/出错插件的处理器必须被跳过；LOADED/ENABLED 正常分发。"""
    registry, calls = _make_registry_with(status)
    await registry.dispatch_event(CxEventType.ON_PLUGIN_LOADED, {"k": "v"})
    assert (len(calls) == 1) is called


class _FakeContext:
    def __init__(self, tool_names):
        self._names = list(tool_names)

    def get_registered_tool_names(self):
        return list(self._names)


class _FakePlugin:
    def __init__(self, context):
        self.context = context


class _FakeTool:
    def __init__(self, name):
        self.name = name


@pytest.mark.asyncio
async def test_disable_stashes_and_unregisters_tools():
    """禁用摘除工具：tool_registry 中不可见，对象进入暂存。"""
    from app.core.tools import tool_registry

    tool = _FakeTool("fake_disabled_tool")
    tool_registry.register(tool)  # type: ignore[arg-type]
    lifecycle = CxPluginLifecycle()
    fake = _FakePlugin(_FakeContext(["fake_disabled_tool"]))
    luominest_plugin_registry._instances["fake_plugin_tools"] = fake
    try:
        await lifecycle._stash_and_unregister_tools("fake_plugin_tools")
        assert tool_registry.get("fake_disabled_tool") is None
        assert lifecycle._disabled_tool_stash["fake_plugin_tools"] == [tool]
    finally:
        tool_registry.unregister("fake_disabled_tool")
        luominest_plugin_registry._instances.pop("fake_plugin_tools", None)
        lifecycle._disabled_tool_stash.pop("fake_plugin_tools", None)


@pytest.mark.asyncio
async def test_enable_restores_stashed_tools():
    """启用回装工具：暂存清空，tool_registry 恢复可见。"""
    from app.core.tools import tool_registry

    tool = _FakeTool("fake_stashed_tool")
    lifecycle = CxPluginLifecycle()
    lifecycle._disabled_tool_stash["fake_plugin_tools"] = [tool]
    try:
        lifecycle._restore_stashed_tools("fake_plugin_tools")
        assert tool_registry.get("fake_stashed_tool") is tool
        assert "fake_plugin_tools" not in lifecycle._disabled_tool_stash
    finally:
        tool_registry.unregister("fake_stashed_tool")

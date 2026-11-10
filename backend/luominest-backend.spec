# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for LuomiNest backend.
Bundles the FastAPI backend (main.py + app package) into a single executable.
Voice/STT providers that depend on heavy native libs (torch, faster-whisper,
sherpa-onnx, funasr) are NOT bundled by default - they are lazily imported
at runtime inside try/except blocks, so the backend starts fine without them.
Users who need local voice features should install the `voice` extra into the
runtime environment next to the executable.
"""
import sys
from pathlib import Path
block_cipher = None
# Project root (backend/)
PROJECT_ROOT = Path(SPECPATH)
# 后端 exe 图标（Windows），使任务管理器/通知显示项目图标而非默认图标
ICON_PATH = str(PROJECT_ROOT.parent / 'frontend' / 'resources' / 'icon.ico')
if not Path(ICON_PATH).exists():
    ICON_PATH = None
# ---------------------------------------------------------------------------
# Hidden imports - modules that PyInstaller's static analysis can't detect
# because they are imported dynamically via importlib / importlib.import_module
# or inside try/except blocks.
# ---------------------------------------------------------------------------
hiddenimports = [
    # --- FastAPI / Starlette / Pydantic ---
    'fastapi',
    'fastapi.middleware.cors',
    'fastapi.responses',
    'starlette.responses',
    'starlette.routing',
    'starlette.middleware',
    'pydantic',
    'pydantic_settings',
    'pydantic.fields',
    # --- Uvicorn ---
    'uvicorn',
    'uvicorn.logging',
    'uvicorn.loops',
    'uvicorn.loops.auto',
    'uvicorn.protocols',
    'uvicorn.protocols.http',
    'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets',
    'uvicorn.protocols.websockets.auto',
    'uvicorn.lifespan',
    'uvicorn.lifespan.on',
    # --- Database ---
    'aiosqlite',
    'sqlalchemy',
    'sqlalchemy.dialects.sqlite',
    'sqlalchemy.dialects.sqlite.aiosqlite',
    # postgresql 方言 / asyncpg / pgvector / redis 已移除：app 代码 0 处 import，
    # 属"未来分布式"占位；真做分布式时随 pyproject 的分布式 extras 一并恢复
    # --- MQTT ---
    'paho.mqtt.client',
    # --- HTTP / WebSocket clients ---
    'httpx',
    'aiohttp',
    'websockets',
    # LLM SDK（openai/anthropic）已移除：接入层为自研 httpx 适配器，SDK 零引用
    # --- Auth / crypto ---
    'cryptography',
    'jose',
    'passlib',
    'passlib.handlers.bcrypt',
    # --- Document parsing ---
    'fitz',            # PyMuPDF
    'docx',            # python-docx
    # --- Utils ---
    'loguru',
    'tenacity',
    'numpy',
    'apscheduler',
    'apscheduler.triggers.interval',
    'apscheduler.triggers.cron',
    'apscheduler.triggers.date',
    'edge_tts',
    'mcp',
    # --- Sherpa-ONNX TTS（离线 TTS 引擎，含 native lib）---
    'sherpa_onnx',
    'soundfile',
    # --- App internal packages (dynamically imported in app_factory lifespan) ---
    'app.core.tools',
    'app.core.tools.builtin',
    'app.core.tools.mcp',
    'app.core.tools.mcp.manager',
    'app.core.scheduler',
    'app.core.scheduler.manager',
    'app.core.workflow',
    'app.core.workflow.register_tools',
    'app.engines.memory',
    'app.infrastructure.database.conversation_store',
    'app.infrastructure.database.json_store',
    'app.services.platform_router',
    'app.services.cleanup_service',
    'app.runtime.platform.registry',
    'app.runtime.provider.tts',
    'app.runtime.provider.tts.tts_registry',
    'app.runtime.provider.stt',
    'app.runtime.provider.llm',
]
# ---------------------------------------------------------------------------
# Packages to exclude - heavy / unused / platform-specific
# ---------------------------------------------------------------------------
excludes = [
    # Heavy ML stack - not bundled by default. Voice providers fall back
    # gracefully when these are missing (try/except in their modules).
    'torch',
    'torchaudio',
    'torchvision',
    'transformers',
    'tokenizers',
    'whisper_cpp_python',
    'faster_whisper',
    'funasr',
    'modelscope',
    'sounddevice',
    'pyaudio',
    # Optional DB drivers probed by SQLAlchemy's hook but not used here.
    # Project uses aiosqlite (SQLite) + asyncpg (PostgreSQL) only.
    'pysqlite2',
    'MySQLdb',
    'mysql',
    'psycopg2',
    # Test / lint tooling - never needed at runtime
    'pytest',
    'pytest_asyncio',
    'pytest_cov',
    'ruff',
    'mypy',
    # Misc
    'tkinter',
    'matplotlib',
    'IPython',
    'notebook',
    'jupyter',
    # PyGObject / GTK - not used by LuomiNest. PyInstaller's hook-gi.py
    # unconditionally queries pygobject metadata at hook-load time and crashes
    # when pygobject is absent. Excluding 'gi' prevents the hook from firing.
    'gi',
    'pygobject',
    # --- 2026-11 依赖治理：venv 存在但 app 零引用，显式排除防止被第三方传递
    # import 拖进产物（python-a2a 曾连带拖入 botocore/flask，见旧 dist 清单）---
    'python_a2a',            # A2A 可选依赖（a2a_tool.py 有 ImportError 降级分支）
    'openai',                # LLM 接入为自研 httpx 适配器，SDK 零引用
    'anthropic',
    'PIL',                   # pillow 死依赖，app/plugins/skills 0 处 import
    'boto3',
    'botocore',
    'flask',
    'langchain',
    'langchain_core',
    'langchain_protocol',
    'onnxruntime',           # pymupdf 2.x 拖挂件，已钉回 1.x
    'networkx',
    'pymupdf4llm',           # venv 内独立包，app 0 处 import
    # 打包环境的构建/测试工具，运行时永远用不到
    # （注意：'wheel' 不能加 —— PyInstaller 的 setuptools vendored-alias 钩子
    #   会向 wheel 建别名，排除它会让 Analysis 直接抛 ValueError）
    'pip',
    'coverage',
]
# UPX 排除：压缩这些 DLL 会导致杀软误报（libcrypto/libssl）或运行时加载异常
# （vcruntime / python 解释器 DLL 需保持原始布局）。名称取自 dist/_internal 实际清单。
upx_exclude = [
    'vcruntime140.dll',
    'vcruntime140_1.dll',
    'msvcp140.dll',
    'python3.dll',
    'python314.dll',
    'libcrypto-3.dll',
    'libssl-3.dll',
    'libffi-8.dll',
    'ucrtbase.dll',
    'sqlite3.dll',
]
# ---------------------------------------------------------------------------
# Data files - ship config templates so the executable can run standalone
# ---------------------------------------------------------------------------
# 内置皮套清单：工坊 UI 以 /avatar/manifest 为单一真相源，缺此文件打包版内置模型
# 全部不可见（且旧版后端只会静默返回空清单，前端无任何报错），这里直接硬失败
_avatar_manifest = PROJECT_ROOT / 'app' / 'data' / 'avatar-manifest.json'
if not _avatar_manifest.exists():
    raise SystemExit(
        f'[spec] FATAL: bundled avatar manifest not found: {_avatar_manifest}. '
        'Check that .gitignore does not exclude backend/app/data/avatar-manifest.json.'
    )
# 插件/技能目录按文件收集并带过滤：跳过 */data/ 段（插件运行时数据目录，cxplugin
# 的 get_data_dir() 会按需自动重建）、__pycache__、.git 与 *.pyc —— 避免把
# plugins/cxp-pdf-reader/data/uploads 里约 20MB 的用户上传 PDF/DOCX（隐私+体积）打进发行包
_DATA_SKIP_DIRS = {'data', '__pycache__', '.git'}


def _collect_tree(root: Path, dest: str) -> list[tuple[str, str]]:
    """Collect (src_file, dest_dir) entries under root, skipping runtime data,
    caches and VCS internals."""
    entries: list[tuple[str, str]] = []
    if not root.exists():
        return entries
    for path in sorted(root.rglob('*')):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(seg in _DATA_SKIP_DIRS for seg in rel.parts):
            continue
        if path.suffix == '.pyc':
            continue
        parent = rel.parent.as_posix()
        entries.append((str(path), dest if parent == '.' else f'{dest}/{parent}'))
    return entries


datas = [
    (str(PROJECT_ROOT / 'config'), 'config'),
    (str(_avatar_manifest), 'app/data'),
    (str(PROJECT_ROOT.parent / 'LICENSE'), '.'),
]
datas += _collect_tree(PROJECT_ROOT / 'plugins', 'plugins')
datas += _collect_tree(PROJECT_ROOT / 'skills', 'skills')
# Filter out paths that don't exist (keeps spec robust on partial checkouts)
datas = [(src, dst) for src, dst in datas if Path(src).exists()]
a = Analysis(
    [str(PROJECT_ROOT / 'main.py')],
    pathex=[str(PROJECT_ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='luominest-backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=upx_exclude,
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON_PATH,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=upx_exclude,
    name='luominest-backend',
)

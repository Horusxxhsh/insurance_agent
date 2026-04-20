from __future__ import annotations

from pathlib import Path
from typing import Any

from insurance_agent.config import get_settings


class GraphRAGService:
    def __init__(self) -> None:
        settings = get_settings()
        self.root = self._resolve_root(settings.graphrag_root)
        self.community_level = settings.graphrag_community_level

    @staticmethod
    def _resolve_root(root: str) -> Path:
        path = Path(root).expanduser()
        if path.is_absolute():
            return path
        project_root = Path(__file__).resolve().parents[3]
        return (project_root / path).resolve()

    def _ensure_root(self) -> None:
        if not self.root.exists():
            raise FileNotFoundError(
                f"GraphRAG 根目录不存在: {self.root}。请先按执行文件.md安装并构建GraphRAG索引。"
            )

    def _ensure_settings(self) -> None:
        settings_file = self.root / "settings.yaml"
        if not settings_file.exists():
            raise FileNotFoundError(
                f"未找到 GraphRAG 配置文件: {settings_file}。请先执行 graphrag init。"
            )

    def _make_serializable(self, value: Any) -> Any:
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, Path):
            return str(value)
        if isinstance(value, dict):
            return {str(key): self._make_serializable(val) for key, val in value.items()}
        if isinstance(value, (list, tuple, set)):
            return [self._make_serializable(item) for item in value]
        class_name = value.__class__.__name__
        if class_name == "DataFrame":
            return value.to_dict(orient="records")
        if class_name == "Series":
            return value.to_dict()
        if hasattr(value, "to_dict"):
            try:
                return self._make_serializable(value.to_dict())
            except Exception:
                pass
        return str(value)

    def local_search(self, query: str) -> dict[str, Any]:
        self._ensure_root()
        self._ensure_settings()
        try:
            from graphrag.cli.query import run_local_search
        except ImportError as exc:  # pragma: no cover
            raise ImportError("未安装 graphrag 包，请先执行 pip install -r requirements.txt") from exc
        response, context = run_local_search(
            data_dir=None,
            root_dir=self.root,
            community_level=self.community_level,
            response_type="Multiple Paragraphs",
            streaming=False,
            query=query,
            verbose=False,
        )
        return {
            "mode": "local",
            "response": self._make_serializable(response),
            "context": self._make_serializable(context),
        }

    def global_search(self, query: str) -> dict[str, Any]:
        self._ensure_root()
        self._ensure_settings()
        try:
            from graphrag.cli.query import run_global_search
        except ImportError as exc:  # pragma: no cover
            raise ImportError("未安装 graphrag 包，请先执行 pip install -r requirements.txt") from exc
        response, context = run_global_search(
            data_dir=None,
            root_dir=self.root,
            community_level=self.community_level,
            dynamic_community_selection=False,
            response_type="Multiple Paragraphs",
            streaming=False,
            query=query,
            verbose=False,
        )
        return {
            "mode": "global",
            "response": self._make_serializable(response),
            "context": self._make_serializable(context),
        }

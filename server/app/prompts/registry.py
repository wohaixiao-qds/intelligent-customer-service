from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PROMPT_VERSION = "v1"
_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
_STATE_FILE = Path(__file__).resolve().parent / "states.json"


@dataclass(frozen=True, slots=True)
class PromptTemplate:
    name: str
    version: str
    body: str
    path: Path


@dataclass(frozen=True, slots=True)
class PromptState:
    name: str
    published_version: str
    available_versions: list[str]
    rollout_version: str | None
    rollout_percentage: int


class PromptRegistry:
    def __init__(
        self,
        template_dir: Path | None = None,
        state_file: Path | None = None,
    ) -> None:
        self.template_dir = template_dir or _TEMPLATE_DIR
        self.state_file = state_file or _STATE_FILE
        self._cache: dict[tuple[str, str], PromptTemplate] = {}

    def get(
        self,
        name: str,
        version: str | None = None,
        *,
        selector: str | None = None,
    ) -> PromptTemplate:
        resolved_version = version or self.resolve_version(name, selector=selector)
        cache_key = (name, resolved_version)
        if cache_key in self._cache:
            return self._cache[cache_key]

        path = self.template_dir / f"{name}.{resolved_version}.txt"
        if not path.exists():
            raise KeyError(f"Prompt template not found: {name}@{resolved_version}")

        template = PromptTemplate(
            name=name,
            version=resolved_version,
            body=path.read_text(encoding="utf-8").strip(),
            path=path,
        )
        self._cache[cache_key] = template
        return template

    def list_states(self) -> list[PromptState]:
        return [
            self.get_state(name)
            for name in sorted(
                {
                    path.stem.rsplit(".", 1)[0]
                    for path in self.template_dir.glob("*.txt")
                }
            )
        ]

    def get_state(self, name: str) -> PromptState:
        available_versions = self._list_available_versions(name)
        if not available_versions:
            raise KeyError(f"Prompt template not found: {name}")

        state_data = self._load_state_data().get(name, {})
        published_version = str(state_data.get("published_version") or DEFAULT_PROMPT_VERSION)
        rollout_version_raw = state_data.get("rollout_version")
        rollout_version = str(rollout_version_raw) if rollout_version_raw is not None else None
        rollout_percentage = int(state_data.get("rollout_percentage") or 0)
        return PromptState(
            name=name,
            published_version=published_version,
            available_versions=available_versions,
            rollout_version=rollout_version,
            rollout_percentage=rollout_percentage,
        )

    def resolve_version(self, name: str, *, selector: str | None = None) -> str:
        state = self.get_state(name)
        if (
            selector
            and state.rollout_version is not None
            and state.rollout_percentage > 0
            and self._bucket(name, selector) < state.rollout_percentage
        ):
            return state.rollout_version
        return state.published_version

    def publish(
        self,
        name: str,
        *,
        published_version: str,
        rollout_version: str | None = None,
        rollout_percentage: int = 0,
    ) -> PromptState:
        available_versions = self._list_available_versions(name)
        if published_version not in available_versions:
            raise KeyError(f"Prompt template not found: {name}@{published_version}")
        if rollout_version is not None and rollout_version not in available_versions:
            raise KeyError(f"Prompt template not found: {name}@{rollout_version}")
        if rollout_percentage < 0 or rollout_percentage > 100:
            raise ValueError("rollout_percentage must be between 0 and 100")

        payload = self._load_state_data()
        payload[name] = {
            "published_version": published_version,
            "rollout_version": rollout_version,
            "rollout_percentage": rollout_percentage,
        }
        self._save_state_data(payload)
        return self.get_state(name)

    def _list_available_versions(self, name: str) -> list[str]:
        versions = sorted(
            {
                path.stem.split(".")[-1]
                for path in self.template_dir.glob(f"{name}.*.txt")
            }
        )
        return versions

    def _load_state_data(self) -> dict[str, dict[str, object]]:
        if not self.state_file.exists():
            return {}
        return dict(json.loads(self.state_file.read_text(encoding="utf-8")))

    def _save_state_data(self, payload: dict[str, dict[str, object]]) -> None:
        self.state_file.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def _bucket(self, name: str, selector: str) -> int:
        digest = hashlib.sha256(f"{name}:{selector}".encode()).hexdigest()
        return int(digest[:8], 16) % 100


_DEFAULT_REGISTRY = PromptRegistry()


def get_prompt_registry() -> PromptRegistry:
    return _DEFAULT_REGISTRY


def set_prompt_registry(registry: PromptRegistry) -> None:
    global _DEFAULT_REGISTRY
    _DEFAULT_REGISTRY = registry

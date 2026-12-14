"""Report configuration.

`config/report.json` carries the numbers a reviewer would otherwise ask about:
the price per TB, the SLO targets, the monthly budget and where the report goes.

    from observe.config import load_config
    cfg = load_config()
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PATH = Path("config") / "report.json"


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class SloTargets:
    success_rate_min: float = 0.98
    p95_max_s: float = 60.0

    def __post_init__(self) -> None:
        if not 0 <= self.success_rate_min <= 1:
            raise ConfigError("slo.success_rate_min must be between 0 and 1")
        if self.p95_max_s <= 0:
            raise ConfigError("slo.p95_max_s must be positive")


@dataclass(frozen=True)
class ReportConfig:
    root: Path
    db: Path
    output: Path
    price_per_tb: float = 6.25
    drift_threshold_pct: float = 30.0
    budget_usd_monthly: float = 50.0
    slo: SloTargets = field(default_factory=SloTargets)

    def __post_init__(self) -> None:
        if self.price_per_tb <= 0:
            raise ConfigError("price_per_tb must be positive")
        if self.budget_usd_monthly < 0:
            raise ConfigError("budget_usd_monthly must not be negative")


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def load_config(path: str | Path | None = None, root: str | Path | None = None) -> ReportConfig:
    root_path = Path(root).resolve() if root else _repo_root()
    cfg_path = Path(path) if path else root_path / DEFAULT_PATH

    raw: dict = {}
    if cfg_path.exists():
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"{cfg_path}: not valid JSON ({exc})") from exc
        if not isinstance(raw, dict):
            raise ConfigError(f"{cfg_path}: top level must be an object")

    unknown = set(raw) - {"db", "output", "price_per_tb", "drift_threshold_pct",
                          "budget_usd_monthly", "slo"}
    if unknown:
        raise ConfigError(f"unknown config keys: {', '.join(sorted(unknown))}")

    slo_raw = raw.get("slo") or {}
    slo = SloTargets(
        success_rate_min=float(slo_raw.get("success_rate_min", SloTargets.success_rate_min)),
        p95_max_s=float(slo_raw.get("p95_max_s", SloTargets.p95_max_s)),
    )

    return ReportConfig(
        root=root_path,
        db=root_path / raw.get("db", "build/observability.db"),
        output=root_path / raw.get("output", "build/report.md"),
        price_per_tb=float(raw.get("price_per_tb", ReportConfig.price_per_tb)),
        drift_threshold_pct=float(
            raw.get("drift_threshold_pct", ReportConfig.drift_threshold_pct)
        ),
        budget_usd_monthly=float(raw.get("budget_usd_monthly", ReportConfig.budget_usd_monthly)),
        slo=slo,
    )
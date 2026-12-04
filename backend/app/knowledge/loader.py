"""Config-driven knowledge corpus loader for jurisdictions, regulations, and presets."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.config import Settings, get_settings
from app.models.jurisdiction import JurisdictionConfig, PresetScenario
from app.models.regulation import RegulationProvision


@dataclass(frozen=True)
class KnowledgeCorpus:
    """In-memory validated regulatory knowledge base."""

    jurisdictions: dict[str, JurisdictionConfig]
    provisions_by_id: dict[str, RegulationProvision]
    provisions_by_jurisdiction: dict[str, list[RegulationProvision]]
    presets: list[PresetScenario]

    def validate_jurisdictions(self, codes: list[str]) -> list[str]:
        """Validate requested jurisdiction codes against loaded config."""
        unknown = [code for code in codes if code not in self.jurisdictions]
        if unknown:
            supported = ", ".join(sorted(self.jurisdictions))
            bad = ", ".join(unknown)
            raise ValueError(f"Unsupported jurisdiction code(s): {bad}. Supported: {supported}")
        return codes

    def list_provisions(self, jurisdictions: list[str] | None = None) -> list[RegulationProvision]:
        """Return all provisions or filter to selected jurisdictions."""
        if not jurisdictions:
            return list(self.provisions_by_id.values())
        result: list[RegulationProvision] = []
        for code in jurisdictions:
            result.extend(self.provisions_by_jurisdiction.get(code, []))
        return result

    def get_provision(self, provision_id: str) -> RegulationProvision | None:
        """Look up a single provision by ID."""
        return self.provisions_by_id.get(provision_id)


def _read_json(path: Path) -> object:
    if not path.exists():
        raise FileNotFoundError(f"Required knowledge base file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_corpus(settings: Settings | None = None) -> KnowledgeCorpus:
    """Load jurisdictions config, regulation JSON files, and presets."""
    cfg = settings or get_settings()

    raw_jurisdictions = _read_json(cfg.jurisdictions_config_path)
    if not isinstance(raw_jurisdictions, list):
        raise ValueError("jurisdictions.json must contain a JSON array.")

    jurisdictions: dict[str, JurisdictionConfig] = {}
    provisions_by_id: dict[str, RegulationProvision] = {}
    provisions_by_jurisdiction: dict[str, list[RegulationProvision]] = {}

    for item in raw_jurisdictions:
        j_cfg = JurisdictionConfig.model_validate(item)
        code = j_cfg.code.upper()
        jurisdictions[code] = j_cfg
        provisions_by_jurisdiction[code] = []

        reg_path = cfg.regulations_dir / j_cfg.data_file
        raw_provisions = _read_json(reg_path)
        if not isinstance(raw_provisions, list):
            raise ValueError(f"{j_cfg.data_file} must contain a JSON array.")

        for raw_prov in raw_provisions:
            prov = RegulationProvision.model_validate(raw_prov)
            if prov.jurisdiction.upper() != code:
                raise ValueError(
                    f"Provision {prov.id} jurisdiction {prov.jurisdiction} "
                    f"does not match file jurisdiction {code}."
                )
            provisions_by_id[prov.id] = prov
            provisions_by_jurisdiction[code].append(prov)

    presets: list[PresetScenario] = []
    if cfg.presets_path.exists():
        raw_presets = _read_json(cfg.presets_path)
        if isinstance(raw_presets, list):
            presets = [PresetScenario.model_validate(p) for p in raw_presets]

    return KnowledgeCorpus(
        jurisdictions=jurisdictions,
        provisions_by_id=provisions_by_id,
        provisions_by_jurisdiction=provisions_by_jurisdiction,
        presets=presets,
    )


@lru_cache(maxsize=1)
def get_corpus() -> KnowledgeCorpus:
    """Return cached default knowledge corpus."""
    return load_corpus()

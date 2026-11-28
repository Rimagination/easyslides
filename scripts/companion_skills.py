#!/usr/bin/env python3
"""Optional companion-skill detection, routing, projection handoff, and SVG audit.

EasySlides remains self-contained and never requires external skills. When
optional companion skills (``easyplot``, ``scansci-svg``) are installed, this
module exposes a deterministic contract for discovery, visual-asset routing,
1:1 slide-slot sizing with template semantic palettes, and pre-embed SVG audits.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

try:
    from defusedxml import ElementTree as ET
    _USING_DEFUSEDXML = True
except ImportError:  # pragma: no cover - stdlib fallback guarded by _reject_unsafe_xml
    from xml.etree import ElementTree as ET
    _USING_DEFUSEDXML = False


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

try:
    from scripts.theme_tokens import apply_theme_overrides, parse_theme_overrides, resolve_template_tokens
except ImportError:  # pragma: no cover - direct script execution
    from theme_tokens import apply_theme_overrides, parse_theme_overrides, resolve_template_tokens


ROOT = SCRIPT_DIR.parent
COMPANION_SKILLS_SCHEMA = "easyslides.companion_skills.v1"
HANDOFF_SCHEMA = "easyslides.companion_handoff.v1"
SVG_AUDIT_SCHEMA = "easyslides.companion_svg_audit.v1"

PX_PER_INCH, MM_PER_INCH, PT_PER_INCH = 96.0, 25.4, 72.0
RECOMMENDED_DPI = 300
DEFAULT_MIN_TICK_FONT_PT, DEFAULT_MIN_LABEL_FONT_PT, DEFAULT_MIN_SVG_TEXT_PX = 12.0, 14.0, 16.0
DEFAULT_FONT_FALLBACK_CHAIN = ("Microsoft YaHei", "DejaVu Sans", "Arial")

INTERNAL_TOOL_NAMES = ("scansci-svg", "easyplot", "easyslides", "matplotlib", "ggplot2", "python-pptx")

COMPANION_SKILL_SPECS: dict[str, dict[str, str]] = {
    "easyplot": {
        "env_var": "EASYSLIDES_EASYPLOT_SKILL",
        "role": "quantitative_plotting",
        "native_fallback": "easyslides_native",
        "fallback_guidance": "Use native EasySlides DrawingML compositions or templates/charts/.",
    },
    "scansci-svg": {
        "env_var": "EASYSLIDES_SCANSCI_SVG_SKILL",
        "role": "scientific_illustration",
        "native_fallback": "easyslides_native",
        "fallback_guidance": "Use native EasySlides DrawingML diagrams or preserve the source figure.",
    },
}

EASYPLOT_ASSET_KINDS = frozenset({"data_chart", "statistical_plot", "analytical_curve", "spatial_map"})
SCANSCI_SVG_ASSET_KINDS = frozenset(
    {"scientific_illustration", "apparatus_schematic", "mechanism_diagram", "selective_rebuild"}
)
CONCEPTUAL_SCHEMATIC_ASSET_KINDS = frozenset(
    {"conceptual_diagram", "conceptual_curve_without_data", "humanities_synthesis"}
)
NATIVE_LAYOUT_ASSET_KINDS = frozenset({"textual_flow", "conceptual_matrix", "scqa_argument"})
NATIVE_RESTRAINT_ASSET_KINDS = NATIVE_LAYOUT_ASSET_KINDS
SUPPORTED_ASSET_KINDS = (
    EASYPLOT_ASSET_KINDS
    | SCANSCI_SVG_ASSET_KINDS
    | CONCEPTUAL_SCHEMATIC_ASSET_KINDS
    | NATIVE_LAYOUT_ASSET_KINDS
)

FRAGILE_SVG_TAGS = frozenset({
    "filter", "mask", "foreignObject", "marker",
    "use", "clipPath", "pattern", "textPath", "animate",
})

_RGBA_RE = re.compile(r"\brgba\s*\(", re.IGNORECASE)
_STYLESHEET_SIZE_RE = re.compile(r"\b(?:all|font(?:-size)?|transform|zoom)\s*:|@import\b", re.IGNORECASE)
_CSS_LENGTH_RE = re.compile(r"^\s*([+-]?(?:\d+(?:\.\d+)?|\.\d+))\s*(px|pt|in|cm|mm|pc|em|rem|%)?\s*$", re.IGNORECASE)
_FONT_SHORTHAND_SIZE_RE = re.compile(
    r"(?<![A-Za-z0-9_./-])(\d+(?:\.\d+)?|\.\d+)\s*(px|pt|in|cm|mm|pc|em|rem|%)(?=\s*(?:/|\s|$|['\"]))",
    re.IGNORECASE,
)
_HIDDEN_STYLE_RE = re.compile(
    r"(?<![\w-])(?:display\s*:\s*none|visibility\s*:\s*(?:hidden|collapse)|opacity\s*:\s*0(?:\.0+)?(?:\s*;|\s*$))",
    re.IGNORECASE,
)
_TRANSFORM_FN_RE = re.compile(r"(scale|matrix)\s*\(([^)]+)\)", re.IGNORECASE)
_TOOL_PATTERNS = tuple(
    (name, re.compile(rf"(?<![A-Za-z0-9_./\\-]){re.escape(name)}(?![A-Za-z0-9_/\\-]|\.[A-Za-z0-9_])", re.IGNORECASE))
    for name in INTERNAL_TOOL_NAMES
)


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _resolve_home(environment: Mapping[str, str] | None, env: Mapping[str, str]) -> Path | None:
    if environment is None:
        return Path.home()
    raw = str(env.get("HOME") or env.get("USERPROFILE") or "").strip()
    return Path(raw).expanduser() if raw else None


def _safe_is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def _candidate_skill_files(
    name: str, env_var: str, env: Mapping[str, str], repo_root: Path, home_dir: Path | None,
) -> tuple[list[tuple[str, Path]], bool]:
    candidates: list[tuple[str, Path]] = []
    explicit = str(env.get(env_var) or "").strip()
    has_explicit = bool(explicit)
    if explicit:
        explicit_path = Path(explicit).expanduser()
        if explicit_path.name == "SKILL.md":
            candidates.append(("env", explicit_path))
        else:
            candidates.append(("env", explicit_path / "SKILL.md"))
    candidates.append(("sibling", repo_root.parent / name / "SKILL.md"))
    codex_home = str(env.get("CODEX_HOME") or "").strip()
    if codex_home:
        candidates.append(("codex_home", Path(codex_home).expanduser() / "skills" / name / "SKILL.md"))
    elif home_dir is not None:
        candidates.append(("codex_home", home_dir / ".codex" / "skills" / name / "SKILL.md"))
    if home_dir is not None:
        candidates.append(("user_agents", home_dir / ".agents" / "skills" / name / "SKILL.md"))
        candidates.append(("skills_manager", home_dir / ".skills-manager" / "skills" / name / "SKILL.md"))
    return candidates, has_explicit


def detect_companion_skills(
    environment: Mapping[str, str] | None = None,
    repo_root: str | Path | None = None,
) -> dict[str, Any]:
    """Probe optional companion skills in deterministic order without failing."""
    env = dict(os.environ if environment is None else environment)
    root = Path(repo_root).resolve() if repo_root is not None else ROOT.resolve()
    home_dir = _resolve_home(environment, env)

    skills: dict[str, dict[str, Any]] = {}
    for name, spec in COMPANION_SKILL_SPECS.items():
        found_path: Path | None = None
        source = "none"
        candidates, has_explicit = _candidate_skill_files(name, spec["env_var"], env, root, home_dir)
        for cand_source, cand in candidates:
            if _safe_is_file(cand):
                try:
                    found_path, source = cand.resolve(), cand_source
                    break
                except OSError:
                    continue
        entry: dict[str, Any] = {
            "name": name,
            "available": found_path is not None,
            "skill_path": str(found_path) if found_path else "",
            "skill_dir": str(found_path.parent) if found_path else "",
            "discovery_source": source,
            **spec,
        }
        if has_explicit and source != "env":
            entry["env_override_invalid"] = True
        skills[name] = entry

    available_names = [name for name, entry in skills.items() if entry["available"]]
    return {
        "schema_version": COMPANION_SKILLS_SCHEMA,
        "optional": True,
        "degraded_to_native": not available_names,
        "available_skills": available_names,
        "skills": skills,
    }


def _normalize_available_skills(available_skills: Mapping[str, Any] | Iterable[str] | str | None) -> set[str]:
    if available_skills is None:
        return set(detect_companion_skills()["available_skills"])
    if isinstance(available_skills, str):
        cleaned = available_skills.strip().lower()
        return {cleaned} if cleaned else set()
    if isinstance(available_skills, Mapping):
        nested = available_skills.get("skills")
        if isinstance(nested, Mapping):
            return {str(k).strip().lower() for k, v in nested.items() if isinstance(v, Mapping) and v.get("available")}
        return {str(k).strip().lower() for k, v in available_skills.items() if bool(v)}
    return {str(item).strip().lower() for item in available_skills if str(item).strip()}


def _normalize_asset_kind(asset_kind: str) -> str:
    return str(asset_kind or "").strip().lower().replace("-", "_")


def route_visual_asset(
    asset_kind: str,
    *,
    has_original_figure: bool = False,
    scenario_profile: str | None = None,
    available_skills: Mapping[str, Any] | Iterable[str] | str | None = None,
) -> dict[str, Any]:
    """Deterministically route a visual asset to EasySlides or a companion skill."""
    kind = _normalize_asset_kind(asset_kind)
    if kind not in SUPPORTED_ASSET_KINDS:
        raise ValueError(f"unsupported asset_kind {asset_kind!r}; expected one of: {', '.join(sorted(SUPPORTED_ASSET_KINDS))}")

    available = _normalize_available_skills(available_skills)
    result: dict[str, Any] = {
        "asset_kind": kind,
        "has_original_figure": bool(has_original_figure),
        "scenario_profile": str(scenario_profile or "").strip() or None,
        "route": "easyslides_native",
        "owner": "easyslides",
        "companion_skill": None,
        "preserve_original": False,
        "fallback_used": False,
        "restraint_enforced": False,
        "require_schematic_label": False,
        "non_empirical_schematic": False,
    }

    if has_original_figure:
        result.update(
            route="preserve_original_figure",
            preserve_original=True,
            reason="Original empirical source figure exists; preserve it instead of redrawing or overwriting.",
        )
    elif kind in NATIVE_LAYOUT_ASSET_KINDS:
        result.update(
            restraint_enforced=True,
            reason="Purely textual, tabular, or SCQA argument structures stay in native EasySlides typography/tables.",
        )
    elif kind in EASYPLOT_ASSET_KINDS:
        if "easyplot" in available:
            result.update(
                route="easyplot",
                owner="easyplot",
                companion_skill="easyplot",
                reason="Quantitative plot routed to optional companion skill easyplot with 1:1 slide-slot sizing.",
            )
        else:
            result.update(
                requested_companion="easyplot",
                fallback_used=True,
                reason="Optional companion skill easyplot is absent; degrading cleanly to EasySlides native charts.",
            )
    elif kind in CONCEPTUAL_SCHEMATIC_ASSET_KINDS:
        result["require_schematic_label"] = True
        result["non_empirical_schematic"] = True
        if "scansci-svg" in available:
            result.update(
                route="scansci-svg",
                owner="scansci-svg",
                companion_skill="scansci-svg",
                reason=(
                    "Conceptual or humanities/social-science theoretical diagram routed to scansci-svg; "
                    "explicitly mark as 'Conceptual schematic / non-empirical' so it is never misread as empirical data."
                ),
            )
        else:
            result.update(
                requested_companion="scansci-svg",
                fallback_used=True,
                reason="Optional companion skill scansci-svg is absent; degrading cleanly to EasySlides native conceptual diagrams.",
            )
    else:  # SCANSCI_SVG_ASSET_KINDS
        result["require_schematic_label"] = True
        if "scansci-svg" in available:
            result.update(
                route="scansci-svg",
                owner="scansci-svg",
                companion_skill="scansci-svg",
                reason="Scientific schematic routed to scansci-svg; mark schematic status explicitly.",
            )
        else:
            result.update(
                requested_companion="scansci-svg",
                fallback_used=True,
                reason="Optional companion skill scansci-svg is absent; degrading cleanly to EasySlides native diagrams.",
            )
    return result


def _template_aliases() -> dict[str, str]:
    aliases_path = ROOT / "templates" / "layouts" / "aliases.json"
    if not _safe_is_file(aliases_path):
        return {"academic_paper_report": "academic_general"}
    try:
        data = json.loads(aliases_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {"academic_paper_report": "academic_general"}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def _resolve_template_dir(template_dir: str | Path) -> Path:
    path = Path(template_dir).expanduser()
    if path.is_absolute():
        if path.is_dir():
            return path.resolve()
        raise FileNotFoundError(f"template directory not found: {path}")
    raw_key = str(template_dir).strip()
    mapped = _template_aliases().get(raw_key)
    candidates = [ROOT / path, ROOT / "templates" / "layouts" / path]
    if mapped:
        candidates.append(ROOT / "templates" / "layouts" / mapped)
    for candidate in candidates:
        if candidate.is_dir():
            return candidate.resolve()
    raise FileNotFoundError(f"template directory not found: {template_dir}")


def build_projection_handoff(
    template_dir: str | Path,
    *,
    palette_id: str | None = None,
    theme_overrides: Mapping[str, str] | None = None,
    slot_width_px: float = 640,
    slot_height_px: float = 400,
    scenario_profile: str | None = None,
    asset_kind: str = "data_chart",
    available_skills: Mapping[str, Any] | Iterable[str] | str | None = None,
    has_original_figure: bool = False,
) -> dict[str, Any]:
    """Build a 1:1 slide-slot sizing, semantic palette, and projection handoff contract."""
    w_px, h_px = float(slot_width_px), float(slot_height_px)
    if not (math.isfinite(w_px) and math.isfinite(h_px) and w_px > 0 and h_px > 0):
        raise ValueError("slot_width_px and slot_height_px must be positive finite numbers")

    resolved_theme = resolve_template_tokens(_resolve_template_dir(template_dir), palette_id)
    tokens = apply_theme_overrides(resolved_theme["tokens"], theme_overrides)
    width_in, height_in = w_px / PX_PER_INCH, h_px / PX_PER_INCH

    return {
        "schema_version": HANDOFF_SCHEMA,
        "template": {
            "template_id": resolved_theme["template_id"],
            "palette_id": resolved_theme["palette_id"],
            "source": resolved_theme["source"],
        },
        "palette": {
            "primary": tokens["primary"],
            "primary_dark": tokens["primary_dark"],
            "accent": tokens["accent"],
            "text": tokens["text_on_light"],
            "text_on_light": tokens["text_on_light"],
            "text_on_dark": tokens["text_on_dark"],
            "muted": tokens["muted_on_light"],
            "background": tokens["background"],
            "surface": tokens["surface"],
            "border": tokens["border"],
            "tokens": tokens,
        },
        "slot": {
            "width_px": round(w_px, 2),
            "height_px": round(h_px, 2),
            "px_per_inch": PX_PER_INCH,
            "width_in": round(width_in, 4),
            "height_in": round(height_in, 4),
            "width_mm": round(width_in * MM_PER_INCH, 2),
            "height_mm": round(height_in * MM_PER_INCH, 2),
            "aspect_ratio": round(w_px / h_px, 4),
            "export_px_at_300dpi": {
                "width": int(round(width_in * RECOMMENDED_DPI)),
                "height": int(round(height_in * RECOMMENDED_DPI)),
            },
        },
        "projection_contract": {
            "recommended_dpi": RECOMMENDED_DPI,
            "min_tick_font_pt": DEFAULT_MIN_TICK_FONT_PT,
            "min_label_font_pt": DEFAULT_MIN_LABEL_FONT_PT,
            "min_svg_text_px": DEFAULT_MIN_SVG_TEXT_PX,
            "recommended_viewbox": f"0 0 {int(round(w_px))} {int(round(h_px))}",
            "font_fallback_chain": list(DEFAULT_FONT_FALLBACK_CHAIN),
            "frameless_canvas": True,
            "forbid_tool_names_in_visible_copy": True,
            "require_source_caption": True,
            "slide_lightweight_output": True,
        },
        "routing": route_visual_asset(
            asset_kind,
            has_original_figure=has_original_figure,
            scenario_profile=scenario_profile,
            available_skills=available_skills,
        ),
    }


def find_leaked_tool_names(text: str, *, allowed_tools: Iterable[str] | None = None) -> list[str]:
    """Return internal tool names found in visible text unless explicitly exempted."""
    if not text:
        return []
    allowed = {str(item).strip().lower() for item in (allowed_tools or []) if str(item).strip()}
    return [name for name, pat in _TOOL_PATTERNS if name.lower() not in allowed and pat.search(text)]


def _detect_prolog_encoding(raw_bytes: bytes) -> str:
    """Detect XML byte encoding for prolog scanning, including BOM-less UTF-16BE/LE."""
    if raw_bytes.startswith(b"\x00\x00\xfe\xff"):
        return "utf-32-be"
    if raw_bytes.startswith(b"\xff\xfe\x00\x00"):
        return "utf-32-le"
    if raw_bytes.startswith(b"\xfe\xff"):
        return "utf-16-be"
    if raw_bytes.startswith(b"\xff\xfe"):
        return "utf-16-le"
    sample = raw_bytes[:64]
    if b"\x00" in sample:
        if sample.startswith((b"\x00<", b"\x00 ", b"\x00\t", b"\x00\r", b"\x00\n")):
            return "utf-16-be"
        if len(sample) >= 2 and sample[1:2] == b"\x00" and sample[0:1] != b"\x00":
            return "utf-16-le"
        even_nulls = sum(1 for i in range(0, len(sample), 2) if sample[i] == 0)
        odd_nulls = sum(1 for i in range(1, len(sample), 2) if sample[i] == 0)
        if even_nulls != odd_nulls:
            return "utf-16-be" if even_nulls > odd_nulls else "utf-16-le"
    return "latin-1"


def _scan_doctype_decl(text: str, start: int) -> int:
    """Scan a <!DOCTYPE ...> declaration; reject internal subsets '[' and unclosed decls."""
    idx = start + 9  # len("<!DOCTYPE")
    n = len(text)
    quote: str | None = None
    while idx < n:
        ch = text[idx]
        if quote is not None:
            if ch == quote:
                quote = None
        elif ch in {"'", '"'}:
            quote = ch
        elif ch == "[":
            raise ValueError("SVG must not contain internal DTD subsets or ENTITY declarations")
        elif ch == ">":
            return idx + 1
        idx += 1
    raise ValueError("SVG contains an unclosed DOCTYPE declaration")


def _reject_unsafe_xml(raw_bytes: bytes) -> None:
    """Scan the full XML prolog up to the root tag; reject <!ENTITY and internal-subset <!DOCTYPE.

    Standard external-only W3C SVG DOCTYPE prologs (such as Matplotlib's
    ``<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" ...>`` with no internal
    subset ``[...]``) are permitted because expat never fetches external DTDs.
    """
    text = raw_bytes.decode(_detect_prolog_encoding(raw_bytes), errors="ignore")
    idx = 0
    n = len(text)
    while idx < n:
        ch = text[idx]
        if ch in " \t\r\n\ufeff":
            idx += 1
            continue
        if ch != "<":
            idx += 1
            continue
        if text.startswith("<!--", idx):
            end = text.find("-->", idx + 4)
            if end == -1:
                return
            idx = end + 3
            continue
        if text.startswith("<?", idx):
            end = text.find("?>", idx + 2)
            if end == -1:
                return
            idx = end + 2
            continue
        if text.startswith("<!", idx):
            upper_head = text[idx : idx + 10].upper()
            if upper_head.startswith("<!ENTITY"):
                raise ValueError("SVG must not contain ENTITY declarations")
            if upper_head.startswith("<!DOCTYPE"):
                idx = _scan_doctype_decl(text, idx)
                continue
            raise ValueError("SVG prolog contains disallowed DTD markup")
        # Reached the root element opening tag.
        return


def _parse_svg_bytes(raw_bytes: bytes) -> ET.Element:
    _reject_unsafe_xml(raw_bytes)
    if _USING_DEFUSEDXML:
        return ET.fromstring(raw_bytes, forbid_dtd=False, forbid_entities=True, forbid_external=True)
    return ET.fromstring(raw_bytes)


def _parse_css_length_px(
    raw: str | None, inherited_px: float = 16.0, *, allow_relative: bool = True,
) -> float | None:
    match = _CSS_LENGTH_RE.match(str(raw or ""))
    if not match:
        return None
    value = float(match.group(1))
    if not math.isfinite(value) or value <= 0:
        return None
    unit = (match.group(2) or "px").lower()
    if unit == "px":
        return value
    if unit == "pt":
        return value * (PX_PER_INCH / PT_PER_INCH)
    if unit == "pc":
        return value * 16.0
    if unit == "in":
        return value * PX_PER_INCH
    if unit == "cm":
        return value * (PX_PER_INCH / 2.54)
    if unit == "mm":
        return value * (PX_PER_INCH / MM_PER_INCH)
    if not allow_relative:
        return None
    if unit in {"em", "rem"}:
        return value * inherited_px
    return (value / 100.0) * inherited_px if unit == "%" else None


def _extract_font_size_px(elem: ET.Element, inherited_px: float) -> float:
    """Resolve font-size (px) from inline CSS (font-size and font shorthand) or attribute."""
    style = elem.attrib.get("style") or ""
    style_px: float | None = None
    for decl in style.split(";"):
        if ":" not in decl:
            continue
        prop, val = decl.split(":", 1)
        prop_name = prop.strip().lower()
        if prop_name == "font-size":
            parsed = _parse_css_length_px(val, inherited_px)
            if parsed is not None:
                style_px = parsed
        elif prop_name == "font":
            m = _FONT_SHORTHAND_SIZE_RE.search(val)
            if m:
                parsed = _parse_css_length_px(f"{m.group(1)}{m.group(2)}", inherited_px)
                if parsed is not None:
                    style_px = parsed
    if style_px is not None:
        return style_px
    attr_px = _parse_css_length_px(elem.attrib.get("font-size"), inherited_px)
    return attr_px if attr_px is not None else inherited_px


def _parse_transform_scale(transform: str | None) -> float:
    """Return effective minimum axis scale from SVG transform scale()/matrix() calls."""
    if not transform:
        return 1.0
    factor = 1.0
    for fn_name, raw_args in _TRANSFORM_FN_RE.findall(transform):
        nums = [float(x) for x in re.findall(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?", raw_args, re.I)]
        name = fn_name.lower()
        if name == "scale" and nums:
            sx = abs(nums[0])
            sy = abs(nums[1]) if len(nums) >= 2 else sx
            factor *= min(sx, sy)
        elif name == "matrix" and len(nums) >= 4:
            sx = math.hypot(nums[0], nums[1])
            sy = math.hypot(nums[2], nums[3])
            factor *= min(sx, sy)
    return factor


def _is_hidden_element(elem: ET.Element) -> bool:
    if str(elem.attrib.get("display") or "").strip().lower() == "none":
        return True
    if str(elem.attrib.get("visibility") or "").strip().lower() in {"hidden", "collapse"}:
        return True
    try:
        if "opacity" in elem.attrib and float(elem.attrib["opacity"]) <= 0:
            return True
    except ValueError:
        pass
    return bool(_HIDDEN_STYLE_RE.search(elem.attrib.get("style") or ""))


def _collect_visible_text_sizes(elem: ET.Element, font_px: float) -> list[float]:
    """Recursively collect resolved font-size (px) for non-empty text and nested tspans."""
    sizes: list[float] = []
    if (elem.text or "").strip():
        sizes.append(font_px)
    for child in elem:
        if _local_tag(child.tag) == "tspan" and not _is_hidden_element(child):
            sizes.extend(_collect_visible_text_sizes(child, _extract_font_size_px(child, font_px)))
        if (child.tail or "").strip():
            sizes.append(font_px)
    return sizes


def _parse_svg_canvas(root: ET.Element) -> tuple[float | None, float | None]:
    parts = [p for p in re.split(r"[\s,]+", str(root.attrib.get("viewBox") or "").strip()) if p]
    if len(parts) == 4:
        try:
            vb_w, vb_h = float(parts[2]), float(parts[3])
            if vb_w > 0 and vb_h > 0:
                return vb_w, vb_h
        except ValueError:
            pass
    w_px = _parse_css_length_px(root.attrib.get("width"), allow_relative=False)
    h_px = _parse_css_length_px(root.attrib.get("height"), allow_relative=False)
    return (w_px, h_px) if (w_px and h_px) else (None, None)


def audit_companion_svg(
    svg_path: str | Path,
    *,
    slot_width_px: float | None = None,
    slot_height_px: float | None = None,
    min_effective_px: float = 14.0,
    blocking_effective_px: float = 12.0,
    allowed_tools: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Audit a companion SVG for DrawingML fragility, scaled text size, and tool leaks."""
    min_px, block_px = float(min_effective_px), float(blocking_effective_px)
    if not (math.isfinite(min_px) and math.isfinite(block_px) and block_px > 0 and min_px >= block_px):
        raise ValueError("require 0 < blocking_effective_px <= min_effective_px")

    path = Path(svg_path)
    if not _safe_is_file(path):
        raise FileNotFoundError(f"SVG file not found: {path}")

    raw_bytes = path.read_bytes()
    root = _parse_svg_bytes(raw_bytes)
    vb_w, vb_h = _parse_svg_canvas(root)

    if __package__:
        from .svg_to_pptx.drawingml_converter import collect_unsupported_visuals
    else:
        from svg_to_pptx.drawingml_converter import collect_unsupported_visuals

    unsupported_visuals = collect_unsupported_visuals(root)
    font_review_reasons = []
    if any(
        _local_tag(elem.tag) == "style" and _STYLESHEET_SIZE_RE.search(elem.text or "")
        for elem in root.iter()
    ):
        font_review_reasons.append("stylesheet-dependent font sizes or scaling")
    if any(elem is not root and _local_tag(elem.tag) == "svg" for elem in root.iter()):
        font_review_reasons.append("nested SVG viewports")

    scales: list[float] = []
    slot_info: dict[str, float] = {}
    for axis, raw_slot, vb_dim in (("width_px", slot_width_px, vb_w), ("height_px", slot_height_px, vb_h)):
        if raw_slot is not None:
            val = float(raw_slot)
            if not (math.isfinite(val) and val > 0):
                raise ValueError(f"slot {axis} must be a positive finite number")
            slot_info[axis] = round(val, 2)
            if vb_dim:
                scales.append(val / vb_dim)

    issues: list[dict[str, Any]] = []
    if slot_info and not scales:
        issues.append({
            "code": "COMPANION-SVG-SCALE-UNKNOWN",
            "severity": "blocking",
            "message": "Cannot compute slot scale: SVG lacks a valid viewBox or absolute root width/height.",
        })
    canvas_scale = min(scales) if scales else 1.0

    fragile_counts: dict[str, int] = {}
    if unsupported_visuals:
        fragile_counts["unsupported_visual"] = len(unsupported_visuals)
    text_count = 0
    min_found_px: float | None = None

    def bump(feature: str) -> None:
        fragile_counts[feature] = fragile_counts.get(feature, 0) + 1

    def walk(elem: ET.Element, inherited_px: float, inherited_scale: float, hidden: bool) -> None:
        nonlocal text_count, min_found_px
        tag = _local_tag(elem.tag)
        elem_hidden = hidden or _is_hidden_element(elem)
        font_px = _extract_font_size_px(elem, inherited_px)
        elem_scale = inherited_scale * _parse_transform_scale(elem.attrib.get("transform"))

        if tag in FRAGILE_SVG_TAGS:
            bump(tag)
        elif tag == "style":
            bump("style")
            if elem.text and _RGBA_RE.search(elem.text):
                bump("rgba")
        elif tag in {"linearGradient", "radialGradient"}:
            if sum(1 for c in elem if _local_tag(c.tag) == "stop") > 2:
                bump("multi_stop_gradient")

        if any(val and _RGBA_RE.search(val) for val in elem.attrib.values()):
            bump("rgba")

        if tag == "text" and not elem_hidden:
            full_text = " ".join("".join(elem.itertext()).split())
            if full_text:
                text_count += 1
                if not font_review_reasons:
                    sizes = _collect_visible_text_sizes(elem, font_px)
                    measured_px = min(sizes) if sizes else font_px
                    eff_px = round(measured_px * elem_scale * canvas_scale, 2)
                    min_found_px = eff_px if min_found_px is None else min(min_found_px, eff_px)

                    if eff_px < min_px:
                        is_block = eff_px < block_px
                        issues.append({
                            "code": "COMPANION-SVG-FONT-BLOCKING" if is_block else "COMPANION-SVG-FONT-WARNING",
                            "severity": "blocking" if is_block else "warning",
                            "message": (
                                f"Visible SVG text scales to {eff_px:.2f} px "
                                f"(< {(block_px if is_block else min_px):.1f} px "
                                f"{'blocking floor' if is_block else 'projection target'})."
                            ),
                            "text_preview": full_text[:80],
                            "svg_font_px": round(measured_px, 2),
                            "effective_px": eff_px,
                            "effective_pt": round(eff_px * PT_PER_INCH / PX_PER_INCH, 2),
                        })

                for leaked in find_leaked_tool_names(full_text, allowed_tools=allowed_tools):
                    issues.append({
                        "code": "COMPANION-SVG-TOOL-NAME-LEAK",
                        "severity": "warning",
                        "message": f"Visible SVG text exposes internal tool name {leaked!r}.",
                        "tool_name": leaked,
                        "text_preview": full_text[:80],
                    })
            return

        for child in elem:
            walk(child, font_px, elem_scale, elem_hidden)

    walk(root, 16.0, 1.0, False)

    if font_review_reasons:
        issues.append({
            "code": "COMPANION-SVG-FONT-REVIEW-REQUIRED",
            "severity": "warning",
            "message": f"Verify text at its actual slide size due to {', '.join(font_review_reasons)}.",
        })
    if text_count == 0:
        issues.append({
            "code": "COMPANION-SVG-NO-MEASURABLE-TEXT",
            "severity": "warning",
            "message": "SVG contains no measurable visible <text> elements (labels may be outlined as paths); verify legibility visually.",
        })

    embed_mode = "rasterize_300dpi_png" if fragile_counts else "inline_drawingml"
    rationale = (
        f"SVG uses DrawingML-fragile feature(s): {', '.join(sorted(fragile_counts))}. "
        "Export a 300 DPI PNG at 1:1 slot size and keep the .svg source file."
        if fragile_counts
        else "SVG uses DrawingML-safe primitives and can be embedded inline via SVG-to-DrawingML."
    )
    blocking_count = sum(1 for item in issues if item["severity"] == "blocking")
    warning_count = sum(1 for item in issues if item["severity"] == "warning")

    return {
        "schema_version": SVG_AUDIT_SCHEMA,
        "svg_path": str(path),
        "status": "fail" if blocking_count else ("warn" if warning_count else "pass"),
        "recommended_embed_mode": embed_mode,
        "embed_rationale": rationale,
        "keep_svg_source": True,
        "viewbox": {"width": round(vb_w, 2), "height": round(vb_h, 2)} if (vb_w and vb_h) else None,
        "slot": slot_info or None,
        "scale": round(canvas_scale, 4),
        "fragile_features": fragile_counts,
        "unsupported_visuals": unsupported_visuals,
        "text_element_count": text_count,
        "min_effective_px_found": min_found_px,
        "thresholds": {"min_effective_px": min_px, "blocking_effective_px": block_px},
        "blocking_count": blocking_count,
        "warning_count": warning_count,
        "issues": issues,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Optional companion-skill detection, routing, handoff, and SVG audit.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_det = sub.add_parser("detect", help="Detect installed optional companion skills")
    p_det.add_argument("--json", action="store_true")

    p_rte = sub.add_parser("route", help="Route a visual asset kind to EasySlides or a companion skill")
    p_rte.add_argument("asset_kind", type=_normalize_asset_kind, choices=sorted(SUPPORTED_ASSET_KINDS))
    p_rte.add_argument("--has-original-figure", action="store_true")
    p_rte.add_argument("--scenario-profile", default=None)
    p_rte.add_argument("--json", action="store_true")

    p_ho = sub.add_parser("handoff", help="Generate a 1:1 slide-slot projection handoff contract")
    p_ho.add_argument("template_dir", help="Official template short name, alias, or directory path")
    p_ho.add_argument("--palette", default=None)
    p_ho.add_argument("--theme-token", action="append", metavar="ROLE=#RRGGBB",
                      help="Apply the same semantic color overrides as build; repeat for multiple roles.")
    p_ho.add_argument("--slot-width", type=float, default=640.0)
    p_ho.add_argument("--slot-height", type=float, default=400.0)
    p_ho.add_argument("--scenario-profile", default=None)
    p_ho.add_argument("--asset-kind", default="data_chart", type=_normalize_asset_kind, choices=sorted(SUPPORTED_ASSET_KINDS))
    p_ho.add_argument("--has-original-figure", action="store_true")
    p_ho.add_argument("--json", action="store_true")

    p_chk = sub.add_parser("check-svg", help="Audit a companion SVG before embedding")
    p_chk.add_argument("svg_path", help="Path to SVG file")
    p_chk.add_argument("--slot-width", type=float, default=None)
    p_chk.add_argument("--slot-height", type=float, default=None)
    p_chk.add_argument("--min-effective-px", type=float, default=14.0)
    p_chk.add_argument("--blocking-effective-px", type=float, default=12.0)
    p_chk.add_argument("--allow-tool", action="append", default=[])
    p_chk.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "detect":
            payload = detect_companion_skills(repo_root=ROOT)
            summary = f"Companion skills: {', '.join(payload['available_skills']) or 'none (using easyslides_native)'}"
        elif args.command == "route":
            payload = route_visual_asset(
                args.asset_kind, has_original_figure=args.has_original_figure, scenario_profile=args.scenario_profile,
            )
            summary = f"{payload['asset_kind']} -> {payload['route']} ({payload['reason']})"
        elif args.command == "handoff":
            payload = build_projection_handoff(
                args.template_dir,
                palette_id=args.palette,
                theme_overrides=parse_theme_overrides(args.theme_token),
                slot_width_px=args.slot_width,
                slot_height_px=args.slot_height,
                scenario_profile=args.scenario_profile,
                asset_kind=args.asset_kind,
                has_original_figure=args.has_original_figure,
            )
            slot, tpl = payload["slot"], payload["template"]
            summary = f"Handoff [{tpl['template_id']}/{tpl['palette_id']}]: {slot['width_in']}x{slot['height_in']} in -> {payload['routing']['route']}"
        else:
            payload = audit_companion_svg(
                args.svg_path,
                slot_width_px=args.slot_width,
                slot_height_px=args.slot_height,
                min_effective_px=args.min_effective_px,
                blocking_effective_px=args.blocking_effective_px,
                allowed_tools=args.allow_tool,
            )
            summary = (
                f"SVG audit [{payload['status']}]: mode={payload['recommended_embed_mode']} "
                f"blocking={payload['blocking_count']} warnings={payload['warning_count']}"
            )
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else summary)
        return 1 if (args.command == "check-svg" and payload["blocking_count"] > 0) else 0
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

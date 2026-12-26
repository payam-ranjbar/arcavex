"""SkParagraph text service: font database, measurement, fit policies, and painting.

This is the single source of truth for shaping and metrics (spec §4.3). The font database
is built once from bundled fonts (``library-seed/fonts`` in dev, plus ``$ARCAVEX_HOME/fonts``)
and registered as the *default* font manager so every fallback lookup is confined to bundled
fonts — system fonts are never consulted, which is what determinism requires. A single shared
``skia.Unicode`` instance backs every paragraph build.

Base paragraph direction is controlled with Unicode BiDi isolates (U+2066 LRI / U+2067 RLI /
U+2069 PDI) because the skia-python 144 binding exposes no ``setTextDirection`` (see ADR 0001).
Fit policies (shrink_to_fit / truncate / wrap) are implemented here on top of scalar paragraph
metrics with the spec's ≤ 8 measurement iterations, since the binding exposes neither
max-lines nor an ellipsis API.
"""

from __future__ import annotations

import struct
import unicodedata
from pathlib import Path

import skia  # type: ignore[import-untyped]

from arcavex.kernel.api import FontMetricsReport
from arcavex.kernel.contracts.types import FontMetricsRequest, MeasureRequest, MeasureResult
from arcavex.kernel.diagnostics import Diagnostic, diagnostic
from arcavex.kernel.ir.models import ResolvedRun
from arcavex.kernel.ir.units import Dim, pt_to_px
from arcavex.services.fsutil import home_dir

_LRI = "⁦"  # LEFT-TO-RIGHT ISOLATE
_RLI = "⁧"  # RIGHT-TO-LEFT ISOLATE
_PDI = "⁩"  # POP DIRECTIONAL ISOLATE
_ELLIPSIS = "…"

_UNBOUNDED_WIDTH = 1.0e7
# Fit tolerance in points: shaped extents within this of the box count as fitting, so
# sub-pixel rounding never triggers a spurious overflow.
_FIT_EPS = 0.25
# Stop the shrink search once the bracket is narrower than this. A distinct quantity from
# _FIT_EPS despite the equal value: this bounds how precisely the returned size is known, while
# _FIT_EPS bounds how far a shaped extent may exceed the box. Sizes closer together than a
# quarter point are indistinguishable once rasterized at any supported DPI.
_SHRINK_SEARCH_EPS_PT = 0.25
# A shrink_to_fit outcome is reported as ``shrunk`` only when the size moved by at least the
# larger of these two: an absolute floor and a fraction of the base size. The search always lands
# a little under the base once the base overflowed at all, so an "any shrink" flag fired for a
# fifth of a point — a 0.13% box delta read as a shrink event. One point is four pixels at 300 dpi
# and 2% is under the step between adjacent sizes on any type scale; neither is a change an author
# would re-set a size over. The resolved size is reported exactly either way.
_SHRINK_REPORT_MIN_PT = 1.0
_SHRINK_REPORT_MIN_FRACTION = 0.02
# Spec §4.3 caps measurement at 8 iterations per fit, which over the [min, base] range leaves a
# bracket of (base - min) / 256 — finer than _SHRINK_SEARCH_EPS_PT for any realistic range, so
# the tolerance above is what normally ends the loop and this is the hard ceiling.
_MAX_FIT_ITERS = 8
# Balance search: the same ≤8-iteration cap as the fit search, and a quarter-point resolution
# like the shrink bracket — widths closer than this are indistinguishable once rasterized.
_MAX_BALANCE_ITERS = 8
_BALANCE_SEARCH_EPS_PT = 0.25
# Used only when the probe layout reports zero height, which SkParagraph does for a run with no
# renderable glyphs. 1.2 is the CSS `normal` line-height default, i.e. a conventional stand-in
# for an unmeasurable line, never a substitute for a metric the shaper did report.
_FALLBACK_LINE_HEIGHT_RATIO = 1.2
# Hard line-break characters SkParagraph treats as forced breaks. The per-line probe removes
# them so it measures exactly one line; without this a "A\nB" probe laid out as two lines and
# the height ratio reported 1 line for text that plainly had 2 (ADR-0001: no per-line metrics).
_HARD_BREAK_CHARS = "\n\r\u2028\u2029"

# The one file type the font database is built from. Every reader of the font store (the loader
# below, ``arcavex font list/add/remove``) filters on this, so "what counts as a font file" has a
# single definition and ``font add`` can never accept a file the loader would then ignore.
FONT_SUFFIX = ".ttf"
FONT_GLOB = f"*{FONT_SUFFIX}"



def _size_to_pt(raw: str, dpi: float) -> float:
    """Resolve a ``font metrics`` size to points with the template grammar.

    A bare number is pixels, exactly as in a template's ``font_size``, so a value copied from
    a template measures the face that template renders; ``40pt`` and ``54px`` are explicit.
    """
    return Dim.parse(raw).to_pt(dpi)


def find_font_dirs() -> list[Path]:
    """Return the ordered list of directories to load fonts from.

    Discovery covers both running from the repo and running from an installed wheel:
    the in-repo ``library-seed/fonts`` directory (located by walking up to the ``pyproject.toml``
    marker) is used in development; the packaged ``arcavex/_bundled/fonts`` directory (shipped in
    the wheel via ``force-include``) is used when installed; and the Arcavex home's ``fonts``
    directory — where ``arcavex font add`` installs — is always appended. All discovered roots are
    returned so an installed engine and a dev checkout render from the same bundled families.
    System font directories are never included.
    """
    dirs: list[Path] = []
    packaged = _packaged_fonts_dir()
    if packaged is not None:
        dirs.append(packaged)
    marker = _find_repo_root()
    if marker is not None:
        seed = marker / "library-seed" / "fonts"
        if seed.is_dir():
            dirs.append(seed)
    installed = installed_fonts_dir()
    if installed.is_dir():
        dirs.append(installed)
    return dirs


def installed_fonts_dir() -> Path:
    """Return the Arcavex home's ``fonts`` directory — where installed families live.

    Resolved through :func:`~arcavex.services.fsutil.home_dir`, the same single source of truth
    ``doctor`` reports, so ``$ARCAVEX_HOME/fonts`` and the ``~/.arcavex/fonts`` default are BOTH
    loaded. Reading only ``$ARCAVEX_HOME`` here meant a font dropped into the default home was
    silently never registered, which is precisely the trap ``arcavex font add`` exists to close.
    The directory need not exist; callers check.
    """
    return home_dir() / "fonts"


def read_font(path: Path) -> tuple[object, str] | None:
    """Return ``(typeface, family_name)`` for a font file, or ``None`` if Skia cannot read it.

    The ONE place a family name is derived from a file. :class:`TextService` registers each file
    under the name this returns, and ``arcavex font add`` reports the same value, so the family a
    template must write can never drift from the family the engine resolves.
    """
    typeface = skia.Typeface.MakeFromFile(str(path))
    if typeface is None:
        return None
    name = _name_table_family(typeface.getTableData(int.from_bytes(b"name", "big")))
    return typeface, name or typeface.getFamilyName()


def _name_table_family(table: bytes) -> str | None:
    """Choose the same OpenType family on every platform, independent of Skia's backend."""
    if len(table) < 6:
        return None
    _format, count, offset = struct.unpack_from(">HHH", table)
    candidates: list[tuple[tuple[int, int, int, int], str]] = []
    for index in range(count):
        start = 6 + index * 12
        if start + 12 > len(table):
            break
        platform, encoding, language, name_id, length, relative = struct.unpack_from(
            ">HHHHHH", table, start
        )
        if name_id not in {1, 16} or platform not in {0, 1, 3}:
            continue
        # Unicode and Windows Unicode records are UTF-16BE; old Macintosh records are Roman.
        if platform == 3 and encoding not in {0, 1, 10}:
            continue
        if platform == 1 and encoding != 0:
            continue
        begin = offset + relative
        if begin < offset or begin + length > len(table):
            continue
        try:
            name = table[begin:begin + length].decode(
                "mac_roman" if platform == 1 else "utf-16-be"
            ).strip("\x00 ")
        except UnicodeDecodeError:
            continue
        if name:
            priority = (0 if name_id == 16 else 1, 0 if language in {0, 0x409} else 1,
                        {3: 0, 0: 1, 1: 2}[platform], index)
            candidates.append((priority, name))
    return min(candidates)[1] if candidates else None


_WEIGHT_WORDS = frozenset(
    "thin extralight ultralight light medium semibold demibold bold extrabold ultrabold black heavy"
    .split()
)


def _legacy_aliases(families: set[str]) -> dict[str, str]:
    """Map the short names older Windows builds registered to the families they meant.

    Those builds dropped a trailing weight word, so ``Archivo Black`` was registered as
    ``Archivo`` and templates were written with ``fonts: {"Archivo Black": Archivo}``. The short
    name still resolves to the same face, but only when it is unambiguous: a real family of that
    name, or two families sharing it, leaves it unresolved (``ARC-RND-010``) as before.
    """
    short: dict[str, list[str]] = {}
    for family in families:
        head, _, last = family.rpartition(" ")
        if head and last.lower() in _WEIGHT_WORDS and head not in families:
            short.setdefault(head, []).append(family)
    return {name: owners[0] for name, owners in short.items() if len(owners) == 1}


def family_name(path: Path) -> str | None:
    """Return the family name the engine will resolve for a font file, or ``None`` if unreadable.

    A file stem and its internal family name routinely differ (``Lateef-Regular.ttf`` provides
    the family ``Lateef``), and a template must name the *family*, so the stem is never a
    substitute for this.
    """
    read = read_font(path)
    return None if read is None else read[1]


def _packaged_fonts_dir() -> Path | None:
    """Return the wheel-bundled fonts directory beside the installed package, if present."""
    # ``arcavex/_bundled/fonts`` is created by the wheel's force-include; it is absent in a raw
    # source checkout, where the repo-root ``library-seed/fonts`` is used instead.
    packaged = Path(__file__).resolve().parents[2] / "_bundled" / "fonts"
    return packaged if packaged.is_dir() else None


def _find_repo_root() -> Path | None:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").is_file():
            return parent
    return None


class TextService:
    """Loads bundled fonts and measures/fits/paints text via SkParagraph."""

    def __init__(self, font_dirs: list[Path] | None = None) -> None:
        """Build the font collection from bundled fonts.

        Args:
            font_dirs: Optional explicit font directories; defaults to
                :func:`find_font_dirs`.
        """
        self._provider = skia.textlayout.TypefaceFontProvider()
        self._families: set[str] = set()
        # family name -> typefaces, plus a flat list, for missing-glyph probing.
        self._by_family: dict[str, list[object]] = {}
        self._all_typefaces: list[object] = []
        dirs = font_dirs if font_dirs is not None else find_font_dirs()
        for directory in dirs:
            for path in sorted(directory.glob(FONT_GLOB)):
                read = read_font(path)
                if read is None:
                    continue
                typeface, family = read
                self._provider.registerTypeface(typeface, skia.String(family))
                self._families.add(family)
                self._by_family.setdefault(family, []).append(typeface)
                self._all_typefaces.append(typeface)
        self._aliases = _legacy_aliases(self._families)
        for alias, family in self._aliases.items():
            self._by_family[alias] = self._by_family[family]
            for typeface in self._by_family[family]:
                self._provider.registerTypeface(typeface, skia.String(alias))
        self._collection = skia.textlayout.FontCollection()
        self._collection.setDefaultFontManager(self._provider)
        self._unicode = skia.Unicode()

    @property
    def families(self) -> set[str]:
        """The set of font family names available in the bundled database."""
        return set(self._families)

    @property
    def resolvable_families(self) -> set[str]:
        """Every name a template may use: :attr:`families` plus legacy short names."""
        return self._families | set(self._aliases)

    def font_metrics(self, req: FontMetricsRequest) -> FontMetricsReport:
        """Measure one family at a size: line/ascent/descent/cap/x-height and sample advance.

        Line height, ascent/descent, and advance go through :meth:`measure` — the one shaper —
        so line height is exactly what a one-line ``fit_content`` text node resolves to. Cap
        height and x-height are not exposed by SkParagraph, so they come from
        ``skia.Font.getMetrics``, which reads the font's own tables. A family not in the
        database still measures with the fallback family but reports ``ARC-RND-010`` as an
        error, so the caller sizes a box for the family it asked for (or fixes the name) rather
        than silently measuring a different face.
        """

        def _err(code: str, message: str, hint: str) -> FontMetricsReport:
            return FontMetricsReport(
                ok=False,
                family=req.family,
                size=req.size,
                dpi=req.dpi,
                sample=req.sample,
                weight=req.weight,
                italic=req.italic,
                diagnostics=[diagnostic(code, message, hint=hint)],
            )

        if req.dpi <= 0:
            return _err(
                "ARC-IR-013",
                f"DPI must be positive (got {req.dpi})",
                "Pass a positive --dpi such as 96.",
            )
        if "\n" in req.sample or "\r" in req.sample:
            return _err(
                "ARC-IR-011",
                "The sample must be a single line",
                "Pass a one-line --sample; the advance of multiple lines is ambiguous.",
            )
        try:
            size_pt = _size_to_pt(req.size, req.dpi)
        except (ValueError, TypeError):
            return _err(
                "ARC-IR-011",
                f"Invalid size {req.size!r}",
                "Use a length such as '40pt' or '54px'; a bare number is pixels.",
            )
        if size_pt <= 0:
            return _err(
                "ARC-IR-011",
                f"Font size must be positive: {req.size!r}",
                "Use a positive length such as '40pt'.",
            )

        if req.family in self.resolvable_families:
            families, fallback = (req.family,), False
        else:
            families, fallback = (self._fallback_family(),), True

        run = ResolvedRun(
            text=req.sample,
            font_families=families,
            font_size_pt=size_pt,
            font_weight=req.weight,
            italic=req.italic,
            color=(0.0, 0.0, 0.0, 1.0),
            letter_spacing_pt=0.0,
        )
        measured = self.measure(
            MeasureRequest(
                text=req.sample,
                font_families=families,
                font_size_pt=size_pt,
                font_weight=req.weight,
                italic=req.italic,
                runs=(run,),
            )
        )

        style = skia.FontStyle(
            req.weight,
            skia.FontStyle.kNormal_Width,
            skia.FontStyle.kItalic_Slant if req.italic else skia.FontStyle.kUpright_Slant,
        )
        typeface = self._provider.matchFamilyStyle(families[0], style)
        resolved = families[0] if typeface is None else typeface.getFamilyName()
        cap = x_height = 0.0
        if typeface is not None:
            font_metrics = skia.Font(typeface, size_pt).getMetrics()
            cap, x_height = float(font_metrics.fCapHeight), float(font_metrics.fXHeight)

        line_height = float(measured.height_pt)
        ascent = float(measured.baseline_pt)
        diagnostics: list[Diagnostic] = []
        if fallback:
            diagnostics.append(
                diagnostic(
                    "ARC-RND-010",
                    f"Font family {req.family!r} is not available; measured the fallback "
                    f"family {resolved!r} instead.",
                    hint="Use a family from 'arcavex font list', or install it with "
                    "'arcavex font add <path/to/font.ttf>'.",
                )
            )
        return FontMetricsReport(
            ok=not fallback,
            family=req.family,
            resolved_family=resolved,
            fallback=fallback,
            size=req.size,
            size_pt=size_pt,
            size_px=pt_to_px(size_pt, req.dpi),
            dpi=req.dpi,
            sample=req.sample,
            weight=req.weight,
            italic=req.italic,
            ascent_pt=ascent,
            descent_pt=max(0.0, line_height - ascent),
            line_height_pt=line_height,
            cap_height_pt=cap,
            x_height_pt=x_height,
            advance_pt=float(measured.width_pt),
            diagnostics=diagnostics,
        )

    def _fallback_family(self) -> str:
        """The family a missing request is measured with: Inter, else the first available."""
        if "Inter" in self._families:
            return "Inter"
        return sorted(self._families)[0] if self._families else "Inter"

    # ------------------------------------------------------------------ measurement
    def measure(self, req: MeasureRequest) -> MeasureResult:
        """Measure and fit text, returning extents, baseline, and the fit outcome.

        Runs the ≤ 8-iteration fit loop for ``shrink_to_fit`` / ``truncate`` and classifies the
        outcome; a plain ``wrap`` request measures once. Callers that only need intrinsic
        extents pass no ``max_width_pt``/``max_height_pt`` and get a single measurement.
        """
        runs = self._runs_of(req)
        base_size = req.font_size_pt
        missing = tuple(self.missing_glyphs(runs))
        para = self._layout(runs, req, base_size)
        w, h, lines = self._metrics(para, runs, req, base_size)
        if self._fits(req, w, h, lines):
            result = _result(w, h, para, lines, base_size, "none")
        elif req.fit_policy == "shrink_to_fit":
            result = self._shrink(req, runs, base_size)
        elif req.fit_policy == "truncate":
            result = self._truncate(req, runs, base_size)
        else:
            # wrap (default): does not fit; the solver applies the overflow policy.
            result = _result(w, h, para, lines, base_size, "overflowing")
        if req.balance:
            result = self._apply_balance(req, runs, result)
        return result.model_copy(update={"missing_glyphs": missing})

    def _shrink(
        self, req: MeasureRequest, runs: tuple[ResolvedRun, ...], base_size: float
    ) -> MeasureResult:
        """Binary-search the largest font size in [min, base] that fits (≤ 8 iterations)."""
        min_size = req.min_size_pt if req.min_size_pt is not None else base_size
        min_size = max(1.0, min(min_size, base_size))
        # If even the smallest allowed size overflows, report non-convergence at min size.
        para_min = self._layout(runs, req, min_size)
        w, h, lines = self._metrics(para_min, runs, req, min_size)
        if not self._fits(req, w, h, lines):
            return _result(w, h, para_min, lines, min_size, "overflowing", converged=False)
        lo, hi = min_size, base_size
        best = min_size
        best_para = para_min
        best_metrics = (w, h, lines)
        for _ in range(_MAX_FIT_ITERS):
            mid = (lo + hi) / 2.0
            para = self._layout(runs, req, mid)
            mw, mh, ml = self._metrics(para, runs, req, mid)
            if self._fits(req, mw, mh, ml):
                best, best_para, best_metrics = mid, para, (mw, mh, ml)
                lo = mid
            else:
                hi = mid
            if hi - lo < _SHRINK_SEARCH_EPS_PT:
                break
        bw, bh, bl = best_metrics
        kind = "shrunk" if shrink_is_visible(base_size, best) else "none"
        return _result(bw, bh, best_para, bl, best, kind)

    def _apply_balance(
        self,
        req: MeasureRequest,
        runs: tuple[ResolvedRun, ...],
        result: MeasureResult,
    ) -> MeasureResult:
        """Narrow the layout width to the tightest that keeps the line count.

        ``balance`` is orthogonal to ``policy``: it runs after the font size is fixed, so it
        composes with ``shrink_to_fit``/``truncate``, and narrowing the width cannot reintroduce
        overflow because the line count (and therefore the height) is held constant. A single
        line has nothing to balance, and an unbounded request (``max_width_pt is None``, e.g. a
        ``fit_content`` measurement that feeds its width back) is left as measured.
        """
        if not req.balance or req.max_width_pt is None or req.max_width_pt <= 0:
            return result
        if result.overflow_kind == "overflowing" or not result.converged:
            return result
        if result.line_count <= 1:
            return result
        probe_runs = (
            (runs[0].model_copy(update={"text": result.out_text}),)
            if result.out_text is not None
            else runs
        )
        size = result.resolved_size_pt or req.font_size_pt
        width = self._narrowest_width(probe_runs, req, size, result.line_count)
        return result if width is None else result.model_copy(update={"layout_width_pt": width})

    def _narrowest_width(
        self,
        runs: tuple[ResolvedRun, ...],
        req: MeasureRequest,
        size: float,
        line_budget: int,
    ) -> float | None:
        """Narrowest layout width that still yields ``line_budget`` lines at ``size``.

        Binary-searches width with the same ≤8-iteration cap as the fit search and a
        quarter-point resolution like the shrink bracket, since narrower differences are
        indistinguishable once rasterized. The predicate only distinguishes "within the line
        budget" from "over", so the result is a near-minimal balanced width, not an exact
        infimum — good enough because the caller only needs the longest line to come out tight.
        """
        hi = req.max_width_pt
        if hi is None or hi <= 0:
            return None
        per_line = self._unit_line_height(runs, req, size)
        lo = 0.0
        for _ in range(_MAX_BALANCE_ITERS):
            mid = (lo + hi) / 2.0
            if mid <= 0.0:
                break
            para = self._build(runs, req, size)
            para.layout(mid)
            h = float(para.Height)
            n = max(1, round(h / per_line)) if h > 0 and per_line > 0 else 1
            if n <= line_budget:
                hi = mid
            else:
                lo = mid
            if hi - lo < _BALANCE_SEARCH_EPS_PT:
                break
        return hi

    def _truncate(
        self, req: MeasureRequest, runs: tuple[ResolvedRun, ...], base_size: float
    ) -> MeasureResult:
        """Binary-search the longest text prefix that fits, then append an ellipsis.

        Measurement uses the *lead run's* style — the style the solver actually paints the
        truncated text in (CR-16) — so the measured prefix and the painted prefix agree, and
        per-run styling is understood to collapse to the lead run on truncation. When even the
        empty ``…`` does not fit (a box shorter than one line), the result is flagged
        non-converged so the solver can emit a located diagnostic (CR-13).
        """
        lead = runs[0]
        lead_size = lead.font_size_pt
        full = "".join(r.text for r in runs)
        normalized = _nfc(full)

        def layout_candidate(text: str) -> skia.textlayout.Paragraph:
            run = lead.model_copy(update={"text": text})
            return self._layout((run,), req, lead_size)

        lo, hi = 0, len(normalized)
        best = ""
        best_para = layout_candidate(normalized + _ELLIPSIS)
        for _ in range(_MAX_FIT_ITERS):
            mid = (lo + hi) // 2
            candidate = normalized[:mid].rstrip() + _ELLIPSIS
            para = layout_candidate(candidate)
            w, h, lines = self._metrics(para, (lead,), req, lead_size)
            if self._fits(req, w, h, lines):
                best, best_para = candidate, para
                lo = mid + 1
            else:
                hi = mid - 1
            if lo > hi:
                break
        w, h, lines = self._metrics(best_para, (lead,), req, lead_size)
        # A box shorter than one line fits no prefix at all: the ellipsis alone is left, which
        # the solver reports rather than silently painting a lone "…".
        degenerate = best == ""
        return _result(
            w, h, best_para, lines, lead_size, "truncated",
            out_text=best or _ELLIPSIS, converged=not degenerate,
        )

    def _fits(self, req: MeasureRequest, w: float, h: float, lines: int) -> bool:
        if req.max_width_pt is not None and w > req.max_width_pt + _FIT_EPS:
            return False
        if req.max_height_pt is not None and h > req.max_height_pt + _FIT_EPS:
            return False
        if req.max_lines is not None and lines > req.max_lines:
            return False
        return True

    # ------------------------------------------------------------------ painting
    def paint(
        self,
        canvas: object,
        req: MeasureRequest,
        x_pt: float,
        y_pt: float,
        width_pt: float,
    ) -> None:
        """Lay out at ``width_pt`` and paint the paragraph at ``(x_pt, y_pt)``."""
        runs = self._runs_of(req)
        paragraph = self._build(runs, req, req.font_size_pt)
        paragraph.layout(width_pt if width_pt > 0 else _UNBOUNDED_WIDTH)
        paragraph.paint(canvas, x_pt, y_pt)

    # ------------------------------------------------------------------ missing glyphs
    def missing_glyphs(self, runs: tuple[ResolvedRun, ...]) -> list[tuple[int, tuple[str, ...]]]:
        """Return ``(codepoint, families_tried)`` for glyphs no bundled font can render.

        Every declared family plus the full bundled set (the collection's fallback pool) is
        probed with ``unicharToGlyph``; whitespace and control characters are ignored. A
        non-empty result becomes a warning diagnostic (spec §4.3).
        """
        missing: list[tuple[int, tuple[str, ...]]] = []
        seen: set[int] = set()
        for run in runs:
            families = run.font_families or ()
            for ch in _nfc(run.text):
                cp = ord(ch)
                if cp in seen or ch.isspace() or unicodedata.category(ch).startswith("C"):
                    continue
                seen.add(cp)
                if not self._has_glyph(cp):
                    missing.append((cp, families))
        return missing

    def _has_glyph(self, codepoint: int) -> bool:
        for typeface in self._all_typefaces:
            if typeface.unicharToGlyph(codepoint) != 0:  # type: ignore[attr-defined]
                return True
        return False

    # ------------------------------------------------------------------ internals
    def _metrics(
        self,
        para: skia.textlayout.Paragraph,
        runs: tuple[ResolvedRun, ...],
        req: MeasureRequest,
        size: float,
    ) -> tuple[float, float, int]:
        """Return ``(width_pt, height_pt, line_count)`` for a laid-out paragraph.

        The line count divides total height by a *measured* single-line height (the paragraph's
        natural height at unbounded width with hard breaks stripped) rather than an invented
        ``size * 1.2`` constant (CR-19). Stripping matters because explicit ``\n`` breaks are
        counted against ``max_lines``: the probe must measure exactly one line or a two-line
        value would divide its own height and report one. The estimate is exact for a single
        style and approximate when lines carry different font sizes.
        """
        w = float(para.LongestLine)
        h = float(para.Height)
        per_line = self._unit_line_height(runs, req, size)
        lines = max(1, round(h / per_line)) if h > 0 and per_line > 0 else 1
        return w, h, lines

    def _unit_line_height(
        self, runs: tuple[ResolvedRun, ...], req: MeasureRequest, size: float
    ) -> float:
        """Measure one line's height, with hard breaks stripped so the probe is a single line.

        Stripping is what makes ``round(h / per_line)`` count explicit hard breaks; before this
        the probe included them, so a two-line ``"A\\nB"`` divided two lines by two lines and
        reported one, and the break slipped past ``max_lines``.
        """
        probe_runs = tuple(
            run.model_copy(update={"text": _without_hard_breaks(run.text)}) for run in runs
        )
        probe = self._build(probe_runs, req, size)
        probe.layout(_UNBOUNDED_WIDTH)
        h = float(probe.Height)
        return h if h > 0 else size * _FALLBACK_LINE_HEIGHT_RATIO

    def _runs_of(self, req: MeasureRequest) -> tuple[ResolvedRun, ...]:
        if req.runs:
            return req.runs
        return (
            ResolvedRun(
                text=req.text,
                font_families=req.font_families or ("Inter",),
                font_size_pt=req.font_size_pt,
                font_weight=req.font_weight,
                italic=req.italic,
                color=req.color,
                letter_spacing_pt=req.letter_spacing_pt,
            ),
        )

    def _layout(
        self, runs: tuple[ResolvedRun, ...], req: MeasureRequest, size: float
    ) -> skia.textlayout.Paragraph:
        para = self._build(runs, req, size)
        para.layout(req.max_width_pt if req.max_width_pt is not None else _UNBOUNDED_WIDTH)
        return para

    def _build(
        self, runs: tuple[ResolvedRun, ...], req: MeasureRequest, size: float
    ) -> skia.textlayout.Paragraph:
        scale = size / req.font_size_pt if req.font_size_pt else 1.0
        pstyle = skia.textlayout.ParagraphStyle()
        pstyle.setTextAlign(_resolve_align(req.align, req.direction))
        base_style = self._text_style(runs[0], req, scale) if runs else None
        if base_style is not None:
            pstyle.setTextStyle(base_style)
        builder = skia.textlayout.ParagraphBuilder.make(
            pstyle, self._collection, self._unicode
        )
        if req.direction == "rtl":
            builder.addText(_RLI)
        elif req.direction == "ltr":
            builder.addText(_LRI)
        for run in runs:
            builder.pushStyle(self._text_style(run, req, scale))
            builder.addText(_nfc(run.text))
            builder.pop()
        if req.direction in {"rtl", "ltr"}:
            builder.addText(_PDI)
        return builder.Build()

    def _text_style(
        self, run: ResolvedRun, req: MeasureRequest, scale: float
    ) -> skia.textlayout.TextStyle:
        text_style = skia.textlayout.TextStyle()
        families = list(run.font_families) if run.font_families else list(
            req.font_families or ("Inter",)
        )
        text_style.setFontFamilies(families)
        text_style.setFontSize(run.font_size_pt * scale)
        text_style.setFontStyle(
            skia.FontStyle(
                run.font_weight,
                skia.FontStyle.kNormal_Width,
                skia.FontStyle.kItalic_Slant if run.italic else skia.FontStyle.kUpright_Slant,
            )
        )
        text_style.setColor(skia.Color4f(*run.color).toColor())
        spacing = run.letter_spacing_pt or req.letter_spacing_pt
        if spacing:
            text_style.setLetterSpacing(spacing)
        if req.language:
            text_style.setLocale(req.language)
        return text_style


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _without_hard_breaks(text: str) -> str:
    """Drop hard-break characters so a probe lays out as exactly one line."""
    return text.translate({ord(c): None for c in _HARD_BREAK_CHARS})


def shrink_is_visible(base_size_pt: float, resolved_size_pt: float) -> bool:
    """Whether a shrink from ``base_size_pt`` to ``resolved_size_pt`` is large enough to flag.

    The threshold is the larger of ``_SHRINK_REPORT_MIN_PT`` and ``_SHRINK_REPORT_MIN_FRACTION``
    of the base size, so a sub-point move never counts and, at display sizes, neither does a
    move under 2%.
    """
    threshold = max(_SHRINK_REPORT_MIN_PT, _SHRINK_REPORT_MIN_FRACTION * base_size_pt)
    return base_size_pt - resolved_size_pt >= threshold


def _result(
    w: float,
    h: float,
    para: skia.textlayout.Paragraph,
    lines: int,
    resolved_size: float,
    kind: str,
    *,
    out_text: str | None = None,
    converged: bool = True,
) -> MeasureResult:
    return MeasureResult(
        width_pt=w,
        height_pt=h,
        baseline_pt=float(para.AlphabeticBaseline),
        line_count=lines,
        resolved_size_pt=resolved_size,
        overflow_kind=kind,  # type: ignore[arg-type]
        out_text=out_text,
        converged=converged,
    )


def _resolve_align(align: str, direction: str) -> object:
    """Map logical/explicit alignment and base direction to a paragraph alignment."""
    tl = skia.textlayout
    if align == "left":
        return tl.TextAlign.kLeft
    if align == "right":
        return tl.TextAlign.kRight
    if align == "center":
        return tl.TextAlign.kCenter
    # logical start/end resolved by base direction
    if align == "end":
        return tl.TextAlign.kLeft if direction == "rtl" else tl.TextAlign.kRight
    return tl.TextAlign.kRight if direction == "rtl" else tl.TextAlign.kLeft

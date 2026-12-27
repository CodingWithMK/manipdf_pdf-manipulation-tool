# ManiPDF UI Design System Reference

Authoritative visual tokens, layout metrics, widget contracts, and QSS rules for
`src/manipdf/gui/main.py` and `src/manipdf/gui/widgets/`.

---

## 1. Theme Palette Tokens

All styling flows through `STYLE_SHEET` token substitution in
`MainWindow.apply_theme(theme_name)` (`src/manipdf/gui/main.py`) and
`ThemeSegmentedToggle._apply_visual_state()` (`src/manipdf/gui/widgets/theme_toggle.py`).

### Brand Accent (Shared Across Themes)
| Role | Hex | Usage |
| :--- | :--- | :--- |
| Primary Accent (`ACCENT_RED`) | `#E53935` | `PrimaryButton`, active sidebar indicator & label, selected tab underline, input focus border, dropdown selection, sidebar title. |
| Primary Hover | `#C62828` | `QPushButton#PrimaryButton:hover` |
| Primary Pressed | `#B71C1C` | `QPushButton#PrimaryButton:pressed` |
| Primary Disabled | `#EF9A9A` (text `#EEEEEE`) | `QPushButton#PrimaryButton:disabled` |
| Toast Success | `rgba(76, 175, 80, 230)` | `ToastNotification(..., "success")` |
| Toast Error | `rgba(244, 67, 54, 230)` | `ToastNotification(..., "error")` |

### Main Window Dark vs. Light Tokens
| Token | Dark Theme | Light Theme |
| :--- | :--- | :--- |
| `%BG_COLOR%` | `#1E1E1E` | `#FAFAFA` |
| `%SIDEBAR_COLOR%` | `#252526` | `#FFFFFF` |
| `%TEXT_COLOR%` | `#FFFFFF` | `#212121` |
| `%DESC_COLOR%` | `#B0B0B0` | `#616161` |
| `%PLACEHOLDER_COLOR%` | `#757575` | `#9E9E9E` |
| `%HOVER_COLOR%` | `#333333` | `#F5F5F5` |
| `%BORDER_COLOR%` | `#3A3A3D` | `#DFDFE3` |
| `%DROP_ZONE_BG%` | `#2A2A2D` | `#F5F6F8` |
| `%INPUT_BG%` | `#252526` | `#FFFFFF` |
| `%STEPPER_BG%` | `#2F2F33` | `#F3F3F5` |
| `%STEPPER_HOVER%` | `#3D3D42` | `#E6E6EA` |
| `%STEPPER_PRESSED%` | `#4A4A50` | `#DCDCE0` |
| `%ARROW_COLOR%` | `#E0E0E0` | `#424242` |
| `%ARROW_DISABLED_COLOR%` | `#666666` | `#BDBDBD` |
| `%TAB_INACTIVE_COLOR%` | `#9E9E9E` | `#757575` |
| `%TAB_HOVER_COLOR%` | `#E0E0E0` | `#212121` |
| `%SCROLL_BG%` | `#232326` | `#F5F5F7` |

### `ThemeSegmentedToggle` Tokens
| Element | Dark Theme | Light Theme |
| :--- | :--- | :--- |
| Track background / border | `#1A1A1C` / `#333336` | `#EBEBED` / `#DCDCE0` |
| Active pill background / border / text | `#2E2E32` / `#45454A` / `#FFFFFF` | `#FFFFFF` / `#D2D2D7` / `#1A1A1A` |
| Inactive text / hover text | `#9E9E9E` / `#E0E0E0` | `#616161` / `#212121` |
| Inactive hover fill | `rgba(255, 255, 255, 0.06)` | `rgba(0, 0, 0, 0.05)` |

---

## 2. Layout & Sizing Constants

Defined in `src/manipdf/gui/main.py`:

- **Window default:** `1100 x 800`, Qt `Fusion` style, sidebar fixed width `240px`.
- **`BasePanel` layout:** margins `(30, 24, 30, 24)`, spacing `14px`; header title `24px bold` (`HeaderTitle`) + description `13px` (`HeaderDesc`), spacing `4px`.
- **`ToolTab` layout (`_configure_tab_layout`):** margins `(24, 20, 24, 24)`, spacing `14px`, `Qt.AlignmentFlag.AlignTop`.
- **`FileDropZone`:** `QSizePolicy(Expanding, Fixed)`:
  - Standard single zone: `DROP_ZONE_HEIGHT = 135`
  - Dual-zone (`Overlay`, `Compare`) or preview (`Extract`): `DROP_ZONE_COMPACT_HEIGHT = 105` (`compact=True`)
- **Inputs:**
  - `INPUT_HEIGHT = 38`, `INPUT_MAX_WIDTH = 520` via `_configure_text_input(...)`
  - `QComboBox` (Rotate angle): `160px` fixed width
  - `QSpinBox`: `110px` (`N-up` Rows/Cols), `160px` (`Create Blank` Pages)
- **Field groups (`_create_field_group`):** `0` outer margins, `6px` spacing between `QLabel#FieldLabel` (`13px`, weight `500`) and its input widget, `QSizePolicy(Expanding, Fixed)` (or `(Fixed, Fixed)` for compact spinbox groups).
- **Action row (`_create_action_row`):** `12px` top margin, `addStretch(1)` left of `QPushButton#PrimaryButton` (`padding: 10px 22px`, `border-radius: 6px`).
- **Trailing stretch rule:** Every non-expandable `ToolTab` MUST end with `layout.addStretch(1)` so Qt never distributes surplus vertical space between widgets. Tabs with intentionally expandable content (`MergeTab` file list, `SelectiveExtractTab` thumbnail preview) omit trailing stretch so their list/scroll area gets the stretch factor (`1`).
- **Sidebar footer (`SidebarFooter`):** `1px solid %BORDER_COLOR%` top border, margins `(16, 14, 16, 16)`, `8px` spacing, uppercase `"THEME"` `SidebarFooterLabel` (`11px`, weight `600`, `letter-spacing: 0.6px`) above `ThemeSegmentedToggle` (`38px` fixed height, `30px` segment buttons, `14x14` icons).

---

## 3. QSS & Custom Rendering Pitfalls

1. **Invisible `QSpinBox` & `QComboBox` arrows:** Whenever QSS customizes `border` or `background-color` on `QSpinBox` or `QComboBox`, Qt drops native OS indicator arrows. Always use `_get_chevron_icon_url(direction, color, size)` (`@lru_cache`, `QPainter` anti-aliased PNG in `tempfile.gettempdir()/manipdf_gui_icons`, returned as `.as_posix()`) and wire `%UP_ARROW_URL%`, `%DOWN_ARROW_URL%`, `%UP_ARROW_DISABLED_URL%`, `%DOWN_ARROW_DISABLED_URL%`, and `%COMBO_ARROW_URL%`.
2. **Dynamic QSS property updates:** After mutating Qt dynamic properties (e.g., `SidebarButton.setProperty("active", ...)` or `FileDropZone.setProperty("hover", ...)`), always call `self.style().unpolish(self); self.style().polish(self)` so QSS selectors re-evaluate immediately.
3. **Preventing theme feedback loops:** Wrap programmatic widget syncs in `QSignalBlocker(...)` (as done in `MainWindow.apply_theme` and `ThemeSegmentedToggle._apply_visual_state`).
4. **Vector icons over static PNG assets:** For small monochrome UI glyphs (sun, moon, chevrons), render via `QPainter` at `scale = 2` with `pixmap.setDevicePixelRatio(2)` so icons remain razor-sharp on Retina/HiDPI displays and tint cleanly per theme.
5. **Freeze-safe branding assets:** Resolve `docs/images/ManiPDF-logo.png` (and any future bundled images) through `resolve_asset_path(...)` / `get_bundle_root()`, never raw CWD-relative strings.
6. **Launch-state cursor bug:** Explicitly set `Qt.CursorShape.PointingHandCursor` on interactive controls and keep `QTimer.singleShot(100, self.refresh_cursors)` in `MainWindow.__init__`.

---

## 4. Async Task & UX Contract

Every tab action MUST follow `ToolTab.run_task(...)`:

```python
self.run_task(
    self.action_btn,
    "Working...",
    core_module.core_function,
    arg1,
    arg2,
    gui_context={"out": out_path},
)
```

- **State & cleanup guarantees:** `run_task` ignores clicks while `self._is_busy` is `True`, disables the button with `"⏳ " + loading_text`, sets `WaitCursor`, pops `gui_context` into `self._task_context`, and runs `PdfWorker` on `QThreadPool.globalInstance()`. Both `_handle_task_finished` and `_handle_task_error` call `_cleanup_ui()` before invoking `on_task_success` / `on_task_error`.
- **Feedback:** Report completion or errors via `self.parent_panel.show_toast(message, "success" | "error")` (5s auto-fade `ToastNotification`).

---

## 5. Adding a New GUI Tab — Checklist

1. Subclass `ToolTab` (or use `ToolTab()` inside the appropriate category panel: `OrganizationPanel`, `SecurityPanel`, `ModificationPanel`, `ConversionPanel`, `AdvancedPanel`).
2. Add `_create_description_label(...)`, bounded `FileDropZone(multiple=..., compact=...)`, `_create_field_group(...)` inputs with explicit width caps, `_create_action_row(primary_btn)`, and `layout.addStretch(1)` (unless expandable).
3. Wire action through `run_task(...)` with `gui_context` and implement `on_task_success` / `on_task_error`.
4. Add unit/layout assertions in `tests/unit/test_gui_widgets.py` and `tests/integration/test_gui_layout.py` (bounds, trailing stretch, Dark & Light QSS), plus a real `QThreadPool` workflow test in `tests/e2e/test_gui_workflows_e2e.py`.

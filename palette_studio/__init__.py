# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025 NXSTYNATE
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.

"""
Palette for Blender
================================

Import terminal color schemes (.itermcolors, Gogh/base16 YAML, kitty .conf)
and apply them as Blender themes. Each Blender theme colour is an exact colour
from the source palette (the 16 ANSI slots plus bg/fg/cursor/selection); the
role -> slot mapping lives in ``color_roles.ROLE_MAP``.

Author: NXSTYNATE
License: GPL-3.0
"""

_needs_reload = "bpy" in locals()

import bpy
import colorsys
import json
import os
import uuid
import traceback
import xml.etree.ElementTree as ET
from bpy.app.handlers import persistent
from bpy.props import (
    StringProperty,
    IntProperty,
    BoolProperty,
    CollectionProperty,
    FloatProperty,
    FloatVectorProperty,
)
from bpy.types import (
    Operator,
    Panel,
    PropertyGroup,
    UIList,
)

from . import (
    color_math,
    color_roles,
    iterm_parser,
    blender_theme_map,
    apply,
    repo,
    popular,
    prefs,
    palette_slots,
    look_styles,
    download_job,
)

if _needs_reload:
    import importlib
    color_math = importlib.reload(color_math)
    color_roles = importlib.reload(color_roles)
    iterm_parser = importlib.reload(iterm_parser)
    blender_theme_map = importlib.reload(blender_theme_map)
    look_styles = importlib.reload(look_styles)
    apply = importlib.reload(apply)
    repo = importlib.reload(repo)
    popular = importlib.reload(popular)
    palette_slots = importlib.reload(palette_slots)
    prefs = importlib.reload(prefs)


# =========================================================================
# Color slot labels — maps index to human-readable role
# =========================================================================

# Defined in palette_slots.py so prefs.py can import them without a cycle.
PALETTE_SLOTS = palette_slots.PALETTE_SLOTS


def _hex_from_rgb(r, g, b):
    # round() rather than truncation: a truncation turns 1.0 into 0xFE, so
    # pure white/black in a theme showed up as #FEFEFE / #010101.
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(round(r * 255)))),
        max(0, min(255, int(round(g * 255)))),
        max(0, min(255, int(round(b * 255)))),
    )


def _rgb_from_hex(hexstr):
    """Parse hex like '#FF00AA' or 'FF00AA' into (r,g,b) floats."""
    h = hexstr.strip().lstrip('#')
    if len(h) != 6:
        return None
    try:
        r = int(h[0:2], 16) / 255.0
        g = int(h[2:4], 16) / 255.0
        b = int(h[4:6], 16) / 255.0
        return (r, g, b)
    except ValueError:
        return None


def _set_palette_color(item, linear):
    """Programmatic swatch/hex synchronization without quantizing source floats."""
    global _suppress_palette_updates
    previous = _suppress_palette_updates
    _suppress_palette_updates = True
    try:
        item.color = linear
        item.hex_value = _hex_from_rgb(*color_math.linear_to_srgb(linear))
    finally:
        _suppress_palette_updates = previous


# =========================================================================
# Property groups
# =========================================================================

class PALETTE_STUDIO_ThemeItem(PropertyGroup):
    name: StringProperty(name="Theme Name")
    path: StringProperty(name="File Path")
    source: StringProperty(name="Source")
    favorite: BoolProperty(name="Favourite", default=False)
    dark: BoolProperty(name="Dark Theme", default=True)
    # Noctalia packs a dark and a light palette into one file, so the entry
    # remembers which one it stands for (empty for every other format).
    variant: StringProperty(name="Variant")


# Live apply debounce: a colour-wheel drag fires an update per mouse move, so
# the re-apply is coalesced through a one-shot timer instead of rewriting the
# whole theme on every tick.
_suppress_palette_updates = False
_suppress_theme_selection = False
_theme_list_initialized = False


def _schedule_live_apply():
    """Coalesce edits into one pending callback (Blender timers use callables)."""
    if not bpy.app.timers.is_registered(_run_live_apply):
        bpy.app.timers.register(_run_live_apply, first_interval=0.05)


def _run_live_apply():
    """One-shot timer body: apply once, then let the next edit schedule again."""
    prefs._reapply_loaded_palette(bpy.context)
    return None


def cancel_live_apply():
    """Drop a pending live apply (called from unregister)."""
    if bpy.app.timers.is_registered(_run_live_apply):
        bpy.app.timers.unregister(_run_live_apply)


def _maybe_live_apply(context):
    """Schedule a live re-apply when a palette is loaded in the editor.

    Palette Editor edits always apply live, like Finetune. During
    ``_populate_palette_from_theme`` the loaded flag is still False, so the
    programmatic writes there never queue an apply.
    """
    if _suppress_palette_updates:
        return
    try:
        wm = context.window_manager
        if not wm.palette_studio_palette_loaded or not len(wm.palette_studio_palette):
            return
    except Exception:
        return
    _schedule_live_apply()


def _on_palette_hex_update(self, context):
    """When hex field is edited, update the color swatch.

    ``hex_value`` is sRGB text, while ``color`` is a ``subtype='COLOR'``
    property, which Blender stores in linear light. Convert on the way in,
    otherwise the swatch drifts lighter than the hex it is supposed to show.
    """
    global _suppress_palette_updates
    if _suppress_palette_updates:
        return
    rgb = _rgb_from_hex(self.hex_value)
    if rgb is None:
        return
    _suppress_palette_updates = True
    try:
        self.color = color_math.srgb_to_linear(rgb)
        self.hex_value = _hex_from_rgb(*rgb)
    finally:
        _suppress_palette_updates = False
    _maybe_live_apply(context)


def _on_palette_color_update(self, context):
    """When color swatch is edited, update the hex field and apply live."""
    global _suppress_palette_updates
    if _suppress_palette_updates:
        return
    _suppress_palette_updates = True
    try:
        self.hex_value = _hex_from_rgb(*color_math.linear_to_srgb(self.color))
    finally:
        _suppress_palette_updates = False
    _maybe_live_apply(context)


def _on_palette_slot_enabled_update(self, context):
    """Quick Adjust checkbox: live-apply (the base colour is untouched)."""
    _maybe_live_apply(context)


def _on_quick_adjust_update(self, context):
    """Quick Adjust sliders: live-apply (debounced)."""
    _maybe_live_apply(context)


def _preview_color_get(self):
    """Return the live palette colour for the read-only header preview."""
    return tuple(self.color)


def _preview_color_set(self, value):
    """Ignore writes: the header preview must never edit the palette."""
    pass


class PALETTE_STUDIO_PaletteColor(PropertyGroup):
    """A single editable color in the palette."""
    slot_id: StringProperty(name="Slot ID")
    label: StringProperty(name="Label")
    color: FloatVectorProperty(
        name="Color",
        subtype='COLOR',
        size=3,
        min=0.0, max=1.0,
        default=(0.5, 0.5, 0.5),
        update=_on_palette_color_update,
    )
    hex_value: StringProperty(
        name="Hex",
        default="#808080",
        maxlen=7,
        update=_on_palette_hex_update,
    )
    # Read-only colour button for the header preview. Blender dims disabled
    # swatches by 50%, so a getter/setter property keeps it enabled (full
    # brightness) while the setter discards every edit.
    preview_color: FloatVectorProperty(
        name="Preview Color",
        description="Read-only preview; edit palette colors on the Palette page",
        subtype='COLOR',
        size=3,
        min=0.0, max=1.0,
        get=_preview_color_get,
        set=_preview_color_set,
    )
    # Quick Adjust skips unchecked ANSI slots; their swatch stays editable.
    enabled: BoolProperty(
        name="Enabled",
        description="Include this ANSI slot in the Quick Adjust sliders",
        default=True,
        update=_on_palette_slot_enabled_update,
    )
    source_missing: BoolProperty(default=False)
    # Store original color for reset
    orig_r: bpy.props.FloatProperty(default=0.5)
    orig_g: bpy.props.FloatProperty(default=0.5)
    orig_b: bpy.props.FloatProperty(default=0.5)


# =========================================================================
# Helpers
# =========================================================================

def _populate_palette_from_theme(wm, palette_theme):
    """Fill the editable palette collection from a parsed iTerm theme."""
    # Cleared first: the live-apply callbacks stay inert while the collection
    # is being rebuilt (see _maybe_live_apply).
    wm.palette_studio_palette_loaded = False
    wm.palette_studio_palette.clear()

    cancel_live_apply()
    ansi = palette_theme.get("ansi") or []
    from .color_roles import resolve_slot
    role_defaults = {
        "cursor": resolve_slot(palette_theme, "cursor"),
        "selection": resolve_slot(palette_theme, "selection"),
    }

    for slot_id, label in PALETTE_SLOTS:
        item = wm.palette_studio_palette.add()
        item.slot_id = slot_id
        item.label = label
        item.source_missing = not slot_id.startswith('ansi_') and palette_theme.get(slot_id) is None

        # Determine the color for this slot
        if slot_id.startswith("ansi_"):
            idx = int(slot_id.split("_")[1])
            if idx < len(ansi) and ansi[idx]:
                c = ansi[idx]
            else:
                c = (0.5, 0.5, 0.5)
        else:
            c = palette_theme.get(slot_id)
            if c is None:
                # Use sensible defaults for missing extras
                if slot_id == "bg":
                    c = ansi[0] if len(ansi) > 0 and ansi[0] else (0.1, 0.1, 0.1)
                elif slot_id == "fg":
                    c = ansi[7] if len(ansi) > 7 and ansi[7] else (0.9, 0.9, 0.9)
                elif slot_id in role_defaults:
                    c = role_defaults[slot_id]
                else:
                    c = (0.5, 0.5, 0.5)

        # ``color`` is a subtype='COLOR' property, so Blender holds it in
        # linear light; the parsed theme and ``hex_value`` are sRGB. Convert on
        # the way in or the swatch renders lighter than the hex code.
        linear = color_math.srgb_to_linear(c[:3])
        _set_palette_color(item, linear)
        item.orig_r = linear[0]
        item.orig_g = linear[1]
        item.orig_b = linear[2]
        item.enabled = True

    # Quick Adjust starts neutral for every newly loaded palette.
    wm.palette_quick_hue = 0.5
    wm.palette_quick_sat = 1.0
    wm.palette_quick_val = 1.0
    wm.palette_quick_alpha = 1.0

    wm.palette_studio_palette_loaded = True
    wm.palette_studio_palette_theme_name = palette_theme.get("name", "Unknown")
    _store_palette_session(wm)


_QUICK_ADJUST_PROPS = ("palette_quick_hue", "palette_quick_sat",
                       "palette_quick_val", "palette_quick_alpha")


def _store_palette_session(wm):
    """Remember the loaded palette with its edits in the add-on preferences.

    WindowManager properties are lost on File > New / Open and on restart, while
    Blender keeps showing the edited theme. Saved alongside that theme, so both
    are kept or discarded together.
    """
    try:
        addon_prefs = bpy.context.preferences.addons[__package__].preferences
        addon_prefs.palette_session = json.dumps({
            "name": wm.palette_studio_palette_theme_name,
            "quick": [getattr(wm, prop) for prop in _QUICK_ADJUST_PROPS],
            "slots": {item.slot_id: {
                "color": list(item.color),
                "orig": [item.orig_r, item.orig_g, item.orig_b],
                "enabled": item.enabled,
                "missing": item.source_missing,
            } for item in wm.palette_studio_palette},
        })
    except Exception:
        traceback.print_exc()


def _restore_palette_session(wm):
    """Refill the Palette Editor from the saved session; never touches the theme."""
    try:
        addon_prefs = bpy.context.preferences.addons[__package__].preferences
        if not addon_prefs.palette_session:
            return False
        # Read everything first: a damaged value must not leave half a palette.
        data = json.loads(addon_prefs.palette_session)
        name = str(data["name"])
        quick = [float(value) for value in data["quick"]]
        slots = []
        for slot_id, label in PALETTE_SLOTS:
            saved = data["slots"][slot_id]
            color, orig = ([float(c) for c in saved[key]] for key in ("color", "orig"))
            if len(color) != 3 or len(orig) != 3:
                raise ValueError("invalid colour")
            slots.append((slot_id, label, color, orig,
                          bool(saved["enabled"]), bool(saved["missing"])))
        if len(quick) != len(_QUICK_ADJUST_PROPS):
            raise ValueError("invalid Quick Adjust values")
    except (AttributeError, KeyError, TypeError, ValueError):
        return False

    # Flag off while filling, so the update callbacks cannot queue an apply.
    wm.palette_studio_palette_loaded = False
    wm.palette_studio_palette.clear()
    for slot_id, label, color, orig, enabled, missing in slots:
        item = wm.palette_studio_palette.add()
        item.slot_id = slot_id
        item.label = label
        item.source_missing = missing
        _set_palette_color(item, color)
        item.orig_r, item.orig_g, item.orig_b = orig
        item.enabled = enabled
    for prop, value in zip(_QUICK_ADJUST_PROPS, quick):
        setattr(wm, prop, value)
    wm.palette_studio_palette_theme_name = name
    wm.palette_studio_palette_loaded = True
    return True


# Finetune palette colours: (theme key consumed by build_palette, preference).
_FINETUNE_COLOR_PROPS = (
    ("playhead_color", "finetune_playhead"),
    ("keyframe_selected_color", "finetune_keyframe_selected"),
    ("axis_x_color", "finetune_axis_x"),
    ("axis_y_color", "finetune_axis_y"),
    ("axis_z_color", "finetune_axis_z"),
    ("object_selected_color", "finetune_object_selected"),
    ("object_active_color", "finetune_active_object"),
)


_ACCENT_ROLES = ("accent_primary", "accent_secondary", "accent_tertiary")


def _slot_color(theme, slot_id):
    """Resolve a palette slot id ("ansi_3", "selection", …) to RGB in a
    normalized theme dict. Returns None when the slot is missing/empty.

    A slot carrying Quick Adjust alpha comes back as RGBA, so an accent or
    Finetune pick pointing at it inherits that alpha.
    """
    if not slot_id:
        return None
    if slot_id.startswith("ansi_"):
        try:
            idx = int(slot_id.split("_", 1)[1])
        except (ValueError, IndexError):
            return None
        ansi = theme.get("ansi") or []
        if 0 <= idx < len(ansi) and ansi[idx]:
            color = ansi[idx]
            return tuple(color[:4]) if len(color) > 3 else tuple(color[:3])
        return None
    color = theme.get(slot_id)
    if color:
        return tuple(color[:4]) if len(color) > 3 else tuple(color[:3])
    return None


def _palette_slot_enabled(wm, slot_id):
    """Quick Adjust checkbox state for one slot (missing slot = excluded)."""
    try:
        for item in wm.palette_studio_palette:
            if item.slot_id == slot_id:
                return bool(item.enabled)
    except Exception:
        pass
    return False


def _apply_quick_adjust(theme, wm):
    """Apply the Palette Editor's Quick Adjust sliders to ANSI 0-15.

    Hue is a position on the hue circle, exactly like Blender's own hue slider:
    0.5 is neutral and 0/1 wrap around. Saturation and value are multipliers
    where 1.0 is neutral. Alpha is written as the slot's alpha. Only checked
    slots are touched, and every value is recomputed from the slot's untouched
    base colour, so the sliders are non-destructive: at their defaults this
    returns the theme unchanged and the palette is byte-identical to a plain
    apply. bg/fg/cursor/selection are never touched.

    Alpha is only added to a tuple when it is actually below 1, so the default
    path keeps the plain RGB values the rest of the pipeline expects.
    """
    try:
        hue = float(wm.palette_quick_hue)
        sat = float(wm.palette_quick_sat)
        val = float(wm.palette_quick_val)
        alpha = float(wm.palette_quick_alpha)
    except (AttributeError, TypeError):
        return theme

    hue_shift = hue - 0.5
    neutral = (abs(hue_shift) < 1e-9
               and abs(sat - 1.0) < 1e-9
               and abs(val - 1.0) < 1e-9)
    alpha_on = abs(alpha - 1.0) > 1e-6
    if neutral and not alpha_on:
        return theme

    ansi = list(theme.get("ansi") or ())
    for i in range(min(16, len(ansi))):
        color = ansi[i]
        if not color:
            continue
        if not _palette_slot_enabled(wm, "ansi_%d" % i):
            continue

        r, g, b = color[:3]
        if not neutral:
            h, s, v = colorsys.rgb_to_hsv(r, g, b)
            h = (h + hue_shift) % 1.0
            s = min(1.0, max(0.0, s * sat))
            v = min(1.0, max(0.0, v * val))
            r, g, b = colorsys.hsv_to_rgb(h, s, v)

        ansi[i] = (r, g, b, alpha) if alpha_on else (r, g, b)

    theme["ansi"] = ansi
    return theme


def _apply_accent_overrides(theme, addon_prefs, reset_axes=True):
    """Copy the user's colour choices into a normalized theme dict.

    Covers the three accent roles, the three Outline roles, the Background 1/2
    surface overrides and the Finetune palette colours (Playhead, Axis X/Y/Z).
    The dropdown roles pick *which palette slot* supplies the colour, so they
    are resolved against whatever theme is being applied; the two background
    roles carry a literal colour instead. Missing slots are left for
    build_palette() to fall back on.

    When ``reset_axes`` is set (any palette/theme apply), the axis dropdowns are
    written back to their ANSI defaults first — an axis pick is a per-palette
    tweak. Doing it here, before build_palette() runs, keeps the dropdown and the
    applied theme in sync. Live Finetune tweaks pass reset_axes=False.
    """
    if addon_prefs is None:
        return theme
    if reset_axes:
        try:
            from . import prefs as _prefs_mod
            _prefs_mod.reset_axis_colors(addon_prefs)
        except Exception:
            pass
    for role in ("accent_primary", "accent_secondary", "accent_tertiary",
                 "outline_color", "outline_color_2", "outline_color_3"):
        color = _slot_color(theme, getattr(addon_prefs, role, None))
        if color:
            theme[role] = color
    # Background 1 / 2 are direct colour overrides (Finetune toggle + swatch)
    # rather than slot picks. Their properties hold LINEAR light while the theme
    # dict and apply.py work in sRGB. Nothing is written while a toggle is off,
    # so color_roles.SLOT_CHAINS supplies the palette background instead
    # (Background 2 falls back to Background 1, then to the background).
    try:
        from . import prefs as _prefs_mod
        for role in ("bg_primary", "bg_secondary"):
            if not getattr(addon_prefs, "finetune_%s_custom" % role, False):
                continue
            rgba = getattr(_prefs_mod, "_effective_%s" % role)(addon_prefs)
            theme[role] = (*color_math.linear_to_srgb(rgba[:3]), rgba[3])
    except Exception:
        pass
    # Finetune colours may point at an accent role, so this runs after the
    # accent loop above has filled them in.
    for key, prop in _FINETUNE_COLOR_PROPS:
        pick = getattr(addon_prefs, prop, None)
        color = _slot_color(theme, pick)
        if not color and pick in _ACCENT_ROLES:
            # The accent itself fell back (e.g. Tertiary -> Selection -> ANSI 5
            # in a palette without a selection colour): follow that fallback
            # instead of this control's own unrelated default.
            color = color_roles.resolve_slot(theme, pick)
        if color:
            theme[key] = color
    return theme


def _build_theme_from_palette(wm, addon_prefs=None, reset_axes=True):
    """Reconstruct an iTerm theme dict from the editable palette."""
    theme = {
        "name": wm.palette_studio_palette_theme_name,
        "ansi": [],
    }

    # Build a lookup. ``item.color`` is linear light (COLOR subtype), the
    # theme dict expects sRGB.
    palette_map = {}
    for item in wm.palette_studio_palette:
        palette_map[item.slot_id] = color_math.linear_to_srgb(item.color)

    # ANSI 0-15
    for i in range(16):
        key = f"ansi_{i}"
        theme["ansi"].append(palette_map.get(key, (0.5, 0.5, 0.5)))

    # Named
    theme["bg"] = palette_map.get("bg", theme["ansi"][0])
    theme["fg"] = palette_map.get("fg", theme["ansi"][7])
    theme["cursor"] = palette_map.get("cursor")
    theme["selection"] = palette_map.get("selection")
    # Display missing roles using their shared fallback, but retain absence
    # until edited. In particular, tertiary accent has its own selection fallback.
    for item in wm.palette_studio_palette:
        if item.slot_id in ('cursor', 'selection') and item.source_missing:
            if tuple(item.color) == (item.orig_r, item.orig_g, item.orig_b):
                theme[item.slot_id] = None

    # Set extras to None that we don't expose
    theme["cursor_text"] = None
    theme["selected_text"] = None
    theme["bold"] = None

    # Quick Adjust rewrites the ANSI colours; the accent roles and Finetune
    # picks resolve afterwards so they follow the adjusted values.
    theme = _apply_quick_adjust(theme, wm)

    return _apply_accent_overrides(theme, addon_prefs, reset_axes)


# =========================================================================
# Operators
# =========================================================================

class PALETTE_STUDIO_OT_refresh_repo(Operator):
    """Download the enabled palette sources in the background"""
    bl_idname = "palette_studio.refresh_repo"
    bl_label = "Refresh Theme List"
    bl_options = {'REGISTER'}

    def execute(self, context):
        addon_prefs = context.preferences.addons[__package__].preferences

        # One job at a time: downloads run in a separate process polled by a
        # bpy.app.timers callback (never a thread), so the UI stays responsive.
        if download_job.is_running():
            self.report({'WARNING'},
                        "A palette download is already running. Use Cancel to stop it.")
            return {'CANCELLED'}

        try:
            cache_dir = repo.get_cache_dir()
        except Exception as e:
            self.report({'ERROR'}, f"Failed to refresh: {e}")
            traceback.print_exc()
            return {'CANCELLED'}

        # Respect Blender's online access setting (required for extensions platform)
        if not bpy.app.online_access:
            self.report({'ERROR'},
                "Online access is disabled. Enable in Preferences > System > Network.")
            return {'CANCELLED'}
        enabled = addon_prefs.get_enabled_sources()
        if not enabled:
            self.report({'ERROR'}, "No sources enabled. Turn one on in Settings > Sources.")
            return {'CANCELLED'}

        def _on_finished(result):
            # Runs on Blender's main thread from the coordinator's timer.
            try:
                live = bpy.context.preferences.addons[__package__].preferences
            except Exception:
                return
            # A partial refresh still published new palettes, so list them.
            # Never auto-apply a palette from here.
            if result.get("status") not in ("ok", "partial"):
                return
            try:
                repo.ensure_index_flags()
                themes = repo.get_theme_list()
                if not themes:
                    live.themes_loaded = False
                    return
                live.themes_loaded = True
                wm = bpy.context.window_manager
                query = wm.palette_studio_theme_search
                if query:
                    themes = repo.search_themes(query, themes)
                _populate_theme_list(wm, themes)
                prefs.schedule_save()
                prefs._redraw_after_apply()
            except Exception:
                traceback.print_exc()

        try:
            started = download_job.start(
                'remote', cache_dir=cache_dir,
                enabled_sources=enabled, on_finished=_on_finished,
            )
        except Exception as e:
            self.report({'ERROR'}, f"Failed to refresh: {e}")
            traceback.print_exc()
            return {'CANCELLED'}

        if not started:
            self.report({'WARNING'}, "A palette download is already running.")
            return {'CANCELLED'}

        self.report({'INFO'}, "Downloading palettes in the background. Use Cancel to stop.")
        return {'FINISHED'}


def _unload_library(context):
    """Empty the browser and delete the downloads; returns how many items stayed."""
    global _theme_list_initialized
    _theme_list_initialized = True
    if bpy.app.timers.is_registered(_restore_theme_list):
        bpy.app.timers.unregister(_restore_theme_list)
    wm = context.window_manager

    # Flag first so the search/sort callbacks don't repopulate the list
    # from an index we are about to delete.
    context.preferences.addons[__package__].preferences.themes_loaded = False
    _removed, failed = repo.clear_cache()

    wm.palette_studio_theme_search = ""
    wm.palette_studio_themes.clear()
    wm.palette_studio_theme_active = -1
    wm.palette_studio_theme_count = 0
    prefs.schedule_save()
    return failed


_UNLOAD_FAILED = "Some downloaded files could not be deleted. Try Unload again."


class PALETTE_STUDIO_OT_unload_themes(Operator):
    """Unload the theme list and delete downloaded theme files"""
    bl_idname = "palette_studio.unload_themes"
    bl_label = "Unload"
    bl_options = {'REGISTER'}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(
            self, event,
            title="Unload Palettes?",
            message="Deletes the downloaded palette files. Your Blender theme, "
                    "presets and favourites are kept. Download again any time.",
            confirm_text="Unload",
            icon='WARNING',
        )

    def execute(self, context):
        if download_job.is_running():
            self.report({'WARNING'}, "Cancel the refresh and wait for it to finish before unloading")
            return {'CANCELLED'}
        if _unload_library(context):
            download_job.set_message(_UNLOAD_FAILED, failed=True)
            self.report({'WARNING'}, _UNLOAD_FAILED)
        else:
            message = "Downloads removed. Your current theme is kept."
            download_job.set_message(message)
            self.report({'INFO'}, message)
        prefs._redraw_after_apply()
        return {'FINISHED'}


class PALETTE_STUDIO_OT_reset_everything(Operator):
    """Delete the downloaded palettes and return all Palette Studio settings to default"""
    bl_idname = "palette_studio.reset_everything"
    bl_label = "Reset Everything"
    bl_options = {'REGISTER'}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(
            self, event,
            title="Reset Everything?",
            message="Deletes downloaded palettes, favourites and all Palette Studio settings. "
                    "Finetune changes are removed from the current theme. Its palette colors "
                    "and your saved presets are kept. This cannot be undone.",
            confirm_text="Reset Everything",
            icon='WARNING',
        )

    def execute(self, context):
        if download_job.is_running():
            self.report({'WARNING'}, "Cancel the download and wait for it to finish first")
            return {'CANCELLED'}
        cancel_live_apply()
        addon_prefs = context.preferences.addons[__package__].preferences
        # First, while the palette is still loaded: fonts and overrides go back.
        prefs.reset_finetune(context)
        # Blender still shows the palette's colours afterwards, so the saved
        # "previous theme" must not be replaced by them on the next apply.
        applied = addon_prefs.palette_applied
        detach_loaded_palette(context)
        failed = _unload_library(context)
        prefs.reset_all_settings(addon_prefs)
        addon_prefs.palette_applied = applied
        prefs.schedule_save(force=True)
        message = _UNLOAD_FAILED if failed else "Palette Studio was reset."
        download_job.set_message(message, failed=bool(failed))
        self.report({'WARNING' if failed else 'INFO'}, message)
        prefs._redraw_after_apply()
        return {'FINISHED'}


class PALETTE_STUDIO_OT_reset_finetune(Operator):
    """Return every Finetune setting except UI Scale to its default"""
    bl_idname = "palette_studio.reset_finetune"
    bl_label = "Reset Finetune"
    bl_options = {'REGISTER'}

    def execute(self, context):
        prefs.reset_finetune(context)
        self.report({'INFO'}, "Finetune reset")
        return {'FINISHED'}


class PALETTE_STUDIO_OT_load_palette(Operator):
    """Load the selected theme into the palette editor for customization"""
    bl_idname = "palette_studio.load_palette"
    bl_label = "Load into Editor"
    bl_options = {'REGISTER'}

    def execute(self, context):
        from . import iterm_parser

        wm = context.window_manager
        idx = wm.palette_studio_theme_active
        if idx < 0 or idx >= len(wm.palette_studio_themes):
            self.report({'ERROR'}, "No theme selected")
            return {'CANCELLED'}

        theme_item = wm.palette_studio_themes[idx]

        try:
            palette_theme = _parse_theme_item(theme_item)
            _snapshot_before_first_apply(context)
            _populate_palette_from_theme(wm, palette_theme)
            if not prefs._reapply_loaded_palette(context):
                raise RuntimeError("Could not apply the reloaded palette")
            self.report({'INFO'}, f"Loaded palette: {theme_item.name}")
        except Exception as e:
            self.report({'ERROR'}, f"Failed to load: {e}")
            traceback.print_exc()
            return {'CANCELLED'}

        return {'FINISHED'}


def _parse_theme_item(item):
    """Parse a browser entry; a Noctalia variant keeps its "(Dark)"/"(Light)" name."""
    palette_theme = iterm_parser.parse_theme_file(item.path, item.variant)
    if item.variant and item.name:
        palette_theme["name"] = item.name
    return palette_theme


def _theme_preset_path(name):
    """Path of an existing saved theme preset with this name, else None.

    Blender stores interface-theme presets as .xml under presets/interface_theme;
    match by display name so names containing spaces resolve correctly.
    """
    name = (name or "").strip()
    if not name:
        return None
    try:
        # Saving writes AddPresetBase.as_filename(name).xml, which turns
        # brackets, dots, spaces etc. into "_": look for that exact file
        # first, or "X (Dark)" never matches and cannot be overwritten.
        from bl_operators.presets import AddPresetBase
        filename = AddPresetBase.as_filename(name)
        if filename:
            found = bpy.utils.preset_find(filename, "interface_theme", ext=".xml")
            if found:
                return found
        return bpy.utils.preset_find(
            name, "interface_theme", display_name=True, ext=".xml") or None
    except Exception:
        return None


def _write_theme_preset(name):
    """Native preset writer kept as a small failure-injection boundary."""
    return bpy.ops.wm.interface_theme_preset_add(name=name)


def _save_theme_preset(context, name, existing_path=None):
    """Stage with Blender's native writer, then atomically publish a user preset."""
    from bl_operators.presets import AddPresetBase

    root = bpy.utils.user_resource('SCRIPTS', path='presets/interface_theme', create=True)
    if not root:
        raise OSError("Could not create user theme preset directory")
    root = os.path.realpath(root)
    filename = AddPresetBase.as_filename(name)
    if not filename:
        raise ValueError("Theme name has no usable filename")
    target = os.path.join(root, filename + '.xml')
    if existing_path:
        target = os.path.abspath(existing_path)
        try:
            inside = os.path.commonpath((root, os.path.realpath(target))) == root
        except ValueError:  # different drives on Windows
            inside = False
        if (not inside
                or bpy.utils.is_path_builtin(target)
                or bpy.utils.is_path_extension(target)
                or os.path.islink(target)):
            raise ValueError("Built-in and extension presets cannot be overwritten; choose a new name")
    elif os.path.lexists(target):
        raise FileExistsError("Preset already exists; confirm overwrite first")

    pending_name = 'palette_studio_pending_' + uuid.uuid4().hex
    pending_path = os.path.join(root, pending_name + '.xml')
    theme = context.preferences.themes[0]
    previous_path = theme.filepath
    menu = bpy.types.USERPREF_MT_interface_theme_presets
    previous_label = menu.bl_label
    published = False
    try:
        result = _write_theme_preset(pending_name)
        if result != {'FINISHED'}:
            raise OSError("Blender could not write the theme preset")
        if ET.parse(pending_path).getroot().tag != 'bpy':
            raise ValueError("Blender produced an invalid theme preset")
        os.replace(pending_path, target)
        published = True
        theme.filepath = target
        # Blender's Remove button finds the file by this label, not title-cased.
        menu.bl_label = bpy.path.display_name(os.path.basename(target), title_case=False)
        return target
    finally:
        if not published:
            theme.filepath = previous_path
            # The native writer renames the menu to the pending file.
            menu.bl_label = previous_label
        if os.path.isfile(pending_path):
            os.remove(pending_path)


class PALETTE_STUDIO_OT_save_theme(Operator):
    """Save the customized palette as a new user theme"""
    bl_idname = "palette_studio.save_theme"
    bl_label = "Save as New Theme"
    bl_options = {'REGISTER'}

    theme_name: StringProperty(
        name="Theme Name",
        description="Name for the new custom theme",
        default="",
    )
    # Set by the follow-up invocation that shows the overwrite confirmation.
    confirm_flow: BoolProperty(default=False, options={'SKIP_SAVE'})

    def draw(self, context):
        layout = self.layout
        layout.label(text="Save Palette Preset", icon='FILE_TICK')
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.prop(self, "theme_name", text="Name")
        if not self.confirm_flow and _theme_preset_path(self.theme_name):
            box = layout.box()
            box.label(text="This preset name already exists.", icon='ERROR')
            box.label(text="Continue to confirm overwrite.")

    def invoke(self, context, event):
        if self.confirm_flow:
            name = self.theme_name.strip()
            return context.window_manager.invoke_confirm(
                self, event,
                title="Overwrite Theme?",
                message=f'A theme named "{name}" already exists. Overwrite it?',
                confirm_text="Overwrite",
                icon='ERROR',
            )

        wm = context.window_manager
        if wm.palette_studio_palette_loaded and wm.palette_studio_palette_theme_name:
            self.theme_name = wm.palette_studio_palette_theme_name
        else:
            self.theme_name = "Custom Theme"

        existing = _theme_preset_path(self.theme_name)
        return context.window_manager.invoke_props_dialog(
            self, confirm_text="Overwrite" if existing else "Save")

    def execute(self, context):
        from . import blender_theme_map, apply

        wm = context.window_manager

        if not wm.palette_studio_palette_loaded or len(wm.palette_studio_palette) == 0:
            self.report({'ERROR'}, "No palette loaded. Load a theme first.")
            return {'CANCELLED'}

        name = self.theme_name.strip()
        if not name:
            self.report({'ERROR'}, "Enter a theme name")
            return {'CANCELLED'}

        existing_path = _theme_preset_path(name)

        # First pass with a name clash: ask before touching the saved theme.
        if existing_path and not self.confirm_flow:
            bpy.ops.palette_studio.save_theme(
                'INVOKE_DEFAULT', confirm_flow=True, theme_name=name)
            return {'FINISHED'}

        try:
            palette_theme = _build_theme_from_palette(
                wm, context.preferences.addons[__package__].preferences, reset_axes=False)
            palette = blender_theme_map.build_palette(palette_theme)
            apply.apply_theme_to_blender(palette)

            _save_theme_preset(context, name, existing_path)

            if existing_path:
                self.report({'INFO'}, f"Overwrote custom theme: {name}")
            else:
                self.report({'INFO'}, f"Saved custom theme: {name}")
        except Exception as e:
            self.report({'ERROR'}, f"Failed to save theme: {e}")
            traceback.print_exc()
            return {'CANCELLED'}

        return {'FINISHED'}


class PALETTE_STUDIO_OT_reset_palette(Operator):
    """Reset all palette colors to the original theme values"""
    bl_idname = "palette_studio.reset_palette"
    bl_label = "Reset to Original"
    bl_options = {'REGISTER'}

    def execute(self, context):
        wm = context.window_manager
        for item in wm.palette_studio_palette:
            _set_palette_color(item, (item.orig_r, item.orig_g, item.orig_b))
            item.enabled = True
        _maybe_live_apply(context)

        # Quick Adjust back to neutral. These writes queue one debounced live
        # re-apply (see _maybe_live_apply), which is what makes the reset
        # visible now that there is no Apply button.
        wm.palette_quick_hue = 0.5
        wm.palette_quick_sat = 1.0
        wm.palette_quick_val = 1.0
        wm.palette_quick_alpha = 1.0

        self.report({'INFO'}, "Palette reset to original")
        return {'FINISHED'}


_keep_roundness = False


def detach_loaded_palette(context):
    """Disconnect source/editor state without changing Blender's current theme."""
    global _suppress_theme_selection
    cancel_live_apply()
    wm = context.window_manager
    wm.palette_studio_palette_loaded = False
    wm.palette_studio_palette.clear()
    wm.palette_studio_palette_theme_name = ''
    wm.palette_studio_last_error = ''
    addon_prefs = context.preferences.addons[__package__].preferences
    addon_prefs.last_selected_theme_path = ''
    addon_prefs.last_selected_theme_variant = ''
    # A newly chosen native preset owns its gradients, not the previous palette.
    addon_prefs.look_style_shading_defaults = ''
    # ...and its own text/grid colours: saved native snapshots are stale.
    addon_prefs.native_text_snapshot = ''
    addon_prefs.native_grid_snapshot = ''
    addon_prefs.native_rows_snapshot = ''
    addon_prefs.native_fields_snapshot = ''
    # Roundness set on a native theme stays on for the next one, like the sizes.
    global _keep_roundness
    _keep_roundness = _keep_roundness or bool(addon_prefs.native_roundness_snapshot)
    addon_prefs.native_roundness_snapshot = ''
    addon_prefs.palette_applied = False
    addon_prefs.palette_session = ''
    prefs.schedule_save()
    _suppress_theme_selection = True
    try:
        wm.palette_studio_theme_active = -1
    finally:
        _suppress_theme_selection = False
    # A Text/Grid/Font override that is still switched on keeps applying to the
    # new native theme. The preset loads after this reset hook, so wait a tick.
    if not bpy.app.timers.is_registered(_refresh_native_overrides):
        bpy.app.timers.register(_refresh_native_overrides, first_interval=0.0, persistent=True)


def _refresh_native_overrides():
    """Re-apply still-enabled global overrides to a native theme (one-shot)."""
    global _keep_roundness
    keep_roundness, _keep_roundness = _keep_roundness, False
    try:
        context = bpy.context
        addon_prefs = context.preferences.addons[__package__].preferences
        if context.window_manager.palette_studio_palette_loaded:
            return None
        prefs.adopt_native_text_styles(addon_prefs)
        prefs.write_theme_fields(context, addon_prefs)
        if keep_roundness:
            prefs.write_roundness(context, addon_prefs)
        prefs._redraw_after_apply()
        if addon_prefs.finetune_text_custom or addon_prefs.finetune_text_sel_custom:
            prefs._on_global_text_update(addon_prefs, context)
        if addon_prefs.finetune_grid_custom:
            prefs._on_grid_color_update(addon_prefs, context)
        if addon_prefs.finetune_rows_custom:
            prefs._on_rows_update(addon_prefs, context)
    except Exception:
        traceback.print_exc()
    return None


_native_reset_previous = globals().get('_native_reset_previous')


def _native_theme_reset(context, filepath):
    # Blender's native ExecutePreset calls reset_cb before loading its XML.
    detach_loaded_palette(context)
    if _native_reset_previous is not None:
        _native_reset_previous(context, filepath)


def _install_native_theme_hook():
    global _native_reset_previous
    menu = bpy.types.USERPREF_MT_interface_theme_presets
    callback = getattr(menu, 'reset_cb', None)
    if callback is not _native_theme_reset:
        # Retain the original across a Python module reload, too.
        if getattr(callback, '__module__', None) != __name__:
            _native_reset_previous = callback
        menu.reset_cb = staticmethod(_native_theme_reset)


def _remove_native_theme_hook():
    menu = bpy.types.USERPREF_MT_interface_theme_presets
    if getattr(menu, 'reset_cb', None) is _native_theme_reset:
        if _native_reset_previous is None:
            del menu.reset_cb
        else:
            menu.reset_cb = staticmethod(_native_reset_previous)


# Blender's own Reset button and Remove Preset reset the theme without calling
# the hook above. Both are listed in ``wm.operators`` once they have run, and
# Blender redraws afterwards, so drawing is where they are noticed.
_THEME_RESET_OPERATORS = {"PREFERENCES_OT_reset_default_theme",
                          "WM_OT_interface_theme_preset_remove"}
_seen_theme_resets = set()


def _theme_resets(context):
    return {op.as_pointer() for op in context.window_manager.operators
            if op.bl_idname in _THEME_RESET_OPERATORS}


def _watch_theme_reset(_self, context):
    """Draw callback: queue one detach after a reset by Blender itself."""
    global _seen_theme_resets
    resets = _theme_resets(context)
    if resets - _seen_theme_resets and not bpy.app.timers.is_registered(_after_theme_reset):
        bpy.app.timers.register(_after_theme_reset, first_interval=0.0, persistent=True)
    _seen_theme_resets = resets


def _after_theme_reset():
    try:
        detach_loaded_palette(bpy.context)
        prefs._redraw_after_apply()
    except Exception:
        traceback.print_exc()
    return None


# ------------------------------------------------------------------
# Restore Previous Theme: the theme Blender showed before a palette was applied
# ------------------------------------------------------------------
_THEME_PRESET_MENU = "USERPREF_MT_interface_theme_presets"
_PREVIOUS_THEME_FILE = "previous_theme.xml"
_PREVIOUS_THEME_META = "previous_theme.json"


def _previous_theme_dir(create=False):
    """Private folder (extension user data, not the preset menu or the cache)."""
    try:
        return bpy.utils.extension_path_user(__package__, path="previous_theme", create=create)
    except Exception:
        return None


def has_previous_theme():
    folder = _previous_theme_dir()
    return bool(folder) and os.path.isfile(os.path.join(folder, _PREVIOUS_THEME_FILE))


def _rna_xml():
    """Blender's theme XML writer (renamed to ``_rna_xml`` in Blender 5.x)."""
    try:
        import _rna_xml as module
    except ImportError:
        import rna_xml as module
    return module


def snapshot_previous_theme(context):
    """Store the current theme before a palette replaces it (best effort).

    Only called while no palette is loaded, i.e. Blender shows a native or
    restored theme. Uses Blender's own preset XML writer, written atomically,
    so "Restore Previous Theme" loads it exactly like a theme preset.
    """
    try:
        folder = _previous_theme_dir(create=True)
        if not folder:
            return False
        menu = getattr(bpy.types, _THEME_PRESET_MENU)
        target = os.path.join(folder, _PREVIOUS_THEME_FILE)
        pending = target + ".tmp"
        _rna_xml().xml_file_write(context, pending, menu.preset_xml_map)
        if ET.parse(pending).getroot().tag != 'bpy':
            raise ValueError("invalid theme snapshot")
        os.replace(pending, target)
        meta = os.path.join(folder, _PREVIOUS_THEME_META)
        with open(meta + ".tmp", "w", encoding="utf-8") as handle:
            json.dump({"filepath": context.preferences.themes[0].filepath}, handle)
        os.replace(meta + ".tmp", meta)
        return True
    except Exception:
        traceback.print_exc()
        return False


def _snapshot_before_first_apply(context):
    """Snapshot once per detached state: the first palette apply only.

    ``palette_applied`` (saved with the preferences) also covers the cases
    where the session flag is lost while Blender still shows a palette: a
    restart that cannot reselect the last palette, or File > New / Open.
    """
    try:
        if context.window_manager.palette_studio_palette_loaded:
            return
        addon_prefs = context.preferences.addons[__package__].preferences
    except Exception:
        return
    if getattr(addon_prefs, "palette_applied", False):
        return
    # Put the native text/grid colours back first so a still-enabled global
    # override is not saved as part of the "previous" theme. The palette
    # apply that follows overwrites the theme anyway.
    prefs.restore_native_overrides(context, addon_prefs)
    snapshot_previous_theme(context)


class PALETTE_STUDIO_OT_restore_previous_theme(Operator):
    """Return to the theme Blender showed before a palette was applied"""
    bl_idname = "palette_studio.restore_previous_theme"
    bl_label = "Restore Previous Theme"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return has_previous_theme()

    def execute(self, context):
        folder = _previous_theme_dir()
        path = os.path.join(folder, _PREVIOUS_THEME_FILE)
        try:
            with open(os.path.join(folder, _PREVIOUS_THEME_META), "r", encoding="utf-8") as handle:
                original = str(json.load(handle).get("filepath") or "")
        except (OSError, ValueError, AttributeError):
            original = ""
        cancel_live_apply()
        # Blender's own preset loader: resets the theme, then loads the XML.
        # Its reset hook also detaches the loaded palette (see reset_cb).
        result = bpy.ops.script.execute_preset(filepath=path, menu_idname=_THEME_PRESET_MENU)
        if result != {'FINISHED'}:
            self.report({'ERROR'}, "Could not restore the previous theme")
            return {'CANCELLED'}
        detach_loaded_palette(context)
        # Show the preset name the user had, not our private snapshot file.
        context.preferences.themes[0].filepath = original
        menu = getattr(bpy.types, _THEME_PRESET_MENU)
        menu.bl_label = (bpy.path.display_name(os.path.basename(original), title_case=False)
                         if original else "Presets")
        prefs._redraw_after_apply()
        self.report({'INFO'}, "Previous theme restored")
        return {'FINISHED'}


class PALETTE_STUDIO_OT_restore_theme(Operator):
    """Restore Blender's theme and detach the previously loaded palette"""
    bl_idname = "palette_studio.restore_theme"
    bl_label = "Restore Blender Theme"
    bl_options = {'REGISTER'}

    def execute(self, context):
        cancel_live_apply()
        result = bpy.ops.preferences.reset_default_theme()
        if result == {'FINISHED'}:
            detach_loaded_palette(context)
        return result


class PALETTE_STUDIO_OT_preview_swatches(Operator):
    """Show color swatches for the selected theme"""
    bl_idname = "palette_studio.preview"
    bl_label = "Preview Theme Colors"
    bl_options = {'REGISTER'}

    def execute(self, context):
        from . import iterm_parser, blender_theme_map

        wm = context.window_manager
        idx = wm.palette_studio_theme_active
        if idx < 0 or idx >= len(wm.palette_studio_themes):
            self.report({'ERROR'}, "No theme selected")
            return {'CANCELLED'}

        theme_item = wm.palette_studio_themes[idx]

        try:
            palette_theme = iterm_parser.parse_theme_file(
                theme_item.path, theme_item.variant)
            _apply_accent_overrides(
                palette_theme, context.preferences.addons[__package__].preferences,
                reset_axes=False)
            palette = blender_theme_map.build_palette(palette_theme)
            summary = blender_theme_map.palette_summary(palette)
            print(f"\n=== Theme: {theme_item.name} ===")
            print(f"  Dark theme: {palette['dark']}")
            print("  ANSI Colors:")
            for i, c in enumerate(palette['ansi']):
                print(f"    [{i:2d}] {_hex_from_rgb(*c[:3])}")
            print("  Derived palette:")
            print(summary)
            self.report({'INFO'}, f"Preview printed to console for: {theme_item.name}")
        except Exception as e:
            self.report({'ERROR'}, f"Preview failed: {e}")
            return {'CANCELLED'}

        return {'FINISHED'}


# =========================================================================

class PALETTE_STUDIO_OT_sync_noctalia(Operator):
    """Load the color scheme Noctalia is using right now"""

    bl_idname = "palette_studio.sync_noctalia"
    bl_label = "Sync Current Theme"
    bl_options = {'REGISTER'}

    def execute(self, context):
        global _suppress_theme_selection
        from . import repo, iterm_parser, blender_theme_map, apply

        found = repo.noctalia_sync_source()
        if not found:
            self.report(
                {'WARNING'},
                "No Noctalia theme found (is Noctalia installed?)")
            return {'CANCELLED'}

        kind, payload = found
        try:
            if kind == "kitty":
                # The terminal theme Noctalia rewrites on every palette change.
                # Plain kitty syntax, and the only source that also reflects
                # wallpaper-generated palettes.
                palette_theme = iterm_parser.parse_theme_file(payload)
                palette_theme["name"] = "Noctalia"
            else:
                name, variant, path = payload
                palette_theme = iterm_parser.parse_theme_file(path, variant)
                palette_theme["name"] = "%s (%s)" % (name, variant.capitalize())
            addon_prefs = context.preferences.addons[__package__].preferences
            _apply_accent_overrides(palette_theme, addon_prefs, reset_axes=False)
            palette = blender_theme_map.build_palette(palette_theme)
            _snapshot_before_first_apply(context)
            apply.apply_theme_to_blender(palette)
            # Same order as picking a theme in the browser: apply first, then
            # refill the Palette Editor so both show the same colours.
            wm = context.window_manager
            _populate_palette_from_theme(wm, palette_theme)
            # The synced palette is not a browser entry: drop the previous
            # selection so Reload and the next restart do not bring it back.
            addon_prefs.last_selected_theme_path = ''
            addon_prefs.last_selected_theme_variant = ''
            wm.palette_studio_last_error = ''
            _suppress_theme_selection = True
            try:
                wm.palette_studio_theme_active = -1
            finally:
                _suppress_theme_selection = False
            prefs.schedule_save()
        except Exception as e:  # noqa: BLE001 - report anything, never crash
            self.report({'ERROR'}, f"Sync failed: {e}")
            return {'CANCELLED'}

        self.report({'INFO'}, f"Synced Noctalia theme ({kind})")
        return {'FINISHED'}


class PALETTE_STUDIO_OT_toggle_favourite(Operator):
    """Toggle a palette's favourite state without loading or selecting it."""
    bl_idname = "palette_studio.toggle_favourite"
    bl_label = "Toggle Favourite"
    bl_options = {'REGISTER'}

    theme_path: StringProperty(options={'SKIP_SAVE'})
    # Noctalia dark/light entries share one file; the variant tells them apart.
    theme_variant: StringProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        wm = context.window_manager
        from . import prefs as prefs_module
        selected = (next((item for item in wm.palette_studio_themes
                          if item.path == self.theme_path
                          and (not self.theme_variant or item.variant == self.theme_variant)),
                         None)
                    if self.theme_path else prefs_module._selected_theme(wm))
        if selected is None:
            self.report({'WARNING'}, "Palette is no longer in the list")
            return {'CANCELLED'}

        selected_name, selected_path = selected.name, selected.path
        variant = selected.variant
        key = prefs_module.favorite_key(selected_path, variant)
        prefs = context.preferences.addons[__package__].preferences
        favorite_paths = prefs_module.get_favorite_paths()
        if prefs_module.is_favorite(selected_path, variant, favorite_paths):
            favorite_paths.discard(key)
            if variant and selected_path in favorite_paths:
                # A pre-1.2.2 (Nov 2026) favourite covered every variant of the file:
                # keep the other variants starred, unstar only this one.
                # The on-screen list may hide siblings (dark/light filter or
                # search), so also read the variants from the file itself.
                favorite_paths.discard(selected_path)
                variants = {item.variant for item in wm.palette_studio_themes
                            if item.path == selected_path}
                try:
                    from . import iterm_parser
                    variants.update(iterm_parser.noctalia_variants(selected_path))
                except Exception:
                    pass
                favorite_paths.update(
                    prefs_module.favorite_key(selected_path, other)
                    for other in variants if other and other != variant)
            message = "Removed from favourites"
        else:
            favorite_paths.add(key)
            message = "Added to favourites"
        prefs.favorite_theme_paths = json.dumps(sorted(favorite_paths))
        prefs_module.schedule_save()

        # List rebuilding preserves the path/variant without reapplying it.
        _on_theme_search_update(self, context)
        self.report({'INFO'}, f"{message}: {selected_name}")
        return {'FINISHED'}


class PALETTE_STUDIO_OT_swap_gradient_colors(Operator):
    """Swap viewport colors and enable both custom overrides"""
    bl_idname = "palette_studio.swap_gradient_colors"
    bl_label = "Swap Gradient Colors"

    @classmethod
    def poll(cls, context):
        return context.window_manager.palette_studio_palette_loaded

    def execute(self, context):
        addon_prefs = context.preferences.addons[__package__].preferences
        a, b = tuple(addon_prefs.finetune_gradient_a), tuple(addon_prefs.finetune_gradient_b)
        with prefs.suspend_updates():
            addon_prefs.finetune_gradient_a_custom = True
            addon_prefs.finetune_gradient_b_custom = True
            addon_prefs.finetune_gradient_a, addon_prefs.finetune_gradient_b = b, a
        return {'FINISHED'} if prefs._reapply_loaded_palette(context) else {'CANCELLED'}


class PALETTE_STUDIO_OT_surprise_me(Operator):
    """Apply a random palette from the current library"""

    bl_idname = "palette_studio.surprise_me"
    bl_label = "Surprise Me"
    bl_options = {'REGISTER'}

    def execute(self, context):
        import random

        wm = context.window_manager
        count = len(wm.palette_studio_themes)
        if not count:
            self.report({'WARNING'}, "No palettes to explore yet")
            return {'CANCELLED'}
        current = wm.palette_studio_theme_active
        choices = [index for index in range(count) if index != current]
        if not choices:
            self.report({'INFO'}, "Only one palette in the list")
            return {'CANCELLED'}
        wm.palette_studio_theme_active = random.choice(choices)
        return {'FINISHED'}


class PALETTE_STUDIO_UL_theme_list(UIList):
    bl_idname = "PALETTE_STUDIO_UL_theme_list"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.use_filter_show = False

    def draw_filter(self, context, layout):
        # Search lives above the list; keep the optional filter drawer helpful.
        layout.label(text="Use the search field above.", icon='INFO')

    def draw_item(self, context, layout, data, item, icon, active_data, active_property, index):
        row = layout.row(align=True)
        action = row.operator("palette_studio.toggle_favourite", text="", emboss=False,
                              icon='SOLO_ON' if item.favorite else 'SOLO_OFF')
        action.theme_path = item.path
        action.theme_variant = item.variant
        if self.layout_type == 'GRID':
            return
        source = repo.SOURCE_LABELS.get(item.source)
        row.label(text=f"{item.name} ({source})" if source else item.name)
        if not item.dark:
            # An icon instead of a word leaves the source name readable.
            row.label(text="", icon='LIGHT_SUN')


# =========================================================================
# Panels
# =========================================================================

class PALETTE_STUDIO_PT_sidebar(Panel):
    bl_idname = "PALETTE_STUDIO_PT_sidebar"
    bl_label = "Palette Studio"
    bl_category = "Palette Studio"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'

    def draw(self, context):
        layout = self.layout
        addon_prefs = context.preferences.addons[__package__].preferences

        # Both surfaces expose the same task pages and all native preset actions.
        prefs.draw_sections(layout, addon_prefs, context)






# =========================================================================
# Registration
# =========================================================================

classes = (
    PALETTE_STUDIO_ThemeItem,
    PALETTE_STUDIO_PaletteColor,
    PALETTE_STUDIO_OT_refresh_repo,
    PALETTE_STUDIO_OT_unload_themes,
    PALETTE_STUDIO_OT_reset_everything,
    PALETTE_STUDIO_OT_reset_finetune,
    PALETTE_STUDIO_OT_load_palette,
    PALETTE_STUDIO_OT_save_theme,
    PALETTE_STUDIO_OT_reset_palette,
    PALETTE_STUDIO_OT_restore_previous_theme,
    PALETTE_STUDIO_OT_restore_theme,
    PALETTE_STUDIO_OT_preview_swatches,
    PALETTE_STUDIO_OT_sync_noctalia,
    PALETTE_STUDIO_OT_toggle_favourite,
    PALETTE_STUDIO_OT_swap_gradient_colors,
    PALETTE_STUDIO_OT_surprise_me,
    PALETTE_STUDIO_UL_theme_list,
    PALETTE_STUDIO_PT_sidebar,
)


def _current_addon_prefs():
    """The live preferences instance for this add-on, if Blender has one."""
    try:
        addon = bpy.context.preferences.addons.get(__package__)
    except Exception:
        return None
    return getattr(addon, "preferences", None) if addon is not None else None


def _snapshot_settings(cls):
    """Copy the current values of cls' properties off the live instance."""
    instance = _current_addon_prefs()
    if instance is None:
        return {}
    saved = {}
    for name in getattr(cls, "__annotations__", None) or {}:
        try:
            value = getattr(instance, name)
            saved[name] = value if isinstance(value, (str, int, float, bool)) else tuple(value)
        except Exception:
            pass
    return saved


def _restore_settings(saved):
    """Write a snapshot back onto the live preferences instance."""
    if not saved:
        return
    instance = _current_addon_prefs()
    if instance is None:
        return
    with prefs.suspend_updates():
        for name, value in saved.items():
            try:
                setattr(instance, name, value)
            except Exception:
                pass


def _register_class(cls):
    """Keep identical registrations; replace reloaded definitions with saved settings.

    Property-name equality is insufficient: callbacks, defaults and draw methods
    can change without adding properties. Snapshot preferences before replacement.
    """
    stale = getattr(bpy.types, cls.__name__, None)

    if stale is cls:
        return

    saved = _snapshot_settings(cls) if stale is not None else {}

    if stale is not None:
        _unregister_class(stale)

    try:
        bpy.utils.register_class(cls)
    except ValueError:
        # Identifier held by a class we cannot see on bpy.types.
        _unregister_class(cls)
        for sub in list(bpy.types.AddonPreferences.__subclasses__()):
            if sub.__name__ == cls.__name__:
                _unregister_class(sub)
        bpy.utils.register_class(cls)

    _restore_settings(saved)


def _unregister_class(cls):
    """Unregister a class, tolerating one that is no longer registered."""
    try:
        bpy.utils.unregister_class(cls)
    except Exception:
        pass


def _on_theme_active_update(self, context):
    """Apply the theme as soon as the list selection changes.

    Selecting a theme in the Palette Browser is the apply action: the browser
    has no Apply button, only Reset. The Palette Editor is refilled from the
    same parsed theme so the slots always match what was just applied.
    The live theme (`preferences.themes[0]`) is changed in memory here;
    auto-save writes the preferences shortly afterwards.
    """
    if _suppress_theme_selection or prefs.updates_suspended():
        return
    try:
        addon_prefs = context.preferences.addons[__package__].preferences
    except (KeyError, AttributeError):
        return

    wm = context.window_manager

    idx = wm.palette_studio_theme_active
    if idx < 0 or idx >= len(wm.palette_studio_themes):
        return

    theme_item = wm.palette_studio_themes[idx]

    try:
        from . import iterm_parser, blender_theme_map, apply

        palette_theme = _parse_theme_item(theme_item)
        # Finetune settings, axis picks included, stay until the user resets them.
        _apply_accent_overrides(palette_theme, addon_prefs, reset_axes=False)
        palette = blender_theme_map.build_palette(palette_theme)
        _snapshot_before_first_apply(context)
        apply.apply_theme_to_blender(palette)
        # Keep the Palette Editor in step with what was just applied. Safe to
        # call from here: the populate clears the loaded flag first, so the
        # per-slot update callbacks it fires cannot queue another apply.
        _populate_palette_from_theme(wm, palette_theme)
        # Persist the stable identity, not the list index: sorting and source
        # filters can move a palette between sessions.
        addon_prefs.last_selected_theme_path = theme_item.path
        addon_prefs.last_selected_theme_variant = theme_item.variant
        wm.palette_studio_last_error = ""
        prefs.schedule_save()
        # No XML export - the selection itself is the apply.
    except Exception as ex:
        # Keep browsing usable, but tell the user (update callbacks cannot
        # report): the hero card shows this until the next successful apply.
        # An unreadable palette file is expected; anything else is a bug.
        if isinstance(ex, (OSError, ValueError)):
            print("Palette Studio: could not read %s: %s" % (theme_item.path, ex))
        else:
            traceback.print_exc()
        wm.palette_studio_last_error = "Could not apply %s: %s" % (
            theme_item.name, str(ex) or type(ex).__name__)


def _on_theme_search_update(self, context):
    """Live-filter the theme list as the user types."""
    from . import repo

    wm = context.window_manager

    try:
        addon_prefs = context.preferences.addons[__package__].preferences
        loaded = addon_prefs.themes_loaded
    except (KeyError, AttributeError):
        loaded = True

    if not loaded:
        # Unloaded: keep the list empty instead of reloading from disk.
        wm.palette_studio_themes.clear()
        wm.palette_studio_theme_count = 0
        return

    query = wm.palette_studio_theme_search

    all_themes = repo.get_theme_list()
    filtered = repo.search_themes(query, all_themes)
    _populate_theme_list(wm, filtered)


def _on_theme_sort_update(self, context):
    """Re-sort the current list when sort mode changes."""
    _on_theme_search_update(self, context)


def _sort_themes(themes, sort_mode, favorite_paths=None):
    """Sort theme list based on the selected mode."""
    favorite_paths = favorite_paths or set()
    if sort_mode == 'FAVOURITES':
        return sorted(
            themes,
            key=lambda t: (not prefs.is_favorite(t.get("path", ""), t.get("variant", ""),
                                                 favorite_paths),
                           t["name"].lower()),
        )
    if sort_mode == 'POPULAR':
        # Popular themes ranked by their position in the curated list,
        # non-popular themes alphabetically after.
        return sorted(themes, key=lambda t: (popular.popular_rank(t["name"]),
                                             t["name"].lower()))
    elif sort_mode == 'AZ':
        return sorted(themes, key=lambda t: t["name"].lower())
    elif sort_mode == 'ZA':
        return sorted(themes, key=lambda t: t["name"].lower(), reverse=True)
    return themes


def _sort_mode_for(context=None):
    """Current sort mode from the persisted add-on preferences."""
    try:
        src = context if context is not None else bpy.context
        return src.preferences.addons[__package__].preferences.theme_sort
    except Exception:
        return 'POPULAR'


def _filter_mode_for(context=None):
    """Current dark/light filter from the persisted add-on preferences."""
    try:
        src = context if context is not None else bpy.context
        return src.preferences.addons[__package__].preferences.theme_filter
    except Exception:
        return 'ALL'


def _source_filter_for(context=None):
    """Enabled source keys, or None when the preferences are unavailable."""
    try:
        src = context if context is not None else bpy.context
        prefs = src.preferences.addons[__package__].preferences
    except Exception:
        return None
    return set(prefs.get_enabled_sources())


def _filter_by_sources(themes, context=None):
    """Hide themes whose remote source is currently disabled in preferences.

    Purely a visibility filter: disabling a source never rewrites the index,
    so re-enabling it shows the already-cached themes again instantly.
    """
    enabled = _source_filter_for(context)
    if enabled is None:
        return themes
    return [t for t in themes if t.get("source") in enabled]


def _filter_themes(themes, filter_mode):
    """Keep only themes matching the dark/light filter."""
    if filter_mode == 'DARK':
        return [t for t in themes if t.get("dark", True)]
    if filter_mode == 'LIGHT':
        return [t for t in themes if not t.get("dark", True)]
    return themes


def _populate_theme_list(wm, themes_list, sort_mode=None, filter_mode=None):
    """Rebuild presentation without applying a source or discarding edits."""
    global _suppress_theme_selection, _theme_list_initialized
    if sort_mode is None:
        sort_mode = _sort_mode_for()
    if filter_mode is None:
        filter_mode = _filter_mode_for()

    last_path = ""
    last_variant = ""
    try:
        from . import prefs as _prefs
        favorite_paths = _prefs.get_favorite_paths()
        addon_prefs = bpy.context.preferences.addons[__package__].preferences
        last_path = addon_prefs.last_selected_theme_path
        last_variant = addon_prefs.last_selected_theme_variant
    except Exception:
        favorite_paths = set()

    themes_list = _filter_by_sources(themes_list)
    # Of identical copies, show the selected one, else a favourite.
    themes_list = repo.hide_exact_copies(themes_list, lambda t: (
        t["path"] == last_path and t.get("variant", "") == last_variant,
        prefs.is_favorite(t["path"], t.get("variant", ""), favorite_paths)))
    themes_list = _filter_themes(themes_list, filter_mode)
    themes_list = _sort_themes(themes_list, sort_mode, favorite_paths)

    wm.palette_studio_themes.clear()
    for t in themes_list:
        item = wm.palette_studio_themes.add()
        item.name = t["name"]
        item.path = t["path"]
        item.source = t.get("source", "")
        item.favorite = prefs.is_favorite(t.get("path", ""), t.get("variant", ""),
                                          favorite_paths)
        item.dark = bool(t.get("dark", True))
        item.variant = t.get("variant", "")

    wm.palette_studio_theme_count = len(wm.palette_studio_themes)

    restored_index = next(
        (i for i, item in enumerate(wm.palette_studio_themes)
         if item.path == last_path and item.variant == last_variant), -1)
    _suppress_theme_selection = True
    try:
        wm.palette_studio_theme_active = restored_index
    finally:
        _suppress_theme_selection = False
    _theme_list_initialized = True
    return wm.palette_studio_theme_count


_ensuring_theme_list = False


@persistent
def _on_load_post(*_args):
    """File > New / Open replace the WindowManager and empty the list."""
    global _theme_list_initialized
    _theme_list_initialized = False


def _ensure_theme_list(context):
    """Queue one cache restore outside draw; an empty filtered list is initialized."""
    if _theme_list_initialized or _ensuring_theme_list:
        return
    if not bpy.app.timers.is_registered(_restore_theme_list):
        bpy.app.timers.register(_restore_theme_list, first_interval=0.0)


def _restore_theme_list():
    _restore_theme_list_now(bpy.context)
    prefs._redraw_after_apply()
    return None


def _restore_theme_list_now(context):
    """Restore a previously loaded theme list from the saved index.

    Runs lazily on the first panel draw of each window, so a restart no
    longer needs a manual "Load Themes". Cheap when the list is already
    populated. Never touches the network.
    """
    global _ensuring_theme_list, _theme_list_initialized
    _theme_list_initialized = True

    wm = getattr(context, "window_manager", None)
    if wm is None or _ensuring_theme_list:
        return
    # Bring the Palette Editor back first, with unsaved edits. This needs no
    # library, so it also covers a palette synced from Noctalia.
    if not wm.palette_studio_palette_loaded:
        _restore_palette_session(wm)
    if len(wm.palette_studio_themes) > 0:
        return

    try:
        addon_prefs = context.preferences.addons[__package__].preferences
    except (KeyError, AttributeError):
        return

    if not addon_prefs.themes_loaded:
        # Fall back to an existing cache when preferences were not saved on
        # quit. Unload removes the cache, so this stays consistent.
        if not repo.has_index():
            return

    _ensuring_theme_list = True
    try:
        repo.ensure_index_flags()
        themes = repo.get_theme_list()
        if not themes:
            addon_prefs.themes_loaded = False
            return

        # Restored from cache: mark as loaded so the browser switches out of
        # its first-run state even when preferences were not saved on quit.
        addon_prefs.themes_loaded = True

        query = wm.palette_studio_theme_search
        if query:
            themes = repo.search_themes(query, themes)

        _populate_theme_list(wm, themes)

        # No saved session (preferences from before 1.3.2): use the remembered
        # selection, but do not re-apply the theme; its saved look still wins.
        index = wm.palette_studio_theme_active
        if index >= 0 and not wm.palette_studio_palette_loaded:
            item = wm.palette_studio_themes[index]
            try:
                palette_theme = _parse_theme_item(item)
                _populate_palette_from_theme(wm, palette_theme)
            except Exception:
                traceback.print_exc()
    except Exception:
        traceback.print_exc()
    finally:
        _ensuring_theme_list = False


def _migrate_legacy_preferences():
    """Copy settings from the pre-rename "Palette Custom" add-on, once.

    Carries favourites, Finetune overrides and sort/source settings across
    the palette_custom -> palette_studio rename. Runs on a fresh install
    only, guarded by the ``migrated_from_legacy`` marker so later edits are
    never overwritten.
    """
    try:
        addons = bpy.context.preferences.addons
    except Exception:
        return

    new_addon = addons.get(__package__)
    if new_addon is None:
        return
    new_prefs = getattr(new_addon, "preferences", None)
    if new_prefs is None:
        return
    if getattr(new_prefs, "migrated_from_legacy", False):
        return

    from .repo import LEGACY_PACKAGES

    for legacy in LEGACY_PACKAGES:
        old_addon = addons.get(legacy)
        if old_addon is None:
            continue
        old_prefs = getattr(old_addon, "preferences", None)
        if old_prefs is None:
            continue

        try:
            new_names = {
                p.identifier for p in new_prefs.bl_rna.properties
                if not p.is_readonly
            }
            old_names = {p.identifier for p in old_prefs.bl_rna.properties}
        except Exception:
            continue

        for name in new_names & old_names:
            if name in {"rna_type", "name"}:
                continue
            try:
                setattr(new_prefs, name, getattr(old_prefs, name))
            except Exception:
                pass

        try:
            old_dir = bpy.utils.extension_path_user(legacy, path='cache', create=False)
            new_dir = repo.get_cache_dir()
            if old_dir:
                new_prefs.last_selected_theme_path = repo.rebase_cache_path(
                    new_prefs.last_selected_theme_path, old_dir, new_dir)
                favorites = json.loads(new_prefs.favorite_theme_paths or '[]')
                if isinstance(favorites, list):
                    new_prefs.favorite_theme_paths = json.dumps([
                        repo.rebase_cache_path(path, old_dir, new_dir)
                        for path in favorites if isinstance(path, str)])
        except (AttributeError, OSError, TypeError, ValueError, RuntimeError):
            pass  # Missing legacy cache must not block preference migration.
        new_prefs.migrated_from_legacy = True
        break


def _update_stored_paths():
    """After a Blender upgrade, point saved paths at this version's cache."""
    addon_prefs = _current_addon_prefs()
    if addon_prefs is None:
        return
    try:
        cache_dir = repo.get_cache_dir()
        path = repo.current_cache_path(addon_prefs.last_selected_theme_path, cache_dir)
        if path != addon_prefs.last_selected_theme_path:
            addon_prefs.last_selected_theme_path = path
        stored = json.loads(addon_prefs.favorite_theme_paths or '[]')
        updated = sorted({repo.current_cache_path(key, cache_dir)
                          for key in stored if isinstance(key, str) and key})
        if updated != stored:
            addon_prefs.favorite_theme_paths = json.dumps(updated)
        repo.update_index_paths(cache_dir)
    except Exception:
        traceback.print_exc()


def register():
    from . import prefs

    for cls in classes:
        _register_class(cls)

    prefs.register()

    try:
        from . import repo
        repo.migrate_legacy_cache()
    except Exception:
        pass

    # Theme list
    bpy.types.WindowManager.palette_studio_themes = CollectionProperty(type=PALETTE_STUDIO_ThemeItem)
    bpy.types.WindowManager.palette_studio_theme_active = IntProperty(
        default=-1,
        update=_on_theme_active_update,
    )
    bpy.types.WindowManager.palette_studio_theme_search = StringProperty(
        name="Search", default="",
        description="Filter themes by name",
        update=_on_theme_search_update,
    )
    bpy.types.WindowManager.palette_studio_theme_count = IntProperty(default=0)
    # Last palette that failed to apply from the browser (shown in the hero card).
    bpy.types.WindowManager.palette_studio_last_error = StringProperty(default="")

    # Palette editor
    bpy.types.WindowManager.palette_studio_palette = CollectionProperty(type=PALETTE_STUDIO_PaletteColor)
    bpy.types.WindowManager.palette_studio_palette_loaded = BoolProperty(default=False)
    bpy.types.WindowManager.palette_studio_palette_theme_name = StringProperty(default="")
    # Palette Editor > Quick Adjust: relative offsets applied to the checked
    # ANSI 0-15 slots on top of their (never overwritten) base colours.
    bpy.types.WindowManager.palette_quick_hue = FloatProperty(
        name="Hue",
        description="Hue position for the checked ANSI colours (like Blender's own "
                    "hue slider: 0.5 leaves them unchanged, 0/1 wrap around)",
        default=0.5, min=0.0, max=1.0,
        update=_on_quick_adjust_update,
    )
    bpy.types.WindowManager.palette_quick_sat = FloatProperty(
        name="Saturation",
        description="Saturation multiplier for the checked ANSI colours "
                    "(1.0 leaves them unchanged)",
        default=1.0, min=0.0, max=2.0,
        update=_on_quick_adjust_update,
    )
    bpy.types.WindowManager.palette_quick_val = FloatProperty(
        name="Value",
        description="Brightness multiplier for the checked ANSI colours "
                    "(1.0 leaves them unchanged)",
        default=1.0, min=0.0, max=2.0,
        update=_on_quick_adjust_update,
    )
    bpy.types.WindowManager.palette_quick_alpha = FloatProperty(
        name="Alpha",
        description="Alpha written to every checked ANSI colour",
        default=1.0, min=0.0, max=1.0,
        update=_on_quick_adjust_update,
    )

    with prefs.suspend_updates():
        _migrate_legacy_preferences()
        _update_stored_paths()
        prefs.initialize_settings()
    _install_native_theme_hook()
    global _seen_theme_resets
    _seen_theme_resets = _theme_resets(bpy.context)
    bpy.types.USERPREF_PT_theme.append(_watch_theme_reset)
    if _on_load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load_post)
    # The Cancel button can be drawn for a child that outlived a disable.
    download_job.register()


def unregister():
    from . import prefs

    global _theme_list_initialized
    _theme_list_initialized = False
    # Pending callbacks must not fire into a half-removed add-on.
    _remove_native_theme_hook()
    bpy.types.USERPREF_PT_theme.remove(_watch_theme_reset)
    if _on_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load_post)
    download_job.shutdown()
    cancel_live_apply()
    prefs.cancel_save()
    for timer in (_restore_theme_list, _refresh_native_overrides, _after_theme_reset):
        if bpy.app.timers.is_registered(timer):
            bpy.app.timers.unregister(timer)

    # Tolerant removal: a previous register() may have stopped partway, so a
    # property can legitimately be missing here.
    for prop_name in (
        "palette_quick_alpha",
        "palette_quick_val",
        "palette_quick_sat",
        "palette_quick_hue",
        "palette_studio_palette_theme_name",
        "palette_studio_palette_loaded",
        "palette_studio_palette",
        "palette_studio_last_error",
        "palette_studio_theme_count",
        "palette_studio_theme_search",
        "palette_studio_theme_active",
        "palette_studio_themes",
    ):
        if hasattr(bpy.types.WindowManager, prop_name):
            try:
                delattr(bpy.types.WindowManager, prop_name)
            except Exception:
                pass

    prefs.unregister()

    for cls in reversed(classes):
        _unregister_class(cls)


if __name__ == "__main__":
    register()

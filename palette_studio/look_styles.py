# SPDX-License-Identifier: GPL-3.0-or-later
"""UI-only surface shades; source palettes and semantic colors stay untouched."""
import colorsys

from . import color_math as cm


ROUNDNESS = {
    'LAYERED': 0.5,
    'CARD': 0.8,
    'STUDIO': 0.4,
    'TINTED': 0.95,
}

# Base (panel_dark, panel_light, control_dark, control_light) shifts.
# Default (LAYERED) and Card keep their exact original treatments.
SURFACE_SHIFTS = {
    'LAYERED': (0.035, -0.035, 0.075, 0.03),
    'CARD': (0.065, 0.04, 0.025, -0.025),
    'STUDIO': (0.04, -0.02, 0.10, 0.05),
    'TINTED': (0.04, -0.025, 0.075, 0.025),
}

# Optional per-role (dark, light) overrides for styles that separate headers,
# panels, subpanels, inputs or cards. Absent keys use the style's base shift.
PRIMARY_ROLE_SHIFTS = {
    'STUDIO': {
        'ui_panel_header': (0.075, -0.055),
        'ui_panel_sub': (-0.015, -0.04),
        'header_bg': (-0.035, -0.05),
        'input_bg': (-0.03, -0.045),
    },
    'TINTED': {
        'ui_panel_header': (0.065, -0.04),
        'ui_panel_sub': (0.02, -0.015),
        'header_bg': (0.03, -0.03),
    },
}

SECONDARY_ROLE_SHIFTS = {
    'STUDIO': {
        'ui_card': (0.065, -0.01),
    },
}

# Palette-harmonized tint specs: (source_key, {role: (dark_weight, light_weight)}).
# All tints pass through _readable() so source text contrast is preserved.
_TINT_SPECS = {
    'TINTED': (
        'accent_primary',
        {
            'ui_panel': (0.08, 0.08),
            'ui_panel_header': (0.13, 0.13),
            'ui_panel_sub': (0.05, 0.05),
            'header_bg': (0.10, 0.10),
            'control': (0.06, 0.06),
        },
    ),
}

# Styles with opaque navigation/tab bar background (others use alpha 0.0).
OPAQUE_TAB_STYLES = frozenset(('CARD', 'STUDIO'))

_PRIMARY_KEYS = ('ui_panel', 'ui_panel_header', 'ui_panel_sub', 'header_bg')
_CONTROL_KEYS = (
    'ui_card', 'ui_popup', 'widget_bg', 'widget_hover', 'widget_active',
    'button_bg', 'button_hover', 'toolbar_bg', 'tab_inactive_bg',
)


def tabs_alpha(style):
    """Return navigation/tabs background alpha for ``style``."""
    return 1.0 if style in OPAQUE_TAB_STYLES else 0.0


def _readable(color, rgb, text):
    text_lum = cm.luminance(*text[:3])

    def contrast(rgb):
        lum = cm.luminance(*rgb[:3])
        return (max(lum, text_lum) + 0.05) / (min(lum, text_lum) + 0.05)

    minimum = min(4.5, contrast(color))
    # Reduce the effect rather than recolor text or worsen a low-contrast source.
    for _ in range(8):
        if contrast(rgb) >= minimum:
            return (*rgb, *color[3:])
        rgb = tuple((a + b) * 0.5 for a, b in zip(color[:3], rgb))
    return tuple(color)


def _shade(color, amount, text):
    hue, lightness, saturation = colorsys.rgb_to_hls(*color[:3])
    rgb = colorsys.hls_to_rgb(hue, cm.clamp(lightness + amount), saturation)
    return _readable(color, rgb, text)


def _tint(color, accent, amount, text):
    rgb = tuple(a + (b - a) * amount for a, b in zip(color[:3], accent[:3]))
    return _readable(color, rgb, text)


def surface_palette(palette, style, primary_custom=False, secondary_custom=False):
    """Return a styled copy, leaving explicit surface picks exact."""
    if style not in ROUNDNESS:
        return palette
    p = dict(palette)
    dark = palette['dark']
    idx = 0 if dark else 1
    shifts = SURFACE_SHIFTS[style]
    panel_base, control_base = shifts[idx], shifts[2 + idx]
    primary_roles = PRIMARY_ROLE_SHIFTS.get(style, {})
    secondary_roles = SECONDARY_ROLE_SHIFTS.get(style, {})
    tint_spec = _TINT_SPECS.get(style)
    if tint_spec is not None:
        source_key, tint_weights = tint_spec
        tint_source = palette.get(source_key, palette['ui_accent'])
    else:
        tint_weights = {}
        tint_source = None

    if not primary_custom:
        for key in _PRIMARY_KEYS:
            shift = primary_roles[key][idx] if key in primary_roles else panel_base
            p[key] = _shade(palette[key], shift, palette['ui_text'])
            weight = tint_weights[key][idx] if key in tint_weights else 0.0
            if weight:
                p[key] = _tint(p[key], tint_source, weight, palette['ui_text'])
        if 'input_bg' in primary_roles:
            p['input_bg'] = _shade(palette['input_bg'], primary_roles['input_bg'][idx], palette['ui_text'])
            weight = tint_weights['input_bg'][idx] if 'input_bg' in tint_weights else 0.0
            if weight:
                p['input_bg'] = _tint(p['input_bg'], tint_source, weight, palette['ui_text'])

    if not secondary_custom:
        control_tint = tint_weights['control'][idx] if 'control' in tint_weights else 0.0
        for key in _CONTROL_KEYS:
            shift = secondary_roles[key][idx] if key in secondary_roles else control_base
            p[key] = _shade(palette[key], shift, palette['ui_text'])
            if control_tint:
                p[key] = _tint(p[key], tint_source, control_tint, palette['ui_text'])
    return p

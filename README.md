![Palette Studio - Blender ANSI themes](assets/palette-studio-banner-1600x600.png)

# Palette Studio

**Version `1.3.0`.** Refreshed **Look Styles** (four clean flat styles in a 2×2 grid: Default, Card, Studio, Tinted), Outliner readability improvements, and reliability fixes for Restore Previous Theme, preset saving, the palette list, and global overrides (see the 1.3.0 notes below). Builds on 1.2.2 (Blender 5.3 support and Restore Previous Theme) and 1.2.1 defaults. Existing saved source choices and the optional Noctalia default are preserved.

1000+ easy to customize themes in 1 click!

Turn the color schemes you already use in your terminal into full Blender themes.

▶️ **[Watch the demo video](assets/palette-studio-demo-video.mp4)**

Palette Studio pulls palettes from a few public theme repositories and rebuilds them as complete Blender UI themes: surfaces, borders, text, accents, viewport and node colors, the whole thing. Browse, preview, tweak, apply, and keep the ones you like.

> **Palette Studio is an unofficial, independently maintained modification of the original Palette add-on.**
> I really liked [nxstynate/palette](https://github.com/nxstynate/palette) - it was an awesome idea! But there were features I wish were there, so I started adding them, and eventually it turned into this. It is not affiliated with or endorsed by the original author.


**Disclaimer:** I did not make any of the color schemes here. They come from public terminal and editor theme repos, and I only made them nicer to live in.

---

## Installation

1. Download `add-on-palette-studio-v<version>.zip` from
   [Releases](../../releases/latest).
2. In Blender, go to **Edit > Preferences > Add-ons > Install** and select the zip.
3. Enable **Palette Studio**.
4. Save preferences

## Usage

The list starts empty, so the palettes need to be downloaded first.

1. Open the **Palette Studio** sidebar tab (<kbd>N</kbd>) and choose **Settings**.
2. Click **Download Palettes** and wait while the enabled sources are fetched.

*If you have multiple sources enabled, it will take a bit more time to load all the themes.*

Once themes are there:

1. Click a theme. Blender updates instantly.
2. Search, sort, and mark **Favorites** to narrow things down.
3. Selecting a theme applies it immediately. After restarting, the browser remembers your selection and the Palette page refills with its colors, but Blender's saved appearance is left untouched; the source palette is not re-applied. **Restore Blender Theme** returns to Blender's default theme and detaches the loaded palette and remembered selection, so later browser filters do not reapply it.

By default iTerm2-Color-Schemes is the main source. Enable the others on the **Settings** page to browse the full list (NvChad base46, base24, kitty-themes, alacritty-theme and the Noctalia community palettes). Noctalia is on by default too and also lists the color schemes already on your machine. Existing saved source choices are preserved when upgrading.

**Worth remembering:** **Save Preferences** keeps the current look after restarting Blender and remains below every page. **Save Palette Preset** on the Palette page stores the edited palette as a named Blender theme preset. **Restore Blender Theme** is in Settings.

Everything lives in **Edit > Preferences > Add-ons > Palette Studio**, and in the 3D Viewport sidebar (<kbd>N</kbd>) under the **Palette Studio** tab, so you can open it while you work.

### The workspace — v1.3.0

The complete UI is available in both Preferences and the sidebar. A current-palette hero card with a slim, single-row ANSI 0–7 preview sits above four icon task pages. The preview is read-only; use Palette to edit colors.

- **Browse** — a large always-visible search, All / Dark / Light filter pills, sort, a clickable favorite star on every palette row and the collapsible **Blender Presets** section at the bottom. The shuffle button picks a **Surprise Me** random palette. Use the **Palette** page to edit.
- **Palette** — a two-column color workbench: every one of the 20 live-editable slots is a large swatch tile with its label, grouped into Base Colors, Standard ANSI and Bright ANSI. **Show Hex** adds a hex field under each tile; **Quick Adjust** sits below the colors, starts expanded in new profiles and keeps saved fold choices. Reset, reload and Save Palette Preset remain available.
- **Finetune** (formerly Appearance) — four clickable **Look Style** tiles in a 2×2 grid: **Default**, **Card**, **Studio** and **Tinted**. Default is selected for new profiles. **Interface**, **Fonts & Text**, **Viewport** and **Animation** are boxed disclosures that start collapsed in new profiles. Fonts & Text contains Blender's native Interface Font picker and all text/font overrides. Viewport adds Static/Gradient/Vignette backgrounds, custom Gradient A/B picks and Swap A/B.
- **Settings** — boxed **Sources** and **Blender Theme** cards. Six remote sources sit in a two-column grid. **Download Palettes** and **Unload Palettes** stay together without a section heading; progress and Cancel appear during downloads. **noctalia sync (optional)** imports the current local Noctalia theme when that source is enabled. Restore Blender Theme is inside its card; native presets stay in Browse.

The current build maps Common > Animation > Channels to bright blue, Sub-channels to blue, Active Channel Group to bright green and Channel Group to green. Selected Dope Sheet/Timeline keyframe borders use the palette foreground at full opacity. The header preview shows exact palette colors and stays read-only.

### 1.3.0 — Refreshed Look Styles and reliability fixes

- **Look Styles:** Kept **Default** and **Card**, dropped **Outlined**, **Inset** and **Accent** (existing saved selections migrate cleanly to **Default** on startup without repainting Blender's saved theme), and added two new flat, modern styles in a clean 2×2 grid:
  - **Studio** — high-contrast workstation depth with recessed headers and inputs, distinct panel headers and bright controls.
  - **Tinted** — pill-soft corners with a subtle primary-accent wash across panels and controls that adapts live to your Primary accent pick.
- **Outliner readability:** Active and selected object names use the palette foreground in every Look Style, so they stay readable instead of blending into the background.
- **Restore Previous Theme:** Keeps the theme you had before your first palette, even after File > New/Open or a restart.
- **Palette list & presets:** The palette list no longer comes up empty after File > New or File > Open; saving over an existing preset with symbols in its name (for example "Nord (Dark)") overwrites it instead of creating a duplicate; after a palette is applied, Blender's own theme Save no longer overwrites the preset you last loaded.
- **Overrides & polish:** Global Text overrides now reach list text and Outliner object names; turning Grid Color Custom off without a palette loaded puts back the preset's own grid color; active editor outline is themed on Blender 4.5 too; Light/Dark detection works for two-variant files; slow connections get more download time; Surprise Me tells you when there is only one palette.

### 1.2.2 — Blender 5.3 support and review fixes

- Works on Blender 4.5 LTS, 5.2 LTS and 5.3. Blender 5.3 removed a few theme colors (editor header text and title colors, the File Browser selected-file color); Palette Studio skips what a version does not have and keeps everything else.
- **Restore Previous Theme** (Settings) returns to the theme Blender showed before the first palette was applied.
- Noctalia dark and light variants are starred independently; older favorites keep working.
- Turning a global Text or Text Selected override off, with no palette loaded, brings back the theme's own colors.
- A palette that fails to load now shows the reason in the header card instead of failing silently.
- Downloads: old download logs are pruned (the newest five are kept), and a refresh where every source fails is reported as an error.
- The unused Local-folder source mode and a few hidden legacy settings were removed. Your files are never touched.
- Developer option: start Blender with `PALETTE_STUDIO_DEBUG=1` to print the theme fields the running Blender version does not have.

### 1.2.1 — default source and header hotfix

- iTerm2-Color-Schemes replaces NvChad as the default main source for new preferences. Existing saved source choices are unchanged; Noctalia remains enabled by default.
- Removes the "1000+ palettes, ready to explore." message from the empty header.

### 1.2.0 — workspace cleanup

Removes the Channel Text controls from Finetune, the source/apply footer from Browse, and extra Download/Noctalia section headings and messages from Settings. Saved preferences and download guards remain intact. Install through Blender.

## Requirements

- Blender 4.5 or newer (tested on 4.5 LTS, 5.2 LTS and 5.3)
- An internet connection for the first download

## Documentation

Full walkthrough of the workspace lives in [palette_studio/README.md](palette_studio/README.md).

## License

GPL-3.0-or-later, which is what Blender requires of add-ons that use bpy. Full text is in [LICENSE](LICENSE).

## Credits

- Original add-on ("Palette", © 2025 NXSTYNATE, GPL-3.0-or-later): [nxstynate/palette](https://github.com/nxstynate/palette)
- Palette Studio modifications and maintenance: **Pr83-Glitch** (2025-present)

Palette Studio is an unofficial community fork. NXSTYNATE's original copyright and license notices are preserved in the source; the changes made here are maintained separately by Pr83-Glitch.

## Theme sources

- [NvChad base46](https://github.com/NvChad/base46)
- [iTerm2-Color-Schemes](https://github.com/mbadolato/iTerm2-Color-Schemes) - on by default
- [tinted-theming base24](https://github.com/tinted-theming/schemes)
- [kitty-themes](https://github.com/kovidgoyal/kitty-themes)
- [alacritty-theme](https://github.com/alacritty/alacritty-theme)
- [Noctalia community palettes](https://github.com/noctalia-dev/community-palettes) (the Noctalia source also picks up the schemes in your own `~/.config/noctalia/colorschemes`)
Nothing is bundled with the add-on; the files are fetched and cached on your machine. Credit for every scheme goes to whoever made it, so check the repositories above for their licenses. I didnt create or own these schemes.

Each source is pinned to a reviewed upstream commit, so the downloaded sets are reproducible. Updating a source is a manual, reviewed change made in the add-on code.

Found a bug or have an idea? Open an issue. Including your Blender version and what you were doing helps a lot.

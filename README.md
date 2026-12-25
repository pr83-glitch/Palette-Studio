![Palette Studio - Blender ANSI themes](assets/palette-studio-banner-1600x600.png)

# Palette Studio

Over 1000 terminal and editor color schemes, turned into complete Blender themes.

![Palette Studio demo](assets/palette-studio-demo.gif)

Palette Studio downloads popular color schemes such as Tokyo Night, Catppuccin, Gruvbox, Nord and Dracula, and applies them across the whole Blender interface: panels, widgets, text, the 3D viewport, node editors and the timeline. Every color can be edited afterwards, and the result can be saved as a regular Blender theme preset.

> Palette Studio is an unofficial, independently maintained fork of [nxstynate/palette](https://github.com/nxstynate/palette). I loved the original, kept wishing it did just one more thing, and a few dozen "one more things" later, here we are. It is not affiliated with or endorsed by the original author. I didn't make any of the color schemes either; credit goes to their respective authors.

---

## Installation

1. Download the latest zip from [Releases](../../releases/latest).
2. In Blender, open **Edit > Preferences > Add-ons**, open the menu in the top-right corner and choose **Install from Disk**.
3. Select the zip and enable **Palette Studio**.

## First use

1. Open the sidebar in the 3D Viewport (<kbd>N</kbd>) and switch to the **Palette Studio** tab.
2. In **Settings**, click **Download Palettes**. The list is cached, so this is only needed once, or when you enable more sources.
3. In **Browse**, select a theme to apply it.

Changes are saved automatically, so they are still there after a restart.

Downloading requires **Allow Online Access** (**Edit > Preferences > System > Network**).

The same controls are also available in **Edit > Preferences > Add-ons > Palette Studio**.

---

## Features

### Browse
- Search, filter by **Dark** / **Light**, and sort the list. Each theme shows its source in brackets, light themes have a sun icon, and exact copies are listed once.
- Mark favorites with the star icon; **Favorites First** sorting keeps them at the top.
- The shuffle button applies a random theme from the current list, for when 1000+ options is somehow not enough choice.
- **Blender Presets** gives access to Blender's built-in theme presets.

### Palette
- Edit any of the 20 theme colors (background, foreground, cursor, selection and the 16 ANSI colors). Changes apply live.
- **Show Hex** adds hex input fields.
- **Quick Adjust** shifts hue, saturation, value and alpha for the selected ANSI colors at once.
- **Reset to Original** restores the theme's original colors.
- **Save Palette Preset** saves the current result as a Blender theme preset. Existing presets are only overwritten after confirmation.

### Finetune

**Look Styles** change surface shading and corner roundness while keeping the theme's colors:

| Style | Description |
|---|---|
| **Default** | Layered tones for backgrounds, panels and controls |
| **Card** | Distinct, opaque panels with softer corners |
| **Studio** | Higher contrast, with recessed headers and inputs |
| **Tinted** | Round corners and a subtle tint from the Primary accent color |

Additional settings:
- **Interface:** accent colors, outline colors, custom panel and widget backgrounds, Outliner alternate rows, corner roundness, icon border and UI scale.
- **Fonts & Text:** interface font, text and selected-text colors, font size and text shadow.
- **Viewport:** background type (single color, gradient or vignette) and colors, axis colors, selected/active object colors, edge and vertex display sizes, grid color and camera passepartout.
- **Animation:** playhead and selected keyframe colors.

Custom colors you switch on here take priority over both the theme and the Look Style. A few settings follow other choices: picking a Look Style sets the roundness (**Default** also resets the outline colors).

These settings stay when you pick another palette. Display sizes, icon border and camera passepartout you changed also stay on Blender's own themes. Display sizes show the current theme's own values until you change them. **Reset Finetune** at the bottom of the page returns them all to default, except the UI scale and interface font.

### Settings
- **Sources:** choose which theme collections to download. Once downloaded, the switches also act as filters.
- **Download Palettes** / **Unload Palettes:** fetch the list, or remove it along with the downloaded files.
- **Auto-Save Preferences:** on by default. Blender saves all of its preferences together, so this also saves other preference changes you made.
- **Reset Everything:** deletes the downloads, favorites and all Palette Studio settings after a confirmation. Your palette colors and saved presets stay, but Finetune changes are removed from the current theme.
- **noctalia sync:** applies the colors currently used by the [Noctalia](https://github.com/noctalia-dev) shell on Linux, including wallpaper-generated ones. This option is for the 3 other Noctalia users like me lol.
- **Blender Theme:** **Restore Previous Theme** returns to the theme you used before Palette Studio; **Restore Blender Theme** returns to Blender's default theme.

---

## Theme sources

The two default sources give you over 800 palettes; enabling all of them gives you over 1700.

- [iTerm2-Color-Schemes](https://github.com/mbadolato/iTerm2-Color-Schemes) (enabled by default)
- [Noctalia community palettes](https://github.com/noctalia-dev/community-palettes) (enabled by default; also lists local schemes from `~/.config/noctalia/colorschemes`)
- [NvChad base46](https://github.com/NvChad/base46)
- [tinted-theming base24](https://github.com/tinted-theming/schemes)
- [kitty-themes](https://github.com/kovidgoyal/kitty-themes)
- [alacritty-theme](https://github.com/alacritty/alacritty-theme)

No color schemes are bundled with the add-on; they are downloaded and cached locally. Please refer to each repository for its license.

## Requirements

- Blender 4.5 or newer (tested on 4.5 LTS, 5.2 LTS and 5.3)
- An internet connection for the initial download

Release notes for each version are on the [Releases](../../releases) page.

## License and credits

GPL-3.0-or-later, as required for Blender add-ons. See [LICENSE](LICENSE).

- Original add-on ("Palette", © 2025 NXSTYNATE): [nxstynate/palette](https://github.com/nxstynate/palette)
- Palette Studio modifications and maintenance: **Pr83-Glitch**

Bug reports and suggestions are welcome as GitHub issues. Please include your Blender version and the steps that led to the problem. Screenshots of cursed color combinations are also appreciated.

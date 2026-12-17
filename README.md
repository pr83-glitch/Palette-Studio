![Palette Studio - Blender ANSI themes](assets/palette-studio-banner-1600x600.png)

# Palette Studio

**Make Blender look the way you want.** Pick from over 1000 color themes, apply one with a single click, then tweak any color you like.

![Palette Studio demo](assets/palette-studio-demo.gif)

Palette Studio takes the color schemes people use in their code editors and terminals (Tokyo Night, Catppuccin, Gruvbox, Nord, Dracula and hundreds more) and turns them into complete Blender themes: panels, buttons, text, the 3D viewport, node editors, the timeline, everything.

> **This is an unofficial, independently maintained version of the original Palette add-on.**
> I really liked [nxstynate/palette](https://github.com/nxstynate/palette). It was an awesome idea! But there were features I wished it had, so I started adding them, and eventually it turned into this. It is not affiliated with or endorsed by the original author.

**Disclaimer:** I didn't make any of the color schemes. They come from public theme collections; I just made them work nicely in Blender.

---

## Install

1. Download the latest `add-on-palette-studio-v<version>.zip` from [Releases](../../releases/latest).
2. In Blender, open **Edit > Preferences > Add-ons**, click the small arrow menu in the top-right corner and choose **Install from Disk**.
3. Pick the zip you downloaded and make sure **Palette Studio** is turned on.

## Get started

The theme list is empty at first, so you need to download it once:

1. In the 3D Viewport, press <kbd>N</kbd> to open the sidebar and click the **Palette Studio** tab.
2. Go to **Settings** and click **Download Palettes**. It takes a moment, a bit longer if you turn on more sources.

> If the download is blocked, allow Blender to go online: **Edit > Preferences > System > Network > Allow Online Access**.

Then go back to **Browse** and click any theme. Blender changes right away.

When you find one you like, click **Save Preferences** (at the bottom of every page) so Blender keeps it after a restart. Changed your mind? **Settings > Blender Theme** has **Restore Previous Theme** (the look you had before) and **Restore Blender Theme** (Blender's own default colors).

## What you can do

Palette Studio lives in the sidebar (<kbd>N</kbd> > **Palette Studio**) and in **Edit > Preferences > Add-ons > Palette Studio**. Both have the same controls, split into four pages:

- **Browse**: search the themes, show only dark or light ones, star your favorites, or hit the shuffle button for a random surprise.
- **Palette**: change any of the theme's colors by clicking its swatch. Every change shows up live. **Quick Adjust** shifts the hue, saturation or brightness of many colors at once, and **Reset to Original** undoes your edits. **Save Palette Preset** saves your version as a regular Blender theme.
- **Finetune**: change how the interface looks on top of the colors:
  - **Look Styles**: four looks to choose from: **Default**, **Card** (soft, rounded panels), **Studio** (high contrast) and **Tinted** (a light wash of your accent color).
  - Fonts and text colors, the 3D viewport background (plain, gradient or vignette), corner roundness, UI size and animation colors.
- **Settings**: choose which theme collections to download from, download or remove them, and get back to Blender's default theme.

## What's new

See the [Releases](../../releases) page for what changed in each version.

## Requirements

- Blender 4.5 or newer (tested on 4.5 LTS, 5.2 LTS and 5.3)
- An internet connection for the first download

## More details

A longer walkthrough of every page and option is in [palette_studio/README.md](palette_studio/README.md).

## Where the themes come from

- [iTerm2-Color-Schemes](https://github.com/mbadolato/iTerm2-Color-Schemes) (on by default)
- [NvChad base46](https://github.com/NvChad/base46)
- [tinted-theming base24](https://github.com/tinted-theming/schemes)
- [kitty-themes](https://github.com/kovidgoyal/kitty-themes)
- [alacritty-theme](https://github.com/alacritty/alacritty-theme)
- [Noctalia community palettes](https://github.com/noctalia-dev/community-palettes) (also on by default; on Linux it also picks up the color schemes in your own `~/.config/noctalia/colorschemes`)

Nothing is bundled with the add-on. Themes are downloaded and stored on your computer. All credit goes to the people who made each scheme, so check those repositories for their licenses. Each source is locked to a reviewed version, so everyone gets the same set.

## License

GPL-3.0-or-later, the license Blender requires for add-ons. The full text is in [LICENSE](LICENSE).

## Credits

- Original add-on ("Palette", © 2025 NXSTYNATE, GPL-3.0-or-later): [nxstynate/palette](https://github.com/nxstynate/palette)
- Palette Studio changes and maintenance: **Pr83-Glitch**

NXSTYNATE's original copyright and license notices are kept in the source code.

## Found a bug or have an idea?

Open an issue. Mentioning your Blender version and what you were doing helps a lot.

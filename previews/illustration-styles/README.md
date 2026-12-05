# Illustration styles

Explore Contribution City's illustration styles and theme variations.

## Pixel-art

The pixel-art illustration style is available in 14 themes. Each preview uses the same calendar layout and deterministic sample contribution data, allowing you to compare the palettes and visual treatments.

Click any preview to open its SVG.

<table>
<tr>
<td align="center" width="50%">
<a href="pixel-art-navy-cyan.svg"><img src="pixel-art-navy-cyan.svg" width="100%" alt="Pixel art — Navy Cyan"></a>
<strong>navy-cyan</strong><br>
<code>--theme navy-cyan</code>
</td>
<td align="center" width="50%">
<a href="pixel-art-matrix-green.svg"><img src="pixel-art-matrix-green.svg" width="100%" alt="Pixel art — Matrix Green"></a>
<strong>matrix-green</strong><br>
<code>--theme matrix-green</code>
</td>
</tr>
<tr>
<td align="center" width="50%">
<a href="pixel-art-sunset-neon.svg"><img src="pixel-art-sunset-neon.svg" width="100%" alt="Pixel art — Sunset Neon"></a>
<strong>sunset-neon</strong><br>
<code>--theme sunset-neon</code>
</td>
<td align="center" width="50%">
<a href="pixel-art-monochrome-slate.svg"><img src="pixel-art-monochrome-slate.svg" width="100%" alt="Pixel art — Monochrome Slate"></a>
<strong>monochrome-slate</strong><br>
<code>--theme monochrome-slate</code>
</td>
</tr>
<tr>
<td align="center" width="50%">
<a href="pixel-art-solar-amber.svg"><img src="pixel-art-solar-amber.svg" width="100%" alt="Pixel art — Solar Amber"></a>
<strong>solar-amber</strong><br>
<code>--theme solar-amber</code>
</td>
<td align="center" width="50%">
<a href="pixel-art-profile.svg"><img src="pixel-art-profile.svg" width="100%" alt="Pixel art — Profile"></a>
<strong>profile</strong><br>
<code>--theme profile</code>
</td>
</tr>
<tr>
<td align="center" width="50%">
<a href="pixel-art-profile-light.svg"><img src="pixel-art-profile-light.svg" width="100%" alt="Pixel art — Profile Light"></a>
<strong>profile-light</strong><br>
<code>--theme profile-light</code>
</td>
<td align="center" width="50%">
<a href="pixel-art-navy-cyan-light.svg"><img src="pixel-art-navy-cyan-light.svg" width="100%" alt="Pixel art — Navy Cyan Light"></a>
<strong>navy-cyan-light</strong><br>
<code>--theme navy-cyan-light</code>
</td>
</tr>
<tr>
<td align="center" width="50%">
<a href="pixel-art-neon-harbor.svg"><img src="pixel-art-neon-harbor.svg" width="100%" alt="Pixel art — Neon Harbor"></a>
<strong>neon-harbor</strong><br>
<code>--theme neon-harbor</code>
</td>
<td align="center" width="50%">
<a href="pixel-art-cyberpunk.svg"><img src="pixel-art-cyberpunk.svg" width="100%" alt="Pixel art — Cyberpunk"></a>
<strong>cyberpunk</strong><br>
<code>--theme cyberpunk</code>
</td>
</tr>
<tr>
<td align="center" width="50%">
<a href="pixel-art-emerald-matrix.svg"><img src="pixel-art-emerald-matrix.svg" width="100%" alt="Pixel art — Emerald Matrix"></a>
<strong>emerald-matrix</strong><br>
<code>--theme emerald-matrix</code>
</td>
<td align="center" width="50%">
<a href="pixel-art-copper-forge.svg"><img src="pixel-art-copper-forge.svg" width="100%" alt="Pixel art — Copper Forge"></a>
<strong>copper-forge</strong><br>
<code>--theme copper-forge</code>
</td>
</tr>
<tr>
<td align="center" width="50%">
<a href="pixel-art-arctic-glass.svg"><img src="pixel-art-arctic-glass.svg" width="100%" alt="Pixel art — Arctic Glass"></a>
<strong>arctic-glass</strong><br>
<code>--theme arctic-glass</code>
</td>
<td align="center" width="50%">
<a href="pixel-art-sunset-grid.svg"><img src="pixel-art-sunset-grid.svg" width="100%" alt="Pixel art — Sunset Grid"></a>
<strong>sunset-grid</strong><br>
<code>--theme sunset-grid</code>
</td>
</tr>
</table>

## Generate your own

```bash
contribution-city generate \
  --input contributions.json \
  --illustration-style pixel-art \
  --theme navy-cyan \
  --layout calendar \
  --output city.svg
```

Replace `navy-cyan` with any of the 14 theme names above.

---

[Back to the gallery index](../README.md) | [Customization guide](../../examples/README.md)

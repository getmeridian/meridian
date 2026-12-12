# Meridian Editorial Illustration Style Guide

Meridian's blog hero artwork uses one cohesive visual language: **mid-century Swiss cartographic risograph and gold-foil editorial print**. It pairs naturally with the site's warm archival cream (`#FDFAF6`), deep obsidian (`#1A1D2E` / `#1C1E28`), burnished gold (`#C8933A` / `#D4A24E`), and pine emerald (`#23744F` / `#5CE88E`) tokens.

## Visual Invariants

- **Paper stock & grain:** warm archival cream paper (`#fdfaf6`, `#f5f0e8`) with subtle tactile risograph paper grain (or deep matte obsidian archival stock `#161822` for nocturnal print variants).
- **Palette (strictly four inks):**
  - Warm archival cream (`#fdfaf6`, `#f5f0e8`) — open negative-space sky and contour highlights.
  - Deep obsidian ink (`#1a1d2e`) — stippled shadows, architectural silhouettes, fine astronomical degree arcs.
  - Burnished gold foil (`#c8933a`, `#d4a24e`) — focal compass-keyhole marks, primary signal rivers, beacon pins, orbital rings.
  - Muted pine emerald (`#23744f`) — layered topographic contour waves and secondary signal channels.
- **Motifs:** compass-keyhole portals, delicate Swiss astronomical degree ticks, dotted meridian arcs, stippled topographic contour hills, slender minimalist towers/pavilions, golden great-circle routes.
- **Framing & constraints:** widescreen `16:9` (`1672x941` native, saved as WebP quality 88 in `website/src/assets/blog/<slug>-hero.webp`), generous negative space in the upper third, **strictly zero text, zero letters, zero numbers, zero logos, zero watermarks**.

## Reference Anchor & Generation Workflow

Keep `07-introducing-meridian-4-hero.webp` (original `v5`) as the primary style-reference anchor when generating new post artwork via Codex built-in `image_gen`. Always label it explicitly as `Input images: Image 1: style reference` and describe a **fresh, distinct composition** so the model carries over the print craft and four-ink palette without cloning the layout.

## Proven Prompt Recipes

### Flagship Compass-Keyhole Portal (`07-introducing-meridian-4`, original `v5`)
```text
Use case: illustration-story
Asset type: wide 16:9 editorial blog hero cover
Primary request: A refined mid-century modern Swiss cartographic editorial print illustration: warm cream archival paper layered with deep obsidian ink, burnished gold foil accents, and muted emerald lines depicting a stylized circular compass-keyhole portal channeling flowing topographic contour waves and four crisp golden signal streams across an abstract architectural horizon of slender nodes.
Style/medium: tactile editorial risograph and foil-stamped technical poster illustration
Composition/framing: wide 16:9 landscape, museum-quality geometric balance and clean margins
Lighting/mood: crisp flat editorial print lighting, warm archival paper grain
Color palette: warm cream paper (#fdfaf6, #f5f0e8), obsidian ink (#1a1d2e), burnished gold (#c8933a), muted emerald (#23744f)
Constraints: strictly zero text, zero letters, zero numbers, zero watermarks, zero logos.
```

### Featherweight Monolith on Topographic Hills (`04-meridian-architecture`, `v5b`)
```text
Primary request: A single slender, razor-sharp obsidian-and-gold-foil vertical monolith standing effortlessly atop sweeping stippled emerald-and-obsidian topographic contour hills, with thin golden orbital meridian rings and delicate astronomical compass ticks radiating across an open warm archival cream sky toward tiny distant horizon beacons, evoking extreme lightness and zero bloat.
```

### Cartographic Hemisphere & Great-Circle Routes (`06-choosing-vps`, `v5c`)
```text
Primary request: A grand stylized cartographic hemisphere and meridian projection rendered in fine stippled obsidian ink and muted emerald topographic coastlines, crossed by sweeping burnished gold-foil great-circle route arcs connecting tiny golden compass-pin beacons, framed by delicate Swiss astronomical degree arcs and an inlaid gold compass-keyhole medallion at the horizon.
```

### Family Hub Astrolabe & Pavilions (`03-tech-friend-guide`, `v5e`)
```text
Primary request: A central burnished gold-foil astrolabe compass nestled among layered emerald and obsidian topographic contour waves, with graceful dotted golden meridian arcs radiating outward to six minimalist mid-century geometric pavilions and tiny luminous signal nodes across a warm archival cream sky, suggesting one serene server connecting a whole family.
```

### Additional Reusable Directions
- **SNI Prism & Four Rivers (`01-why-vless-reality`, `v5a`):** single obsidian-and-gold beam entering a geometric compass-prism left-of-center and fanning into four layered gold-foil and emerald contour rivers.
- **Bauhaus Shield Arches (`02-proxy-server-hardening`, `v5d`):** concentric stippled obsidian and pine-emerald arches framing a gold-foil keyhole doorway over topographic waves.
- **Five Architectural Instruments (`05-proxy-tools-comparison`, `v5h`):** five distinct mid-century geometric structures lined up across a contour ridge (stepped obsidian ziggurat, stippled emerald geodesic dome, stacked brutalist block tower, curved archway pavilion, and a slender gold-foil compass obelisk with dotted meridian rings).
- **Nocturnal Obsidian Stock (`v5f`):** the same four-ink risograph + gold-foil craft inverted onto deep matte obsidian paper (`#161822`) with warm cream stippled contours.

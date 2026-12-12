# 海风手记的前端素材

## 插画

首页、登录页和关于页共用海岸列车插画。原图使用内置 imagegen 工具生成，前端使用本地 WebP 文件。主题变量和窄屏切换规则在 [style.css](src/style.css)。

| 视图 | 日间 | 夜间 |
| --- | --- | --- |
| 横版 | [coast.webp](public/images/coast.webp) | [coast-night.webp](public/images/coast-night.webp) |
| 手机首页 | [coast-mobile.webp](public/images/coast-mobile.webp) | [coast-mobile-night.webp](public/images/coast-mobile-night.webp) |

## 字体

[Ma Shan Zheng](https://github.com/google/fonts/tree/main/ofl/mashanzheng) 用于中文题字，[Caveat](https://github.com/google/fonts/tree/main/ofl/caveat) 用于站名和手写副标题。两个 WOFF2 文件均为子集，页面无需访问外部字体服务。更换中文题字时可用 fonttools 的 pyftsubset 将新用字加入 brush.woff2。原始授权文件随字体分发，见 [Ma Shan Zheng 授权](public/fonts/mashanzheng-LICENSE.txt) 和 [Caveat 授权](public/fonts/caveat-LICENSE.txt)。

## 插画生成提示词

### 横版日间

```text
Use case: illustration-story
Asset type: finished wide full-bleed hero illustration for a Chinese personal journal website, no typography.
Paint an exceptionally beautiful panoramic 3:1 landscape (ideally 3072x1024). One nostalgic summer day on a seaside railway in Japan, viewed a little from above. An old two-car dark turquoise-green and cream electric train, beautifully detailed, with sunlight shining on front glass and a small round lamp, curves along the coastal tracks from the far right toward the viewer going left, its full front at x=75%, y=59%, its body trailing away towards upper right. Black metal overhead wire poles, fine catenary lines, glints of sun, a few small colorful seaside houses and dense green trees on the far right hillside behind it. Small yellow and white wildflowers in bright grass along the bottom right, glittering clear turquoise ocean under a wonderful airy pale cyan blue sky, light blue layered island headlands on the horizon, a tiny white sailboat mid-distance in the center. A few tiny gestural soaring seabirds. Large luminous puffy white summer clouds billow over the land mainly in the upper right and center.
Composition CRITICAL: railway, its wires, train, greenery and village confined to the RIGHT half. The left 43% should be open, luminous, uncluttered light sky fading to warm ivory at the horizon, with calm light blue sea BELOW, beautiful quiet negative space for text to be added later, no land or objects in that area. Horizon at about 60% height. Keep main details away from top and bottom crop edges. Horizontal, flowing, airy, serene and sunlit.
Style: masterful hand-painted Japanese animation background art, watercolor and gouache on subtly textured paper, crisp expressive ink linework, painterly dappled little brush strokes, fine lived-in detail, gorgeous atmospheric perspective. Saturated teal shadows, marine blues, sap greens, golden yellows and warm whites. The joy of a summer holiday. NOT photo, NOT 3D, no text, no readable signs, no border, no overlays, no watermark.
```

### 横版夜间，参考横版日间图

```text
Use case: lighting-weather
Asset type: night theme illustration for the same Chinese journal.
Edit the supplied panoramic watercolor landscape. Show the exact same view at deep blue summer night, retaining the exact wide 3:1 aspect ratio, train and coastline positions and shapes. Gorgeous cobalt-blue sky with a small full moon at x=54%, y=22% with reflected moonbeam on the water, subtle scattered tiny stars, wispy midnight blue and lavender clouds, warm honey-glowing lights in the windows of the town and train, train headlamp shining softly, a few tiny golden fireflies in the flowers. Deep indigo and cool blue-turquoise shadows. Keep the left 40% of the sky and sea very dark blue, open and calm for text overlay later. Keep the masterful hand-painted Japanese animation background style and paper texture of the original. No text, no border, no UI, no new vehicles or people.
```

### 竖版日间，参考横版日间图

```text
Use case: precise-object-edit
Edit reference railway watercolor into a portrait 4:5 ratio composition for the mobile edition, retaining the identical masterful painting style, colors, same train design, same light. Reframe and repaint it into a 4:5 portrait. Move train down to the LOWER RIGHT, its full front at x=74% y=76%, rails and yellow wildflowers along bottom. Sparkling sea, sailboat and horizon at y=70%. The TOP HALF of the image must be luminous uncluttered pale cyan sky negative space for typography to be added later. Keep poles, wires, large clouds, birds, mountains and trees out of top half, please, while maintaining the rich texture and luminous seaside light. No text, no watermark, no UI.
```

### 竖版夜间，依次参考竖版日间图和横版夜间图

```text
Use case: lighting-weather
Edit this supplied portrait 4:5 watercolor seaside train illustration into a night scene with a deep cobalt blue sky with tiny stars, a small full moon at x=83%,y=44%, and keep upper center very dark for overlay text later. Keep the positions, sizes and shapes of the train and coastline and all other details exactly. Use the same style, color palette, night atmosphere and lighting as the second reference image, which is a night time landscape. Keep the PORTRAIT composition of the first reference. No text, no watermark, no border, no UI.
```

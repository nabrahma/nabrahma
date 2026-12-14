# Profile artwork

- Keep the user's original kitchen render and its animated SVG overlays. Keep the role text under nabrahma.
- Draw all pixel art and animation in code. Never use image generation, including for concepts, references, textures, or intermediate assets. No tracing, converting, or embedding generated pictures.
- Work from the existing dioramas and the user's references. Keep four independent links and leave out the stack banner.
- Use the pixelfx skill when available. Review contrast, moving light and loop seams at profile size. Keep the SVGs self-contained, script-free and usable with reduced motion.
- Regenerate with `python scripts/gen_profile.py` and run `python -m unittest discover -s tests`. The stats workflow has a separate generator. Use `python scripts/gen_oss_svg.py --sample build/stats-test.svg` for an offline preview.
- With Playwright and Chromium installed, run `node tests/check_motion.cjs` to check each link and compare the 12-second loop boundary. Add `--frames` to review the full cycle under `build/pixel-loop/`.
- Run `node tests/check_scenes.cjs` to check the six project timelines, foreground occlusion and the RealIndex landing. Add `--frames --fall` for frame-by-frame review under `build/rooms/`.

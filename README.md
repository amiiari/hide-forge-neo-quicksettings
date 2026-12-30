ahaha yes! i dont like how i cant hide those quicksettings (ui, model, text encoder, .etc) stuff in forge neo so this is an extension that does it!

you can even choose which ones to remove!!! wow! in settings yeah

NEW: you can also rename the UI Preset entries (like showing `sd` as `anima` and `xl` as `illustrious`) — set "Preset display labels" in the same settings page, format `value:label, value:label`. it's display-only, so all your per-preset settings keep working.

NEWER:
- **per-preset generation defaults** — switching preset swaps the txt2img/img2img prompt's header (the lines of that preset's default prompt before its first blank line: LoRA, artist, quality tags) and keeps the rest of your prompt, like the Krita fork's styles (an empty box, or one still holding a preset's untouched default prompt, gets the whole new default prompt); it fills the negative prompt, hires-fix upscaler / denoising / upscale-by, img2img denoising, and every ADetailer unit's model + prompt + negative prompt with that preset's defaults. set them on each preset's own settings page (Settings → SD, Settings → XL, ...). every page load re-applies all of it except the prompt + negative prompt boxes. empty = that box is left alone; the word `EMPTY` = actually clear the field.
- **Settings → Defaults → Apply also saves those fields** (all but the main prompt + negative prompt, which you set on the preset's settings page) into the *active* preset's defaults, so you can set everything up in the UI and snapshot it instead of typing values into settings boxes.
- **hidden presets** — tick the presets you never use under "Hidden presets" and they vanish from the dropdown. the active one always stays visible.

## Installation

1. Clone or copy this extension into your Forge Neo `extensions/` folder:
   ```
   <Forge-Neo>/extensions/hide-quicksettings/
   ```
2. Restart the WebUI (or reload UI from Settings).
3. Go to **Settings → Hide Quicksettings** and configure what you want hidden.
4. Click **Apply settings**, then click **Reload UI**.

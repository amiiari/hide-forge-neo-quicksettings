import gradio as gr
from modules import script_callbacks, shared
from modules_forge.presets import PresetArch as _PresetArch

import preset_header  # this extension's folder: the header swap on a preset switch

# Mapping of setting labels -> elem_id for Forge quicksetting dropdowns
HIDABLE_QUICKSETTINGS = {
    "UI Preset":              "forge_ui_preset",
    "Checkpoint":             "setting_sd_model_checkpoint",
    "VAE / Text Encoder":     "setting_sd_modules",
    "Diffusion in Low Bits":  "forge_ui_dtype",
    "Refresh Button":         "forge_refresh_checkpoint",
}

def _preset_choices(PresetArch):
    """Preset choices with optional display labels ("sd:anima, xl:illustrious").
    Only the shown text changes; the underlying values stay sd/xl/... so all
    per-preset config keys (forge_checkpoint_sd, xl_t2i_cfg, ...) keep working.
    Presets ticked in "Hidden presets" are dropped from the dropdown, except
    the currently active one (so the dropdown never loses its value)."""
    labels = {}
    raw = getattr(shared.opts, "hide_quicksettings_preset_labels", "") or ""
    for part in raw.split(","):
        if ":" in part:
            key, label = part.split(":", 1)
            if key.strip() and label.strip():
                labels[key.strip()] = label.strip()
    hidden = set(getattr(shared.opts, "hide_quicksettings_hidden_presets", None) or [])
    current = getattr(shared.opts, "forge_preset", "sd")
    return [(labels.get(name, name), name) for name in PresetArch.choices()
            if name not in hidden or name == current]


def _patched_make_checkpoint_manager_ui():
    from modules_forge import main_entry
    from modules import ui_common
    from modules_forge.main_entry import (
        sd_models,
        refresh_models,
        PresetArch,
        Context,
        forge_unet_storage_dtype_options,
        checkpoint_change,
        modules_change,
        dtype_change,
    )

    hidden = set(_get_hidden())

    if shared.opts.sd_model_checkpoint in [None, "None", "none", ""]:
        if len(sd_models.checkpoints_list) == 0:
            sd_models.list_models()
        if len(sd_models.checkpoints_list) > 0:
            shared.opts.set("sd_model_checkpoint", next(iter(sd_models.checkpoints_list.values())).name)

    preset_choices = _preset_choices(PresetArch)
    if "UI Preset" not in hidden:
        ui_forge_preset = gr.Dropdown(label="UI Preset", value=lambda: shared.opts.forge_preset, choices=preset_choices, elem_id="forge_ui_preset")
    else:
        # Create invisible component so downstream code doesn't break
        with gr.Group(visible=False):
            ui_forge_preset = gr.Dropdown(label="UI Preset", value=lambda: shared.opts.forge_preset, choices=preset_choices, elem_id="forge_ui_preset")

    if "Checkpoint" not in hidden:
        ui_checkpoint = gr.Dropdown(label="Checkpoint", value=None, choices=None, elem_id="setting_sd_model_checkpoint", elem_classes=["model_selection"])
    else:
        with gr.Group(visible=False):
            ui_checkpoint = gr.Dropdown(label="Checkpoint", value=None, choices=None, elem_id="setting_sd_model_checkpoint", elem_classes=["model_selection"])

    if "VAE / Text Encoder" not in hidden:
        ui_vae = gr.Dropdown(label="VAE / Text Encoder", value=None, choices=None, multiselect=True, elem_id="setting_sd_modules", elem_classes=["model_selection"])
    else:
        with gr.Group(visible=False):
            ui_vae = gr.Dropdown(label="VAE / Text Encoder", value=None, choices=None, multiselect=True, elem_id="setting_sd_modules", elem_classes=["model_selection"])

    def refresh_model_list():
        ckpt_list, vae_list = refresh_models()
        return [gr.update(choices=ckpt_list), gr.update(choices=vae_list)]

    # Refresh button — always create it (it's inside the quicksettings row)
    if "Refresh Button" in hidden:
        with gr.Group(visible=False):
            refresh_button = ui_common.ToolButton(value=ui_common.refresh_symbol, elem_id="forge_refresh_checkpoint", tooltip="Refresh")
    else:
        refresh_button = ui_common.ToolButton(value=ui_common.refresh_symbol, elem_id="forge_refresh_checkpoint", tooltip="Refresh")

    # Forge neo >= 2.3x chains on_refresh_checkpoint callbacks off this event (main_entry._refreshed_callback)
    main_entry._event_refresh = refresh_button.click(fn=refresh_model_list, outputs=[ui_checkpoint, ui_vae], queue=False)
    Context.root_block.load(fn=refresh_model_list, outputs=[ui_checkpoint, ui_vae], queue=False)

    if "Diffusion in Low Bits" not in hidden:
        ui_forge_unet_dtype = gr.Dropdown(label="Diffusion in Low Bits", value=lambda: shared.opts.forge_unet_storage_dtype, choices=list(forge_unet_storage_dtype_options.keys()), elem_id="forge_ui_dtype")
    else:
        with gr.Group(visible=False):
            ui_forge_unet_dtype = gr.Dropdown(label="Diffusion in Low Bits", value=lambda: shared.opts.forge_unet_storage_dtype, choices=list(forge_unet_storage_dtype_options.keys()), elem_id="forge_ui_dtype")

    ui_checkpoint.input(checkpoint_change, inputs=[ui_checkpoint, ui_forge_preset], queue=False, show_progress=False)
    ui_vae.input(modules_change, inputs=[ui_vae, ui_forge_preset], queue=False, show_progress=False)
    ui_forge_unet_dtype.input(dtype_change, inputs=[ui_forge_unet_dtype, ui_forge_preset], queue=False, show_progress=False)

    # Update globals so other code referencing them still works
    main_entry.ui_forge_preset = ui_forge_preset
    main_entry.ui_checkpoint = ui_checkpoint
    main_entry.ui_vae = ui_vae
    main_entry.ui_forge_unet_dtype = ui_forge_unet_dtype

    # Feature 3+5: preset switch (and UI load) applies per-preset generation defaults
    _wire_preset_swap(ui_forge_preset)

def _get_hidden():
    """Hidden items. Presence-based (not truthiness): an emptied checkbox group
    must mean "hide nothing", not "fall back to the stale pre-rename key"."""
    data = shared.opts.data
    if 'hide_quicksettings_hidden_items' in data:
        return data['hide_quicksettings_hidden_items'] or []
    return data.get('forge_neo_workflow_hidden_quicksettings') or []

def _apply_patch():
    from modules_forge import main_entry
    if not hasattr(main_entry, 'make_checkpoint_manager_ui'):
        print("[hide-quicksettings] make_checkpoint_manager_ui not found on main_entry — patch skipped", flush=True)
        return
    hidden = set(_get_hidden())
    # Never mutate opts.quicksettings_list here: Options.save() dumps that very
    # list into config.json, so an in-place remove would be PERSISTED by the
    # next unrelated settings save and survive uninstalling this extension.
    stale = {"Checkpoint": "sd_model_checkpoint", "VAE / Text Encoder": "sd_vae"}
    for label, qs_key in stale.items():
        if label in hidden and qs_key in shared.opts.quicksettings_list:
            print(f"[hide-quicksettings] '{qs_key}' is in Settings > Quicksettings List and "
                  f"will still render there; remove it from that setting to hide it.", flush=True)

    main_entry.make_checkpoint_manager_ui = _patched_make_checkpoint_manager_ui

# ---------------------------------------------------------------- Feature 3+5
# Per-preset generation defaults: switching the UI Preset dropdown swaps the txt2img
# prompt's header (preset_header.py) and fills the negative prompt, hires-fix upscaler / denoising / upscale-by,
# and the ADetailer unit fields with that preset's defaults (Settings -> the
# preset's own page, e.g. SD / XL). Every UI (re)load re-applies all but the prompts.
# Empty default = leave that box alone.

# (elem_id to capture, per-preset option key template, value type). All but
# _MAIN_PROMPTS are also saved into the ACTIVE preset's defaults by
# Settings -> Defaults -> Apply (Feature 6).
_GEN_TARGETS = [
    ("txt2img_prompt", "{p}_default_prompt", "str"),
    ("txt2img_neg_prompt", "{p}_default_neg_prompt", "str"),
    ("img2img_prompt", "{p}_default_prompt", "str"),
    ("img2img_neg_prompt", "{p}_default_neg_prompt", "str"),
    ("txt2img_hr_upscaler", "{p}_default_hr_upscaler", "str"),
    ("txt2img_denoising_strength", "{p}_default_hr_denoise", "float"),
    ("txt2img_hr_scale", "{p}_default_hr_scale", "float"),
    ("img2img_denoising_strength", "{p}_default_i2i_denoise", "float"),
    # Sampler/scheduler are deliberately NOT here: Forge Neo already switches
    # them per preset natively ({preset}_t2i_sampler / _t2i_scheduler /
    # _i2i_sampler / _i2i_scheduler, applied by main_entry.on_preset_change) —
    # and its handler runs after ours, so a duplicate here loses the race
    # anyway. Configure those on each preset's own Settings page.
]


def _unit_elem_suffix(n):
    """ADetailer's elem_id suffix for unit n (1-based): '', '_2nd', '_3rd', '_4th', ..."""
    if n == 1:
        return ""
    d = {1: "st", 2: "nd", 3: "rd"}
    return "_" + str(n) + ("th" if 11 <= n % 100 <= 13 else d.get(n % 10, "th"))


# One slot per ADetailer unit (however many ad_max_models says exist), on BOTH
# tabs — txt2img and img2img have separate ADetailer component instances, and
# a preset switch should reconfigure the whole app like a separate install.
_AD_UNITS = int(shared.opts.data.get("ad_max_models", 2) or 2)
for _u in range(1, _AD_UNITS + 1):
    _suf = _unit_elem_suffix(_u)
    for _tab in ("txt2img", "img2img"):
        _GEN_TARGETS += [
            (f"script_{_tab}_adetailer_ad_model{_suf}", f"{{p}}_default_ad_model_{_u}", "str"),
            (f"script_{_tab}_adetailer_ad_prompt{_suf}", f"{{p}}_default_ad_prompt_{_u}", "str"),
            (f"script_{_tab}_adetailer_ad_negative_prompt{_suf}", f"{{p}}_default_ad_neg_prompt_{_u}", "str"),
        ]

_captured = {}

# The main prompt boxes: filled on preset SWITCH only. Not on page load (that would
# overwrite whatever ui-config/you put there on every F5), and never snapshotted by
# Defaults -> Apply (an empty box saved as EMPTY, and Lan reads
# {preset}_default_neg_prompt directly) — edit them on the preset's Settings page.
_MAIN_PROMPTS = {"txt2img_prompt", "txt2img_neg_prompt", "img2img_prompt", "img2img_neg_prompt"}


def _apply_preset(preset, targets):
    out = []
    for elem, key_tpl, typ in targets:
        raw = getattr(shared.opts, key_tpl.format(p=preset), "")
        raw = "" if raw is None else str(raw).strip()
        if not raw:
            out.append(gr.skip())
            continue
        if raw == "EMPTY":  # sentinel: actually clear the field
            value = ""
        elif typ == "float":
            try:
                value = float(raw)
            except ValueError:
                out.append(gr.skip())
                continue
        else:
            value = raw
        # Keep the server-side component value in sync too: extensions that
        # read widget .value directly (e.g. Batch ADetailer's unit-defaults
        # snapshot) then see the active preset's values, not stale ones.
        try:
            _captured[elem].value = value
        except Exception:
            pass
        out.append(gr.update(value=value))
    return out[0] if len(out) == 1 else out


def _snapshot_preset(preset, targets, values):
    """Save the given UI values into the given preset's settings. Also syncs the
    server-side component .value so e.g. Batch ADetailer sees them at once.

    The txt2img and img2img instances of a widget share one setting key; the
    value that differs from the stored default wins, so changing either tab
    saves (otherwise the untouched tab's stale value silently overwrites)."""
    winner_by_key = {}
    elems_by_key = {}
    for (elem, key_tpl, typ), val in zip(targets, values):
        if val is None:
            continue
        if typ == "float":
            raw = str(val)
        else:
            raw = str(val).strip() or "EMPTY"
        key = key_tpl.format(p=preset)
        elems_by_key.setdefault(key, []).append(elem)
        if key not in winner_by_key or raw != str(getattr(shared.opts, key, "")):
            winner_by_key[key] = (raw, val)
    changed = False
    for key, (raw, val) in winner_by_key.items():
        for elem in elems_by_key[key]:
            try:
                _captured[elem].value = val
            except Exception:
                pass
        old = str(getattr(shared.opts, key, ""))
        if old != raw:
            print(f"[hide-quicksettings] defaults-save: {key}: {old!r} -> {raw!r}", flush=True)
            shared.opts.set(key, raw)
            changed = True
    if changed:
        shared.opts.save(shared.config_filename)


def _wire_preset_swap(preset_dd):
    """Called from inside the patched checkpoint-manager builder, so we are
    guaranteed to be inside the live gr.Blocks context (the txt2img tab incl.
    the ADetailer accordion is built before the top bar in Forge Neo)."""
    from modules_forge.main_entry import Context

    targets = [t for t in _GEN_TARGETS if t[0] in _captured]
    if not targets:
        print("[hide-quicksettings] no components captured - preset swap not wired", flush=True)
        return
    comps = [_captured[t[0]] for t in targets]
    # the main prompts (not the negatives) get their header swapped, not the whole template: see
    # preset_header.py. They're inputs too, so the swap sees what's in the box
    swapped = [i for i, t in enumerate(targets) if t[0] in ("txt2img_prompt", "img2img_prompt")]

    def _on_apply(preset, *prompts):
        out = _apply_preset(preset, targets)
        out = out if isinstance(out, list) else [out]
        new = str(getattr(shared.opts, f"{preset}_default_prompt", "") or "").strip()
        if new and new != "EMPTY":
            templates = [str(getattr(shared.opts, f"{p}_default_prompt", "") or "") for p in _PresetArch.choices()]
            for i, current in zip(swapped, prompts):
                value = preset_header.swap(current or "", new, templates)
                try:
                    _captured[targets[i][0]].value = value
                except Exception:
                    pass
                out[i] = gr.update(value=value)
        return out[0] if len(out) == 1 else out

    preset_dd.change(_on_apply, inputs=[preset_dd] + [comps[i] for i in swapped], outputs=comps,
                     queue=False, show_progress=False)

    # Also apply on every page load, so ADetailer models and hires settings come
    # back after a restart regardless of ui-config — everything but the prompts.
    rest = [t for t in targets if t[0] not in _MAIN_PROMPTS]
    rest_comps = [_captured[t[0]] for t in rest]
    if rest:
        Context.root_block.load(lambda preset: _apply_preset(preset, rest), inputs=[preset_dd],
                                outputs=rest_comps, queue=False, show_progress=False)

    # Feature 6: Settings -> Defaults -> Apply also saves these fields into the
    # ACTIVE preset's defaults, then refreshes their Settings-page boxes — those
    # hold build-time values, and "Apply settings" would write them back.
    apply_btn = _captured.get("ui_defaults_apply")
    if apply_btn is None:
        print("[hide-quicksettings] Defaults > Apply not found - preset defaults save not wired", flush=True)
        return
    setting_keys = [k for k in (shared.settings_components or {})
                    if any(k == tpl.format(p=name) for name in _PresetArch.choices() for _, tpl, _ in rest)]

    def _on_defaults_apply(*values):
        preset = getattr(shared.opts, "forge_preset", None)
        if preset:
            _snapshot_preset(preset, rest, values)
        return [getattr(shared.opts, k) for k in setting_keys]

    apply_btn.click(_on_defaults_apply, inputs=rest_comps,
                    outputs=[shared.settings_components[k] for k in setting_keys],
                    queue=False, show_progress=False)


def _on_after_component(component, **kwargs):
    elem_id = kwargs.get("elem_id")
    if elem_id == "ui_defaults_apply" or elem_id in {t[0] for t in _GEN_TARGETS}:
        _captured[elem_id] = component


script_callbacks.on_after_component(_on_after_component)


# Apply the patch before UI is built (happens at import time via script loading)
_apply_patch()

def _register_settings():
    for key, info in shared.options_section(
        ("hide_quicksettings", "Hide Quicksettings", "ui"),
        {
            "hide_quicksettings": shared.OptionHTML(
                "Hide quicksetting dropdowns from the top bar to simplify your workspace."
            ),
            "hide_quicksettings_hidden_items": shared.OptionInfo(
                [],
                "Hidden Quicksettings",
                gr.CheckboxGroup,
                lambda: {"choices": list(HIDABLE_QUICKSETTINGS)},
            )
            .info("Select which quicksetting elements to hide from the top bar. Requires UI reload.")
            .needs_reload_ui(),
            "hide_quicksettings_preset_labels": shared.OptionInfo(
                "",
                "Preset display labels",
            )
            .info("Rename entries of the UI Preset dropdown, format: value:label, value:label (e.g. sd:anima, xl:illustrious). Display only — configs still use the real preset names. Requires UI reload.")
            .needs_reload_ui(),
            "hide_quicksettings_hidden_presets": shared.OptionInfo(
                [],
                "Hidden presets",
                gr.CheckboxGroup,
                lambda: {"choices": _PresetArch.choices()},
            )
            .info("Remove presets you never use from the UI Preset dropdown. The currently active preset always stays visible. Requires UI reload.")
            .needs_reload_ui(),
        },
    ).items():
        shared.opts.add_option(key, info)

    # Per-preset generation defaults, registered on each preset's own settings page.
    # ADetailer fields are generated for every unit slot (ad_max_models).
    for _name in _PresetArch.choices():
        _fields = {
            f"{_name}_default_prompt": shared.OptionInfo(
                "", "Default prompt", gr.Textbox, {"lines": 6}
            ).info("Filled into txt2img prompt when switching to this preset. Leave empty to keep the current prompt."),
            f"{_name}_default_neg_prompt": shared.OptionInfo(
                "", "Default negative prompt", gr.Textbox, {"lines": 3}
            ).info("Filled into txt2img negative prompt when switching to this preset. Leave empty to keep the current one."),
            f"{_name}_default_hr_upscaler": shared.OptionInfo(
                "", "Default hires upscaler"
            ).info("Hires-fix upscaler name for this preset (e.g. 4xUltrasharp_4xUltrasharpV10). Empty = leave alone."),
            f"{_name}_default_hr_denoise": shared.OptionInfo(
                "", "Default hires denoising strength"
            ).info("e.g. 0.3 — empty = leave alone."),
            f"{_name}_default_hr_scale": shared.OptionInfo(
                "", "Default hires upscale by"
            ).info("e.g. 1.25 — empty = leave alone."),
            f"{_name}_default_i2i_denoise": shared.OptionInfo(
                "", "Default img2img denoising strength"
            ).info("e.g. 0.5 — empty = leave alone."),
        }
        for _u in range(1, _AD_UNITS + 1):
            _fields[f"{_name}_default_ad_model_{_u}"] = shared.OptionInfo(
                "", f"Default ADetailer model (unit {_u})"
            ).info("Exact model filename, e.g. face_yolov9c.pt. Empty = leave alone.")
            _fields[f"{_name}_default_ad_prompt_{_u}"] = shared.OptionInfo(
                "", f"Default ADetailer prompt (unit {_u})", gr.Textbox, {"lines": 2}
            ).info("Empty = leave alone; the word EMPTY = clear the field (ADetailer then uses the main prompt).")
            _fields[f"{_name}_default_ad_neg_prompt_{_u}"] = shared.OptionInfo(
                "", f"Default ADetailer negative prompt (unit {_u})", gr.Textbox, {"lines": 2}
            ).info("Empty = leave alone; EMPTY = clear.")
        for key, info in shared.options_section((f"ui_{_name}", _name.upper(), "presets"), _fields).items():
            shared.opts.add_option(key, info)


script_callbacks.on_ui_settings(_register_settings)

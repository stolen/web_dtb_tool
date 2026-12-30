"""Rocknix compatibility overlay (``mipi-panel.dtbo``) generation.

Ported from the sibling ``overlay_server/rocknix_dtbo.py`` and rebased onto the
external ``fdt`` parser (the pyFDT fork).  The overlay is assembled on pyFDT's
explicit overlay model (:class:`fdt.Overlay`, :class:`fdt.Fragment`, and
``fdt.Ref`` reference cells) and finalized into the ``fragment@N`` /
``__symbols__`` / ``__fixups__`` / ``__local_fixups__`` form at serialization,
rather than as a raw node tree built by hand.  The legacy flag vocabulary
(``DR*``, ``HPi``, ``SRs``, ``LSi``, ``RSi``, ``JPmm``, ``JPk36``, ``Dno``) is
preserved; feature toggles guard the fragment groups on top of it.

Two intentional deviations from the legacy generator: its unconditional early
return for ``odroidgo3``-compatible trees is limited to a display-only feature
set, so enabling gamepad/sound/keys on such a tree still emits those fragments;
and an internally referenced label (volume keys) now yields the canonical
``__symbols__`` metadata the legacy generator omitted.
"""

import logging
import math
import os

import yaml

from . import config
from .fdt_compat import fdt

_log = logging.getLogger("dtbid.overlay")

FEATURES = ("display", "gamepad", "sound", "keys")
ALL_FEATURES = frozenset(FEATURES)

# Frequency features carry values measured on one board, so they are offered only
# to the families listed under ``optional`` in ``overlay_defaults.yaml`` and are
# never part of a default set.
OPTIONAL_FEATURES = ("gpu", "cpu")
FEATURE_LABELS = {
    "gpu": "GPU 400/480/520 MHz",
    "cpu": "CPU 600/816/1200 MHz",
}

NPLL_HZ = 1040000000
VDD_LOGIC_MIN_UV = 1000000
GPU_OPPS = ((400000000, 1050000), (480000000, 1125000), (520000000, 1175000))
CPU_OPPS = ((600000000, 950000), (816000000, 1050000), (1200000000, 1300000))
CPU_MAX_UV = 1350000

FLAGS = frozenset(
    {
        "Dno",
        "DR90",
        "DR180",
        "DR270",
        "HPi",
        "SRs",
        "LSi",
        "RSi",
        "LSxi",
        "LSyi",
        "RSxi",
        "RSyi",
        "JPmm",
        "JPk36",
    }
)

# User-facing symptoms mapped to the feature that addresses them.  A symptom
# either carries a single tuning `flag`, or a list of `options` when several
# fixes are possible (the chosen option supplies the flag).
SYMPTOMS = (
    {
        "id": "rotation",
        "label": "Image is rotated or flipped",
        "feature": "display",
        "flag": None,
        "options": [
            {"label": "90 degrees", "flag": "DR90"},
            {"label": "180 degrees", "flag": "DR180"},
            {"label": "270 degrees", "flag": "DR270"},
        ],
    },
    {"id": "blank", "label": "Screen stays black or shows nothing", "feature": "display", "flag": None, "options": []},
    {"id": "hp_detect", "label": "Speaker works only when headphones are plugged", "feature": "sound", "flag": "HPi", "options": []},
    {"id": "no_speaker", "label": "Headphones work but the speaker does not", "feature": "sound", "flag": "SRs", "options": []},
    {
        "id": "joysticks",
        "label": "Joysticks are completely broken",
        "feature": "gamepad",
        "flag": None,
        "options": [
            {"label": "Single joystick", "flag": "JPmm"},
            {"label": "K36 joysticks", "flag": "JPk36"},
        ],
    },
    {
        "id": "axis_inverted",
        "label": "Some joystick axis inverted",
        "feature": "gamepad",
        "flag": None,
        "multiple": True,
        "options": [
            {"label": "Left Horizontal", "flag": "LSxi"},
            {"label": "Left Vertical", "flag": "LSyi"},
            {"label": "Right Horizontal", "flag": "RSxi"},
            {"label": "Right Vertical", "flag": "RSyi"},
        ],
    },
    {"id": "volume_keys", "label": "Volume keys do not work", "feature": "keys", "flag": None, "options": []},
)


def normalize_features(features):
    """Return the requested feature set, rejecting empty or unknown requests."""
    requested = frozenset(features or ())
    if not requested:
        raise ValueError("at least one feature must be enabled")
    unknown = requested - ALL_FEATURES - frozenset(OPTIONAL_FEATURES)
    if unknown:
        raise ValueError("unknown features: " + ", ".join(sorted(unknown)))
    return requested


def default_features(family_id, path=None):
    """Feature set a family starts with, from ``overlay_defaults.yaml``."""
    document = _load_defaults(path)
    default = list(document.get("default") or ["display"])
    overrides = document.get("families") or {}
    return normalize_features(overrides.get(family_id, default))


def offered_features(family_id, path=None):
    """Features selectable for a family: the common ones plus its optional ones."""
    optional = (_load_defaults(path).get("optional") or {}).get(family_id) or []
    return FEATURES + tuple(name for name in OPTIONAL_FEATURES if name in optional)


def _load_defaults(path=None):
    path = path or config.OVERLAY_DEFAULTS_FILE
    try:
        with open(path, encoding="utf-8") as handle:
            document = yaml.safe_load(handle) or {}
    except FileNotFoundError:
        return {"default": ["display"], "families": {}}
    return document


def prop_default(panel, prop, default):
    try:
        return panel.get_property(prop).value
    except AttributeError:
        return default


def absfrac(x):
    return abs(x - round(x))


def panel_to_desc(panel, flags, name=None, comment=False, diagonal=None):
    g_name = name + " " if name else ""
    acc = []

    delays = [
        prop_default(panel, "prepare-delay-ms", 50),
        prop_default(panel, "reset-delay-ms", 50),
        prop_default(panel, "init-delay-ms", 50),
        prop_default(panel, "enable-delay-ms", 50),
        20,
    ]
    delays_str = ",".join(map(str, delays))

    fmtprop = panel.get_property("dsi,format")
    fmt = ["rgb888", "rgb666", "rgb666_packed", "rgb565"][fmtprop.value] if fmtprop else "rgb888"
    lanes = panel.get_property("dsi,lanes").value
    flags_bits = panel.get_property("dsi,flags").value
    flags_bits |= 0x0400

    timings = panel.get_subnode("display-timings")
    native = None if "Dno" in flags else timings.get_property("native-mode").value

    modes = {}
    orig_def_fps = None
    for mode_node in timings.nodes:
        clock = round(mode_node.get_property("clock-frequency").value / 1000)
        hor = [
            mode_node.get_property("hactive").value,
            mode_node.get_property("hfront-porch").value,
            mode_node.get_property("hsync-len").value,
            mode_node.get_property("hback-porch").value,
        ]
        ver = [
            mode_node.get_property("vactive").value,
            mode_node.get_property("vfront-porch").value,
            mode_node.get_property("vsync-len").value,
            mode_node.get_property("vback-porch").value,
        ]

        mode = {"clock": clock, "hor": hor, "ver": ver}
        if mode_node.get_property("phandle").value == native:
            mode["default"] = True

        htotal = sum(hor)
        vtotal = sum(ver)
        fps = clock * 1000 / (htotal * vtotal)

        if fps not in modes:
            modes[fps] = mode
        if mode_node.get_property("phandle").value == native:
            modes[fps]["default"] = True
            orig_def_fps = fps

    try:
        w = panel.get_property("width-mm").value
        h = panel.get_property("height-mm").value
    except AttributeError:
        diag_mm = (diagonal * 25.4) if diagonal else (3.5 * 2.54)
        randmode = list(modes.values())[0]
        hactive = randmode["hor"][0]
        vactive = randmode["ver"][0]
        pxdiag = math.sqrt(hactive * hactive + vactive * vactive)
        w = round(diag_mm * hactive / pxdiag)
        h = round(diag_mm * vactive / pxdiag)

    acc += [f"G {g_name}size={w},{h} delays={delays_str} format={fmt} lanes={lanes} flags=0x{flags_bits:x}", ""]

    def_fps = 60
    if orig_def_fps:
        def_fps = orig_def_fps
    common_fpss = [50 / 1.001, 50, 50.0070, 57.5, 59.7275, 60 / 1.001, 60, 60.0988, 75.47, 90, 120]
    common_fpss = [fps for fps in common_fpss if fps != orig_def_fps]
    for targetfps in [orig_def_fps] + common_fpss:
        if not targetfps:
            continue
        warn = ""
        greaterfps = [fps for fps in modes if fps >= targetfps]
        if greaterfps == []:
            basefps = max(modes)
            basemode = modes[basefps]
            clock = None
        else:
            basefps = min(greaterfps)
            basemode = modes[basefps]
            clock = basemode["clock"]
        hor = basemode["hor"].copy()
        ver = basemode["ver"].copy()
        htotal = sum(hor)
        vtotal = sum(ver)
        perfectclock = targetfps * htotal * vtotal / 1000
        if not clock:
            warn = "(CAN FAIL) "
            clock = math.ceil(perfectclock / 10) * 10
        elif clock > 1.25 * perfectclock:
            clock = math.ceil(perfectclock / 10) * 10

        maxvtotal = round(vtotal * 1.25)
        options = [
            (absfrac(c * 1000 / targetfps / vt), c, vt)
            for vt in range(vtotal, maxvtotal + 1)
            for c in range(clock, round(1.25 * perfectclock), 10)
            if ((c * 1000 / targetfps / vt) >= htotal) and ((c * 1000 / targetfps / vt) < htotal * 1.05)
        ]
        if options == []:
            acc += [f"# failed to find mode for fps={targetfps:.6f} c={clock} h={htotal} v={vtotal}"]
            continue
        (mindev, newclock, newvtotal) = min(options)
        newhtotal = round(newclock * 1000 / targetfps / newvtotal)
        addhtotal = newhtotal - htotal
        addvtotal = newvtotal - vtotal
        expectedfps = newclock * 1000 / newvtotal / newhtotal
        hor[2] += addhtotal
        ver[2] += addvtotal
        hor_str = ",".join(map(str, hor))
        ver_str = ",".join(map(str, ver))
        maybe_default = " default=1" if targetfps == def_fps else ""
        maybe_comment = f" # {warn}fps={expectedfps:.6f} (target={targetfps:.6f})" if comment else ""
        acc += [f"M clock={newclock} horizontal={hor_str} vertical={ver_str}{maybe_default}{maybe_comment}"]

    acc += [""]

    iseq0 = panel.get_property("panel-init-sequence")
    if (hasattr(iseq0, "value")) and (isinstance(iseq0.value, int)):
        iseq = b"".join(map(lambda w: w.to_bytes(4, "big"), list(iseq0)))
    else:
        iseq = bytearray(iseq0)

    while iseq:
        cmd = iseq[0]
        wait = iseq[1]
        datalen = iseq[2]
        iseq = iseq[3:]

        data = iseq[0:datalen]
        iseq = iseq[datalen:]

        maybe_wait = f" wait={wait}" if (wait) else ""
        maybe_comment = f" # orig_cmd=0x{cmd:x}" if comment else ""
        acc += [f"I seq={data.hex()}{maybe_wait}{maybe_comment}"]

    return acc


def node_by_phandle(dt, phandle):
    nodes = [p.parent for p in dt.search("phandle", fdt.ItemType.PROP_WORDS) if p.value == phandle]
    return nodes[0]


def resolve_phandle(dt, phandle):
    p = node_by_phandle(dt, phandle)
    return os.path.join(p.path, p.name)


def _add_fragment(model, target):
    """Append a fragment for ``target`` (a ``/`` path or ``&label``) and return its body."""
    index = len(model.fragments)
    if target.startswith("&"):
        fragment = fdt.Fragment(target=fdt.Ref(label=target[1:]), index=index)
    else:
        fragment = fdt.Fragment(target_path=target, index=index)
    model.fragments.append(fragment)
    return fragment.body


def _set(body, path, name, value):
    """Set a property at a body-relative ``path`` (creating missing nodes)."""
    node = body.get_node(path, create=True) if path else body
    node.set_property(name, value)


def _serialize(model):
    tree = fdt.FDT()
    tree.header.version = 17
    tree.overlay = model
    fdt.finalize(tree)
    return tree.to_dtb()


def add_gpio_vol_keys(dt, body):
    symbols = dt.get_node("__symbols__")

    keydata = dt.get_node("/play_joystick").get_property("key-gpios").data
    pindata = dt.get_node("/pinctrl/buttons/gpio-key-pin").get_property("rockchip,pins").data
    vol_up = keydata[14 * 3 : 15 * 3]
    vol_up_pin = pindata[14 * 4 : 15 * 4]
    vol_dn = keydata[15 * 3 : 16 * 3]
    vol_dn_pin = pindata[15 * 4 : 16 * 4]

    gpio_path = resolve_phandle(dt, vol_up[0])
    gpio_sym = [p.name for p in symbols.props if p.value == gpio_path][0]

    pins_path = "pinctrl/btns/btn-pins-vol-overlay"
    keys_path = "gpio-keys-overlay"

    pins_node = body.get_node(pins_path, create=True)
    pins_node.set_property(
        "rockchip,pins",
        vol_up_pin[0:3] + [fdt.Ref(label="pcfg_pull_up")] + vol_dn_pin[0:3] + [fdt.Ref(label="pcfg_pull_up")],
    )
    pins_node.set_label("overlay_btns")

    _set(body, keys_path, "compatible", "gpio-keys")
    _set(body, keys_path, "autorepeat", None)
    _set(body, keys_path, "pinctrl-0", [fdt.Ref(label="overlay_btns")])
    _set(body, keys_path, "pinctrl-names", "default")

    _set(body, keys_path + "/button-vol-up", "gpios", [fdt.Ref(label=gpio_sym), vol_up[1], vol_up[2]])
    _set(body, keys_path + "/button-vol-up", "label", "VOLUMEUP")
    _set(body, keys_path + "/button-vol-up", "linux,code", 0x73)

    _set(body, keys_path + "/button-vol-down", "gpios", [fdt.Ref(label=gpio_sym), vol_dn[1], vol_dn[2]])
    _set(body, keys_path + "/button-vol-down", "label", "VOLUMEDOWN")
    _set(body, keys_path + "/button-vol-down", "linux,code", 0x72)


def switch_joypad_to_mymini(body):
    body.set_property("compatible", "rocknix-joypad")
    body.set_property("io-channel-names", ["key-RY", "key-RX", "key-LY", "key-LX"])
    body.set_property(
        "io-channels",
        [fdt.Ref(label="saradc"), 3, fdt.Ref(label="saradc"), 3, fdt.Ref(label="saradc"), 2, fdt.Ref(label="saradc"), 1],
    )
    body.set_property("button-adc-scale", 2)
    body.set_property("button-adc-deadzone", 216)
    body.set_property("button-adc-fuzz", 54)
    body.set_property("button-adc-flat", 54)
    body.set_property("abs_x-p-tuning", 180)
    body.set_property("abs_x-n-tuning", 180)
    body.set_property("abs_y-p-tuning", 180)
    body.set_property("abs_y-n-tuning", 180)
    body.set_property("abs_rx-p-tuning", 0)
    body.set_property("abs_rx-n-tuning", 0)
    body.set_property("abs_ry-p-tuning", 0)
    body.set_property("abs_ry-n-tuning", 0)
    body.set_property("poll-interval", 10)


def _build_display(dt, model, symbols, panel, flags):
    body = _add_fragment(model, "/")

    dsipath = symbols.get_property("dsi").value
    panelpath = dsipath + "/panel@0"

    pdesc = [line for line in panel_to_desc(panel, flags) if line != ""]
    _set(body, panelpath, "compatible", "rocknix,generic-dsi")
    _set(body, panelpath, "panel_description", pdesc)
    if "DR90" in flags:
        _set(body, panelpath, "rotation", 90)
    elif "DR180" in flags:
        _set(body, panelpath, "rotation", 180)
    elif "DR270" in flags:
        _set(body, panelpath, "rotation", 270)

    compat = dt.get_node("/").get_property("compatible").data[0]
    return body, panelpath, compat


def _build_panel_gpios(dt, model, symbols, panel, body, panelpath):
    panel_rst_gpio = panel.get_property("reset-gpios").data
    gpio_sym = [p.name for p in symbols.props if p.value == resolve_phandle(dt, panel_rst_gpio[0])][0]
    gpio_num = int(gpio_sym[4:])

    pins_path = "pinctrl/gpio-lcd/lcd-rst"
    _set(body, panelpath, "reset-gpios", [fdt.Ref(label=gpio_sym), panel_rst_gpio[1], panel_rst_gpio[2]])
    _set(body, pins_path, "rockchip,pins", [gpio_num, panel_rst_gpio[1], 0, fdt.Ref(label="pcfg_pull_none")])
    try:
        panel_ps = dt.get_node(resolve_phandle(dt, panel.get_property("power-supply").value))
        panel_ps_gpio = panel_ps.get_property("gpio").data
        gpio_sym = [p.name for p in symbols.props if p.value == resolve_phandle(dt, panel_ps_gpio[0])][0]
        gpio_num = int(gpio_sym[4:])
        panel_reg_path = "vcc18-lcd0"
        _set(body, panel_reg_path, "gpio", [fdt.Ref(label=gpio_sym), panel_ps_gpio[1], panel_ps_gpio[2]])
        panel_ps_pin_path = "pinctrl/vcc18-lcd/vcc18-lcd-n"
        _set(body, panel_ps_pin_path, "rockchip,pins", [gpio_num, panel_ps_gpio[1], 0, fdt.Ref(label="pcfg_pull_none")])
    except (AttributeError, IndexError, ValueError):
        pass
    try:
        panel_en_gpio = panel.get_property("enable-gpios").data
        gpio_sym = [p.name for p in symbols.props if p.value == resolve_phandle(dt, panel_en_gpio[0])][0]
        _set(body, panelpath, "enable-gpios", [fdt.Ref(label=gpio_sym), panel_en_gpio[1], panel_en_gpio[2]])
    except (AttributeError, IndexError, ValueError):
        pass


def _build_keys(dt, model):
    need_adckeys_disable = False
    if not dt.exist_node("/adc-keys"):
        need_adckeys_disable = True
    else:
        adckeys_status = dt.get_node("/adc-keys").get_property("status")
        if (adckeys_status) and (adckeys_status.value == "disabled"):
            need_adckeys_disable = True
    if need_adckeys_disable:
        body = _add_fragment(model, "/")
        _set(body, "adc-keys", "dtbo_comment", "deliberately-disabled-adc-keys")
        _set(body, "adc-keys", "status", "disabled")
        if dt.exist_node("/play_joystick"):
            add_gpio_vol_keys(dt, body)
    else:
        body = _add_fragment(model, "/")
        _set(body, "adc-keys", "status", "okay")
    return need_adckeys_disable


def _build_gamepad(model, flags, need_adckeys_disable):
    body = _add_fragment(model, "&joypad")
    if "JPk36" in flags:
        pass
    elif ("JPmm" in flags) or (need_adckeys_disable):
        switch_joypad_to_mymini(body)

    left_x = "LSi" in flags or "LSxi" in flags
    left_y = "LSi" in flags or "LSyi" in flags
    if (not left_x) ^ need_adckeys_disable:
        body.set_property("invert-absx", 1)
    if (not left_y) ^ need_adckeys_disable:
        body.set_property("invert-absy", 1)

    if "RSi" in flags or "RSxi" in flags:
        body.set_property("invert-absrx", 1)
    if "RSi" in flags or "RSyi" in flags:
        body.set_property("invert-absry", 1)


def _build_sound(dt, model, symbols, flags):
    try:
        snd = dt.get_node("/rk817-sound")
        hpdet = snd.get_property("hp-det-gpio").data
        hp_det = dt.get_node("/pinctrl/headphone/hp-det")
        hp_det_pins = hp_det.get_property("rockchip,pins")
        hp_det_pull_node = node_by_phandle(dt, hp_det_pins[3])
        hpdet_gpio_path = resolve_phandle(dt, hpdet[0])
        gpiosyms = [p.name for p in symbols.props if p.value == hpdet_gpio_path]
        gpio_sym = gpiosyms[0]

        body = _add_fragment(model, "/")

        force_simple_audio_routing = "SRs" in flags
        amp_gpio = None
        if not force_simple_audio_routing:
            if snd.exist_property("spk-con-gpio"):
                amp_gpio = snd.get_property("spk-con-gpio").data
            elif snd.exist_property("rockchip,codec"):
                snd_codec_ph = snd.get_property("rockchip,codec").value
                snd_codec_path = resolve_phandle(dt, snd_codec_ph)
                snd_codec = dt.get_node(snd_codec_path)
                if snd_codec.exist_property("spk-ctl-gpios"):
                    amp_gpio = snd_codec.get_property("spk-ctl-gpios").data

        if amp_gpio:
            rk817_path = "rk817-sound-amplified"
            amp_gpio_sym = [p.name for p in symbols.props if p.value == resolve_phandle(dt, amp_gpio[0])][0]
            gpio_num = int(amp_gpio_sym[4:])

            amp_path = "audio-amplifier"
            _set(body, amp_path, "enable-gpios", [fdt.Ref(label=amp_gpio_sym), amp_gpio[1], amp_gpio[2]])

            amp_pc_path = "pinctrl/speaker/spk-amp-enable-h"
            _set(body, amp_pc_path, "rockchip,pins", [gpio_num, amp_gpio[1], 0, fdt.Ref(label="pcfg_pull_none")])
        else:
            rk817_path = "rk817-sound-simple"

        _set(body, rk817_path, "status", "okay")
        if "HPi" in flags:
            hpdet[2] = 1 if hpdet[2] == 0 else 0
        _set(body, rk817_path, "simple-audio-card,hp-det-gpio", [fdt.Ref(label=gpio_sym), hpdet[1], hpdet[2]])
        pins_path = "pinctrl/headphone/hp-det"
        pull = "pcfg_pull_down" if hp_det_pull_node.exist_property("bias-pull-down") else "pcfg_pull_up"
        _set(body, pins_path, "rockchip,pins", hp_det_pins[0:3] + [fdt.Ref(label=pull)])
    except Exception as exc:
        _log.info("sound fragment skipped: %s", exc)


def _build_gpu(model):
    """Replace the single 560 MHz GPU step of the EE clone with three real ones."""
    body = _add_fragment(model, "&cru")
    # The property has to be replaced whole; only the first rate (NPLL) differs.
    body.set_property(
        "assigned-clock-rates",
        [NPLL_HZ, 200000000, 200000000, 150000000, 150000000, 100000000, 200000000],
    )

    body = _add_fragment(model, "&gpu_opp_table")
    _set(body, "opp-560000000", "status", "disabled")
    for hz, microvolt in GPU_OPPS:
        _set(body, f"opp-{hz}", "opp-hz", [0, hz])
        _set(body, f"opp-{hz}", "opp-microvolt", microvolt)

    body = _add_fragment(model, "&vdd_logic")
    body.set_property("regulator-min-microvolt", VDD_LOGIC_MIN_UV)


def _build_cpu(model):
    """Add the low CPU steps that the Rocknix device tree leaves out."""
    body = _add_fragment(model, "&cpu0_opp_table")
    for hz, microvolt in CPU_OPPS:
        _set(body, f"opp-{hz}", "opp-hz", [0, hz])
        _set(body, f"opp-{hz}", "opp-microvolt", [microvolt, microvolt, CPU_MAX_UV])
        _set(body, f"opp-{hz}", "clock-latency-ns", 40000)
    _set(body, f"opp-{CPU_OPPS[0][0]}", "opp-suspend", None)


def make_dtbo(dtb_data, flags=(), features=ALL_FEATURES):
    """Build a Rocknix ``.dtbo`` overlay from a stock DTB.

    ``flags`` is the legacy tuning vocabulary; ``features`` selects which
    fragment groups to emit and must be non-empty.
    """
    flags = list(flags)
    features = normalize_features(features)

    dt = fdt.parse_dtb(dtb_data)
    symbols = dt.get_node("__symbols__")
    model = fdt.Overlay()

    if "display" in features:
        panel = dt.get_node(symbols.get_property("dsi").value + "/panel@0")
        body, panelpath, compat = _build_display(dt, model, symbols, panel, flags)
        if "odroidgo3" in compat and features <= {"display"}:
            return _serialize(model)
        _build_panel_gpios(dt, model, symbols, panel, body, panelpath)

    need_adckeys_disable = False
    if "keys" in features:
        need_adckeys_disable = _build_keys(dt, model)

    if "gamepad" in features:
        _build_gamepad(model, flags, need_adckeys_disable)

    if "sound" in features:
        _build_sound(dt, model, symbols, flags)

    if "gpu" in features:
        _build_gpu(model)

    if "cpu" in features:
        _build_cpu(model)

    return _serialize(model)


__all__ = [
    "ALL_FEATURES",
    "FEATURES",
    "FEATURE_LABELS",
    "FLAGS",
    "OPTIONAL_FEATURES",
    "SYMPTOMS",
    "default_features",
    "make_dtbo",
    "normalize_features",
    "offered_features",
]

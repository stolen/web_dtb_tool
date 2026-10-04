"""Extract a normalized, comparable hardware fingerprint from a DTB.

The fingerprint captures the features that actually discriminate RK3326
handhelds (panel, joypad topology, audio, keys, memory, wireless) and keeps the
root identity strings only for display.  Absent features are represented
explicitly with ``present: false`` (or ``null``) so "not present" is never
confused with "not extracted"; extraction failures are recorded in ``errors``.
"""

import hashlib
import os
import re

from .fdt_compat import ItemType, load_dtb_bytes


class InvalidDtb(ValueError):
    """Raised when input cannot be parsed as a device tree blob."""


def _nodes(dt):
    stack = [dt.get_node("/")]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(list(getattr(node, "nodes", []) or []))


def _prop(node, name):
    if node is None:
        return None
    try:
        return node.get_property(name)
    except Exception:
        return None


def _data(node, name):
    prop = _prop(node, name)
    if prop is None:
        return None
    return getattr(prop, "data", None)


def _strs(node, name):
    data = _data(node, name)
    if data is None:
        return []
    if isinstance(data, (list, tuple)):
        return [str(x) for x in data if x is not None and str(x) != ""]
    return [str(data)]


def _first_str(node, name):
    values = _strs(node, name)
    return values[0] if values else None


def _first_int(data):
    if isinstance(data, (list, tuple)) and data:
        try:
            return int(data[0])
        except (TypeError, ValueError):
            return None
    if isinstance(data, int):
        return data
    return None


def _symbol_maps(dt):
    """Return (path->symbol name, phandle->path)."""
    sym = None
    try:
        sym = dt.get_node("__symbols__")
    except Exception:
        sym = None
    path_to_sym = {}
    if sym is not None:
        for prop in getattr(sym, "props", []) or []:
            value = getattr(prop, "value", None)
            if isinstance(value, str):
                path_to_sym[value] = prop.name
    ph_to_path = {}
    try:
        for prop in dt.search("phandle", ItemType.PROP_WORDS):
            parent = getattr(prop, "parent", None)
            if parent is None:
                continue
            try:
                ph_to_path[int(prop.value)] = os.path.join(parent.path, parent.name)
            except (TypeError, ValueError):
                continue
    except Exception:
        pass
    return path_to_sym, ph_to_path


def _gpio(data, maps):
    if not isinstance(data, (list, tuple)) or len(data) < 2:
        return None
    path_to_sym, ph_to_path = maps
    try:
        phandle = int(data[0])
    except (TypeError, ValueError):
        return None
    path = ph_to_path.get(phandle)
    controller = path_to_sym.get(path) if path else None
    if controller is None:
        controller = f"phandle:0x{phandle:x}"
    flags = int(data[2]) if len(data) > 2 else 0
    return {
        "controller": controller,
        "pin": int(data[1]),
        "polarity": "active-low" if (flags & 1) else "active-high",
    }


def _find_joypad_node(dt):
    candidates = []
    for node in _nodes(dt):
        compat = ",".join(_strs(node, "compatible")).lower()
        name = (node.name or "").lower()
        if "joypad" in compat or "joypad" in name or name == "play_joystick":
            candidates.append(node)
    if not candidates:
        return None
    for node in candidates:
        if (node.name or "").lower() in ("joypad", "play_joystick"):
            return node
    for node in candidates:
        if "joypad" in ",".join(_strs(node, "compatible")).lower():
            return node
    return candidates[0]


_GENERIC_PANEL_COMPAT = {"simple-panel-dsi", "panel-simple", "rocknix,generic-dsi", "simple-panel"}


def _panel_controller(compatible):
    """Pick the most specific panel controller from a compatible list."""
    for entry in compatible:
        if entry not in _GENERIC_PANEL_COMPAT:
            return entry
    return compatible[0] if compatible else None


_JOYPAD_FAMILIES = (
    ("singleadc", ("singleadc", "odroidgo3")),
    ("odroidgo2", ("odroidgo2",)),
    ("xu10", ("xu10",)),
    ("legacy-rocknix", ("rocknix-joypad",)),
    ("play-joystick", ("play_joystick", "play-joystick")),
)


def _joypad_family(driver):
    """Normalize vendor and mainline joypad driver names into families."""
    text = (driver or "").lower()
    for family, needles in _JOYPAD_FAMILIES:
        if any(needle in text for needle in needles):
            return family
    return text or None


def _panel(dt, maps):
    dsi_path = None
    try:
        sym = dt.get_node("__symbols__")
        if sym is not None and sym.get_property("dsi") is not None:
            dsi_path = sym.get_property("dsi").value
    except Exception:
        dsi_path = None

    panel = None
    if isinstance(dsi_path, str):
        try:
            panel = dt.get_node(dsi_path + "/panel@0")
        except Exception:
            panel = None
    if panel is None:
        for node in _nodes(dt):
            if (node.name or "").startswith("panel@"):
                panel = node
                break
    if panel is None:
        return {"present": False}

    compatible = _strs(panel, "compatible")
    result = {
        "present": True,
        "controller": _panel_controller(compatible),
        "compatible": compatible,
        "reset": _gpio(_data(panel, "reset-gpios"), maps),
        "enable": _gpio(_data(panel, "enable-gpios"), maps),
        "lanes": _first_int(_data(panel, "dsi,lanes")),
        "format": _first_int(_data(panel, "dsi,format")),
        "flags": _first_int(_data(panel, "dsi,flags")),
    }

    # Power supply is a phandle to a regulator node carrying a 'gpio'.
    power = _data(panel, "power-supply")
    if isinstance(power, (list, tuple)) and power:
        _, ph_to_path = maps
        reg_path = ph_to_path.get(int(power[0])) if power else None
        if reg_path:
            try:
                reg = dt.get_node(reg_path)
                result["power_supply"] = _gpio(_data(reg, "gpio"), maps)
            except Exception:
                result["power_supply"] = None
        else:
            result["power_supply"] = None
    else:
        result["power_supply"] = None

    init = _data(panel, "panel-init-sequence")
    if isinstance(init, (bytes, bytearray)) and len(init) > 0:
        result["init_seq"] = {
            "present": True,
            "hash": hashlib.md5(bytes(init)).hexdigest()[:12],
            "length": len(init),
        }
    else:
        result["init_seq"] = {"present": False, "hash": None, "length": 0}

    timings = None
    try:
        sub = panel.get_subnode("display-timings")
        if sub is not None and list(getattr(sub, "nodes", []) or []):
            child = list(sub.nodes)[0]
            timings = {
                "clock_frequency": _first_int(_data(child, "clock-frequency")),
                "hactive": _first_int(_data(child, "hactive")),
                "vactive": _first_int(_data(child, "vactive")),
            }
    except Exception:
        timings = None
    result["timings"] = timings
    return result


def _joypad(dt):
    node = _find_joypad_node(dt)
    if node is None:
        return {"present": False}
    compatible = _strs(node, "compatible")
    io_channels = _data(node, "io-channels")
    driver = compatible[0] if compatible else None
    return {
        "present": True,
        "node": node.name,
        "driver": driver,
        "family": _joypad_family(driver),
        "compatible": compatible,
        "amux_count": _first_int(_data(node, "amux-count")),
        "adc_channels": (len(io_channels) // 2) if isinstance(io_channels, (list, tuple)) else None,
        "invert_absx": _prop(node, "invert-absx") is not None,
        "invert_absy": _prop(node, "invert-absy") is not None,
    }


def _keys(dt):
    adc = None
    try:
        adc = dt.get_node("adc-keys")
    except Exception:
        adc = None
    gpio_vol = False
    for node in _nodes(dt):
        name = (node.name or "").lower()
        if name in ("gpio-keys-vol", "gpio-keys-volume") or name.startswith("gpio-keys") and "vol" in name:
            gpio_vol = True
    status = _first_str(adc, "status") if adc is not None else None
    return {
        "present": bool(adc is not None or gpio_vol),
        "adc_keys": adc is not None,
        "adc_keys_status": status,
        "gpio_keys_vol": gpio_vol,
    }


def _audio(dt):
    codec = None
    amp_gpio = None
    hp_gpio = None
    for node in _nodes(dt):
        compatible = _strs(node, "compatible")
        joined = ",".join(compatible).lower()
        if codec is None and ("codec" in joined or "rk817" in joined or "rk816" in joined):
            codec = compatible[0] if compatible else node.name
        for amp_prop in ("rockchip,spk-ctl-gpios", "spk-ctl-gpios"):
            prop = _prop(node, amp_prop)
            if prop is not None and amp_gpio is None:
                amp_gpio = getattr(prop, "data", None)
        hp = _prop(node, "simple-audio-card,hp-det-gpios")
        if hp is not None and hp_gpio is None:
            hp_gpio = getattr(hp, "data", None)
    hp_polarity = None
    if isinstance(hp_gpio, (list, tuple)) and len(hp_gpio) > 2:
        hp_polarity = "active-low" if (int(hp_gpio[2]) & 1) else "active-high"
    amp_present = amp_gpio is not None
    return {
        "present": bool(codec or amp_present or hp_gpio is not None),
        "codec": codec,
        "amp": {"present": amp_present, "gpio": list(amp_gpio) if amp_gpio is not None else None},
        "hp_det": {"present": hp_gpio is not None, "polarity": hp_polarity},
    }


_WIRELESS_HINTS = ("wifi", "wlan", "wireless", "realtek", "rtl8", "rtl88", "bcm", "brcm", "aic", "sdiowifi", "esp")


def _wireless(dt):
    for node in _nodes(dt):
        compatible = _strs(node, "compatible")
        if not compatible:
            continue
        joined = ",".join(compatible).lower()
        name = (node.name or "").lower()
        if any(hint in joined for hint in _WIRELESS_HINTS) or "wireless" in name or "wlan" in name or "wifi" in name:
            chip = _first_str(node, "wifi_chip_type") or compatible[0]
            return {"present": True, "chip": chip, "compatible": compatible}
    return {"present": False, "chip": None, "compatible": []}


def _memory(dt):
    node = None
    for candidate in _nodes(dt):
        name = (candidate.name or "").lower()
        if name == "memory" or name.startswith("memory@"):
            node = candidate
            break
    if node is None:
        return {"present": False, "size_bytes": None}
    data = _data(node, "reg")
    size = None
    if isinstance(data, (list, tuple)):
        values = list(data)
        if len(values) >= 4:
            size = (int(values[2]) << 32) | int(values[3])
        elif len(values) == 3:
            size = (int(values[1]) << 32) | int(values[2])
        elif len(values) == 2:
            size = int(values[1])
    return {"present": True, "size_bytes": size}


def _root(dt):
    root = dt.get_node("/")
    compatible = _strs(root, "compatible")
    soc = None
    for entry in compatible:
        parts = entry.split(",")
        if len(parts) == 2:
            match = re.match(r"^(rk[0-9]+)", parts[1])
            if match:
                soc = match.group(1)
                break
    return {
        "soc": soc,
        "compatible": compatible,
        "model": _first_str(root, "model"),
    }


def fingerprint_from_dtb_bytes(data):
    """Parse DTB bytes and return the fingerprint dict."""
    try:
        dt = load_dtb_bytes(data)
    except Exception as exc:
        raise InvalidDtb(f"not a valid device tree blob: {exc}") from exc

    errors = []
    fingerprint = {"errors": errors}

    for name, fn, args in (
        ("panel", _panel, (dt, _symbol_maps(dt))),
        ("joypad", _joypad, (dt,)),
        ("keys", _keys, (dt,)),
        ("audio", _audio, (dt,)),
        ("wireless", _wireless, (dt,)),
        ("memory", _memory, (dt,)),
        ("root", _root, (dt,)),
    ):
        try:
            fingerprint[name] = fn(*args)
        except Exception as exc:  # pragma: no cover - defensive
            fingerprint[name] = {"present": False, "extraction_error": str(exc)}
            errors.append(f"{name}: {exc}")

    return fingerprint

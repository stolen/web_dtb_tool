"""Decode a parsed FDT into the DTS dict shape used by dereferencing.

This replaces the ``FDT.to_dts`` -> ``parse_dts_content`` text round-trip with a
direct walk of the parsed tree.  Property values keep their real structure:

* words (cells)        -> ``list[int]``
* a single string      -> ``str`` (unquoted)
* several strings      -> ``list[str]`` (ordered)
* a byte sequence      -> ``bytes``
* a flag (no value)    -> ``True``
* ``phandle``          -> scalar ``int``

It also returns the two reference maps consumed by
:func:`dtbid.dts.dereference_phandles`, built directly from node paths and the
``__symbols__`` node rather than re-derived from the dict.
"""

from ..fdt_compat import PropBytes, Property, PropStrings, PropWords

__all__ = ["fdt_to_dict"]


def _value(prop):
    if isinstance(prop, PropStrings):
        data = list(prop.data)
        return data[0] if len(data) == 1 else data
    if isinstance(prop, PropWords):
        return list(prop.data)
    if isinstance(prop, PropBytes):
        return bytes(prop.data)
    if isinstance(prop, Property):
        return True
    return getattr(prop, "data", None)


def _add_child(out, name, child):
    existing = out.get(name, None)
    if name in out and isinstance(existing, list) and existing and all(
        isinstance(item, dict) for item in existing
    ):
        existing.append(child)
    elif name in out:
        out[name] = [existing, child]
    else:
        out[name] = child


def _convert(node):
    out = {}
    for prop in node.props:
        value = _value(prop)
        if prop.name == "phandle" and isinstance(value, list) and value:
            value = value[0]
        out[prop.name] = value
    for child in node.nodes:
        _add_child(out, child.name, _convert(child))
    return out


def _phandle_to_path(dt):
    mapping = {}
    for path, _nodes, props in dt.walk():
        for prop in props:
            if prop.name != "phandle":
                continue
            value = getattr(prop, "value", None)
            if isinstance(value, int):
                mapping[value] = path
    return mapping


def _path_to_symbol(dt):
    mapping = {}
    if not dt.exist_node("/__symbols__"):
        return mapping
    for prop in dt.get_node("/__symbols__").props:
        data = getattr(prop, "data", None)
        if isinstance(data, (list, tuple)) and data:
            mapping[str(data[0])] = prop.name
    return mapping


def fdt_to_dict(dt):
    """Return ``(node_dict, path_to_symbol, phandle_to_path)`` for a parsed FDT."""
    return _convert(dt.get_node("/")), _path_to_symbol(dt), _phandle_to_path(dt)

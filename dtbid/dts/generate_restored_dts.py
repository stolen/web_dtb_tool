def generate_restored_dts(restored_dts, path_to_symbol):
    """
    Generate a DTS string from the restored DTS dictionary and the path-to-symbol mapping.

    :param restored_dts: The restored DTS structure as a dictionary.
    :param path_to_symbol: A dictionary mapping paths to symbolic names.
    :return: A string representation of the DTS.
    """
    def render_node(node, path="", indent=1):
        """
        Recursively render a DTS node.
        
        :param node: The current node in the DTS structure.
        :param path: The current path in the DTS structure.
        :param indent: The current indentation level.
        :return: A string representation of the current node.
        """
        rendered = ""
        indent_str = "    " * indent  # Create indentation string
        for key, value in node.items():
            if key == 'phandle':
                continue
            current_path = f"{path}/{key}".strip("/")
            symbol = path_to_symbol.get(f"/{current_path}", None)
            
            if value is True:
                rendered += f"{indent_str}{key};\n"
            elif isinstance(value, dict):
                # Render subnodes
                node_header = f"{symbol}: {key}" if symbol else key
                rendered += f"{indent_str}{node_header} {{\n"
                rendered += render_node(value, current_path, indent + 1)
                rendered += f"{indent_str}}};\n"
            elif isinstance(value, (bytes, bytearray)):
                cells = " ".join(f"{byte:02x}" for byte in value)
                rendered += f"{indent_str}{key} = [{cells}];\n"
            elif isinstance(value, str):
                rendered += f'{indent_str}{key} = "{value}";\n'
            elif isinstance(value, list):
                # Render lists, including string lists and nested cell arrays
                rendered += f"{indent_str}{key} = "
                elements = []
                for item in value:
                    if isinstance(item, str):
                        elements.append(f'"{item}"')
                    elif isinstance(item, list):
                        # Nested lists are rendered as grouped arrays
                        elements.append("<" + " ".join(map(str, item)) + ">")
                    else:
                        elements.append("<" + str(item) + ">")
                rendered += ", ".join(elements) + ";\n"
            else:
                # Render single property values
                rendered += f"{indent_str}{key} = <{value}>;\n"
        return rendered

    # Render the root node
    rendered_dts = "/dts-v1/;\n\n"

    includes = restored_dts.get('$includes', [])
    del restored_dts['$includes']
    if len(includes) > 0:
        for i in includes:
            rendered_dts += "#include " + i + "\n"
        rendered_dts += "\n"

    rendered_dts += "/ {\n"
    if '__symbols__' in restored_dts:
        del restored_dts['__symbols__']
    rendered_dts += render_node(restored_dts)
    rendered_dts += "};\n"

    return rendered_dts



if __name__ == "__main__":
    restored_dts = {"abc": {"def": {"foo": [["&aaa", "456"], ["&bbb"]]}}}
    path_to_symbol = {"/abc/def": "examplesym"}

    dts_text = generate_restored_dts(restored_dts, path_to_symbol)
    print(dts_text)

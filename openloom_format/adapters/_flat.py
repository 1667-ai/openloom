"""Loomsidian note and Webloom graph conversion."""

from ._tree import AdapterError, add_node, record, string_list, tree


def position(value):
    data = record(value)
    if any(type(data.get(axis)) not in (int, float) for axis in ("x", "y")):
        raise AdapterError("A Webloom position needs numeric x and y coordinates.")
    return {"x": data["x"], "y": data["y"]}


def note_state(data):
    state = {}
    for name in ("collapsed", "unread", "lastVisited"):
        if name in data:
            types = (int, float) if name == "lastVisited" else (bool,)
            if type(data[name]) not in types:
                raise AdapterError("Invalid Loomsidian view state.")
            state[name] = data[name]
    return state


def read_note(data, warnings):
    branches = tree()
    branches["currentNodeId"] = data.get("current")
    nodes = record(data.get("nodes"))
    hoisted = string_list(data.get("hoisted", []))
    if any(key not in nodes for key in hoisted):
        raise AdapterError("A hoisted note refers to a missing node.")
    if hoisted:
        branches["extensions"] = {"loomsidian": {"hoisted": hoisted}}
    for key, raw in nodes.items():
        item = record(raw)
        if "parentId" not in item:
            raise AdapterError("Each Loomsidian node needs parentId.")
        parent = item["parentId"]
        parents = [] if parent is None else [parent]
        role = "mixed" if parents else "human"
        node = add_node(branches, key, item.get("text"), role, parents)
        if "bookmarked" in item:
            node["meta"] = {"bookmarked": item["bookmarked"]}
        node["extensions"] = {"loomsidian": note_state(item)}
    warnings.add("Inferred author roles from the root and used note order for siblings.")
    return branches


def read_graph(data, warnings):
    branches = tree()
    current = data.get("selected_node_id")
    if current is not None:
        branches["currentNodeId"] = current
    path = string_list(data.get("selected_path", []))
    parents_by_id = {}
    for key, raw in record(data.get("nodes")).items():
        item = record(raw)
        if item.get("id") != key:
            raise AdapterError("A Webloom node ID differs from its map key.")
        if item.get("loading"):
            raise AdapterError("Finish the Webloom generation before exporting.")
        legacy = item.get("parent_id")
        parents = string_list(item.get("parent_ids", [legacy] if legacy is not None else []))
        if len(set(parents)) != len(parents):
            raise AdapterError("A Webloom node has duplicate parents.")
        parents_by_id[key] = parents
        if item.get("type") not in ("ai", "human"):
            raise AdapterError("Expected a Webloom human or ai node.")
        role = "model" if item["type"] == "ai" else "human"
        node = add_node(branches, key, item.get("text"), role, parents)
        if "position" in item:
            node["extensions"] = {"webloom": {"position": position(item["position"])}}
        if role == "model" and item.get("model") is not None:
            node["generation"] = {"model": item["model"]}
    if path:
        # A unique route is implicit in 2.0. Validate the supplied path before omitting it.
        if path[-1] != current or parents_by_id.get(path[0]) != []:
            raise AdapterError("A Webloom path must connect a root to the selected node.")
        for parent, key in zip(path, path[1:]):
            if parent not in parents_by_id.get(key, []):
                raise AdapterError("A Webloom path must follow existing parent links.")
            if len(parents_by_id[key]) > 1:
                branches["currentPath"] = path
    return branches


def write_note(branches, parents, texts, warnings):
    warnings.add("Loomsidian cannot store author roles.")
    nodes = {}
    for key, text in texts.items():
        node = branches["nodes"][key]
        state = record(node.get("extensions", {}).get("loomsidian", {}))
        nodes[key] = {
            "text": text, "parentId": parents[key][0] if parents[key] else None,
            "bookmarked": node.get("meta", {}).get("bookmarked", False),
            "collapsed": False, "unread": False, "searchResultState": None,
            **note_state(state),
        }
    selection = branches.get("currentNodeId", branches["rootNodeIds"][0])
    state = record(branches.get("extensions", {}).get("loomsidian", {}))
    hoisted = string_list(state.get("hoisted", []))
    if any(key not in nodes for key in hoisted):
        raise AdapterError("A hoisted note refers to a missing node.")
    return {"nodes": nodes, "current": selection, "hoisted": hoisted, "searchTerm": "", "generating": None}


def write_graph(branches, parents, texts, warnings):
    nodes = {}
    for index, (key, text) in enumerate(texts.items()):
        node = branches["nodes"][key]
        role = node["author"]["role"]
        if role not in ("model", "human"):
            warnings.add("Webloom represents unsupported author roles as human.")
        view = record(node.get("extensions", {}).get("webloom", {}))
        nodes[key] = {
            "id": key, "parent_ids": parents[key], "text": text,
            "type": "ai" if role == "model" else "human",
            "model": node.get("generation", {}).get("model"),
            "position": position(view.get("position", {"x": 0, "y": 240 * index})),
            "loading": False, "error": None,
        }
    selected = branches.get("currentNodeId", branches["rootNodeIds"][0])
    path = branches.get("currentPath")
    if path is None:
        path = [selected]
        while parents[path[-1]]:
            path.append(parents[path[-1]][0])
        path.reverse()
    return {"nodes": nodes, "selected_node_id": selected, "selected_path": path}

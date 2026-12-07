"""Deterministic SVG layout. Nodes link to explanations, never directly to quizzes."""
import re
import unicodedata


# Each point keeps its existing anchor; groups only change the visual hierarchy.
GROUPS = {
    "ch00": [("算法与实现", [1]), ("抽象与系统", [2]), ("计算与社会", [3])],
    "ch01": [("位与主存", [1]), ("数值表示", [3, 4, 5]), ("逻辑与检错", [2, 7]), ("编码与压缩", [6])],
    "ch02": [("机器组成", [1, 3]), ("指令与运算", [2, 4]), ("程序控制", [5]), ("处理效率", [6])],
    "ch03": [("系统基础", [1, 5]), ("进程协作", [2, 3]), ("存储管理", [4]), ("系统安全", [6])],
    "ch04": [("网络基础", [1, 4]), ("寻址与传输", [2, 3]), ("网络应用", [5]), ("安全与密码", [6])],
    "ch05": [("表达与控制", [1, 5]), ("常用算法", [2]), ("递归分析", [3]), ("正确性分析", [4])],
    "ch06": [("语言基础", [1, 4]), ("范式与推理", [3, 6, 7]), ("执行机制", [2]), ("过程与组织", [5])],
    "ch07": [("需求与建模", [1, 4]), ("过程与权属", [2, 7]), ("模块与复用", [5, 6]), ("质量与维护", [3])],
    "ch08": [("线性结构", [1]), ("树与抽象", [2, 3]), ("连续存储", [4]), ("链接与寻址", [5])],
    "ch09": [("模型与结构", [1, 4]), ("操作与完整性", [2, 3]), ("分析与发现", [5]), ("文件与索引", [6])],
    "ch10": [("几何与建模", [1, 4]), ("成像与可见性", [2, 3]), ("光照与材质", [5]), ("动画与运动", [6])],
    "ch11": [("搜索与推理", [1, 5]), ("学习与网络", [2, 3]), ("智能与感知", [4]), ("语言与语义", [6])],
    "ch12": [("监督学习", [1]), ("强化学习", [2]), ("价值与策略", [3])],
    "tb12": [("计算模型", [1, 2]), ("判定与复杂度", [3, 4]), ("问题分类", [5]), ("公钥密码", [6])],
}


def text_lines(text, limit=17):
    """Wrap Chinese characters and whole Latin words inside a fixed SVG text area."""
    lines, current, width = [], "", 0
    for token in re.findall(r"（[^）]*）|[A-Za-z0-9’'−-]+|.", text):
        size = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in token)
        if current and width + size > limit:
            lines.append(current.strip())
            current, width = "", 0
        current += token
        width += size
    if current:
        lines.append(current.strip())
    return lines


def build_mindmap(chapter):
    points = {p["id"]: p for p in chapter["points"]}
    definitions = GROUPS.get(chapter["id"], [("知识结构", list(range(1, len(points) + 1)))])
    groups, represented = [], set()
    for title, indices in definitions:
        leaves = []
        for index in indices:
            ident = f'{chapter["id"]}-k{index:02}'
            if ident not in points:
                continue
            labels = [points[ident]["title"]]
            if chapter["id"] == "ch01" and index == 1:
                labels = ["位（Bit）", "字节（Byte）", "主存（Main memory）"]
            elif chapter["id"] == "ch01" and index == 6:
                labels = ["信息编码（Encoding）", "数据压缩（Compression）"]
            leaves.extend({"id": ident, "title": points[ident]["title"], "lines": text_lines(label)} for label in labels)
            represented.add(ident)
        if leaves:
            groups.append({"title": title, "leaves": leaves})
    # A future topic must remain visible even before its visual grouping is curated.
    missing = [p for p in chapter["points"] if p["id"] not in represented]
    if missing:
        if not groups:
            groups.append({"title": "知识结构", "leaves": []})
        groups[-1]["leaves"].extend({"id": p["id"], "title": p["title"], "lines": text_lines(p["title"])} for p in missing)
    max_leaves = max((len(g["leaves"]) for g in groups), default=1)
    height = max(720, max_leaves * 172 + 200)
    center = height / 2
    for i, group in enumerate(groups):
        if len(groups) == 3:
            side, y = [("left", center), ("right", center - 170), ("right", center + 170)][i]
        elif len(groups) == 2:
            side, y = ("left" if i == 0 else "right"), center
        else:
            side = "left" if i % 2 == 0 else "right"
            y = center + (-170 if i < 2 else 170)
        left = side == "left"
        root_x, root_y = (595 if left else 845), center + (-30 if y < center else 55 if y > center else 15)
        label_width = len(group["title"]) * 26
        line_start, line_end = (500 - label_width, 500) if left else (940, 940 + label_width)
        end_x, dot_x, leaf_dot = (510, line_start - 15, 210) if left else (930, line_end + 15, 1230)
        direction = -1 if left else 1
        control_y = root_y + (y - root_y) * .25
        group.update(key=f"map-group-{i}", side=side, y=y, dot_x=dot_x,
                     label_x=500 if left else 940, anchor="end" if left else "start",
                     line_start=line_start, line_end=line_end, hit_x=line_start - 20,
                     hit_width=label_width + 40,
                     path=f"M {root_x} {root_y} C {root_x + direction * 45} {control_y}, {end_x - direction * 35} {y}, {end_x} {y}")
        for j, leaf in enumerate(group["leaves"]):
            leaf_y = y + (j - (len(group["leaves"]) - 1) / 2) * 88
            leaf.update(x=192 if left else 1248, y=leaf_y, dot_x=leaf_dot,
                        text_y=leaf_y - (len(leaf["lines"]) - 1) * 14 + 7,
                        anchor="end" if left else "start",
                        path=f"M {dot_x} {y} C {(dot_x + leaf_dot)/2} {y}, {(dot_x + leaf_dot)/2} {leaf_y}, {leaf_dot} {leaf_y}")
    number = chapter["id"][2:] if chapter["id"].startswith("ch") else "补充"
    return {"width": 1440, "height": height, "center": center, "number": number,
            "title_lines": text_lines(chapter["title"], 18), "groups": groups}

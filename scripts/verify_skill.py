#!/usr/bin/env python3
"""验证 Skill 结构是否可被加载：目录名、frontmatter、引用完整性。

用法：
    python verify_skill.py [技能目录]
    python verify_skill.py                      # 默认校验脚本所在技能的上级目录
    python verify_skill.py ~/.workbuddy/skills/building-floor-3d

退出码 0 = 全部通过，1 = 有错误（错误项前标 ✗）。
"""
import os
import re
import sys

def main():
    if len(sys.argv) > 1:
        root = os.path.abspath(os.path.expanduser(sys.argv[1]))
    else:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    errors, warns, oks = [], [], []

    if not os.path.isdir(root):
        print(f"✗ 目录不存在: {root}")
        return 1

    skill = os.path.join(root, "SKILL.md")
    if not os.path.isfile(skill):
        print(f"✗ 缺少 SKILL.md: {root}")
        return 1

    text = open(skill, encoding="utf-8").read()

    # 1. frontmatter
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        errors.append("SKILL.md 缺少合法 frontmatter（--- 包裹的 YAML）")
        fm = {}
    else:
        fm = {k.strip(): v.strip() for k, v in
              re.findall(r"^(\w+):\s*(.*)$", m.group(1), re.M)}
        name = fm.get("name", "")
        desc = fm.get("description", "")

        # 2. 目录名必须等于 name
        dirname = os.path.basename(root)
        if not name:
            errors.append("frontmatter 缺少 name")
        elif name != dirname:
            errors.append(f"目录名({dirname}) 与 name({name}) 不一致 —— 技能不会被正确加载")
        else:
            oks.append(f"name 与目录名一致: {name}")

        # 3. description 质量
        if not desc:
            errors.append("frontmatter 缺少 description")
        elif len(desc) < 60:
            warns.append(f"description 偏短({len(desc)} 字)，可能触发不到")
        else:
            oks.append(f"description {len(desc)} 字")

        if fm.get("agent_created") in ("true", "True"):
            oks.append("agent_created: true")
        else:
            warns.append("缺少 agent_created: true（后续无法被 skill_manage 修改）")

    # 4. 正文规模
    body_lines = len(text.splitlines())
    if body_lines < 30:
        warns.append(f"SKILL.md 正文仅 {body_lines} 行，偏薄")
    else:
        oks.append(f"SKILL.md {body_lines} 行")

    # 5. 引用的 references 文件必须存在
    refs = set(re.findall(r"references/([\w\-.]+\.md)", text))
    if refs:
        missing = [r for r in sorted(refs) if not os.path.isfile(os.path.join(root, "references", r))]
        if missing:
            errors.append("SKILL.md 引用了不存在的文件: " + ", ".join(missing))
        else:
            oks.append(f"引用的 {len(refs)} 个 references 文件都存在")
    else:
        warns.append("SKILL.md 没有引用任何 references 文件")

    # 6. 反向检查：references 目录里有文件却没人引用
    refdir = os.path.join(root, "references")
    if os.path.isdir(refdir):
        all_refs = {f for f in os.listdir(refdir) if f.endswith(".md")}
        orphan = all_files = all_refs - refs
        concat = "".join(open(os.path.join(refdir, f), encoding="utf-8").read()
                         for f in all_refs if f not in refs)
        unused = [f for f in sorted(orphan)
                  if f not in text and f not in concat]
        if unused:
            warns.append("以下 references 未被任何文件引用（孤儿文件）: " + ", ".join(unused))

    # 7. 报告
    print(f"校验目录: {root}\n")
    for x in oks:
        print(f"  ✓ {x}")
    for x in warns:
        print(f"  ! {x}")
    for x in errors:
        print(f"  ✗ {x}")
    print()
    if errors:
        print(f"结果: 失败（{len(errors)} 个错误）")
        return 1
    print("结果: 通过 —— 结构可被加载")
    if warns:
        print("（警告不阻塞加载，但建议修）")
    return 0

if __name__ == "__main__":
    sys.exit(main())

import re
from typing import List, Dict

# 一级标题：Abstract, Introduction, Conclusion, References, Acknowledgements, 或 "1. Xxx"
_H1_RE = re.compile(
    r'^(?:'
    r'(?:Abstract|Introduction|Conclusion[s]?|Related\s+Work|References|Acknowledgement[s]?|Appendix(?:\s+[A-Z])?)'
    r'|'
    r'\d{1,2}\.\s+[A-Z]'
    r').*$'
)
# 二级标题: "3.1 Xxx" 或 "3.1. Xxx"
_H2_RE = re.compile(r'^\d{1,2}\.\d{1,2}\.?\s+[A-Z]')
# 三级标题: "3.1.2 Xxx"
_H3_RE = re.compile(r'^\d{1,2}\.\d{1,2}\.\d{1,2}\.?\s+')
# 图表标注行
_FIG_RE = re.compile(r'^(Figure|Fig\.|Table)\s+\d', re.IGNORECASE)
# 页眉/页脚：很短 + 全是数字或论文标题重复
_NOISE_RE = re.compile(r'^\s*\d{1,3}\s*$')


def _clean_paragraph(text: str) -> str:
    """合并断行（学术 PDF 的列排版），去除连字符断词"""
    # 连字符断行：xxx-\nyyy => xxxyyy
    text = re.sub(r'-\n(?=[a-z])', '', text)
    # 普通行内换行合并为空格（仅对非空行）
    lines = text.split('\n')
    merged: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            merged.append('')  # 保留段落间空行
        elif merged and merged[-1] and not merged[-1].endswith(('-', ':', '.')):
            merged[-1] += ' ' + stripped
        else:
            merged.append(stripped)
    return '\n'.join(merged).strip()


def _heading_level(line: str) -> int | None:
    """返回标题级别 0/1/2，或 None（不是标题）"""
    stripped = line.strip()
    if len(stripped) < 3 or len(stripped) > 120:
        return None
    if _H3_RE.match(stripped):
        return 2
    if _H2_RE.match(stripped):
        return 1
    if _H1_RE.match(stripped):
        return 0
    return None


class SectionBuilder:
    """把整篇文本切成带层级的章节树，识别标题和正文"""

    @staticmethod
    def split_into_nodes(text: str) -> List[Dict]:
        lines = text.split('\n')
        nodes: List[Dict] = []
        current_title: str | None = None
        current_level: int = 0
        para_lines: list[str] = []

        def flush():
            """将累积的段落保存为一个节点"""
            content = _clean_paragraph('\n'.join(para_lines))
            if not content and current_title is None:
                return
            nodes.append({
                'level': current_level,
                'order_index': len(nodes),
                'title': current_title,
                'content': content if content else None,
                'summary_cache': None,
            })

        for line in lines:
            stripped = line.strip()

            # 过滤页码等噪声行
            if _NOISE_RE.match(stripped):
                continue

            hlevel = _heading_level(stripped)
            if hlevel is not None:
                # 保存之前累积的节点
                flush()
                current_title = stripped
                current_level = hlevel
                para_lines = []
            else:
                para_lines.append(line)

        # 最后一块
        flush()

        # 如果没识别到任何标题，回退到按空行分段
        if len(nodes) <= 1:
            return SectionBuilder._fallback_split(text)

        return nodes

    @staticmethod
    def _fallback_split(text: str) -> List[Dict]:
        """回退：按空行分段，每段一个节点"""
        blocks = re.split(r'\n\s*\n', text)
        nodes = []
        for block in blocks:
            content = _clean_paragraph(block)
            if not content or len(content) < 10:
                continue
            # 取首行作为标题（如果足够短）
            first_line = content.split('\n')[0].strip()
            title = first_line if len(first_line) < 100 else None
            body = content if title is None else content[len(first_line):].strip()
            nodes.append({
                'level': 1,
                'order_index': len(nodes),
                'title': title,
                'content': body if body else content,
                'summary_cache': None,
            })
        return nodes

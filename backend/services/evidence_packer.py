from typing import Dict, List


class EvidencePacker:
    """将图谱声明、证据片段与向量检索内容统一打包为 LLM 上下文。"""

    @staticmethod
    def build_evidence_pack(query: str, linked_entities: List[dict], statements: List[dict], passages: List[dict]) -> Dict:
        statement_lines = []
        for idx, st in enumerate(statements, start=1):
            s_name = st.get("subject", "")
            pred = st.get("predicate", "")
            o_name = st.get("object", "")
            val = st.get("value_text") or st.get("value_num") or ""
            status = st.get("status", "")
            base = f"[{idx}] ({status}) {s_name} {pred} {o_name}".strip()
            if val:
                base = f"{base} => {val}"
            statement_lines.append(base)

        evidence_lines = []
        for idx, st in enumerate(statements, start=1):
            for ev in st.get("evidences", []):
                evidence_lines.append(
                    f"[S{idx}] paper={ev.get('paper_id')} page={ev.get('page')} node={ev.get('node_id')} asset={ev.get('asset_id')} type={ev.get('support_type')} snippet={ev.get('snippet', '')[:240]}"
                )

        passage_lines = []
        for i, p in enumerate(passages[:5], start=1):
            passage_lines.append(
                f"[P{i}] paper={p.get('paper_id')} title={p.get('paper_title', '')} page={p.get('page')} score={p.get('score')} content={p.get('content', '')[:300]}"
            )

        return {
            "query": query,
            "linked_entities": linked_entities,
            "statements": statements,
            "vector_passages": passages,
            "prompt_context": "\n".join(
                [
                    "=== LINKED ENTITIES ===",
                    str(linked_entities),
                    "=== TRUSTED/CANDIDATE STATEMENTS ===",
                    "\n".join(statement_lines) if statement_lines else "(none)",
                    "=== EVIDENCE LINKS ===",
                    "\n".join(evidence_lines) if evidence_lines else "(none)",
                    "=== VECTOR PASSAGES ===",
                    "\n".join(passage_lines) if passage_lines else "(none)",
                ]
            ),
        }

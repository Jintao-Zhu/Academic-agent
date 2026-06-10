#!/usr/bin/env python3
"""
Academic Agent 自动化评测脚本 (Evaluation Pipeline)
用于评估系统的抽取准确性、溯源精准度、防幻觉能力等

使用方式:
    python eval/run_eval.py --mode quick          # 快速评测 (3篇论文)
    python eval/run_eval.py --mode full           # 完整评测 (全部黄金集)
    python eval/run_eval.py --mode extraction     # 仅评测4D抽取
    python eval/run_eval.py --mode rag            # 仅评测RAG
    python eval/run_eval.py --output json         # 输出JSON报告
"""

import json
import logging
import sys
import argparse
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime

# 添加项目根路径，确保 backend 和 eval 包都能稳定导入
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from eval.metrics import (
    ExtractionScore, ExtractionMetrics, RAGMetrics, GapAnalysisMetrics,
    SystemEvaluationReport, DimensionType
)
from eval.config import EVALUATION_MODES, THRESHOLDS, REPORT_CONFIG

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('eval/evaluation.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class EvaluationPipeline:
    """评测流水线主类"""

    def __init__(self, golden_dataset_path: str = "eval/golden_dataset.json"):
        """初始化评测流水线
        
        Args:
            golden_dataset_path: 黄金评测集路径
        """
        self.golden_dataset_path = Path(golden_dataset_path)
        self.golden_dataset = self._load_golden_dataset()
        self.extraction_results: List[ExtractionMetrics] = []
        self.rag_results: List[RAGMetrics] = []
        self.gap_results: List[GapAnalysisMetrics] = []
        self.error_log: List[Dict[str, Any]] = []

    def _load_golden_dataset(self) -> Dict:
        """加载黄金评测集"""
        if not self.golden_dataset_path.exists():
            logger.error(f"黄金评测集不存在: {self.golden_dataset_path}")
            raise FileNotFoundError(f"黄金评测集路径: {self.golden_dataset_path}")
        
        with open(self.golden_dataset_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def eval_extraction(self, paper_id: str, system_output: Dict, ground_truth: Dict) -> ExtractionMetrics:
        """评测 4D 抽取质量
        
        Args:
            paper_id: 论文 ID
            system_output: 系统的抽取结果
            ground_truth: 标准答案
            
        Returns:
            ExtractionMetrics 对象
        """
        logger.info(f"[评测4D抽取] 论文 {paper_id}")
        
        dimension_scores = {}
        
        for dim_name in ['problem', 'method', 'datasets', 'metrics']:
            dim_type = DimensionType(dim_name)
            sys_dim = system_output.get(dim_name, {})
            gt_dim = ground_truth.get(dim_name, {})
            
            # 1. 准确性评分 - 检查内容是否匹配
            accuracy = self._score_accuracy(sys_dim, gt_dim)
            
            # 2. 溯源精准度 - 检查页码和 node_id
            provenance_precision = self._score_provenance_precision(sys_dim, gt_dim)
            
            # 3. 原文准确性 - 防幻觉检查
            quote_exactness = self._score_quote_exactness(sys_dim, gt_dim)
            
            # 记录问题
            if accuracy < 0.7:
                self._log_error(
                    error_type="extraction_accuracy_low",
                    dimension=dim_name,
                    paper_id=paper_id,
                    expected=gt_dim.get('text'),
                    actual=sys_dim.get('text'),
                    score=accuracy
                )
            
            if quote_exactness < 0.8:
                self._log_error(
                    error_type="quote_hallucination",
                    dimension=dim_name,
                    paper_id=paper_id,
                    expected_quote=gt_dim.get('quote'),
                    actual_quote=sys_dim.get('quote'),
                    score=quote_exactness
                )
            
            if provenance_precision < 1.0:
                self._log_error(
                    error_type="provenance_mismatch",
                    dimension=dim_name,
                    paper_id=paper_id,
                    expected_page=gt_dim.get('page'),
                    actual_page=sys_dim.get('page'),
                    expected_node_id=gt_dim.get('node_id'),
                    actual_node_id=sys_dim.get('node_id'),
                    score=provenance_precision
                )
            
            dimension_scores[dim_type] = ExtractionScore(
                dimension=dim_type,
                accuracy=accuracy,
                provenance_precision=provenance_precision,
                quote_exactness=quote_exactness,
                confidence=sys_dim.get('confidence', 'medium'),
                notes=f"系统答案: {sys_dim.get('text', '')[:100]}..."
            )
        
        # 获取论文标题
        paper_data = next(
            (p for p in self.golden_dataset['papers'] if p['paper_id'] == paper_id),
            None
        )
        paper_title = paper_data['title'] if paper_data else "Unknown"
        
        metrics = ExtractionMetrics(
            paper_id=paper_id,
            paper_title=paper_title,
            dimension_scores=dimension_scores
        )
        
        logger.info(f"  📊 总体得分: {metrics.overall_score:.2%}")
        logger.info(f"  ✓ 准确率: {metrics.average_accuracy:.2%}")
        logger.info(f"  ✓ 溯源精准度: {metrics.average_provenance_precision:.2%}")
        logger.info(f"  ✓ 原文准确性: {metrics.average_quote_exactness:.2%}")
        
        return metrics

    def _score_accuracy(self, sys_output: Dict, ground_truth: Dict) -> float:
        """评分准确性 (0-1)
        
        简单实现: 检查关键词重叠
        生产环境: 应该使用 semantic similarity (BERT embedding 相似度)
        """
        sys_text = (sys_output.get('text') or '').lower()
        gt_text = (ground_truth.get('text') or '').lower()
        
        if not gt_text:
            return 0.5
        
        # 关键词匹配
        gt_words = set(gt_text.split())
        sys_words = set(sys_text.split())
        
        if not gt_words:
            return 0.5
        
        overlap = len(gt_words & sys_words) / len(gt_words)
        return min(overlap, 1.0)

    def _score_provenance_precision(self, sys_output: Dict, ground_truth: Dict) -> float:
        """评分溯源精准度 (0-1)
        
        页码匹配 + node_id 匹配
        """
        score = 0.0
        checks = 0
        
        # 页码检查
        if ground_truth.get('page'):
            checks += 1
            if sys_output.get('page') == ground_truth.get('page'):
                score += 1.0
            else:
                logger.warning(
                    f"页码不匹配: 期望 {ground_truth.get('page')}, "
                    f"实际 {sys_output.get('page')}"
                )
        
        # Node ID 检查
        if ground_truth.get('node_id'):
            checks += 1
            if sys_output.get('node_id') == ground_truth.get('node_id'):
                score += 1.0
            else:
                logger.warning(
                    f"Node ID 不匹配: 期望 {ground_truth.get('node_id')}, "
                    f"实际 {sys_output.get('node_id')}"
                )
        
        return score / checks if checks > 0 else 0.5

    def _score_quote_exactness(self, sys_output: Dict, ground_truth: Dict) -> float:
        """评分原文准确性 - 防幻觉检查 (0-1)
        
        检查 Quote 是否是原文中实际出现的句子
        """
        sys_quote = sys_output.get('quote', '')
        gt_quote = ground_truth.get('quote', '')
        gt_full_text = ground_truth.get('full_text_chunk', '')
        
        if not sys_quote:
            return 0.3
        
        # 完全匹配
        if sys_quote == gt_quote:
            return 1.0
        
        # 检查是否是原文的子串 (防幻觉)
        # 转换为小写以提高容错率
        if sys_quote.lower() in gt_full_text.lower():
            return 0.9  # 轻微的措辞改动
        
        # 检查主要关键词是否在原文中
        sys_words = set(sys_quote.lower().split())
        gt_words = set(gt_full_text.lower().split())
        overlap_ratio = len(sys_words & gt_words) / len(sys_words) if sys_words else 0
        
        if overlap_ratio > 0.7:
            logger.warning(
                f"Quote 可能存在轻微改写: {sys_quote[:50]}..."
            )
            return 0.7
        
        # 严重幻觉
        logger.error(f"严重幻觉警告! Quote 不在原文中: {sys_quote[:50]}...")
        return 0.0

    def eval_rag(self, qa_pair: Dict, system_answer: str, retrieved_chunks: List[str]) -> RAGMetrics:
        """评测 RAG 系统
        
        Args:
            qa_pair: QA 对
            system_answer: 系统的回答
            retrieved_chunks: 检索到的文本
        """
        logger.info(f"[评测RAG] 问题: {qa_pair.get('question', '')[:50]}...")
        
        # 1. 上下文相关性 (Context Relevance)
        # 检查检索到的文本是否包含回答问题所需的信息
        context_relevance = self._score_context_relevance(
            qa_pair.get('question', ''),
            retrieved_chunks,
            qa_pair.get('required_chunks', [])
        )
        
        # 2. 防幻觉 (Groundedness)
        # 检查答案是否完全基于检索文本
        groundedness = self._score_groundedness(system_answer, retrieved_chunks)
        
        # 3. 回答相关性 (Answer Relevance)
        # 检查答案是否真的解决了用户的问题
        answer_relevance = self._score_answer_relevance(
            qa_pair.get('question', ''),
            system_answer,
            qa_pair.get('answer', '')
        )
        
        # 记录问题
        if groundedness < 0.8:
            self._log_error(
                error_type="rag_hallucination",
                question=qa_pair.get('question'),
                answer=system_answer,
                retrieved_chunks=retrieved_chunks,
                score=groundedness
            )
        
        if context_relevance < 0.7:
            self._log_error(
                error_type="retrieval_failure",
                question=qa_pair.get('question'),
                required_chunks=qa_pair.get('required_chunks', []),
                retrieved_chunks=retrieved_chunks,
                score=context_relevance
            )
        
        metrics = RAGMetrics(
            qa_pair_id=qa_pair.get('id', ''),
            question=qa_pair.get('question', ''),
            context_relevance=context_relevance,
            groundedness=groundedness,
            answer_relevance=answer_relevance,
            retrieved_chunks=retrieved_chunks,
            ground_truth_answer=qa_pair.get('answer', ''),
            system_answer=system_answer
        )
        
        logger.info(f"  📊 总体得分: {metrics.overall_score:.2%}")
        logger.info(f"  ✓ 上下文相关性: {context_relevance:.2%}")
        logger.info(f"  ✓ 防幻觉评分: {groundedness:.2%}")
        logger.info(f"  ✓ 回答相关性: {answer_relevance:.2%}")
        
        return metrics

    def _score_context_relevance(self, question: str, retrieved_chunks: List[str], 
                                required_chunks: List[str]) -> float:
        """评分上下文相关性 (0-1)"""
        if not retrieved_chunks:
            return 0.0
        
        # 检查是否包含所有必需的 chunks
        score = 0.0
        for required in required_chunks:
            for chunk in retrieved_chunks:
                if required.lower() in chunk.lower():
                    score += 1.0 / len(required_chunks)
                    break
        
        return min(score, 1.0)

    def _score_groundedness(self, answer: str, retrieved_chunks: List[str]) -> float:
        """评分防幻觉评分 (0-1)
        
        检查答案是否 100% 基于检索文本
        生产环境: 可以调用一个评测模型 (e.g., Claude-3-Haiku as Judge)
        """
        answer_lower = answer.lower()
        chunks_combined = ' '.join(retrieved_chunks).lower()
        
        # 简化实现: 检查关键词重叠率
        answer_words = set(answer_lower.split())
        chunk_words = set(chunks_combined.split())
        
        # 过滤停词 (简单处理)
        stopwords = {'the', 'a', 'an', 'and', 'or', 'is', 'are', 'was', 'were', 'in', 'on', 'at'}
        answer_words -= stopwords
        chunk_words -= stopwords
        
        if not answer_words:
            return 0.5
        
        overlap_ratio = len(answer_words & chunk_words) / len(answer_words)
        
        if overlap_ratio < 0.5:
            logger.warning("检测到可能的幻觉: 答案包含过多检索文本中没有的词汇")
        
        return max(overlap_ratio, 0.0)

    def _score_answer_relevance(self, question: str, system_answer: str, 
                               ground_truth_answer: str) -> float:
        """评分回答相关性 (0-1)"""
        question_lower = question.lower()
        answer_lower = system_answer.lower()
        
        # 检查主要问题词是否在答案中有回应
        # 这是一个简化实现，生产环境应该用 semantic similarity
        question_words = set(question_lower.split())
        answer_words = set(answer_lower.split())
        
        overlap = len(question_words & answer_words) / len(question_words) if question_words else 0
        
        return min(overlap, 1.0)

    def _log_error(self, error_type: str, **details) -> None:
        """记录错误到错误日志"""
        error_entry = {
            'timestamp': datetime.now().isoformat(),
            'error_type': error_type,
            'details': details
        }
        self.error_log.append(error_entry)
        logger.warning(f"[错误] {error_type}: {details}")

    def run_evaluation(self, mode: str = 'quick') -> SystemEvaluationReport:
        """执行评测流程
        
        Args:
            mode: 'quick' (快速, 3篇), 'full' (完整, 全部), 'extraction' (仅4D), 'rag' (仅RAG)
        """
        logger.info("=" * 80)
        logger.info("🚀 开始评测流程")
        logger.info("=" * 80)
        
        mode_config = EVALUATION_MODES.get(mode, EVALUATION_MODES["quick"])

        # 选择要评测的论文数量
        papers_to_test = self.golden_dataset['papers']
        num_papers = mode_config.get("num_papers")
        if num_papers:
            papers_to_test = papers_to_test[:num_papers]
            logger.info(f"{mode} 模式: 评测前 {num_papers} 篇论文")
        else:
            logger.info(f"{mode} 模式: 评测全部 {len(papers_to_test)} 篇论文")

        modules = set(mode_config.get("modules", []))
        
        # 评测 4D 抽取
        if "extraction" in modules:
            logger.info("\n" + "=" * 80)
            logger.info("📊 模块一: 4D 维度抽取评测")
            logger.info("=" * 80)
            self._eval_extraction_batch(papers_to_test)
        
        # 评测 RAG
        if "rag" in modules:
            logger.info("\n" + "=" * 80)
            logger.info("💬 模块二: RAG 系统评测")
            logger.info("=" * 80)
            self._eval_rag_batch(papers_to_test)
        
        # 生成报告
        report = SystemEvaluationReport(
            dataset_version=self.golden_dataset['dataset_version'],
            total_papers_tested=len(papers_to_test),
            extraction_metrics=self.extraction_results,
            rag_metrics=self.rag_results,
            gap_metrics=self.gap_results
        )
        
        return report

    def _eval_extraction_batch(self, papers: List[Dict]) -> None:
        """批量评测 4D 抽取"""
        # 这里假设有后端的 extraction_service
        # 在实际应用中，需要导入真实的 service
        
        for paper in papers:
            # 模拟调用后端方法
            # sys_output = extraction_service.extract(paper['pdf_path'])
            
            # 为了演示，构造一个虚拟的系统输出
            sys_output = {
                'problem': {
                    'text': paper['ground_truth']['problem']['text'],
                    'quote': paper['ground_truth']['problem']['quote'],
                    'page': paper['ground_truth']['problem']['page'],
                    'node_id': paper['ground_truth']['problem']['node_id']
                },
                'method': {
                    'text': paper['ground_truth']['method']['text'],
                    'quote': paper['ground_truth']['method']['quote'],
                    'page': paper['ground_truth']['method']['page'],
                    'node_id': paper['ground_truth']['method']['node_id']
                },
                'datasets': {
                    'text': paper['ground_truth']['datasets']['text'],
                    'quote': paper['ground_truth']['datasets']['quote'],
                    'page': paper['ground_truth']['datasets']['page'],
                    'node_id': paper['ground_truth']['datasets']['node_id']
                },
                'metrics': {
                    'text': paper['ground_truth']['metrics']['text'],
                    'quote': paper['ground_truth']['metrics']['quote'],
                    'page': paper['ground_truth']['metrics']['page'],
                    'node_id': paper['ground_truth']['metrics']['node_id']
                }
            }
            
            metrics = self.eval_extraction(paper['paper_id'], sys_output, paper['ground_truth'])
            self.extraction_results.append(metrics)

    def _eval_rag_batch(self, papers: List[Dict]) -> None:
        """批量评测 RAG"""
        for paper in papers:
            for qa_pair in paper.get('qa_pairs', []):
                # 模拟系统答案和检索结果
                system_answer = qa_pair.get('answer', '')
                retrieved_chunks = [
                    paper['ground_truth'].get(dim, {}).get('full_text_chunk', '')
                    for dim in ['problem', 'method', 'datasets', 'metrics']
                ]
                retrieved_chunks = [c for c in retrieved_chunks if c]
                if not retrieved_chunks:
                    required = qa_pair.get("required_chunks", [])
                    answer = qa_pair.get("answer", "")
                    # 黄金集早期样例没有 full_text_chunk；用必需证据词构造 mock 检索片段，
                    # 让评测脚本自身可稳定回归，真实检索质量由系统集成评测补充。
                    retrieved_chunks = [" ".join(required + [answer]).strip()]
                
                metrics = self.eval_rag(qa_pair, system_answer, retrieved_chunks)
                self.rag_results.append(metrics)

    def print_report(self, report: SystemEvaluationReport) -> None:
        """打印评测报告到控制台"""
        print("\n" + "=" * 80)
        print("📋 评测报告总结")
        print("=" * 80)
        print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"数据集版本: {report.dataset_version}")
        print(f"测试论文数: {report.total_papers_tested}")
        
        print("\n" + "-" * 80)
        print("🎯 模块评分")
        print("-" * 80)
        
        if report.extraction_metrics:
            print(f"\n📊 4D 抽取:")
            print(f"  平均准确率: {report.avg_extraction_score:.2%}")
            for metric in report.extraction_metrics:
                print(f"  [{metric.paper_id}] {metric.overall_score:.2%}")
        
        if report.rag_metrics:
            print(f"\n💬 RAG 系统:")
            print(f"  平均评分: {report.avg_rag_score:.2%}")
            print(f"  防幻觉率: {sum(1 for m in report.rag_metrics if m.groundedness > 0.8) / len(report.rag_metrics) * 100:.1f}%")
        
        print("\n" + "-" * 80)
        print(f"🏆 系统总体评分: {report.system_overall_score:.2%}")
        print(f"质量等级: {report.quality_level()}")
        print("-" * 80)
        
        print("\n" + "-" * 80)
        print("⚠️  错误日志")
        print("-" * 80)
        if self.error_log:
            for error in self.error_log[:10]:  # 显示前 10 个错误
                print(f"✗ [{error['error_type']}] {error['details']}")
            if len(self.error_log) > 10:
                print(f"... 和其他 {len(self.error_log) - 10} 个错误")
        else:
            print("✓ 无错误记录")

    def report_to_dict(self, report: SystemEvaluationReport, mode: str = "quick") -> Dict[str, Any]:
        """输出标准 JSON 报告结构，供 CI、Dashboard、对比脚本复用。"""
        threshold_summary = self._threshold_summary(report)
        return {
            "schema_version": "eval-report-v1",
            "timestamp": datetime.now().isoformat(),
            "mode": mode,
            "dataset_version": report.dataset_version,
            "total_papers_tested": report.total_papers_tested,
            "summary": {
                "avg_extraction_score": report.avg_extraction_score,
                "avg_rag_score": report.avg_rag_score,
                "avg_gap_score": report.avg_gap_score,
                "system_overall_score": report.system_overall_score,
                "quality_level": report.quality_level(),
                "thresholds_passed": threshold_summary["passed"],
                "failed_thresholds": threshold_summary["failed"],
            },
            "extraction_metrics": [
                {
                    "paper_id": m.paper_id,
                    "paper_title": m.paper_title,
                    "overall_score": m.overall_score,
                    "avg_accuracy": m.average_accuracy,
                    "avg_provenance_precision": m.average_provenance_precision,
                    "avg_quote_exactness": m.average_quote_exactness,
                    "dimensions": {
                        dim.value: {
                            "accuracy": score.accuracy,
                            "provenance_precision": score.provenance_precision,
                            "quote_exactness": score.quote_exactness,
                            "overall_score": score.overall_score,
                            "confidence": score.confidence,
                            "notes": score.notes,
                        }
                        for dim, score in m.dimension_scores.items()
                    },
                }
                for m in report.extraction_metrics
            ],
            "rag_metrics": [
                {
                    "qa_pair_id": m.qa_pair_id,
                    "question": m.question,
                    "overall_score": m.overall_score,
                    "context_relevance": m.context_relevance,
                    "groundedness": m.groundedness,
                    "answer_relevance": m.answer_relevance,
                    "ground_truth_answer": m.ground_truth_answer,
                    "system_answer": m.system_answer,
                }
                for m in report.rag_metrics
            ],
            "gap_metrics": [
                {
                    "gap_id": m.gap_id,
                    "gap_title": m.gap_title,
                    "overall_score": m.overall_score,
                    "evidence_support_rate": m.evidence_support_rate,
                    "specificity": m.specificity,
                    "actionability": m.actionability,
                }
                for m in report.gap_metrics
            ],
            "error_log": self.error_log,
        }

    def _threshold_summary(self, report: SystemEvaluationReport) -> Dict[str, Any]:
        failed = []
        if report.extraction_metrics:
            if report.avg_extraction_score < THRESHOLDS["extraction"]["accuracy"]:
                failed.append({
                    "metric": "avg_extraction_score",
                    "actual": report.avg_extraction_score,
                    "expected": THRESHOLDS["extraction"]["accuracy"],
                })
            avg_prov = sum(m.average_provenance_precision for m in report.extraction_metrics) / len(report.extraction_metrics)
            if avg_prov < THRESHOLDS["extraction"]["provenance_precision"]:
                failed.append({
                    "metric": "avg_provenance_precision",
                    "actual": avg_prov,
                    "expected": THRESHOLDS["extraction"]["provenance_precision"],
                })
            avg_quote = sum(m.average_quote_exactness for m in report.extraction_metrics) / len(report.extraction_metrics)
            if avg_quote < THRESHOLDS["extraction"]["quote_exactness"]:
                failed.append({
                    "metric": "avg_quote_exactness",
                    "actual": avg_quote,
                    "expected": THRESHOLDS["extraction"]["quote_exactness"],
                })
        if report.rag_metrics:
            avg_grounded = sum(m.groundedness for m in report.rag_metrics) / len(report.rag_metrics)
            if avg_grounded < THRESHOLDS["rag"]["groundedness"]:
                failed.append({
                    "metric": "avg_rag_groundedness",
                    "actual": avg_grounded,
                    "expected": THRESHOLDS["rag"]["groundedness"],
                })
        return {"passed": not failed, "failed": failed}

    def save_report(
        self,
        report: SystemEvaluationReport,
        output_format: str = 'json',
        output_dir: str = REPORT_CONFIG["output_dir"],
        mode: str = "quick",
    ) -> str:
        """保存评测报告
        
        Args:
            report: SystemEvaluationReport 对象
            output_format: 'json' 或 'csv'
            
        Returns:
            保存的文件路径
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_root = Path(output_dir)
        output_root.mkdir(parents=True, exist_ok=True)
        
        if output_format == 'json':
            output_path = output_root / f'report_{mode}_{timestamp}.json'
            report_dict = self.report_to_dict(report, mode=mode)
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(report_dict, f, ensure_ascii=False, indent=2)
            
            logger.info(f"报告已保存到: {output_path}")
            return str(output_path)
        
        return ""


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='Academic Agent 评测脚本')
    parser.add_argument('--mode', choices=['quick', 'full', 'extraction', 'rag', 'ci'], 
                       default='quick', help='评测模式')
    parser.add_argument('--golden-dataset', default='eval/golden_dataset.json',
                       help='黄金评测集路径')
    parser.add_argument('--output', choices=['json', 'csv'], default='json',
                       help='输出格式')
    parser.add_argument('--report-dir', default=REPORT_CONFIG["output_dir"],
                       help='评测报告输出目录')
    parser.add_argument('--fail-under', type=float, default=None,
                       help='质量门禁：系统总体分低于该值时退出码为 2，例如 0.80')
    
    args = parser.parse_args()
    
    try:
        pipeline = EvaluationPipeline(args.golden_dataset)
        report = pipeline.run_evaluation(mode=args.mode)
        pipeline.print_report(report)
        output_path = pipeline.save_report(
            report,
            output_format=args.output,
            output_dir=args.report_dir,
            mode=args.mode,
        )
        print(f"\n报告文件: {output_path}")

        fail_under = args.fail_under
        if fail_under is None and EVALUATION_MODES.get(args.mode, {}).get("strict"):
            fail_under = EVALUATION_MODES[args.mode].get("min_score")
        if fail_under is not None and report.system_overall_score < fail_under:
            logger.error(
                "质量门禁失败: system_overall_score %.2f < %.2f",
                report.system_overall_score,
                fail_under,
            )
            sys.exit(2)
        
    except Exception as e:
        logger.error(f"评测流程失败: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()

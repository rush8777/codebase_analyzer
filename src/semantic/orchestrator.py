"""
Intent-aware retrieval orchestrator for intelligent query processing
"""

import re
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum

from core.models import ProjectIndex, Symbol
from api import CodebaseAPI
from .embeddings import SemanticEmbedder
from .classifier import AnswerabilityClassifier, AnswerabilityClass


class QueryIntent(Enum):
    """Classification of user query intents"""
    NAVIGATION = "navigation"      # go to definition, find references
    EXPLANATION = "explanation"    # what does X do
    FLOW_TRACING = "flow_tracing"  # how does request move
    DISCOVERY = "discovery"        # where is X implemented
    UNKNOWN = "unknown"


@dataclass
class RetrievalPlan:
    """Plan for how to answer a query"""
    intent: QueryIntent
    tools: List[str]
    expansion_strategy: str
    max_context_chunks: int
    confidence: float


@dataclass
class RetrievalResult:
    """Result from retrieval orchestration"""
    query: str
    intent: QueryIntent
    symbols: List[Dict]
    chunks: List[Dict]
    call_graph_context: List[Dict]
    expansion_context: List[Dict]
    confidence: float


class IntentClassifier:
    """Classifies user query intent using heuristics"""
    
    def __init__(self):
        # Intent patterns
        self.intent_patterns = {
            QueryIntent.NAVIGATION: [
                r'\bgo to\b', r'\bfind\b', r'\bwhere is\b', r'\blocate\b',
                r'\bdefinition\b', r'\bdeclare\b', r'\bimplement\b'
            ],
            QueryIntent.EXPLANATION: [
                r'\bwhat does\b', r'\bexplain\b', r'\bhow does\b', r'\bwhy\b',
                r'\bpurpose\b', r'\bmeaning\b', r'\bdescribe\b'
            ],
            QueryIntent.FLOW_TRACING: [
                r'\bflow\b', r'\btrace\b', r'\bcall chain\b', r'\brequest\b',
                r'\bexecution\b', r'\bsequence\b', r'\bpath\b'
            ],
            QueryIntent.DISCOVERY: [
                r'\bwhere\b', r'\bwhich\b', r'\bfind all\b', r'\blist\b',
                r'\bsearch\b', r'\bshow me\b', r'\bget\b'
            ]
        }
    
    def classify_intent(self, query: str) -> QueryIntent:
        """Classify query intent"""
        query_lower = query.lower()
        
        # Score each intent
        intent_scores = {}
        for intent, patterns in self.intent_patterns.items():
            score = 0
            for pattern in patterns:
                matches = len(re.findall(pattern, query_lower))
                score += matches
            intent_scores[intent] = score
        
        # Get intent with highest score
        if max(intent_scores.values()) == 0:
            return QueryIntent.UNKNOWN
        
        best_intent = max(intent_scores, key=intent_scores.get)
        return best_intent if intent_scores[best_intent] > 0 else QueryIntent.UNKNOWN


class RetrievalOrchestrator:
    """Orchestrates retrieval based on query intent"""
    
    def __init__(self, project_index: ProjectIndex):
        self.project_index = project_index
        self.api = CodebaseAPI(project_index)
        self.embedder = SemanticEmbedder()
        self.classifier = AnswerabilityClassifier()
        self.intent_classifier = IntentClassifier()
        
        # Initialize vector store
        store_path = project_index.root_path / ".codebase_indexer" / "vectors.pkl"
        self.embedder.initialize_vector_store(store_path)
        
        # Pre-embed chunks if needed
        self._ensure_embeddings()
    
    def _ensure_embeddings(self):
        """Ensure all chunks are embedded"""
        all_chunks = []
        for file_index in self.project_index.files.values():
            all_chunks.extend(file_index.chunks)
        
        # Check if chunks need embedding
        chunks_to_embed = []
        for chunk in all_chunks:
            if chunk.id not in self.embedder.vector_store.vectors:
                chunks_to_embed.append(chunk)
        
        if chunks_to_embed:
            print(f"🔄 Embedding {len(chunks_to_embed)} new chunks...")
            embedded_chunks = self.embedder.embed_chunks(chunks_to_embed)
            
            # Classify answerability
            classifications = self.classifier.classify_chunks(chunks_to_embed, self.project_index)
            for chunk, classification in zip(embedded_chunks, classifications.values()):
                chunk.answerability_class = classification.value
            
            # Store embeddings
            self.embedder.store_embeddings(embedded_chunks)
    
    def create_retrieval_plan(self, query: str) -> RetrievalPlan:
        """Create a plan for how to answer the query"""
        intent = self.intent_classifier.classify_intent(query)
        
        # Determine tools based on intent
        tools = []
        expansion_strategy = "minimal"
        max_context_chunks = 5
        confidence = 0.5
        
        if intent == QueryIntent.NAVIGATION:
            tools = ["search_symbols", "get_callers", "get_callees"]
            expansion_strategy = "definition_context"
            max_context_chunks = 3
            confidence = 0.8
            
        elif intent == QueryIntent.EXPLANATION:
            tools = ["search_symbols", "retrieve_chunks", "get_symbol_summary"]
            expansion_strategy = "full_context"
            max_context_chunks = 7
            confidence = 0.7
            
        elif intent == QueryIntent.FLOW_TRACING:
            tools = ["search_symbols", "get_callers", "get_callees"]
            expansion_strategy = "call_chain"
            max_context_chunks = 10
            confidence = 0.6
            
        elif intent == QueryIntent.DISCOVERY:
            tools = ["search_symbols", "search_files", "retrieve_chunks"]
            expansion_strategy = "broad_search"
            max_context_chunks = 8
            confidence = 0.7
        
        return RetrievalPlan(
            intent=intent,
            tools=tools,
            expansion_strategy=expansion_strategy,
            max_context_chunks=max_context_chunks,
            confidence=confidence
        )
    
    def orchestrate_retrieval(self, query: str, k: int = 10) -> RetrievalResult:
        """Orchestrate complete retrieval process"""
        plan = self.create_retrieval_plan(query)
        
        # Execute retrieval based on plan
        symbols = []
        chunks = []
        call_graph_context = []
        expansion_context = []
        
        # Symbol search
        if "search_symbols" in plan.tools:
            symbol_results = self.api.search_symbols(query, limit=plan.max_context_chunks)
            symbols.extend(symbol_results)
        
        # Semantic chunk retrieval
        if "retrieve_chunks" in plan.tools:
            semantic_results = self.embedder.search_similar(query, top_k=plan.max_context_chunks)
            
            # Convert semantic results to chunk format
            for chunk_id, similarity, metadata in semantic_results:
                chunk_result = {
                    "chunk_id": chunk_id,
                    "similarity": similarity,
                    "metadata": metadata
                }
                chunks.append(chunk_result)
        
        # Call graph context
        if "get_callers" in plan.tools or "get_callees" in plan.tools:
            for symbol in symbols[:3]:  # Limit to top symbols
                symbol_name = symbol.name
                
                if "get_callers" in plan.tools:
                    callers = self.api.get_callers(symbol_name)
                    call_graph_context.extend(callers)
                
                if "get_callees" in plan.tools:
                    callees = self.api.get_callees(symbol_name)
                    call_graph_context.extend(callees)
        
        # Expansion context
        expansion_context = self._expand_context(
            symbols, chunks, plan.expansion_strategy, plan.max_context_chunks
        )
        
        # Calculate final confidence
        final_confidence = self._calculate_confidence(
            plan.confidence, symbols, chunks, call_graph_context
        )
        
        return RetrievalResult(
            query=query,
            intent=plan.intent,
            symbols=symbols,
            chunks=chunks,
            call_graph_context=call_graph_context,
            expansion_context=expansion_context,
            confidence=final_confidence
        )
    
    def _expand_context(self, symbols: List[Dict], chunks: List[Dict], 
                       strategy: str, max_chunks: int) -> List[Dict]:
        """Expand context based on strategy"""
        expanded = []
        
        if strategy == "definition_context":
            # Add definitions and immediate context
            for symbol in symbols[:3]:
                # Get definition
                definitions = self.api.go_to_definition(symbol.name)
                expanded.extend(definitions)
                
                # Get direct references
                references = self.api.find_references(symbol.name, include_definitions=False)
                expanded.extend(references[:2])
        
        elif strategy == "full_context":
            # Add comprehensive context
            for symbol in symbols[:2]:
                # Definition
                definitions = self.api.go_to_definition(symbol.name)
                expanded.extend(definitions)
                
                # Call hierarchy
                callers = self.api.get_callers(symbol.name)
                callees = self.api.get_callees(symbol.name)
                expanded.extend(callers[:2])
                expanded.extend(callees[:2])
        
        elif strategy == "call_chain":
            # Focus on call relationships
            for symbol in symbols[:5]:
                callers = self.api.get_callers(symbol.name)
                callees = self.api.get_callees(symbol.name)
                expanded.extend(callers[:3])
                expanded.extend(callees[:3])
        
        elif strategy == "broad_search":
            # Broad discovery
            for symbol in symbols:
                definitions = self.api.go_to_definition(symbol.name)
                expanded.extend(definitions)
        
        return expanded[:max_chunks]
    
    def _calculate_confidence(self, base_confidence: float, 
                             symbols: List[Dict], chunks: List[Dict],
                             call_context: List[Dict]) -> float:
        """Calculate final confidence based on retrieval results"""
        # Boost confidence based on result quality
        confidence = base_confidence
        
        # Symbol quality boost
        if symbols:
            avg_importance = sum(s.metadata.get('importance_score', 0) for s in symbols) / len(symbols)
            confidence += min(avg_importance / 10.0, 0.2)
        
        # Chunk quality boost
        if chunks:
            avg_similarity = sum(c.get('similarity', 0) for c in chunks) / len(chunks)
            confidence += min(avg_similarity, 0.2)
        
        # Call graph boost
        if call_context:
            confidence += 0.1
        
        return min(confidence, 1.0)
    
    def get_tool_results(self, query: str) -> Dict[str, Any]:
        """Get results for specific tools (for LLM consumption)"""
        plan = self.create_retrieval_plan(query)
        results = {}
        
        # Symbol search
        if "search_symbols" in plan.tools:
            symbols = self.api.search_symbols(query, limit=plan.max_context_chunks)
            results["symbols"] = [
                {
                    "id": s.id,
                    "name": s.name,
                    "type": s.type,
                    "file": s.file_path,
                    "position": s.position,
                    "importance": s.metadata.get('importance_score', 0)
                }
                for s in symbols
            ]
        
        # File search
        if "search_files" in plan.tools:
            files = self.api.search_files(query, limit=5)
            results["files"] = [
                {
                    "id": f.id,
                    "name": f.name,
                    "path": f.file_path,
                    "language": f.metadata.get('language', 'unknown'),
                    "symbol_count": f.metadata.get('symbol_count', 0)
                }
                for f in files
            ]
        
        # Callers
        if "get_callers" in plan.tools:
            callers = []
            for symbol in results.get("symbols", [])[:3]:
                symbol_callers = self.api.get_callers(symbol["name"])
                callers.extend(symbol_callers)
            results["callers"] = [
                {
                    "caller": c.caller_symbol_id,
                    "file": c.file_path,
                    "position": c.position,
                    "type": c.call_type
                }
                for c in callers[:10]
            ]
        
        # Callees
        if "get_callees" in plan.tools:
            callees = []
            for symbol in results.get("symbols", [])[:3]:
                symbol_callees = self.api.get_callees(symbol["name"])
                callees.extend(symbol_callees)
            results["callees"] = [
                {
                    "callee": c.callee_symbol_id,
                    "file": c.file_path,
                    "position": c.position,
                    "type": c.call_type
                }
                for c in callees[:10]
            ]
        
        # Chunk retrieval
        if "retrieve_chunks" in plan.tools:
            semantic_results = self.embedder.search_similar(query, top_k=plan.max_context_chunks)
            results["chunks"] = [
                {
                    "chunk_id": chunk_id,
                    "similarity": similarity,
                    "file": metadata.get('file_path', ''),
                    "symbols": metadata.get('symbol_names', []),
                    "type": metadata.get('chunk_type', ''),
                    "importance": metadata.get('importance_score', 0),
                    "answerability": metadata.get('answerability_class', 'unknown')
                }
                for chunk_id, similarity, metadata in semantic_results
            ]
        
        # Symbol summaries
        if "get_symbol_summary" in plan.tools:
            summaries = []
            for symbol in results.get("symbols", [])[:3]:
                summary = self._get_symbol_summary(symbol["id"])
                summaries.append(summary)
            results["summaries"] = summaries
        
        return results
    
    def _get_symbol_summary(self, symbol_id: str) -> Dict[str, Any]:
        """Get summary of a symbol"""
        # Parse symbol_id
        if ':' in symbol_id:
            name, file_path = symbol_id.split(':', 1)
        else:
            name = symbol_id
            file_path = None
        
        # Get symbol details
        symbols = self.project_index.symbol_table.get(name, [])
        target_symbol = None
        
        for symbol in symbols:
            if file_path and str(symbol.file_path) == file_path:
                target_symbol = symbol
                break
            elif not file_path:
                target_symbol = symbol
                break
        
        if not target_symbol:
            return {"error": "Symbol not found"}
        
        # Build summary
        summary = {
            "id": f"{target_symbol.name}:{target_symbol.file_path}",
            "name": target_symbol.name,
            "type": target_symbol.symbol_type.value,
            "file": str(target_symbol.file_path),
            "position": {
                "line": target_symbol.range.start.line,
                "column": target_symbol.range.start.column
            },
            "importance": target_symbol.importance_score,
            "reference_count": target_symbol.reference_count,
            "visibility": target_symbol.visibility,
            "docstring": target_symbol.docstring,
            "parameters": target_symbol.parameters,
            "return_type": target_symbol.return_type
        }
        
        # Add call relationships
        callers = self.api.get_callers(name)
        callees = self.api.get_callees(name)
        
        summary["callers_count"] = len(callers)
        summary["callees_count"] = len(callees)
        
        return summary

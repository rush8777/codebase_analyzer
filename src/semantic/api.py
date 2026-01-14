"""
Unified semantic retrieval API - combines all semantic capabilities
"""

import os
from pathlib import Path
from typing import List, Dict, Optional, Any

from core.models import ProjectIndex
from api import CodebaseAPI
from .embeddings import SemanticEmbedder
from .classifier import AnswerabilityClassifier
from .orchestrator import RetrievalOrchestrator
from .chat import ChatToolInterface


class SemanticAPI:
    """High-level API for all semantic capabilities"""
    
    def __init__(self, project_index: ProjectIndex, api_key: Optional[str] = None):
        self.project_index = project_index
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        
        # Initialize components
        self.embedder = SemanticEmbedder(self.api_key)
        self.classifier = AnswerabilityClassifier()
        self.orchestrator = RetrievalOrchestrator(project_index)
        self.chat = ChatToolInterface(project_index, self.api_key)
        
        # Initialize vector store
        store_path = project_index.root_path / ".codebase_indexer" / "vectors.pkl"
        self.embedder.initialize_vector_store(store_path)
        
        # Ensure embeddings are up to date
        self._ensure_embeddings()
    
    def _ensure_embeddings(self):
        """Ensure all chunks are embedded and classified"""
        all_chunks = []
        for file_index in self.project_index.files.values():
            all_chunks.extend(file_index.chunks)
        
        # Find chunks that need embedding
        chunks_to_embed = []
        for chunk in all_chunks:
            if chunk.id not in self.embedder.vector_store.vectors:
                chunks_to_embed.append(chunk)
        
        if chunks_to_embed:
            print(f"🔄 Processing {len(chunks_to_embed)} new chunks...")
            
            # Generate embeddings
            embedded_chunks = self.embedder.embed_chunks(chunks_to_embed)
            
            # Classify answerability
            classifications = self.classifier.classify_chunks(chunks_to_embed, self.project_index)
            for chunk, classification in zip(embedded_chunks, classifications.values()):
                chunk.answerability_class = classification.value
            
            # Store embeddings
            self.embedder.store_embeddings(embedded_chunks)
    
    def semantic_search(self, query: str, k: int = 10, 
                       min_answerability: str = "support_logic") -> List[Dict]:
        """
        Perform semantic search with ranking
        
        Args:
            query: Search query
            k: Number of results to return
            min_answerability: Minimum answerability class (core_logic, support_logic, config, test)
        
        Returns:
            List of ranked chunks with final scores
        """
        # Get semantic results
        semantic_results = self.embedder.search_similar(query, top_k=k * 2)  # Get more for filtering
        
        # Filter by answerability
        from .classifier import AnswerabilityClass
        class_hierarchy = {
            "core_logic": 5,
            "support_logic": 4, 
            "config": 3,
            "test": 2,
            "generated": 1,
            "unknown": 0
        }
        
        min_level = class_hierarchy.get(min_answerability, 0)
        filtered_results = []
        
        for chunk_id, similarity, metadata in semantic_results:
            answerability = metadata.get('answerability_class', 'unknown')
            answerability_level = class_hierarchy.get(answerability, 0)
            
            if answerability_level >= min_level:
                # Calculate final score
                symbol_importance = metadata.get('importance_score', 0.0) / 10.0  # Normalize to 0-1
                answerability_weight = self.classifier.get_answerability_weight(
                    AnswerabilityClass(answerability)
                )
                
                final_score = (
                    similarity *                    # Semantic similarity
                    symbol_importance *            # Symbol importance
                    answerability_weight           # Answerability weight
                )
                
                filtered_results.append({
                    "chunk_id": chunk_id,
                    "similarity": similarity,
                    "final_score": final_score,
                    "metadata": metadata
                })
        
        # Sort by final score and return top k
        filtered_results.sort(key=lambda x: x["final_score"], reverse=True)
        return filtered_results[:k]
    
    def intelligent_search(self, query: str, k: int = 10) -> Dict[str, Any]:
        """
        Intent-aware intelligent search combining all capabilities
        
        Args:
            query: Search query
            k: Number of results
        
        Returns:
            Comprehensive search results with context
        """
        # Use orchestrator for intent-aware retrieval
        retrieval_result = self.orchestrator.orchestrate_retrieval(query, k)
        
        # Enhance with semantic search
        semantic_results = self.semantic_search(query, k)
        
        return {
            "query": query,
            "intent": retrieval_result.intent.value,
            "confidence": retrieval_result.confidence,
            "symbols": retrieval_result.symbols,
            "chunks": semantic_results,
            "call_graph_context": retrieval_result.call_graph_context,
            "expansion_context": retrieval_result.expansion_context,
            "total_results": len(retrieval_result.symbols) + len(semantic_results)
        }
    
    def ask_about_code(self, question: str) -> Dict[str, Any]:
        """
        Ask a natural language question about the codebase
        
        Args:
            question: Natural language question
        
        Returns:
            Answer with sources and confidence
        """
        response = self.chat.ask(question)
        
        return {
            "question": question,
            "answer": response.content,
            "confidence": response.confidence,
            "sources": response.sources or [],
            "tool_calls": response.tool_calls
        }
    
    def get_symbol_context(self, symbol_id: str, depth: int = 2) -> Dict[str, Any]:
        """
        Get comprehensive context for a symbol
        
        Args:
            symbol_id: Symbol identifier
            depth: Depth of call graph traversal
        
        Returns:
            Complete symbol context with relationships
        """
        # Get symbol summary
        summary = self.orchestrator._get_symbol_summary(symbol_id)
        
        # Get call relationships
        callers = self.orchestrator.api.get_callers(symbol_id)
        callees = self.orchestrator.api.get_callees(symbol_id)
        
        # Get semantic chunks for this symbol
        symbol_name = symbol_id.split(':')[0] if ':' in symbol_id else symbol_id
        semantic_chunks = self.semantic_search(symbol_name, k=5)
        
        # Expand call graph if depth > 1
        expanded_callers = []
        expanded_callees = []
        
        if depth > 1:
            for caller in callers[:3]:  # Limit expansion
                caller_name = caller.caller_symbol_id.split(':')[0]
                expanded = self.orchestrator.api.get_callers(caller_name)
                expanded_callers.extend(expanded[:2])
            
            for callee in callees[:3]:  # Limit expansion
                callee_name = callee.callee_symbol_id.split(':')[0]
                expanded = self.orchestrator.api.get_callees(callee_name)
                expanded_callees.extend(expanded[:2])
        
        return {
            "symbol": summary,
            "direct_callers": callers,
            "direct_callees": callees,
            "expanded_callers": expanded_callers,
            "expanded_callees": expanded_callees,
            "semantic_chunks": semantic_chunks,
            "depth": depth
        }
    
    def trace_execution_flow(self, entry_symbol: str, max_depth: int = 5) -> List[Dict]:
        """
        Trace execution flow from an entry point
        
        Args:
            entry_symbol: Starting symbol name
            max_depth: Maximum traversal depth
        
        Returns:
            Execution flow as a list of steps
        """
        flow = []
        visited = set()
        
        def trace_symbol(symbol_name: str, depth: int, path: List[str]):
            if depth > max_depth or symbol_name in visited:
                return
            
            visited.add(symbol_name)
            
            # Get symbol info
            symbols = self.project_index.symbol_table.get(symbol_name, [])
            if not symbols:
                return
            
            symbol = symbols[0]  # Take first match
            callees = self.orchestrator.api.get_callees(f"{symbol_name}:{symbol.file_path}")
            
            step = {
                "symbol": symbol_name,
                "file": str(symbol.file_path),
                "line": symbol.range.start.line,
                "type": symbol.symbol_type.value,
                "depth": depth,
                "callees_count": len(callees),
                "path": path.copy()
            }
            flow.append(step)
            
            # Recursively trace callees
            for callee in callees[:3]:  # Limit branching
                callee_name = callee.callee_symbol_id.split(':')[0]
                trace_symbol(callee_name, depth + 1, path + [symbol_name])
        
        trace_symbol(entry_symbol, 0, [])
        return flow
    
    def discover_implementation(self, feature_name: str) -> Dict[str, Any]:
        """
        Discover where a feature is implemented
        
        Args:
            feature_name: Name or description of feature
        
        Returns:
            Implementation locations and related code
        """
        # Multi-pronged discovery
        results = {
            "feature": feature_name,
            "symbols": [],
            "files": [], 
            "chunks": [],
            "relationships": []
        }
        
        # Symbol search
        symbol_results = self.orchestrator.api.search_symbols(feature_name, limit=10)
        results["symbols"] = symbol_results
        
        # Semantic search
        semantic_results = self.semantic_search(feature_name, k=10)
        results["chunks"] = semantic_results
        
        # File search
        file_results = self.orchestrator.api.search_files(feature_name, limit=5)
        results["files"] = file_results
        
        # Build relationships between found items
        if symbol_results:
            top_symbol = symbol_results[0]
            symbol_name = top_symbol["name"]
            
            # Get call relationships
            callers = self.orchestrator.api.get_callers(symbol_name)
            callees = self.orchestrator.api.get_callees(symbol_name)
            
            results["relationships"] = {
                "callers": callers[:5],
                "callees": callees[:5]
            }
        
        return results
    
    def get_codebase_insights(self) -> Dict[str, Any]:
        """Get high-level insights about the codebase"""
        # Get project stats
        stats = self.orchestrator.api.get_project_stats()
        
        # Get top symbols by importance
        top_symbols = self.orchestrator.api.get_top_symbols(limit=10)
        
        # Get important files
        important_files = self.orchestrator.api.get_important_files(limit=10)
        
        # Analyze chunk distribution
        chunk_types = {}
        answerability_dist = {}
        
        for file_index in self.project_index.files.values():
            for chunk in file_index.chunks:
                chunk_type = chunk.chunk_type
                chunk_types[chunk_type] = chunk_types.get(chunk_type, 0) + 1
                
                # Get answerability from vector store
                metadata = self.embedder.vector_store.get_metadata(chunk.id)
                if metadata:
                    answerability = metadata.get('answerability_class', 'unknown')
                    answerability_dist[answerability] = answerability_dist.get(answerability, 0) + 1
        
        return {
            "project_stats": stats,
            "top_symbols": top_symbols,
            "important_files": important_files,
            "chunk_distribution": chunk_types,
            "answerability_distribution": answerability_dist,
            "total_embeddings": len(self.embedder.vector_store.vectors)
        }

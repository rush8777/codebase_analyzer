"""
Semantic search using embeddings and natural language queries
"""

from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

from core.models import Symbol, Chunk, ProjectIndex


@dataclass
class SemanticResult:
    """Result of semantic search"""
    content: str
    file_path: Path
    symbol_names: List[str]
    score: float
    chunk_type: str
    position: Optional[Tuple[int, int]] = None
    context: str = ""
    explanation: str = ""


class SemanticSearchEngine:
    """Handles semantic search using embeddings"""
    
    def __init__(self, project_index: ProjectIndex, model_name: str = "all-MiniLM-L6-v2"):
        self.project_index = project_index
        self.model = SentenceTransformer(model_name)
        self.embeddings_cache = {}
        self._prepare_chunks()
    
    def _prepare_chunks(self):
        """Prepare chunks for semantic search"""
        self.chunks = []
        
        for file_path, file_index in self.project_index.files.items():
            # Create chunks from symbols
            for symbol in file_index.symbols:
                chunk = self._create_symbol_chunk(symbol)
                if chunk:
                    self.chunks.append(chunk)
            
            # Create file-level chunks for larger context
            if file_index.symbols:
                file_chunk = self._create_file_chunk(file_index)
                if file_chunk:
                    self.chunks.append(file_chunk)
    
    def _create_symbol_chunk(self, symbol: Symbol) -> Optional[Chunk]:
        """Create a chunk from a symbol"""
        # Build content from symbol information
        content_parts = []
        
        # Add symbol declaration
        if symbol.symbol_type.value == "function":
            params = ", ".join([p.get('name', '') for p in symbol.parameters])
            content_parts.append(f"function {symbol.name}({params})")
        elif symbol.symbol_type.value == "class":
            content_parts.append(f"class {symbol.name}")
        else:
            content_parts.append(f"{symbol.symbol_type.value} {symbol.name}")
        
        # Add docstring if available
        if symbol.docstring:
            content_parts.append(symbol.docstring)
        
        # Add comments if available
        if symbol.comments:
            content_parts.extend(symbol.comments)
        
        if not content_parts:
            return None
        
        content = "\n".join(content_parts)
        
        return Chunk(
            id=f"{symbol.file_path}:{symbol.name}",
            content=content,
            file_path=symbol.file_path,
            range=symbol.range,
            symbol_names=[symbol.name],
            chunk_type=symbol.symbol_type.value,
            importance_score=self._calculate_importance(symbol)
        )
    
    def _create_file_chunk(self, file_index) -> Optional[Chunk]:
        """Create a file-level chunk"""
        # Get overview of file
        symbol_names = [s.name for s in file_index.symbols]
        
        if not symbol_names:
            return None
        
        content = f"File: {file_index.file_path.name}\n"
        content += f"Language: {file_index.language}\n"
        content += f"Symbols: {', '.join(symbol_names)}\n"
        
        # Add imports
        if file_index.imports:
            imports = [imp.source for imp in file_index.imports]
            content += f"Imports: {', '.join(imports)}\n"
        
        return Chunk(
            id=f"file:{file_index.file_path}",
            content=content,
            file_path=file_index.file_path,
            range=Range(
                start=Position(line=1, column=0),
                end=Position(line=1, column=0)
            ),
            symbol_names=symbol_names,
            chunk_type="file",
            importance_score=0.5
        )
    
    def _calculate_importance(self, symbol: Symbol) -> float:
        """Calculate importance score for a symbol"""
        score = 0.0
        
        # Public symbols are more important
        if symbol.visibility == "public":
            score += 0.3
        
        # Exported symbols are more important
        if symbol.is_exported:
            score += 0.3
        
        # Functions and classes are generally more important
        if symbol.symbol_type.value in ["function", "class", "method"]:
            score += 0.2
        
        # Symbols with docstrings might be more important
        if symbol.docstring:
            score += 0.1
        
        # Symbols with more parameters might be more complex/important
        if symbol.parameters:
            score += min(0.1, len(symbol.parameters) * 0.02)
        
        return min(score, 1.0)
    
    def search(self, query: str, limit: int = 10, 
               file_filter: Optional[Path] = None,
               symbol_types: Optional[List[str]] = None) -> List[SemanticResult]:
        """Perform semantic search"""
        if not query or not self.chunks:
            return []
        
        # Get query embedding
        query_embedding = self.model.encode([query])
        
        # Filter chunks if needed
        filtered_chunks = self._filter_chunks(self.chunks, file_filter, symbol_types)
        
        if not filtered_chunks:
            return []
        
        # Get chunk embeddings
        chunk_texts = [chunk.content for chunk in filtered_chunks]
        chunk_embeddings = self._get_embeddings(chunk_texts)
        
        # Calculate similarities
        similarities = cosine_similarity(query_embedding, chunk_embeddings)[0]
        
        # Create results
        results = []
        for i, chunk in enumerate(filtered_chunks):
            similarity = similarities[i]
            
            # Skip if similarity is too low
            if similarity < 0.1:
                continue
            
            result = SemanticResult(
                content=chunk.content,
                file_path=chunk.file_path,
                symbol_names=chunk.symbol_names,
                score=float(similarity),
                chunk_type=chunk.chunk_type,
                position=(chunk.range.start.line, chunk.range.start.column),
                context=self._get_chunk_context(chunk),
                explanation=self._generate_explanation(query, chunk, similarity)
            )
            results.append(result)
        
        # Sort by score and apply importance boost
        results.sort(key=lambda x: x.score, reverse=True)
        results = self._apply_importance_boost(results)
        
        return results[:limit]
    
    def _filter_chunks(self, chunks: List[Chunk], 
                      file_filter: Optional[Path],
                      symbol_types: Optional[List[str]]) -> List[Chunk]:
        """Filter chunks based on criteria"""
        filtered = chunks
        
        if file_filter:
            filtered = [c for c in filtered if c.file_path == file_filter]
        
        if symbol_types:
            filtered = [c for c in filtered if c.chunk_type in symbol_types]
        
        return filtered
    
    def _get_embeddings(self, texts: List[str]) -> np.ndarray:
        """Get embeddings for texts with caching"""
        embeddings = []
        
        for text in texts:
            if text in self.embeddings_cache:
                embeddings.append(self.embeddings_cache[text])
            else:
                embedding = self.model.encode([text])[0]
                self.embeddings_cache[text] = embedding
                embeddings.append(embedding)
        
        return np.array(embeddings)
    
    def _get_chunk_context(self, chunk: Chunk) -> str:
        """Get context for a chunk"""
        context_parts = []
        
        # Add file path (relative)
        relative_path = chunk.file_path.relative_to(self.project_index.root_path)
        context_parts.append(str(relative_path))
        
        # Add symbol type
        context_parts.append(chunk.chunk_type)
        
        # Add symbol names
        if chunk.symbol_names:
            context_parts.append(", ".join(chunk.symbol_names))
        
        return " | ".join(context_parts)
    
    def _generate_explanation(self, query: str, chunk: Chunk, similarity: float) -> str:
        """Generate explanation for why this chunk matches"""
        explanations = []
        
        if similarity > 0.7:
            explanations.append("Strong match")
        elif similarity > 0.5:
            explanations.append("Good match")
        else:
            explanations.append("Possible match")
        
        # Add type-specific explanations
        if chunk.chunk_type == "function":
            explanations.append("function definition")
        elif chunk.chunk_type == "class":
            explanations.append("class definition")
        elif chunk.chunk_type == "file":
            explanations.append("file overview")
        
        # Add content-based hints
        query_lower = query.lower()
        content_lower = chunk.content.lower()
        
        if "error" in query_lower and "error" in content_lower:
            explanations.append("error handling")
        elif "test" in query_lower and "test" in content_lower:
            explanations.append("test code")
        elif "config" in query_lower and ("config" in content_lower or "setting" in content_lower):
            explanations.append("configuration")
        
        return " | ".join(explanations)
    
    def _apply_importance_boost(self, results: List[SemanticResult]) -> List[SemanticResult]:
        """Apply importance scoring to results"""
        for result in results:
            # Find corresponding chunk
            chunk = None
            for c in self.chunks:
                if c.id == f"{result.file_path}:{result.symbol_names[0] if result.symbol_names else ''}":
                    chunk = c
                    break
            
            if chunk and chunk.importance_score > 0:
                # Boost score based on importance
                result.score = result.score * (1 + chunk.importance_score)
        
        # Re-sort after boosting
        results.sort(key=lambda x: x.score, reverse=True)
        return results
    
    def get_similar_symbols(self, symbol_name: str, limit: int = 5) -> List[SemanticResult]:
        """Find symbols similar to a given symbol"""
        # Find the target symbol
        target_symbols = self.project_index.symbol_table.get(symbol_name, [])
        if not target_symbols:
            return []
        
        target_symbol = target_symbols[0]  # Use first match
        target_chunk = self._create_symbol_chunk(target_symbol)
        
        if not target_chunk:
            return []
        
        # Use the target chunk content as query
        return self.search(target_chunk.content, limit=limit)
    
    def expand_query(self, query: str) -> List[str]:
        """Expand query with related terms"""
        # This is a simplified implementation
        # In practice, you might use word embeddings or thesaurus APIs
        expansions = []
        
        query_lower = query.lower()
        
        # Common code-related expansions
        expansions_map = {
            "function": ["method", "procedure", "def", "func"],
            "class": ["type", "struct", "interface"],
            "error": ["exception", "fail", "issue", "problem"],
            "test": ["testing", "spec", "verify"],
            "config": ["configuration", "settings", "options"],
            "api": ["endpoint", "service", "interface"],
            "database": ["db", "storage", "persistence"],
            "ui": ["interface", "frontend", "gui"],
            "auth": ["authentication", "login", "security"],
        }
        
        for term, related in expansions_map.items():
            if term in query_lower:
                for related_term in related:
                    expanded_query = query.replace(term, related_term)
                    if expanded_query != query:
                        expansions.append(expanded_query)
        
        return expansions

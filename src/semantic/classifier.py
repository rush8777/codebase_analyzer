"""
Answerability classifier for chunk filtering and ranking
"""

from typing import Dict, List, Optional
from dataclasses import dataclass
from enum import Enum

from core.models import Chunk, Symbol, ProjectIndex


class AnswerabilityClass(Enum):
    """Classification of chunks by their value for answering questions"""
    CORE_LOGIC = "core_logic"
    SUPPORT_LOGIC = "support_logic"
    CONFIG = "config"
    TEST = "test"
    GENERATED = "generated"
    UNKNOWN = "unknown"


@dataclass
class ClassificationSignals:
    """Signals used for answerability classification"""
    importance_score: float
    reference_count: int
    file_importance: float
    call_graph_depth: int
    is_public: bool
    is_exported: bool
    has_docstring: bool
    has_comments: bool
    symbol_count: int
    chunk_type: str
    file_path: str


class AnswerabilityClassifier:
    """Non-LLM heuristic classifier for chunk answerability"""
    
    def __init__(self):
        # Classification thresholds (tuned for typical codebases)
        self.thresholds = {
            'high_importance': 2.0,
            'medium_importance': 1.0,
            'low_importance': 0.5,
            'high_references': 5,
            'medium_references': 2,
            'high_file_importance': 1.5,
            'medium_file_importance': 1.0
        }
    
    def _extract_signals(self, chunk: Chunk, project_index: ProjectIndex) -> ClassificationSignals:
        """Extract classification signals from chunk and project context"""
        # Get file importance
        file_importance = project_index.file_importance.get(chunk.file_path, 0.0)
        
        # Calculate call graph depth (how central this chunk is)
        call_graph_depth = self._calculate_call_graph_depth(chunk, project_index)
        
        # Get reference count for symbols in this chunk
        reference_count = self._get_reference_count(chunk, project_index)
        
        # Check if symbols are public/exported
        is_public = self._is_public_chunk(chunk, project_index)
        is_exported = self._is_exported_chunk(chunk, project_index)
        
        # Check documentation
        has_docstring = bool(chunk.attached_docstrings)
        has_comments = bool(chunk.attached_comments)
        
        return ClassificationSignals(
            importance_score=chunk.importance_score,
            reference_count=reference_count,
            file_importance=file_importance,
            call_graph_depth=call_graph_depth,
            is_public=is_public,
            is_exported=is_exported,
            has_docstring=has_docstring,
            has_comments=has_comments,
            symbol_count=len(chunk.symbol_names),
            chunk_type=chunk.chunk_type,
            file_path=str(chunk.file_path)
        )
    
    def _calculate_call_graph_depth(self, chunk: Chunk, project_index: ProjectIndex) -> int:
        """Calculate how central this chunk is in the call graph"""
        depth = 0
        
        for symbol_name in chunk.symbol_names:
            # Count callers (how many things call this)
            callers = project_index.detailed_call_graph.get(f"{symbol_name}:{chunk.file_path}", [])
            depth += len(callers)
            
            # Count callees (how many things this calls)
            for symbol in project_index.symbol_table.get(symbol_name, []):
                callees = project_index.detailed_call_graph.get(f"{symbol.name}:{symbol.file_path}", [])
                depth += len(callees)
        
        return depth
    
    def _get_reference_count(self, chunk: Chunk, project_index: ProjectIndex) -> int:
        """Get total reference count for symbols in this chunk"""
        total_refs = 0
        
        for symbol_name in chunk.symbol_names:
            references = project_index.reference_graph.get(symbol_name, [])
            # Count non-definition references
            usage_refs = [r for r in references if r.reference_type.value != "definition"]
            total_refs += len(usage_refs)
        
        return total_refs
    
    def _is_public_chunk(self, chunk: Chunk, project_index: ProjectIndex) -> bool:
        """Check if chunk contains public symbols"""
        for symbol_name in chunk.symbol_names:
            symbols = project_index.symbol_table.get(symbol_name, [])
            for symbol in symbols:
                if symbol.file_path == chunk.file_path and symbol.visibility == "public":
                    return True
        return False
    
    def _is_exported_chunk(self, chunk: Chunk, project_index: ProjectIndex) -> bool:
        """Check if chunk contains exported symbols"""
        for symbol_name in chunk.symbol_names:
            symbols = project_index.symbol_table.get(symbol_name, [])
            for symbol in symbols:
                if symbol.file_path == chunk.file_path and symbol.is_exported:
                    return True
        return False
    
    def _is_test_file(self, file_path: str) -> bool:
        """Check if this is a test file"""
        path_lower = file_path.lower()
        return any(indicator in path_lower for indicator in [
            'test_', '_test.py', '/tests/', '/test/', 'conftest.py'
        ])
    
    def _is_config_file(self, file_path: str) -> bool:
        """Check if this is a configuration file"""
        path_lower = file_path.lower()
        return any(indicator in path_lower for indicator in [
            'config', 'settings', '.env', 'setup.py', 'requirements'
        ])
    
    def _is_generated_file(self, file_path: str) -> bool:
        """Check if this is a generated file"""
        path_lower = file_path.lower()
        return any(indicator in path_lower for indicator in [
            '__pycache__', 'migrations/', 'build/', 'dist/', '.git/'
        ])
    
    def classify_chunk(self, chunk: Chunk, project_index: ProjectIndex) -> AnswerabilityClass:
        """Classify a chunk's answerability"""
        signals = self._extract_signals(chunk, project_index)
        
        # Quick filters for special file types
        if self._is_test_file(signals.file_path):
            return AnswerabilityClass.TEST
        
        if self._is_config_file(signals.file_path):
            return AnswerabilityClass.CONFIG
        
        if self._is_generated_file(signals.file_path):
            return AnswerabilityClass.GENERATED
        
        # Core logic classification
        if self._is_core_logic(signals):
            return AnswerabilityClass.CORE_LOGIC
        
        # Support logic classification
        if self._is_support_logic(signals):
            return AnswerabilityClass.SUPPORT_LOGIC
        
        return AnswerabilityClass.UNKNOWN
    
    def _is_core_logic(self, signals: ClassificationSignals) -> bool:
        """Determine if this is core logic based on signals"""
        # High importance indicators
        high_importance = (
            signals.importance_score >= self.thresholds['high_importance'] or
            signals.reference_count >= self.thresholds['high_references'] or
            signals.file_importance >= self.thresholds['high_file_importance']
        )
        
        # Public/exported symbols with documentation
        public_documented = (
            (signals.is_public or signals.is_exported) and
            signals.has_docstring and
            signals.importance_score >= self.thresholds['medium_importance']
        )
        
        # Complex central symbols
        central_complex = (
            signals.call_graph_depth >= 3 and
            signals.importance_score >= self.thresholds['medium_importance']
        )
        
        return high_importance or public_documented or central_complex
    
    def _is_support_logic(self, signals: ClassificationSignals) -> bool:
        """Determine if this is support logic"""
        # Medium importance indicators
        medium_importance = (
            signals.importance_score >= self.thresholds['low_importance'] or
            signals.reference_count >= self.thresholds['medium_references'] or
            signals.file_importance >= self.thresholds['medium_file_importance']
        )
        
        # Any public symbol
        has_public = signals.is_public or signals.is_exported
        
        # Has some documentation
        has_docs = signals.has_docstring or signals.has_comments
        
        return medium_importance and (has_public or has_docs)
    
    def get_answerability_weight(self, answerability_class: AnswerabilityClass) -> float:
        """Get ranking weight for answerability class"""
        weights = {
            AnswerabilityClass.CORE_LOGIC: 1.0,
            AnswerabilityClass.SUPPORT_LOGIC: 0.7,
            AnswerabilityClass.CONFIG: 0.4,
            AnswerabilityClass.TEST: 0.3,
            AnswerabilityClass.GENERATED: 0.1,
            AnswerabilityClass.UNKNOWN: 0.2
        }
        return weights.get(answerability_class, 0.2)
    
    def classify_chunks(self, chunks: List[Chunk], project_index: ProjectIndex) -> Dict[str, AnswerabilityClass]:
        """Classify multiple chunks"""
        classifications = {}
        
        for chunk in chunks:
            classification = self.classify_chunk(chunk, project_index)
            classifications[chunk.id] = classification
        
        return classifications
    
    def filter_chunks(self, chunks: List[Chunk], 
                     project_index: ProjectIndex,
                     min_class: AnswerabilityClass = AnswerabilityClass.SUPPORT_LOGIC) -> List[Chunk]:
        """Filter chunks by minimum answerability class"""
        # Define class hierarchy
        class_hierarchy = {
            AnswerabilityClass.CORE_LOGIC: 5,
            AnswerabilityClass.SUPPORT_LOGIC: 4,
            AnswerabilityClass.CONFIG: 3,
            AnswerabilityClass.TEST: 2,
            AnswerabilityClass.GENERATED: 1,
            AnswerabilityClass.UNKNOWN: 0
        }
        
        min_level = class_hierarchy.get(min_class, 0)
        
        filtered_chunks = []
        for chunk in chunks:
            classification = self.classify_chunk(chunk, project_index)
            chunk_level = class_hierarchy.get(classification, 0)
            
            if chunk_level >= min_level:
                filtered_chunks.append(chunk)
        
        return filtered_chunks

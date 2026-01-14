"""
Clean backend APIs for navigation and search operations
"""

from pathlib import Path
from typing import List, Dict, Optional, Any
from dataclasses import dataclass

from core.models import ProjectIndex, Symbol, ReferenceType
from core.indexer import CodebaseIndexer


@dataclass
class SearchResult:
    """Standardized search result"""
    id: str
    name: str
    type: str
    file_path: str
    position: Dict[str, int]
    confidence: float
    context: str = ""
    metadata: Dict[str, Any] = None


@dataclass
class DefinitionResult:
    """Result of go-to-definition operation"""
    symbol_id: str
    name: str
    type: str
    file_path: str
    position: Dict[str, int]
    confidence: float
    importance_score: float
    docstring: Optional[str] = None


@dataclass
class ReferenceResult:
    """Result of find-references operation"""
    symbol_name: str
    file_path: str
    position: Dict[str, int]
    reference_type: str
    confidence: float
    context: str = ""


@dataclass
class CallRelation:
    """Represents a call relationship"""
    caller_symbol_id: str
    callee_symbol_id: str
    file_path: str
    position: Dict[str, int]
    call_type: str
    confidence: float


class NavigationAPI:
    """High-level API for code navigation operations"""
    
    def __init__(self, project_index: ProjectIndex):
        self.project_index = project_index
        self.indexer = CodebaseIndexer(project_index.root_path)
        self.indexer.project_index = project_index  # Use existing index
    
    def go_to_definition(self, symbol_name: str, 
                        current_file: Optional[str] = None,
                        position: Optional[Dict[str, int]] = None) -> List[DefinitionResult]:
        """
        Go to definition of a symbol
        
        Args:
            symbol_name: Name of the symbol to find
            current_file: Current file path (for disambiguation)
            position: Current position in file (for disambiguation)
        
        Returns:
            List of possible definitions, ranked by relevance
        """
        # Use the indexer's enhanced go_to_definition
        raw_results = self.indexer.go_to_definition(symbol_name)
        
        results = []
        for result in raw_results:
            # Get the full symbol for additional info
            symbol = self._get_symbol_by_id(result["symbol_id"])
            if not symbol:
                continue
            
            def_result = DefinitionResult(
                symbol_id=result["symbol_id"],
                name=result["name"],
                type=result["type"],
                file_path=result["file_path"],
                position=result["position"],
                confidence=result["confidence"],
                importance_score=result.get("importance_score", 0.0),
                docstring=symbol.docstring
            )
            results.append(def_result)
        
        # If multiple results, rank by relevance
        if len(results) > 1:
            results = self._rank_definition_results(results, current_file, position)
        
        return results
    
    def find_references(self, symbol_name: str, 
                       include_definitions: bool = True) -> List[ReferenceResult]:
        """
        Find all references to a symbol
        
        Args:
            symbol_name: Name of the symbol
            include_definitions: Whether to include definition references
        
        Returns:
            List of all references to the symbol
        """
        raw_results = self.indexer.find_references(symbol_name)
        
        results = []
        for result in raw_results:
            if not include_definitions and result["type"] == "definition":
                continue
            
            ref_result = ReferenceResult(
                symbol_name=result["symbol_name"],
                file_path=result["file_path"],
                position=result["position"],
                reference_type=result["type"],
                confidence=result["confidence"],
                context=result.get("context", "")
            )
            results.append(ref_result)
        
        return results
    
    def get_callers(self, symbol_name: str) -> List[CallRelation]:
        """
        Get all callers of a function/symbol
        
        Args:
            symbol_name: Name of the symbol to find callers for
        
        Returns:
            List of call relationships where this symbol is the callee
        """
        # Try to find the full symbol ID first
        symbol_id = self._resolve_symbol_id(symbol_name)
        if not symbol_id:
            return []
        
        raw_results = self.indexer.get_callers(symbol_id)
        
        results = []
        for result in raw_results:
            call_rel = CallRelation(
                caller_symbol_id=result["caller_symbol_id"],
                callee_symbol_id=result.get("callee_symbol_id", symbol_id),
                file_path=result["file_path"],
                position=result["position"],
                call_type=result["call_type"],
                confidence=result["confidence"]
            )
            results.append(call_rel)
        
        return results
    
    def get_callees(self, symbol_name: str) -> List[CallRelation]:
        """
        Get all functions/symbols called by this symbol
        
        Args:
            symbol_name: Name of the symbol to find callees for
        
        Returns:
            List of call relationships where this symbol is the caller
        """
        # Try to find the full symbol ID first
        symbol_id = self._resolve_symbol_id(symbol_name)
        if not symbol_id:
            return []
        
        raw_results = self.indexer.get_callees(symbol_id)
        
        results = []
        for result in raw_results:
            call_rel = CallRelation(
                caller_symbol_id=symbol_id,
                callee_symbol_id=result["callee_symbol_id"],
                file_path=result["file_path"],
                position=result["position"],
                call_type=result["call_type"],
                confidence=result["confidence"]
            )
            results.append(call_rel)
        
        return results
    
    def get_call_hierarchy(self, symbol_name: str) -> Dict[str, List[CallRelation]]:
        """
        Get complete call hierarchy for a symbol
        
        Args:
            symbol_name: Name of the symbol
        
        Returns:
            Dictionary with 'callers' and 'callees' keys
        """
        return {
            "callers": self.get_callers(symbol_name),
            "callees": self.get_callees(symbol_name)
        }


class SearchAPI:
    """High-level API for search operations"""
    
    def __init__(self, project_index: ProjectIndex):
        self.project_index = project_index
        self.indexer = CodebaseIndexer(project_index.root_path)
        self.indexer.project_index = project_index
    
    def search_symbols(self, query: str, 
                       symbol_type: Optional[str] = None,
                       limit: int = 20) -> List[SearchResult]:
        """
        Search for symbols by name
        
        Args:
            query: Search query (supports substring matching)
            symbol_type: Filter by symbol type (function, class, method, etc.)
            limit: Maximum number of results
        
        Returns:
            List of matching symbols
        """
        raw_results = self.indexer.search_symbols(query, limit)
        
        results = []
        for result in raw_results:
            if symbol_type and result["type"] != symbol_type:
                continue
            
            search_result = SearchResult(
                id=result["symbol_id"],
                name=result["name"],
                type=result["type"],
                file_path=result["file_path"],
                position=result["position"],
                confidence=1.0,  # Exact matches have high confidence
                metadata={
                    "importance_score": result.get("importance_score", 0.0),
                    "reference_count": result.get("reference_count", 0)
                }
            )
            results.append(search_result)
        
        return results
    
    def search_files(self, query: str, limit: int = 20) -> List[SearchResult]:
        """
        Search for files by name
        
        Args:
            query: Search query (supports substring matching)
            limit: Maximum number of results
        
        Returns:
            List of matching files
        """
        raw_results = self.indexer.search_files(query, limit)
        
        results = []
        for result in raw_results:
            search_result = SearchResult(
                id=result["file_path"],
                name=result["name"],
                type="file",
                file_path=result["file_path"],
                position={"line": 1, "column": 1},
                confidence=1.0,
                metadata={
                    "language": result["language"],
                    "symbol_count": result["symbol_count"],
                    "importance_score": result.get("importance_score", 0.0)
                }
            )
            results.append(search_result)
        
        return results
    
    def get_top_symbols(self, limit: int = 50, 
                       symbol_type: Optional[str] = None) -> List[SearchResult]:
        """
        Get top symbols by importance score
        
        Args:
            limit: Maximum number of results
            symbol_type: Filter by symbol type
        
        Returns:
            List of most important symbols
        """
        raw_results = self.indexer.get_top_symbols(limit, symbol_type)
        
        results = []
        for result in raw_results:
            search_result = SearchResult(
                id=result["symbol_id"],
                name=result["name"],
                type=result["type"],
                file_path=result["file_path"],
                position=result["position"],
                confidence=1.0,
                metadata={
                    "importance_score": result.get("importance_score", 0.0),
                    "reference_count": result.get("reference_count", 0),
                    "dependency_centrality": result.get("dependency_centrality", 0.0)
                }
            )
            results.append(search_result)
        
        return results
    
    def get_important_files(self, limit: int = 20) -> List[SearchResult]:
        """
        Get most important files by importance score
        
        Args:
            limit: Maximum number of results
        
        Returns:
            List of most important files
        """
        important_files = self.indexer.symbol_ranker.get_important_files(limit)
        
        results = []
        for file_path in important_files:
            file_index = self.project_index.files.get(file_path)
            if not file_index:
                continue
            
            search_result = SearchResult(
                id=str(file_path),
                name=file_path.name,
                type="file",
                file_path=str(file_path),
                position={"line": 1, "column": 1},
                confidence=1.0,
                metadata={
                    "language": file_index.language,
                    "symbol_count": len(file_index.symbols),
                    "importance_score": self.project_index.file_importance.get(file_path, 0.0)
                }
            )
            results.append(search_result)
        
        return results


class CodebaseAPI:
    """Unified API combining navigation and search"""
    
    def __init__(self, project_index: ProjectIndex):
        self.project_index = project_index
        self.navigation = NavigationAPI(project_index)
        self.search = SearchAPI(project_index)
    
    def get_project_stats(self) -> Dict[str, Any]:
        """Get overall project statistics"""
        return {
            "total_files": self.project_index.total_files,
            "total_symbols": self.project_index.total_symbols,
            "languages": list(self.project_index.languages),
            "total_chunks": sum(len(file_index.chunks) for file_index in self.project_index.files.values()),
            "total_references": sum(len(refs) for refs in self.project_index.reference_graph.values()),
            "total_call_relationships": sum(len(calls) for calls in self.project_index.detailed_call_graph.values())
        }
    
    def get_file_structure(self, file_path: str) -> Dict[str, Any]:
        """Get detailed structure of a specific file"""
        path = Path(file_path)
        file_index = self.project_index.files.get(path)
        
        if not file_index:
            return {"error": "File not found"}
        
        return {
            "file_path": str(file_path),
            "language": file_index.language,
            "symbols": [
                {
                    "name": symbol.name,
                    "type": symbol.symbol_type.value,
                    "position": {
                        "line": symbol.range.start.line,
                        "column": symbol.range.start.column
                    },
                    "importance_score": symbol.importance_score,
                    "parent_symbol": symbol.parent_symbol,
                    "docstring": symbol.docstring
                }
                for symbol in file_index.symbols
            ],
            "imports": [
                {
                    "source": imp.source,
                    "imported_names": imp.imported_names,
                    "alias_map": imp.alias_map
                }
                for imp in file_index.imports
            ],
            "chunks_count": len(file_index.chunks),
            "dependencies": [str(dep) for dep in file_index.dependencies]
        }
    
    # Delegate methods to sub-APIs
    def go_to_definition(self, *args, **kwargs):
        return self.navigation.go_to_definition(*args, **kwargs)
    
    def find_references(self, *args, **kwargs):
        return self.navigation.find_references(*args, **kwargs)
    
    def get_callers(self, *args, **kwargs):
        return self.navigation.get_callers(*args, **kwargs)
    
    def get_callees(self, *args, **kwargs):
        return self.navigation.get_callees(*args, **kwargs)
    
    def get_call_hierarchy(self, *args, **kwargs):
        return self.navigation.get_call_hierarchy(*args, **kwargs)
    
    def search_symbols(self, *args, **kwargs):
        return self.search.search_symbols(*args, **kwargs)
    
    def search_files(self, *args, **kwargs):
        return self.search.search_files(*args, **kwargs)
    
    def get_top_symbols(self, *args, **kwargs):
        return self.search.get_top_symbols(*args, **kwargs)
    
    def get_important_files(self, *args, **kwargs):
        return self.search.get_important_files(*args, **kwargs)


# Helper methods for NavigationAPI
def _get_symbol_by_id(self, symbol_id: str) -> Optional[Symbol]:
    """Get symbol by its full ID"""
    if ':' in symbol_id:
        name, file_path = symbol_id.split(':', 1)
        file_path = Path(file_path)
        
        symbols = self.project_index.symbol_table.get(name, [])
        for symbol in symbols:
            if symbol.file_path == file_path:
                return symbol
    
    return None


def _resolve_symbol_id(self, symbol_name: str) -> Optional[str]:
    """Resolve symbol name to full ID (pick the most important one if multiple)"""
    symbols = self.project_index.symbol_table.get(symbol_name, [])
    if not symbols:
        return None
    
    # Sort by importance score and pick the best one
    symbols.sort(key=lambda s: s.importance_score, reverse=True)
    return f"{symbols[0].name}:{symbols[0].file_path}"


def _rank_definition_results(self, results: List[DefinitionResult], 
                           current_file: Optional[str], 
                           position: Optional[Dict[str, int]]) -> List[DefinitionResult]:
    """Rank definition results by relevance"""
    if not current_file:
        return results
    
    # Prioritize results in current file
    current_file_results = [r for r in results if r.file_path == current_file]
    other_results = [r for r in results if r.file_path != current_file]
    
    # Within current file, prioritize by proximity to position
    if position and current_file_results:
        current_line = position.get("line", 0)
        current_file_results.sort(key=lambda r: abs(r.position["line"] - current_line))
    
    return current_file_results + other_results


# Add helper methods to NavigationAPI
NavigationAPI._get_symbol_by_id = _get_symbol_by_id
NavigationAPI._resolve_symbol_id = _resolve_symbol_id
NavigationAPI._rank_definition_results = _rank_definition_results

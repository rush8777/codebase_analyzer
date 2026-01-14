"""
Fuzzy search for files and symbols
"""

from pathlib import Path
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
import re
from core.models import Symbol, Chunk, ProjectIndex
from rapidfuzz import fuzz, process


@dataclass
class SearchResult:
    """Result of a fuzzy search"""
    name: str
    file_path: Path
    match_type: str  # "file" or "symbol"
    score: float
    position: Optional[Tuple[int, int]] = None  # (line, column) for symbols
    symbol_type: Optional[str] = None
    context: str = ""


class FuzzySearchEngine:
    """Handles fuzzy searching of files and symbols"""
    
    def __init__(self, project_index):
        self.project_index = project_index
        self._build_search_indexes()
    
    def _build_search_indexes(self):
        """Build search indexes for fast fuzzy matching"""
        self.file_names = []
        self.file_paths = []
        
        # Build file index
        for file_path in self.project_index.files.keys():
            self.file_names.append(file_path.name)
            self.file_paths.append(file_path)
        
        # Build symbol index
        self.symbol_names = []
        self.symbol_data = []
        
        for symbol_name, symbols in self.project_index.symbol_table.items():
            for symbol in symbols:
                self.symbol_names.append(symbol_name)
                self.symbol_data.append({
                    'symbol': symbol,
                    'file_path': symbol.file_path,
                    'type': symbol.symbol_type.value,
                    'position': (symbol.range.start.line, symbol.range.start.column)
                })
    
    def search_files(self, query: str, limit: int = 20) -> List[SearchResult]:
        """Fuzzy search for files"""
        if not query:
            return []
        
        # Use rapidfuzz for fuzzy matching
        results = process.extract(
            query,
            self.file_names,
            scorer=fuzz.WRatio,
            limit=limit
        )
        
        search_results = []
        for filename, score in results:
            if score > 30:  # Minimum score threshold
                file_path = self.file_paths[self.file_names.index(filename)]
                result = SearchResult(
                    name=filename,
                    file_path=file_path,
                    match_type="file",
                    score=score / 100.0,
                    context=str(file_path.relative_to(self.project_index.root_path))
                )
                search_results.append(result)
        
        # Sort by score (descending)
        search_results.sort(key=lambda x: x.score, reverse=True)
        return search_results
    
    def search_symbols(self, query: str, limit: int = 20) -> List[SearchResult]:
        """Fuzzy search for symbols"""
        if not query:
            return []
        
        # Use rapidfuzz for fuzzy matching
        results = process.extract(
            query,
            self.symbol_names,
            scorer=fuzz.WRatio,
            limit=limit
        )
        
        search_results = []
        for symbol_name, score in results:
            if score > 30:  # Minimum score threshold
                # Find all symbols with this name
                matching_symbols = [s for s in self.symbol_data if s['symbol'].name == symbol_name]
                
                for symbol_info in matching_symbols:
                    symbol = symbol_info['symbol']
                    result = SearchResult(
                        name=symbol_name,
                        file_path=symbol_info['file_path'],
                        match_type="symbol",
                        score=score / 100.0,
                        position=symbol_info['position'],
                        symbol_type=symbol_info['type'],
                        context=self._get_symbol_context(symbol)
                    )
                    search_results.append(result)
        
        # Sort by score (descending) and then by relevance
        search_results.sort(key=lambda x: (-x.score, -self._get_symbol_relevance(x)))
        return search_results[:limit]
    
    def search_all(self, query: str, limit: int = 20) -> List[SearchResult]:
        """Search both files and symbols"""
        file_results = self.search_files(query, limit // 2)
        symbol_results = self.search_symbols(query, limit // 2)
        
        # Combine and sort
        all_results = file_results + symbol_results
        all_results.sort(key=lambda x: (-x.score, -self._get_overall_relevance(x)))
        
        return all_results[:limit]
    
    def search_by_pattern(self, pattern: str, search_type: str = "all") -> List[SearchResult]:
        """Search using regex patterns"""
        try:
            regex = re.compile(pattern, re.IGNORECASE)
        except re.error:
            return []
        
        results = []
        
        if search_type in ["all", "files"]:
            # Search file names
            for i, filename in enumerate(self.file_names):
                if regex.search(filename):
                    file_path = self.file_paths[i]
                    result = SearchResult(
                        name=filename,
                        file_path=file_path,
                        match_type="file",
                        score=1.0,
                        context=str(file_path.relative_to(self.project_index.root_path))
                    )
                    results.append(result)
        
        if search_type in ["all", "symbols"]:
            # Search symbol names
            for symbol_info in self.symbol_data:
                symbol = symbol_info['symbol']
                if regex.search(symbol.name):
                    result = SearchResult(
                        name=symbol.name,
                        file_path=symbol_info['file_path'],
                        match_type="symbol",
                        score=1.0,
                        position=symbol_info['position'],
                        symbol_type=symbol_info['type'],
                        context=self._get_symbol_context(symbol)
                    )
                    results.append(result)
        
        return results
    
    def _get_symbol_context(self, symbol) -> str:
        """Get context string for a symbol"""
        context_parts = []
        
        if symbol.parent_symbol:
            context_parts.append(symbol.parent_symbol)
        
        # Add file name (relative to project root)
        relative_path = symbol.file_path.relative_to(self.project_index.root_path)
        context_parts.append(str(relative_path))
        
        return " → ".join(context_parts)
    
    def _get_symbol_relevance(self, result: SearchResult) -> int:
        """Calculate relevance score for symbol ranking"""
        relevance = 0
        
        # Public symbols are more relevant
        if result.symbol_type in ["function", "class", "method"]:
            relevance += 10
        
        # Exported symbols are more relevant
        # (This would need to be implemented based on language-specific export detection)
        
        # Symbols in root directories might be more important
        if len(result.file_path.parts) <= 3:  # Shallow directory structure
            relevance += 5
        
        return relevance
    
    def _get_overall_relevance(self, result: SearchResult) -> int:
        """Calculate overall relevance for mixed file/symbol results"""
        relevance = 0
        
        # Symbols are generally more relevant than files
        if result.match_type == "symbol":
            relevance += 5
        
        # Add symbol-specific relevance
        if result.match_type == "symbol":
            relevance += self._get_symbol_relevance(result)
        
        return relevance
    
    def get_suggestions(self, partial_query: str, limit: int = 10) -> List[str]:
        """Get autocomplete suggestions for partial query"""
        if not partial_query:
            return []
        
        suggestions = set()
        
        # Get file name suggestions
        file_results = process.extract(
            partial_query,
            self.file_names,
            scorer=fuzz.partial_ratio,
            limit=limit
        )
        
        for filename, score in file_results:
            if score > 60:
                suggestions.add(filename)
        
        # Get symbol name suggestions
        symbol_results = process.extract(
            partial_query,
            self.symbol_names,
            scorer=fuzz.partial_ratio,
            limit=limit
        )
        
        for symbol_name, score in symbol_results:
            if score > 60:
                suggestions.add(symbol_name)
        
        return list(suggestions)[:limit]

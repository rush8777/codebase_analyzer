"""
Symbol importance and ranking heuristics for Cursor-level intelligence
"""

import math
from pathlib import Path
from typing import List, Dict, Set, Optional
from dataclasses import dataclass

from .models import Symbol, ReferenceType, ProjectIndex


@dataclass
class RankingFactors:
    """Factors that influence symbol ranking"""
    is_exported: float = 2.0      # Exported symbols are more important
    is_public: float = 1.5        # Public symbols over private
    reference_count_weight: float = 0.1  # Each reference adds importance
    dependency_centrality_weight: float = 0.3  # Central in dependency graph
    file_importance_weight: float = 0.2  # Important files contain important symbols
    docstring_presence: float = 1.2  # Documented symbols are more important
    complexity_bonus: float = 0.1   # Complex symbols might be important


class SymbolRanker:
    """Calculates importance scores for symbols and chunks"""
    
    def __init__(self, factors: Optional[RankingFactors] = None):
        self.factors = factors or RankingFactors()
        self.project_index: Optional[ProjectIndex] = None
    
    def rank_project_symbols(self, project_index: ProjectIndex) -> ProjectIndex:
        """Rank all symbols in a project"""
        self.project_index = project_index
        
        # Calculate file importance first
        self._calculate_file_importance()
        
        # Rank symbols
        for file_path, file_index in project_index.files.items():
            for symbol in file_index.symbols:
                symbol.importance_score = self._calculate_symbol_importance(symbol)
                project_index.symbol_ranks[f"{symbol.name}:{symbol.file_path}"] = symbol.importance_score
        
        # Update reference counts
        self._update_reference_counts()
        
        # Calculate dependency centrality
        self._calculate_dependency_centrality()
        
        return project_index
    
    def _calculate_symbol_importance(self, symbol: Symbol) -> float:
        """Calculate importance score for a single symbol"""
        score = 1.0  # Base score
        
        # Export/Public bonus
        if symbol.is_exported:
            score *= self.factors.is_exported
        elif symbol.visibility == "public":
            score *= self.factors.is_public
        
        # Reference count (will be updated later)
        score += symbol.reference_count * self.factors.reference_count_weight
        
        # Dependency centrality (will be updated later)
        score += symbol.dependency_centrality * self.factors.dependency_centrality_weight
        
        # File importance
        file_score = self.project_index.file_importance.get(symbol.file_path, 1.0)
        score *= (1.0 + file_score * self.factors.file_importance_weight)
        
        # Documentation bonus
        if symbol.docstring and len(symbol.docstring.strip()) > 10:
            score *= self.factors.docstring_presence
        
        # Complexity bonus (based on parameters, etc.)
        complexity = len(symbol.parameters)
        if symbol.symbol_type.value == "class":
            complexity += len(symbol.children) * 0.5
        score += complexity * self.factors.complexity_bonus
        
        # Symbol type weighting
        type_weights = {
            "class": 1.5,
            "function": 1.2,
            "method": 1.1,
            "variable": 0.8,
            "constant": 0.9
        }
        score *= type_weights.get(symbol.symbol_type.value, 1.0)
        
        return min(score, 10.0)  # Cap at 10 for normalization
    
    def _calculate_file_importance(self):
        """Calculate importance scores for files"""
        if not self.project_index:
            return
        
        for file_path, file_index in self.project_index.files.items():
            score = 1.0
            
            # Files with more symbols might be more important
            symbol_count = len(file_index.symbols)
            score += math.log(symbol_count + 1) * 0.1
            
            # Files that are imported by many others are important
            importers = 0
            for other_file_path, other_file_index in self.project_index.files.items():
                if file_path in other_file_index.dependencies:
                    importers += 1
            
            if importers > 0:
                score += math.log(importers + 1) * 0.3
            
            # Files with exported symbols are more important
            exported_count = len([s for s in file_index.symbols if s.is_exported])
            if exported_count > 0:
                score += exported_count * 0.2
            
            # Language-specific factors
            if file_index.language == "python":
                # Python files with __init__ might be packages
                if file_path.name == "__init__.py":
                    score *= 1.5
            
            self.project_index.file_importance[file_path] = min(score, 5.0)
    
    def _update_reference_counts(self):
        """Update reference counts for all symbols"""
        if not self.project_index:
            return
        
        # Reset counts
        for file_index in self.project_index.files.values():
            for symbol in file_index.symbols:
                symbol.reference_count = 0
        
        # Count references from reference graph
        for symbol_name, references in self.project_index.reference_graph.items():
            # Find all symbols with this name
            matching_symbols = []
            for file_index in self.project_index.files.values():
                matching_symbols.extend([s for s in file_index.symbols if s.name == symbol_name])
            
            # Count non-definition references
            usage_refs = [r for r in references if r.reference_type != ReferenceType.DEFINITION]
            
            for symbol in matching_symbols:
                symbol.reference_count = len(usage_refs)
    
    def _calculate_dependency_centrality(self):
        """Calculate how central each symbol is in the dependency graph"""
        if not self.project_index:
            return
        
        # Build symbol dependency graph
        symbol_dependencies: Dict[str, Set[str]] = {}
        symbol_dependents: Dict[str, Set[str]] = {}
        
        # Initialize
        for file_index in self.project_index.files.values():
            for symbol in file_index.symbols:
                symbol_id = f"{symbol.name}:{symbol.file_path}"
                symbol_dependencies[symbol_id] = set()
                symbol_dependents[symbol_id] = set()
        
        # Build relationships from detailed call graph
        for caller, calls in self.project_index.detailed_call_graph.items():
            for call_info in calls:
                callee = call_info.get("callee")
                if callee and caller in symbol_dependencies and callee in symbol_dependencies:
                    symbol_dependencies[caller].add(callee)
                    symbol_dependents[callee].add(caller)
        
        # Calculate centrality using PageRank-inspired algorithm
        centrality = {sid: 1.0 for sid in symbol_dependencies}
        
        # Simple iterative centrality calculation
        for _ in range(10):  # 10 iterations should be enough
            new_centrality = {}
            for symbol_id in symbol_dependencies:
                # Centrality = base + sum(centrality of dependents / out-degree of dependents)
                score = 0.15  # Base score (like PageRank damping)
                
                for dependent in symbol_dependents[symbol_id]:
                    out_degree = len(symbol_dependencies[dependent])
                    if out_degree > 0:
                        score += centrality[dependent] / out_degree
                
                new_centrality[symbol_id] = score
            
            centrality = new_centrality
        
        # Update symbols with centrality scores
        for file_index in self.project_index.files.values():
            for symbol in file_index.symbols:
                symbol_id = f"{symbol.name}:{symbol.file_path}"
                symbol.dependency_centrality = centrality.get(symbol_id, 0.0)
    
    def get_top_symbols(self, limit: int = 50, symbol_type: Optional[str] = None) -> List[Symbol]:
        """Get top N symbols by importance score"""
        if not self.project_index:
            return []
        
        all_symbols = []
        for file_index in self.project_index.files.values():
            all_symbols.extend(file_index.symbols)
        
        # Filter by type if specified
        if symbol_type:
            all_symbols = [s for s in all_symbols if s.symbol_type.value == symbol_type]
        
        # Sort by importance score
        all_symbols.sort(key=lambda s: s.importance_score, reverse=True)
        
        return all_symbols[:limit]
    
    def get_important_files(self, limit: int = 20) -> List[Path]:
        """Get most important files by importance score"""
        if not self.project_index:
            return []
        
        sorted_files = sorted(
            self.project_index.file_importance.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        return [path for path, _ in sorted_files[:limit]]

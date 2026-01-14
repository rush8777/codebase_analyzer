"""
Navigation functionality: go-to definition, find references, call hierarchy
"""

from pathlib import Path
from typing import List, Optional, Dict, Set
from dataclasses import dataclass

from core.models import Symbol, Reference, ReferenceType, ProjectIndex


@dataclass
class NavigationResult:
    """Result of a navigation operation"""
    symbol: Symbol
    file_path: Path
    position: tuple  # (line, column)
    confidence: float = 1.0
    context: str = ""


class NavigationEngine:
    """Handles navigation operations like go-to definition and find references"""
    
    def __init__(self, project_index: ProjectIndex):
        self.project_index = project_index
    
    def go_to_definition(self, symbol_name: str, 
                        current_file: Optional[Path] = None,
                        position: Optional[tuple] = None) -> List[NavigationResult]:
        """Find definition(s) of a symbol"""
        results = []
        
        # Get all symbols with this name
        symbols = self.project_index.symbol_table.get(symbol_name, [])
        
        # Filter for definitions (not just references)
        for symbol in symbols:
            # Check if this is actually a definition
            if self._is_definition(symbol):
                result = NavigationResult(
                    symbol=symbol,
                    file_path=symbol.file_path,
                    position=(symbol.range.start.line, symbol.range.start.column),
                    confidence=1.0,
                    context=self._get_context(symbol)
                )
                results.append(result)
        
        # If multiple definitions, try to find the most relevant one
        if len(results) > 1 and current_file:
            results = self._rank_definitions(results, current_file, position)
        
        return results
    
    def find_all_references(self, symbol_name: str) -> List[NavigationResult]:
        """Find all references to a symbol"""
        results = []
        
        # Get all references from the reference graph
        references = self.project_index.reference_graph.get(symbol_name, [])
        
        for ref in references:
            # Find the symbol at this reference location
            symbol = self._find_symbol_at_location(ref.file_path, ref.range.start)
            
            result = NavigationResult(
                symbol=symbol or Symbol(
                    name=symbol_name,
                    symbol_type=None,  # Unknown type for references
                    file_path=ref.file_path,
                    range=ref.range
                ),
                file_path=ref.file_path,
                position=(ref.range.start.line, ref.range.start.column),
                confidence=ref.confidence,
                context=ref.context
            )
            results.append(result)
        
        return results
    
    def get_call_hierarchy(self, function_name: str) -> Dict[str, List[NavigationResult]]:
        """Get call hierarchy for a function"""
        hierarchy = {
            "callers": [],  # Who calls this function
            "callees": []   # What this function calls
        }
        
        # Find callers
        callers = self.project_index.call_graph.get(function_name, set())
        for caller in callers:
            # Parse caller info to get file and line
            if ":" in caller:
                file_path_str, line_str = caller.rsplit(":", 1)
                file_path = Path(file_path_str)
                try:
                    line = int(line_str)
                    
                    # Find the calling function
                    calling_symbol = self._find_function_at_line(file_path, line)
                    if calling_symbol:
                        result = NavigationResult(
                            symbol=calling_symbol,
                            file_path=file_path,
                            position=(line, 0),
                            context=f"Called from {calling_symbol.name}"
                        )
                        hierarchy["callers"].append(result)
                except ValueError:
                    continue
        
        # Find callees (what this function calls)
        function_symbols = self.project_index.symbol_table.get(function_name, [])
        for func_symbol in function_symbols:
            if func_symbol.symbol_type.value in ["function", "method"]:
                # Analyze function body to find function calls
                callees = self._find_function_calls_in_symbol(func_symbol)
                hierarchy["callees"].extend(callees)
        
        return hierarchy
    
    def get_file_structure(self, file_path: Path) -> Dict:
        """Get hierarchical structure of symbols in a file"""
        file_index = self.project_index.files.get(file_path)
        if not file_index:
            return {}
        
        structure = {
            "file": str(file_path),
            "language": file_index.language,
            "symbols": [],
            "imports": [imp.source for imp in file_index.imports],
            "exports": file_index.exports
        }
        
        # Build hierarchical symbol tree
        symbol_tree = self._build_symbol_tree(file_index.symbols)
        structure["symbols"] = symbol_tree
        
        return structure
    
    def _is_definition(self, symbol: Symbol) -> bool:
        """Check if a symbol is a definition"""
        # Definitions are symbols that are actually declared (not just references)
        return symbol.symbol_type is not None
    
    def _get_context(self, symbol: Symbol) -> str:
        """Get context string for a symbol"""
        if symbol.parent_symbol:
            return f"{symbol.parent_symbol}.{symbol.name}"
        return symbol.name
    
    def _rank_definitions(self, definitions: List[NavigationResult], 
                         current_file: Path, position: Optional[tuple]) -> List[NavigationResult]:
        """Rank definitions by relevance"""
        # Prioritize definitions in the current file
        current_file_defs = [d for d in definitions if d.file_path == current_file]
        other_defs = [d for d in definitions if d.file_path != current_file]
        
        # Within current file, prioritize by proximity to position
        if position and current_file_defs:
            current_line = position[0]
            current_file_defs.sort(key=lambda d: abs(d.position[0] - current_line))
        
        return current_file_defs + other_defs
    
    def _find_symbol_at_location(self, file_path: Path, position) -> Optional[Symbol]:
        """Find symbol at a specific location in a file"""
        file_index = self.project_index.files.get(file_path)
        if not file_index:
            return None
        
        for symbol in file_index.symbols:
            if symbol.range.contains(position):
                return symbol
        
        return None
    
    def _find_function_at_line(self, file_path: Path, line: int) -> Optional[Symbol]:
        """Find function that contains a specific line"""
        file_index = self.project_index.files.get(file_path)
        if not file_index:
            return None
        
        for symbol in file_index.symbols:
            if (symbol.symbol_type.value in ["function", "method"] and
                symbol.range.start.line <= line <= symbol.range.end.line):
                return symbol
        
        return None
    
    def _find_function_calls_in_symbol(self, symbol: Symbol) -> List[NavigationResult]:
        """Find function calls within a symbol's body"""
        # This is a simplified implementation
        # In practice, you'd need to analyze the AST to find actual function calls
        callees = []
        
        # Look for symbols that might be called by this function
        for other_symbol_name, other_symbols in self.project_index.symbol_table.items():
            # Simple heuristic: if the other symbol name appears in this symbol's docstring
            # (this is very basic, real implementation would analyze AST)
            if (symbol.docstring and 
                other_symbol_name in symbol.docstring and
                other_symbol_name != symbol.name):
                
                for other_symbol in other_symbols:
                    if other_symbol.symbol_type.value in ["function", "method"]:
                        result = NavigationResult(
                            symbol=other_symbol,
                            file_path=other_symbol.file_path,
                            position=(other_symbol.range.start.line, other_symbol.range.start.column),
                            context=f"Called by {symbol.name}"
                        )
                        callees.append(result)
        
        return callees
    
    def _build_symbol_tree(self, symbols: List[Symbol]) -> List[Dict]:
        """Build hierarchical tree of symbols"""
        # Group symbols by parent
        root_symbols = []
        symbol_map = {s.name: s for s in symbols}
        
        for symbol in symbols:
            if not symbol.parent_symbol or symbol.parent_symbol not in symbol_map:
                # Root level symbol
                node = {
                    "name": symbol.name,
                    "type": symbol.symbol_type.value,
                    "range": {
                        "start": {"line": symbol.range.start.line, "column": symbol.range.start.column},
                        "end": {"line": symbol.range.end.line, "column": symbol.range.end.column}
                    },
                    "children": []
                }
                root_symbols.append(node)
            else:
                # Child symbol - would be attached to parent in a more complete implementation
                pass
        
        return root_symbols

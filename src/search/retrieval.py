"""
Contextual retrieval and snippet expansion
"""

from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

from core.models import Symbol, Range, Position, FileIndex


@dataclass
class RetrievedSnippet:
    """A retrieved code snippet with context"""
    content: str
    file_path: Path
    range: Range
    symbol_name: Optional[str] = None
    context_type: str = ""  # "definition", "usage", "surrounding", "related"
    confidence: float = 1.0
    metadata: Dict = None


class ContextualRetriever:
    """Handles contextual retrieval and smart snippet expansion"""
    
    def __init__(self, project_index):
        self.project_index = project_index
    
    def get_symbol_with_context(self, symbol_name: str, 
                               context_lines: int = 5,
                               include_imports: bool = True) -> List[RetrievedSnippet]:
        """Get symbol definition with surrounding context"""
        snippets = []
        
        symbols = self.project_index.symbol_table.get(symbol_name, [])
        
        for symbol in symbols:
            # Get the main definition
            main_snippet = self._get_symbol_definition(symbol)
            snippets.append(main_snippet)
            
            # Get surrounding context
            context_snippet = self._get_surrounding_context(symbol, context_lines)
            if context_snippet:
                snippets.append(context_snippet)
            
            # Get imports if requested
            if include_imports:
                import_snippet = self._get_related_imports(symbol)
                if import_snippet:
                    snippets.append(import_snippet)
            
            # Get related symbols
            related_snippets = self._get_related_symbols(symbol)
            snippets.extend(related_snippets)
        
        return snippets
    
    def get_usage_examples(self, symbol_name: str, 
                          max_examples: int = 5) -> List[RetrievedSnippet]:
        """Get usage examples for a symbol"""
        snippets = []
        
        references = self.project_index.reference_graph.get(symbol_name, [])
        
        # Filter for usage references (not definitions)
        usage_refs = [ref for ref in references if ref.reference_type.value == "usage"]
        
        # Limit to max_examples
        usage_refs = usage_refs[:max_examples]
        
        for ref in usage_refs:
            snippet = self._get_usage_snippet(ref)
            if snippet:
                snippets.append(snippet)
        
        return snippets
    
    def get_function_body(self, symbol_name: str) -> Optional[RetrievedSnippet]:
        """Get the complete body of a function"""
        symbols = self.project_index.symbol_table.get(symbol_name, [])
        
        for symbol in symbols:
            if symbol.symbol_type.value in ["function", "method"]:
                return self._get_function_body(symbol)
        
        return None
    
    def get_class_definition(self, class_name: str, 
                           include_methods: bool = True) -> List[RetrievedSnippet]:
        """Get class definition with optional methods"""
        snippets = []
        
        symbols = self.project_index.symbol_table.get(class_name, [])
        
        for symbol in symbols:
            if symbol.symbol_type.value == "class":
                # Get class definition
                class_snippet = self._get_symbol_definition(symbol)
                snippets.append(class_snippet)
                
                # Get methods if requested
                if include_methods:
                    method_snippets = self._get_class_methods(symbol)
                    snippets.extend(method_snippets)
        
        return snippets
    
    def expand_snippet(self, snippet: RetrievedSnippet, 
                      expansion_type: str = "smart") -> RetrievedSnippet:
        """Expand a snippet with additional context"""
        if expansion_type == "smart":
            return self._smart_expand(snippet)
        elif expansion_type == "full_function":
            return self._expand_to_full_function(snippet)
        elif expansion_type == "full_class":
            return self._expand_to_full_class(snippet)
        else:
            return snippet
    
    def _get_symbol_definition(self, symbol: Symbol) -> RetrievedSnippet:
        """Get the definition of a symbol"""
        content = self._read_file_range(symbol.file_path, symbol.range)
        
        return RetrievedSnippet(
            content=content,
            file_path=symbol.file_path,
            range=symbol.range,
            symbol_name=symbol.name,
            context_type="definition",
            confidence=1.0,
            metadata={
                "symbol_type": symbol.symbol_type.value,
                "visibility": symbol.visibility,
                "is_exported": symbol.is_exported
            }
        )
    
    def _get_surrounding_context(self, symbol: Symbol, 
                                context_lines: int) -> Optional[RetrievedSnippet]:
        """Get lines surrounding a symbol"""
        try:
            with open(symbol.file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            start_line = max(0, symbol.range.start.line - context_lines - 1)
            end_line = min(len(lines), symbol.range.end.line + context_lines)
            
            context_content = ''.join(lines[start_line:end_line])
            
            context_range = Range(
                start=Position(line=start_line + 1, column=0),
                end=Position(line=end_line, column=0)
            )
            
            return RetrievedSnippet(
                content=context_content,
                file_path=symbol.file_path,
                range=context_range,
                symbol_name=symbol.name,
                context_type="surrounding",
                confidence=0.8
            )
        except Exception:
            return None
    
    def _get_related_imports(self, symbol: Symbol) -> Optional[RetrievedSnippet]:
        """Get imports related to a symbol"""
        file_index = self.project_index.files.get(symbol.file_path)
        if not file_index or not file_index.imports:
            return None
        
        # Get all imports from the file
        import_lines = []
        for import_stmt in file_index.imports:
            import_content = self._read_file_range(import_stmt.file_path, import_stmt.range)
            import_lines.append(import_content.strip())
        
        if import_lines:
            imports_content = '\n'.join(import_lines)
            
            return RetrievedSnippet(
                content=imports_content,
                file_path=symbol.file_path,
                range=Range(
                    start=Position(line=1, column=0),
                    end=Position(line=1, column=0)
                ),
                symbol_name=symbol.name,
                context_type="imports",
                confidence=0.6
            )
        
        return None
    
    def _get_related_symbols(self, symbol: Symbol) -> List[RetrievedSnippet]:
        """Get symbols related to the given symbol"""
        related_snippets = []
        
        # Find symbols in the same file
        file_index = self.project_index.files.get(symbol.file_path)
        if not file_index:
            return related_snippets
        
        # Get symbols that are close in the file
        for other_symbol in file_index.symbols:
            if other_symbol.name == symbol.name:
                continue
            
            # Check if symbols are close to each other
            line_distance = abs(other_symbol.range.start.line - symbol.range.start.line)
            if line_distance <= 20:  # Within 20 lines
                snippet = self._get_symbol_definition(other_symbol)
                snippet.context_type = "related"
                snippet.confidence = 0.7
                related_snippets.append(snippet)
        
        return related_snippets[:3]  # Limit to 3 related symbols
    
    def _get_usage_snippet(self, reference) -> Optional[RetrievedSnippet]:
        """Get a usage snippet from a reference"""
        content = self._read_file_range(reference.file_path, reference.range)
        
        return RetrievedSnippet(
            content=content,
            file_path=reference.file_path,
            range=reference.range,
            symbol_name=reference.symbol_name,
            context_type="usage",
            confidence=reference.confidence,
            metadata={"reference_type": reference.reference_type.value}
        )
    
    def _get_function_body(self, symbol: Symbol) -> Optional[RetrievedSnippet]:
        """Get the complete body of a function"""
        if symbol.symbol_type.value not in ["function", "method"]:
            return None
        
        # Try to read the entire function
        try:
            with open(symbol.file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # This is a simplified approach - in practice you'd need proper AST parsing
            # to find the exact function boundaries
            start_line = symbol.range.start.line - 1
            end_line = symbol.range.end.line
            
            if end_line <= len(lines):
                function_content = ''.join(lines[start_line:end_line])
                
                return RetrievedSnippet(
                    content=function_content,
                    file_path=symbol.file_path,
                    range=Range(
                        start=symbol.range.start,
                        end=symbol.range.end
                    ),
                    symbol_name=symbol.name,
                    context_type="function_body",
                    confidence=1.0
                )
        except Exception:
            pass
        
        return None
    
    def _get_class_methods(self, class_symbol: Symbol) -> List[RetrievedSnippet]:
        """Get methods of a class"""
        method_snippets = []
        
        file_index = self.project_index.files.get(class_symbol.file_path)
        if not file_index:
            return method_snippets
        
        # Find methods that belong to this class
        for symbol in file_index.symbols:
            if (symbol.symbol_type.value == "method" and 
                symbol.parent_symbol == class_symbol.name):
                
                snippet = self._get_symbol_definition(symbol)
                snippet.context_type = "method"
                method_snippets.append(snippet)
        
        return method_snippets
    
    def _smart_expand(self, snippet: RetrievedSnippet) -> RetrievedSnippet:
        """Smart expansion based on context type"""
        if snippet.context_type == "definition":
            # Expand to include more context
            symbol = self._find_symbol_at_location(snippet.file_path, snippet.range.start)
            if symbol:
                context = self._get_surrounding_context(symbol, 10)
                if context:
                    return context
        
        return snippet
    
    def _expand_to_full_function(self, snippet: RetrievedSnippet) -> RetrievedSnippet:
        """Expand snippet to include full function"""
        if snippet.symbol_name:
            symbol = self._find_symbol_by_name(snippet.symbol_name, snippet.file_path)
            if symbol and symbol.symbol_type.value in ["function", "method"]:
                function_body = self._get_function_body(symbol)
                if function_body:
                    return function_body
        
        return snippet
    
    def _expand_to_full_class(self, snippet: RetrievedSnippet) -> RetrievedSnippet:
        """Expand snippet to include full class"""
        if snippet.symbol_name:
            symbol = self._find_symbol_by_name(snippet.symbol_name, snippet.file_path)
            if symbol and symbol.symbol_type.value == "class":
                class_def = self._get_symbol_definition(symbol)
                if class_def:
                    return class_def
        
        return snippet
    
    def _read_file_range(self, file_path: Path, range_obj: Range) -> str:
        """Read a specific range from a file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            start_line = range_obj.start.line - 1
            end_line = range_obj.end.line
            
            if start_line < 0 or end_line > len(lines):
                return ""
            
            return ''.join(lines[start_line:end_line])
        except Exception:
            return ""
    
    def _find_symbol_at_location(self, file_path: Path, position: Position) -> Optional[Symbol]:
        """Find symbol at a specific location"""
        file_index = self.project_index.files.get(file_path)
        if not file_index:
            return None
        
        for symbol in file_index.symbols:
            if symbol.range.contains(position):
                return symbol
        
        return None
    
    def _find_symbol_by_name(self, name: str, file_path: Path) -> Optional[Symbol]:
        """Find symbol by name in a specific file"""
        file_index = self.project_index.files.get(file_path)
        if not file_index:
            return None
        
        for symbol in file_index.symbols:
            if symbol.name == name:
                return symbol
        
        return None

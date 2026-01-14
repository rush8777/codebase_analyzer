"""
AST-based parsing infrastructure
"""

import ast
import tree_sitter
from pathlib import Path
from typing import List, Dict, Optional, Any, Union
from abc import ABC, abstractmethod

from .models import Symbol, SymbolType, Position, Range, Import, FileIndex
from .call_graph import CallGraphExtractor, ScopeAwareReferenceResolver


class LanguageParser(ABC):
    """Abstract base class for language-specific parsers"""
    
    @abstractmethod
    def parse_file(self, file_path: Path) -> FileIndex:
        """Parse a file and return its index"""
        pass
    
    @abstractmethod
    def extract_symbols(self, tree) -> List[Symbol]:
        """Extract symbols from AST"""
        pass
    
    @abstractmethod
    def extract_imports(self, tree) -> List[Import]:
        """Extract imports from AST"""
        pass
    
    @abstractmethod
    def get_language(self) -> str:
        """Get the language name"""
        pass


class PythonParser(LanguageParser):
    """Python language parser using built-in ast module"""
    
    def __init__(self):
        self.language = "python"
        # NEW: Initialize call graph extractor for this parser
        self.call_graph_extractor = CallGraphExtractor()
    
    def parse_file(self, file_path: Path) -> FileIndex:
        """Parse a Python file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            tree = ast.parse(content)
            symbols = self.extract_symbols(tree, file_path)
            imports = self.extract_imports(tree, file_path)
            
            return FileIndex(
                file_path=file_path,
                language=self.language,
                symbols=symbols,
                imports=imports
            )
        except Exception as e:
            print(f"Error parsing {file_path}: {e}")
            return FileIndex(file_path=file_path, language=self.language)
    
    def extract_symbols(self, tree: ast.AST, file_path: Path) -> List[Symbol]:
        """Extract symbols from Python AST"""
        symbols = []
        
        # NEW: Track scope for accurate reference resolution
        scope_stack = []  # Track current scope hierarchy
        
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # NEW: Update call graph extractor scope
                self.call_graph_extractor.update_function_scope(node, file_path)
                
                symbol = self._extract_function(node, file_path, is_async=isinstance(node, ast.AsyncFunctionDef))
                symbols.append(symbol)
                
            elif isinstance(node, ast.ClassDef):
                symbol = self._extract_class(node, file_path)
                symbols.append(symbol)
                
                # NEW: Process class methods with proper scope
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        method_symbol = self._extract_function(child, file_path, is_async=isinstance(child, ast.AsyncFunctionDef))
                        method_symbol.parent_symbol = node.name
                        method_symbol.scope_id = f"{node.name}.{child.name}:{file_path}"
                        method_symbol.qualified_name = f"{node.name}.{child.name}"
                        symbols.append(method_symbol)
                        
            elif isinstance(node, ast.Name):
                # Handle variable assignments at module level
                if isinstance(node.ctx, ast.Store):
                    symbol = self._extract_variable(node, file_path)
                    if symbol:
                        symbols.append(symbol)
        
        # NEW: Clean up call graph extractor scope
        while self.call_graph_extractor.scope_stack:
            self.call_graph_extractor.exit_function_scope()
        
        return symbols
    
    def _extract_function(self, node: Union[ast.FunctionDef, ast.AsyncFunctionDef], 
                         file_path: Path, is_async: bool = False, parent_class: Optional[str] = None) -> Symbol:
        """Extract function symbol"""
        # Extract parameters
        parameters = []
        for arg in node.args.args:
            param_info = {
                'name': arg.arg,
                'type': getattr(arg, 'annotation', None),
                'default': None
            }
            parameters.append(param_info)
        
        # Extract return type
        return_type = None
        if node.returns:
            return_type = ast.unparse(node.returns) if hasattr(ast, 'unparse') else str(node.returns)
        
        # Extract docstring
        docstring = ast.get_docstring(node) or ""
        
        # NEW: Determine visibility and export status
        visibility = "public"
        is_exported = not node.name.startswith('_')
        
        if node.name.startswith('__') and node.name.endswith('__'):
            visibility = "public"  # Dunder methods are public
        elif node.name.startswith('_'):
            visibility = "private"
        
        # NEW: Create qualified name
        qualified_name = f"{parent_class}.{node.name}" if parent_class else node.name
        
        return Symbol(
            name=node.name,
            symbol_type=SymbolType.FUNCTION,
            file_path=file_path,
            range=Range(
                start=Position(line=node.lineno, column=node.col_offset),
                end=Position(line=node.end_lineno or node.lineno, column=node.end_col_offset or 0)
            ),
            parent_symbol=parent_class,
            parameters=parameters,
            return_type=return_type,
            docstring=docstring,
            is_async=is_async,
            language=self.language,
            decorators=[ast.unparse(d) for d in node.decorator_list] if hasattr(ast, 'unparse') else [],
            visibility=visibility,
            is_exported=is_exported,
            scope_id=f"{qualified_name}:{file_path}",
            qualified_name=qualified_name
        )
    
    def _extract_class(self, node: ast.ClassDef, file_path: Path) -> Symbol:
        """Extract class symbol"""
        # Extract docstring
        docstring = ast.get_docstring(node) or ""
        
        # Extract base classes
        base_classes = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                base_classes.append(base.id)
            elif hasattr(ast, 'unparse'):
                base_classes.append(ast.unparse(base))
        
        # NEW: Determine visibility and export status
        visibility = "public"
        is_exported = not node.name.startswith('_')
        
        if node.name.startswith('_'):
            visibility = "private"
        
        return Symbol(
            name=node.name,
            symbol_type=SymbolType.CLASS,
            file_path=file_path,
            range=Range(
                start=Position(line=node.lineno, column=node.col_offset),
                end=Position(line=node.end_lineno or node.lineno, column=node.end_col_offset or 0)
            ),
            docstring=docstring,
            language=self.language,
            annotations=base_classes,
            decorators=[ast.unparse(d) for d in node.decorator_list] if hasattr(ast, 'unparse') else [],
            visibility=visibility,
            is_exported=is_exported,
            scope_id=f"{node.name}:{file_path}",
            qualified_name=node.name
        )
    
    def _extract_variable(self, node: ast.Name, file_path: Path) -> Optional[Symbol]:
        """Extract variable symbol (only module-level for now)"""
        # This is a simplified version - would need more context for proper scoping
        if node.col_offset == 0:  # Likely module-level
            # NEW: Determine visibility and export status
            visibility = "public"
            is_exported = not node.id.startswith('_')
            
            if node.id.startswith('_'):
                visibility = "private"
            
            # NEW: Check if it's a constant (all caps)
            symbol_type = SymbolType.CONSTANT if node.id.isupper() else SymbolType.VARIABLE
            
            return Symbol(
                name=node.id,
                symbol_type=symbol_type,
                file_path=file_path,
                range=Range(
                    start=Position(line=node.lineno, column=node.col_offset),
                    end=Position(line=node.lineno, column=node.col_offset + len(node.id))
                ),
                is_global=True,
                language=self.language,
                visibility=visibility,
                is_exported=is_exported,
                scope_id=f"module:{file_path}",
                qualified_name=node.id
            )
        return None
    
    def extract_imports(self, tree: ast.AST, file_path: Path) -> List[Import]:
        """Extract imports from Python AST"""
        imports = []
        
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    import_info = Import(
                        source=alias.name,
                        imported_names=[alias.name],
                        alias_map={alias.name: alias.asname} if alias.asname else {},
                        file_path=file_path,
                        range=Range(
                            start=Position(line=node.lineno, column=node.col_offset),
                            end=Position(line=node.end_lineno or node.lineno, column=node.end_col_offset or 0)
                        )
                    )
                    imports.append(import_info)
            
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                imported_names = []
                alias_map = {}
                
                for alias in node.names:
                    imported_names.append(alias.name)
                    if alias.asname:
                        alias_map[alias.name] = alias.asname
                
                import_info = Import(
                    source=module,
                    imported_names=imported_names,
                    alias_map=alias_map,
                    file_path=file_path,
                    range=Range(
                        start=Position(line=node.lineno, column=node.col_offset),
                        end=Position(line=node.end_lineno or node.lineno, column=node.end_col_offset or 0)
                    )
                )
                imports.append(import_info)
        
        return imports
    
    def get_language(self) -> str:
        return self.language


class JavaScriptParser(LanguageParser):
    """JavaScript/TypeScript parser using tree-sitter"""
    
    def __init__(self):
        self.language = "javascript"
        # In a real implementation, you would initialize tree-sitter here
        # self.parser = tree_sitter.Parser()
        # self.parser.set_language(tree_sitter.Language(tree_sitter_javascript.language(), 'javascript'))
    
    def parse_file(self, file_path: Path) -> FileIndex:
        """Parse a JavaScript/TypeScript file"""
        # Placeholder implementation
        return FileIndex(file_path=file_path, language=self.language)
    
    def extract_symbols(self, tree) -> List[Symbol]:
        """Extract symbols from JavaScript AST"""
        # Placeholder implementation
        return []
    
    def extract_imports(self, tree) -> List[Import]:
        """Extract imports from JavaScript AST"""
        # Placeholder implementation
        return []
    
    def get_language(self) -> str:
        return self.language


class ParserFactory:
    """Factory for creating language-specific parsers"""
    
    _parsers = {
        '.py': PythonParser,
        '.js': JavaScriptParser,
        '.jsx': JavaScriptParser,
        '.ts': JavaScriptParser,
        '.tsx': JavaScriptParser,
    }
    
    @classmethod
    def get_parser(cls, file_path: Path) -> Optional[LanguageParser]:
        """Get appropriate parser for file"""
        suffix = file_path.suffix.lower()
        parser_class = cls._parsers.get(suffix)
        return parser_class() if parser_class else None
    
    @classmethod
    def supported_extensions(cls) -> List[str]:
        """Get list of supported file extensions"""
        return list(cls._parsers.keys())

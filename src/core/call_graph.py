"""
Advanced call graph extraction with accurate caller→callee relationships
"""

import ast
from pathlib import Path
from typing import List, Dict, Set, Optional, Any, Tuple
from dataclasses import dataclass

from .models import Symbol, Reference, ReferenceType, Position, Range


@dataclass
class CallRelationship:
    """Represents a caller→callee relationship"""
    caller_symbol_id: str
    callee_symbol_id: str
    file_path: Path
    line: int
    column: int
    call_type: str = "direct"  # direct, method, attribute
    confidence: float = 1.0


class CallGraphExtractor:
    """Extracts accurate call graphs from Python AST"""
    
    def __init__(self):
        self.scope_stack: List[str] = []  # Track current scope
        self.current_function: Optional[str] = None
        self.imports_cache: Dict[str, str] = {}  # alias -> original name
        
    def extract_call_graph(self, file_path: Path, symbols: List[Symbol], 
                          imports: List[Any]) -> List[CallRelationship]:
        """Extract call relationships from a file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            tree = ast.parse(content)
            
            # Build imports cache for name resolution
            self._build_imports_cache(imports)
            
            # Build symbol lookup for this file
            symbol_map = {f"{s.name}:{s.file_path}": s for s in symbols}
            
            # Extract calls
            calls = []
            self._extract_calls_recursive(tree, file_path, symbol_map, calls)
            
            return calls
            
        except Exception as e:
            print(f"Error extracting call graph from {file_path}: {e}")
            return []
    
    def _build_imports_cache(self, imports: List[Any]):
        """Build cache of import aliases for name resolution"""
        self.imports_cache.clear()
        for imp in imports:
            for original, alias in imp.alias_map.items():
                if alias:
                    self.imports_cache[alias] = original
            # Also cache direct imports
            for name in imp.imported_names:
                self.imports_cache[name] = name
    
    def _extract_calls_recursive(self, node: ast.AST, file_path: Path, 
                                symbol_map: Dict[str, Symbol], calls: List[CallRelationship]):
        """Recursively extract function calls from AST"""
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                call_info = self._analyze_call(child, file_path, symbol_map)
                if call_info:
                    calls.extend(call_info)
    
    def _analyze_call(self, call_node: ast.Call, file_path: Path, 
                     symbol_map: Dict[str, Symbol]) -> List[CallRelationship]:
        """Analyze a single call node to extract relationships"""
        relationships = []
        
        # Determine the caller (current function scope)
        caller_id = self.current_function
        
        if not caller_id:
            return relationships  # No caller context
        
        # Analyze different call patterns
        if isinstance(call_node.func, ast.Name):
            # Direct function call: func()
            callee_name = call_node.func.id
            relationships.extend(
                self._create_direct_call_relationships(caller_id, callee_name, call_node, file_path, symbol_map)
            )
            
        elif isinstance(call_node.func, ast.Attribute):
            # Method call: obj.method() or module.function()
            relationships.extend(
                self._create_method_call_relationships(caller_id, call_node.func, file_path, symbol_map)
            )
        
        return relationships
    
    def _create_direct_call_relationships(self, caller_id: str, callee_name: str, 
                                        call_node: ast.Call, file_path: Path,
                                        symbol_map: Dict[str, Symbol]) -> List[CallRelationship]:
        """Create relationships for direct function calls"""
        relationships = []
        
        # Resolve import aliases
        resolved_name = self.imports_cache.get(callee_name, callee_name)
        
        # Find matching symbols (could be multiple with same name)
        matching_symbols = [
            s for s in symbol_map.values() 
            if s.name == resolved_name and s.symbol_type.value in ["function", "method"]
        ]
        
        for symbol in matching_symbols:
            callee_id = f"{symbol.name}:{symbol.file_path}"
            relationship = CallRelationship(
                caller_symbol_id=caller_id,
                callee_symbol_id=callee_id,
                file_path=file_path,
                line=call_node.lineno,
                column=call_node.col_offset,
                call_type="direct",
                confidence=0.9
            )
            relationships.append(relationship)
        
        return relationships
    
    def _create_method_call_relationships(self, caller_id: str, attr_node: ast.Attribute,
                                        file_path: Path, symbol_map: Dict[str, Symbol]) -> List[CallRelationship]:
        """Create relationships for method calls (obj.method())"""
        relationships = []
        
        method_name = attr_node.attr
        
        # Handle different patterns:
        # 1. self.method() - calls method on same class
        # 2. obj.method() - calls method on object
        # 3. module.function() - calls imported function
        
        if isinstance(attr_node.value, ast.Name) and attr_node.value.id == "self":
            # self.method() - look for methods in same class
            matching_symbols = [
                s for s in symbol_map.values()
                if s.name == method_name and s.symbol_type.value == "method"
                and self._is_in_same_class(caller_id, f"{s.name}:{s.file_path}", symbol_map)
            ]
            
        elif isinstance(attr_node.value, ast.Name):
            # module.function() or obj.method()
            base_name = attr_node.value.id
            resolved_base = self.imports_cache.get(base_name, base_name)
            
            # Look for matching methods/functions
            matching_symbols = [
                s for s in symbol_map.values()
                if s.name == method_name and s.symbol_type.value in ["function", "method"]
            ]
        
        else:
            # Complex expression (e.g., self.get_obj().method())
            # For now, skip complex cases
            matching_symbols = []
        
        for symbol in matching_symbols:
            callee_id = f"{symbol.name}:{symbol.file_path}"
            relationship = CallRelationship(
                caller_symbol_id=caller_id,
                callee_symbol_id=callee_id,
                file_path=file_path,
                line=attr_node.lineno,
                column=attr_node.col_offset,
                call_type="method",
                confidence=0.8
            )
            relationships.append(relationship)
        
        return relationships
    
    def _is_in_same_class(self, caller_id: str, callee_id: str, symbol_map: Dict[str, Symbol]) -> bool:
        """Check if caller and callee are in the same class"""
        caller_symbol = symbol_map.get(caller_id)
        callee_symbol = symbol_map.get(callee_id)
        
        if not caller_symbol or not callee_symbol:
            return False
        
        # Both should be methods and have same parent (class)
        return (caller_symbol.symbol_type.value == "method" and
                callee_symbol.symbol_type.value == "method" and
                caller_symbol.parent_symbol == callee_symbol.parent_symbol)
    
    def update_function_scope(self, node: ast.FunctionDef | ast.AsyncFunctionDef, file_path: Path):
        """Update current function scope for call tracking"""
        func_id = f"{node.name}:{file_path}"
        self.current_function = func_id
        self.scope_stack.append(func_id)
    
    def exit_function_scope(self):
        """Exit current function scope"""
        if self.scope_stack:
            self.scope_stack.pop()
        
        # Set to previous function in stack or None
        self.current_function = self.scope_stack[-1] if self.scope_stack else None


class ScopeAwareReferenceResolver:
    """Resolves references with scope awareness to avoid false positives"""
    
    def __init__(self):
        self.scope_stack: List[Dict[str, str]] = []  # Stack of scope: {name: symbol_id}
        self.global_scope: Dict[str, str] = {}  # Global symbols
    
    def resolve_reference(self, name: str, position: Position, 
                         file_path: Path, symbols: List[Symbol]) -> Optional[str]:
        """Resolve a reference to its definition with scope awareness"""
        
        # Check local scopes first (innermost to outermost)
        for scope in reversed(self.scope_stack):
            if name in scope:
                return scope[name]
        
        # Check global scope
        if name in self.global_scope:
            return self.global_scope[name]
        
        # No match found
        return None
    
    def enter_scope(self, scope_type: str, symbols: List[Symbol]):
        """Enter a new scope (function, class, etc.)"""
        scope_symbols = {}
        for symbol in symbols:
            if symbol.scope_id == scope_type:
                scope_symbols[symbol.name] = f"{symbol.name}:{symbol.file_path}"
        
        self.scope_stack.append(scope_symbols)
    
    def exit_scope(self):
        """Exit current scope"""
        if self.scope_stack:
            self.scope_stack.pop()
    
    def set_global_scope(self, symbols: List[Symbol]):
        """Set global scope symbols"""
        for symbol in symbols:
            if symbol.is_global:
                self.global_scope[symbol.name] = f"{symbol.name}:{symbol.file_path}"

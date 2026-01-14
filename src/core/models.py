"""
Core data models for the codebase indexer
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Set
from enum import Enum
from pathlib import Path


class SymbolType(Enum):
    FUNCTION = "function"
    CLASS = "class"
    METHOD = "method"
    VARIABLE = "variable"
    CONSTANT = "constant"
    INTERFACE = "interface"
    TYPE = "type"
    IMPORT = "import"
    EXPORT = "export"
    REACT_COMPONENT = "react_component"
    REACT_HOOK = "react_hook"
    API_HANDLER = "api_handler"


class ReferenceType(Enum):
    DEFINITION = "definition"
    USAGE = "usage"
    CALL = "call"
    IMPORT = "import"
    EXPORT = "export"


@dataclass
class Position:
    """Position in a file"""
    line: int
    column: int
    offset: int = 0


@dataclass
class Range:
    """Range in a file"""
    start: Position
    end: Position
    
    def contains(self, position: Position) -> bool:
        return (self.start.line <= position.line <= self.end.line and
                (self.start.line < position.line or self.start.column <= position.column) and
                (position.line < self.end.line or position.column <= self.end.column))


@dataclass
class Symbol:
    """Represents a code symbol (function, class, variable, etc.)"""
    name: str
    symbol_type: SymbolType
    file_path: Path
    range: Range
    parent_symbol: Optional[str] = None
    children: List[str] = field(default_factory=list)
    
    # Metadata
    visibility: str = "public"  # public, private, protected
    parameters: List[Dict[str, Any]] = field(default_factory=list)
    return_type: Optional[str] = None
    docstring: Optional[str] = None
    comments: List[str] = field(default_factory=list)
    
    # Scope information
    is_global: bool = False
    is_exported: bool = False
    is_async: bool = False
    
    # Language-specific
    language: str = ""
    decorators: List[str] = field(default_factory=list)
    annotations: List[str] = field(default_factory=list)
    
    # NEW: Ranking and importance metrics
    importance_score: float = 0.0
    reference_count: int = 0
    dependency_centrality: float = 0.0
    
    # NEW: Scope tracking
    scope_id: Optional[str] = None  # Unique identifier for scope context
    qualified_name: Optional[str] = None  # Fully qualified name


@dataclass
class Reference:
    """Represents a reference to a symbol"""
    symbol_name: str
    file_path: Path
    range: Range
    reference_type: ReferenceType
    context: str = ""
    confidence: float = 1.0
    
    # NEW: Scope-aware resolution
    caller_symbol_id: Optional[str] = None  # For call references
    callee_symbol_id: Optional[str] = None  # For call references
    scope_id: Optional[str] = None  # Scope context for accurate resolution
    is_dynamic: bool = False  # Runtime-generated calls


@dataclass
class Import:
    """Represents an import statement"""
    source: str  # module/package being imported
    imported_names: List[str]  # specific names imported
    file_path: Path
    range: Range
    alias_map: Dict[str, str] = field(default_factory=dict)  # original -> alias
    is_dynamic: bool = False  # e.g., import() in JS


@dataclass
class Chunk:
    """Represents a logical chunk of code for RAG"""
    id: str
    content: str
    file_path: Path
    range: Range
    symbol_names: List[str] = field(default_factory=list)
    chunk_type: str = "function"  # function, class, module, etc.
    embedding: Optional[List[float]] = None
    
    # Metadata for retrieval
    importance_score: float = 0.0
    usage_count: int = 0
    last_modified: Optional[str] = None
    
    # NEW: Enhanced context for AI-ready chunks
    parent_symbol: Optional[str] = None
    related_imports: List[str] = field(default_factory=list)
    direct_callees: List[str] = field(default_factory=list)
    attached_comments: List[str] = field(default_factory=list)
    attached_docstrings: List[str] = field(default_factory=list)
    
    # NEW: Symbol relationships
    defines_symbols: List[str] = field(default_factory=list)
    references_symbols: List[str] = field(default_factory=list)


@dataclass
class FileIndex:
    """Index for a single file"""
    file_path: Path
    language: str
    symbols: List[Symbol] = field(default_factory=list)
    imports: List[Import] = field(default_factory=list)
    exports: List[str] = field(default_factory=list)
    chunks: List[Chunk] = field(default_factory=list)
    dependencies: Set[Path] = field(default_factory=set)
    last_modified: Optional[str] = None


@dataclass
class ProjectIndex:
    """Index for the entire project"""
    root_path: Path
    files: Dict[Path, FileIndex] = field(default_factory=dict)
    symbol_table: Dict[str, List[Symbol]] = field(default_factory=dict)  # name -> symbols
    reference_graph: Dict[str, List[Reference]] = field(default_factory=dict)
    dependency_graph: Dict[Path, Set[Path]] = field(default_factory=dict)
    call_graph: Dict[str, Set[str]] = field(default_factory=dict)
    
    # Search indexes
    file_index: Dict[str, Path] = field(default_factory=dict)  # filename -> path
    symbol_index: Dict[str, str] = field(default_factory=dict)  # symbol name -> file path
    
    # Metadata
    languages: Set[str] = field(default_factory=set)
    total_symbols: int = 0
    total_files: int = 0
    
    # NEW: Enhanced call graph with proper relationships
    detailed_call_graph: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)  # caller -> [{callee, file, line}]
    
    # NEW: Scope tracking
    scope_map: Dict[str, List[str]] = field(default_factory=dict)  # scope_id -> [symbol_names]
    
    # NEW: Ranking and importance data
    symbol_ranks: Dict[str, float] = field(default_factory=dict)  # symbol_id -> score
    file_importance: Dict[Path, float] = field(default_factory=dict)  # file_path -> score

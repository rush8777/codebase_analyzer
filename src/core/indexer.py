"""
Main indexing engine that orchestrates parsing and symbol extraction
"""

from pathlib import Path
from typing import List, Dict, Set, Optional
import logging
from dataclasses import asdict

from .models import ProjectIndex, FileIndex, Symbol, Reference, ReferenceType
from .parser import ParserFactory
from .call_graph import CallGraphExtractor, ScopeAwareReferenceResolver
from .ranking import SymbolRanker
from .chunking import ChunkEnrichmentPipeline


class CodebaseIndexer:
    """Main indexer class that builds and maintains the project index"""
    
    def __init__(self, root_path: Path):
        self.root_path = root_path
        self.project_index = ProjectIndex(root_path=root_path)
        self.logger = logging.getLogger(__name__)
        
        # NEW: Initialize advanced components
        self.call_graph_extractor = CallGraphExtractor()
        self.scope_resolver = ScopeAwareReferenceResolver()
        self.symbol_ranker = SymbolRanker()
        self.chunk_pipeline = ChunkEnrichmentPipeline()
        
    def index_project(self, exclude_patterns: List[str] = None) -> ProjectIndex:
        """Index the entire project"""
        exclude_patterns = exclude_patterns or [
            ".git", "__pycache__", "node_modules", ".venv", "venv",
            "*.pyc", "*.pyo", "*.pyd", ".DS_Store"
        ]
        
        # Find all source files
        source_files = self._find_source_files(exclude_patterns)
        
        # Parse each file
        for file_path in source_files:
            try:
                file_index = self._parse_file(file_path)
                if file_index and file_index.symbols:
                    self.project_index.files[file_path] = file_index
                    self._update_global_indexes(file_index)
            except Exception as e:
                self.logger.error(f"Failed to index {file_path}: {e}")
        
        # Build relationships
        self._build_relationships()
        
        # NEW: Extract accurate call graphs
        self._extract_detailed_call_graphs()
        
        # NEW: Resolve references with scope awareness
        self._resolve_scope_aware_references()
        
        # NEW: Rank symbols and files
        self.symbol_ranker.rank_project_symbols(self.project_index)
        
        # NEW: Generate enriched chunks
        self._generate_enhanced_chunks()
        
        # Update metadata
        self._update_metadata()
        
        return self.project_index
    
    def _find_source_files(self, exclude_patterns: List[str]) -> List[Path]:
        """Find all source files in the project"""
        source_files = []
        supported_extensions = ParserFactory.supported_extensions()
        
        for file_path in self.root_path.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in supported_extensions:
                # Check if file should be excluded
                if not any(pattern in str(file_path) for pattern in exclude_patterns):
                    source_files.append(file_path)
        
        return source_files
    
    def _parse_file(self, file_path: Path) -> Optional[FileIndex]:
        """Parse a single file"""
        parser = ParserFactory.get_parser(file_path)
        if not parser:
            self.logger.warning(f"No parser available for {file_path}")
            return None
        
        return parser.parse_file(file_path)
    
    def _update_global_indexes(self, file_index: FileIndex):
        """Update global symbol and file indexes"""
        # Update symbol table
        for symbol in file_index.symbols:
            if symbol.name not in self.project_index.symbol_table:
                self.project_index.symbol_table[symbol.name] = []
            self.project_index.symbol_table[symbol.name].append(symbol)
            
            # Update symbol index for quick lookup
            key = f"{symbol.name}:{symbol.file_path}"
            self.project_index.symbol_index[key] = str(symbol.file_path)
        
        # Update file index
        self.project_index.file_index[file_index.file_path.name] = file_index.file_path
    
    def _build_relationships(self):
        """Build dependency graphs, call graphs, and reference mappings"""
        for file_path, file_index in self.project_index.files.items():
            # Build dependency graph
            self._build_dependency_graph(file_index)
            
            # Build call graph
            self._build_call_graph(file_index)
            
            # Build reference graph
            self._build_reference_graph(file_index)
    
    def _build_dependency_graph(self, file_index: FileIndex):
        """Build file-level dependency graph"""
        dependencies = set()
        
        for import_stmt in file_index.imports:
            # Try to resolve import to actual file paths
            resolved_paths = self._resolve_import(import_stmt, file_index.file_path)
            dependencies.update(resolved_paths)
        
        self.project_index.dependency_graph[file_index.file_path] = dependencies
        file_index.dependencies = dependencies
    
    def _resolve_import(self, import_stmt, current_file: Path) -> Set[Path]:
        """Resolve import statement to actual file paths"""
        resolved_paths = set()
        
        # This is a simplified resolver - in practice you'd need more sophisticated logic
        for imported_name in import_stmt.imported_names:
            # Try to find the file in the project
            possible_paths = [
                self.root_path / f"{imported_name}.py",
                self.root_path / f"{imported_name}" / "__init__.py",
                current_file.parent / f"{imported_name}.py",
                current_file.parent / f"{imported_name}" / "__init__.py",
            ]
            
            for path in possible_paths:
                if path.exists() and path in self.project_index.files:
                    resolved_paths.add(path)
        
        return resolved_paths
    
    def _build_call_graph(self, file_index: FileIndex):
        """Build function call relationships (legacy - kept for compatibility)"""
        for symbol in file_index.symbols:
            if symbol.symbol_type.value in ["function", "method"]:
                callers = set()
                
                # Find all references to this symbol
                if symbol.name in self.project_index.reference_graph:
                    for ref in self.project_index.reference_graph[symbol.name]:
                        if ref.reference_type == ReferenceType.CALL:
                            callers.add(f"{ref.file_path}:{ref.range.start.line}")
                
                self.project_index.call_graph[symbol.name] = callers
    
    def _extract_detailed_call_graphs(self):
        """NEW: Extract accurate call graphs with caller→callee relationships"""
        for file_path, file_index in self.project_index.files.items():
            if file_index.language != "python":
                continue  # Skip non-Python files for now
            
            # Extract call relationships
            call_relationships = self.call_graph_extractor.extract_call_graph(
                file_path, file_index.symbols, file_index.imports
            )
            
            # Convert to detailed call graph format
            for call_rel in call_relationships:
                if call_rel.caller_symbol_id not in self.project_index.detailed_call_graph:
                    self.project_index.detailed_call_graph[call_rel.caller_symbol_id] = []
                
                call_info = {
                    "callee": call_rel.callee_symbol_id,
                    "file": str(call_rel.file_path),
                    "line": call_rel.line,
                    "column": call_rel.column,
                    "call_type": call_rel.call_type,
                    "confidence": call_rel.confidence
                }
                self.project_index.detailed_call_graph[call_rel.caller_symbol_id].append(call_info)
    
    def _resolve_scope_aware_references(self):
        """NEW: Resolve references with scope awareness to avoid false positives"""
        for file_path, file_index in self.project_index.files.items():
            # Set up global scope
            global_symbols = [s for s in file_index.symbols if s.is_global]
            self.scope_resolver.set_global_scope(global_symbols)
            
            # Process each function/method scope
            for symbol in file_index.symbols:
                if symbol.symbol_type.value in ["function", "method"]:
                    # Enter function scope
                    self.scope_resolver.enter_scope(f"{symbol.name}:{file_path}", [symbol])
                    
                    # Update symbol's scope ID
                    symbol.scope_id = f"{symbol.name}:{file_path}"
                    
                    # Create qualified name
                    if symbol.parent_symbol:
                        symbol.qualified_name = f"{symbol.parent_symbol}.{symbol.name}"
                    else:
                        symbol.qualified_name = symbol.name
    
    def _build_reference_graph(self, file_index: FileIndex):
        """Build symbol reference mappings"""
        # This is a simplified implementation
        # In practice, you'd need more sophisticated AST analysis to find all references
        
        for symbol in file_index.symbols:
            # Add definition reference
            if symbol.name not in self.project_index.reference_graph:
                self.project_index.reference_graph[symbol.name] = []
            
            definition_ref = Reference(
                symbol_name=symbol.name,
                file_path=symbol.file_path,
                range=symbol.range,
                reference_type=ReferenceType.DEFINITION,
                confidence=1.0
            )
            self.project_index.reference_graph[symbol.name].append(definition_ref)
    
    def _generate_enhanced_chunks(self):
        """NEW: Generate AI-ready enriched chunks"""
        all_chunks = self.chunk_pipeline.process_project(self.project_index)
        
        # Update project index with chunk information
        total_chunks = sum(len(chunks) for chunks in all_chunks.values())
        self.logger.info(f"Generated {total_chunks} enriched chunks across {len(all_chunks)} files")
    
    def get_symbol_by_name(self, name: str) -> List[Symbol]:
        """Get all symbols with a given name"""
        return self.project_index.symbol_table.get(name, [])
    
    def get_symbols_in_file(self, file_path: Path) -> List[Symbol]:
        """Get all symbols in a specific file"""
        file_index = self.project_index.files.get(file_path)
        return file_index.symbols if file_index else []
    
    def get_file_dependencies(self, file_path: Path) -> Set[Path]:
        """Get dependencies for a specific file"""
        return self.project_index.dependency_graph.get(file_path, set())
    
    def get_symbol_references(self, symbol_name: str) -> List[Reference]:
        """Get all references to a symbol"""
        return self.project_index.reference_graph.get(symbol_name, [])
    
    def _update_metadata(self):
        """Update project metadata"""
        self.project_index.total_files = len(self.project_index.files)
        self.project_index.total_symbols = sum(len(file_index.symbols) for file_index in self.project_index.files.values())
        
        # Update languages
        for file_index in self.project_index.files.values():
            self.project_index.languages.add(file_index.language)
    
    # NEW: Enhanced navigation and search APIs
    
    def go_to_definition(self, symbol_id: str) -> List[Dict]:
        """Go to definition of a symbol by ID"""
        # Parse symbol_id to get name and optionally file
        if ':' in symbol_id:
            symbol_name, file_path = symbol_id.split(':', 1)
            file_path = Path(file_path)
        else:
            symbol_name = symbol_id
            file_path = None
        
        results = []
        symbols = self.project_index.symbol_table.get(symbol_name, [])
        
        for symbol in symbols:
            if file_path and symbol.file_path != file_path:
                continue
            
            result = {
                "symbol_id": f"{symbol.name}:{symbol.file_path}",
                "name": symbol.name,
                "type": symbol.symbol_type.value,
                "file_path": str(symbol.file_path),
                "position": {"line": symbol.range.start.line, "column": symbol.range.start.column},
                "confidence": 1.0,
                "importance_score": symbol.importance_score
            }
            results.append(result)
        
        return results
    
    def find_references(self, symbol_id: str) -> List[Dict]:
        """Find all references to a symbol"""
        symbol_name = symbol_id.split(':')[0] if ':' in symbol_id else symbol_id
        
        references = self.project_index.reference_graph.get(symbol_name, [])
        results = []
        
        for ref in references:
            result = {
                "symbol_name": ref.symbol_name,
                "file_path": str(ref.file_path),
                "position": {"line": ref.range.start.line, "column": ref.range.start.column},
                "type": ref.reference_type.value,
                "confidence": ref.confidence,
                "context": ref.context
            }
            results.append(result)
        
        return results
    
    def get_callers(self, symbol_id: str) -> List[Dict]:
        """Get all callers of a function/symbol"""
        callers = []
        
        for caller, calls in self.project_index.detailed_call_graph.items():
            for call_info in calls:
                if call_info.get("callee") == symbol_id:
                    result = {
                        "caller_symbol_id": caller,
                        "file_path": call_info.get("file"),
                        "position": {"line": call_info.get("line"), "column": call_info.get("column")},
                        "call_type": call_info.get("call_type", "direct"),
                        "confidence": call_info.get("confidence", 1.0)
                    }
                    callers.append(result)
        
        return callers
    
    def get_callees(self, symbol_id: str) -> List[Dict]:
        """Get all functions/symbols called by this symbol"""
        calls = self.project_index.detailed_call_graph.get(symbol_id, [])
        
        results = []
        for call_info in calls:
            result = {
                "callee_symbol_id": call_info.get("callee"),
                "file_path": call_info.get("file"),
                "position": {"line": call_info.get("line"), "column": call_info.get("column")},
                "call_type": call_info.get("call_type", "direct"),
                "confidence": call_info.get("confidence", 1.0)
            }
            results.append(result)
        
        return results
    
    def search_symbols(self, query: str, limit: int = 20) -> List[Dict]:
        """Search for symbols by name (simple substring search)"""
        results = []
        query_lower = query.lower()
        
        for file_index in self.project_index.files.values():
            for symbol in file_index.symbols:
                if query_lower in symbol.name.lower():
                    result = {
                        "symbol_id": f"{symbol.name}:{symbol.file_path}",
                        "name": symbol.name,
                        "type": symbol.symbol_type.value,
                        "file_path": str(symbol.file_path),
                        "position": {"line": symbol.range.start.line, "column": symbol.range.start.column},
                        "importance_score": symbol.importance_score,
                        "reference_count": symbol.reference_count
                    }
                    results.append(result)
        
        # Sort by importance score
        results.sort(key=lambda x: x["importance_score"], reverse=True)
        
        return results[:limit]
    
    def search_files(self, query: str, limit: int = 20) -> List[Dict]:
        """Search for files by name"""
        results = []
        query_lower = query.lower()
        
        for file_path, file_index in self.project_index.files.items():
            if query_lower in file_path.name.lower():
                result = {
                    "file_path": str(file_path),
                    "name": file_path.name,
                    "language": file_index.language,
                    "symbol_count": len(file_index.symbols),
                    "importance_score": self.project_index.file_importance.get(file_path, 0.0)
                }
                results.append(result)
        
        # Sort by importance score
        results.sort(key=lambda x: x["importance_score"], reverse=True)
        
        return results[:limit]
    
    def get_top_symbols(self, limit: int = 50, symbol_type: Optional[str] = None) -> List[Dict]:
        """Get top symbols by importance score"""
        symbols = self.symbol_ranker.get_top_symbols(limit, symbol_type)
        
        results = []
        for symbol in symbols:
            result = {
                "symbol_id": f"{symbol.name}:{symbol.file_path}",
                "name": symbol.name,
                "type": symbol.symbol_type.value,
                "file_path": str(symbol.file_path),
                "importance_score": symbol.importance_score,
                "reference_count": symbol.reference_count,
                "dependency_centrality": symbol.dependency_centrality
            }
            results.append(result)
        
        return results

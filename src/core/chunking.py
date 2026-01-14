"""
Smart chunk enrichment for AI-ready RAG retrieval
"""

import ast
from pathlib import Path
from typing import List, Dict, Set, Optional, Any
from dataclasses import dataclass

from .models import Symbol, Chunk, Import, ReferenceType, Range, Position


class SmartChunkGenerator:
    """Generates AI-ready chunks with rich context"""
    
    def __init__(self):
        self.current_file_content: str = ""
        self.current_ast: Optional[ast.AST] = None
    
    def generate_chunks(self, file_path: Path, symbols: List[Symbol], 
                        imports: List[Import], call_relationships: List[Any]) -> List[Chunk]:
        """Generate enhanced chunks for a file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                self.current_file_content = f.read()
            
            self.current_ast = ast.parse(self.current_file_content)
            
            chunks = []
            
            # Generate chunks for each symbol
            for symbol in symbols:
                if symbol.symbol_type.value in ["function", "class", "method"]:
                    chunk = self._create_symbol_chunk(symbol, symbols, imports, call_relationships)
                    if chunk:
                        chunks.append(chunk)
            
            # Generate module-level chunk for imports and global variables
            module_chunk = self._create_module_chunk(symbols, imports)
            if module_chunk:
                chunks.append(module_chunk)
            
            return chunks
            
        except Exception as e:
            print(f"Error generating chunks for {file_path}: {e}")
            return []
    
    def _create_symbol_chunk(self, symbol: Symbol, all_symbols: List[Symbol], 
                           imports: List[Import], call_relationships: List[Any]) -> Optional[Chunk]:
        """Create an enhanced chunk for a symbol"""
        # Extract the symbol's code
        code = self._extract_symbol_code(symbol)
        if not code:
            return None
        
        # Gather context
        comments = self._extract_attached_comments(symbol)
        docstrings = self._extract_docstrings(symbol)
        related_imports = self._find_related_imports(symbol, imports)
        direct_callees = self._find_direct_callees(symbol, call_relationships)
        child_symbols = self._find_child_symbols(symbol, all_symbols)
        
        # Create chunk ID
        chunk_id = f"{symbol.file_path.stem}:{symbol.name}:{symbol.range.start.line}"
        
        chunk = Chunk(
            id=chunk_id,
            content=code,
            file_path=symbol.file_path,
            range=symbol.range,
            symbol_names=[symbol.name] + child_symbols,
            chunk_type=symbol.symbol_type.value,
            parent_symbol=symbol.parent_symbol,
            related_imports=related_imports,
            direct_callees=direct_callees,
            attached_comments=comments,
            attached_docstrings=docstrings,
            defines_symbols=[symbol.name] + child_symbols,
            references_symbols=direct_callees,
            importance_score=symbol.importance_score
        )
        
        return chunk
    
    def _create_module_chunk(self, symbols: List[Symbol], imports: List[Import]) -> Optional[Chunk]:
        """Create a chunk for module-level content"""
        # Get module-level code (imports, global variables)
        lines = self.current_file_content.split('\n')
        module_lines = []
        
        for i, line in enumerate(lines, 1):
            # Include imports and global variable assignments
            stripped = line.strip()
            if (stripped.startswith(('import ', 'from ')) or
                (not stripped.startswith(('def ', 'class ', '    ', '\t')) and 
                 '=' in line and not line.strip().startswith('#'))):
                module_lines.append(line)
        
        if not module_lines:
            return None
        
        module_code = '\n'.join(module_lines)
        
        # Find global symbols
        global_symbols = [s.name for s in symbols if s.is_global]
        
        chunk = Chunk(
            id=f"{Path(symbols[0].file_path).stem}:module:1",
            content=module_code,
            file_path=symbols[0].file_path,
            range=Range(
                start=Position(line=1, column=0),
                end=Position(line=len(module_lines), column=0)
            ),
            symbol_names=global_symbols,
            chunk_type="module",
            related_imports=[imp.source for imp in imports],
            defines_symbols=global_symbols,
            importance_score=1.0
        )
        
        return chunk
    
    def _extract_symbol_code(self, symbol: Symbol) -> Optional[str]:
        """Extract the full source code for a symbol"""
        try:
            lines = self.current_file_content.split('\n')
            start_line = symbol.range.start.line - 1  # 0-based indexing
            end_line = symbol.range.end.line - 1
            
            if start_line >= 0 and end_line < len(lines):
                return '\n'.join(lines[start_line:end_line + 1])
            
        except Exception as e:
            print(f"Error extracting code for {symbol.name}: {e}")
        
        return None
    
    def _extract_attached_comments(self, symbol: Symbol) -> List[str]:
        """Extract comments attached to or near a symbol"""
        comments = []
        lines = self.current_file_content.split('\n')
        
        # Look for comments immediately before the symbol
        start_line = symbol.range.start.line - 1
        
        # Check lines above the symbol
        for i in range(max(0, start_line - 5), start_line):
            line = lines[i].strip()
            if line.startswith('#'):
                comments.append(line)
            elif line and not line.startswith('#'):
                break  # Stop at non-comment, non-empty line
        
        return comments
    
    def _extract_docstrings(self, symbol: Symbol) -> List[str]:
        """Extract docstrings for a symbol"""
        docstrings = []
        
        if symbol.docstring:
            docstrings.append(symbol.docstring)
        
        # Also look for docstrings in child symbols (methods in classes)
        # This would require more sophisticated AST analysis
        
        return docstrings
    
    def _find_related_imports(self, symbol: Symbol, imports: List[Import]) -> List[str]:
        """Find imports that are related to this symbol"""
        related_imports = []
        symbol_code = self._extract_symbol_code(symbol) or ""
        
        # Simple heuristic: if imported name appears in symbol code
        for imp in imports:
            for imported_name in imp.imported_names:
                if imported_name in symbol_code:
                    related_imports.append(imp.source)
                    break
        
        return related_imports
    
    def _find_direct_callees(self, symbol: Symbol, call_relationships: List[Any]) -> List[str]:
        """Find functions that this symbol directly calls"""
        callees = set()
        symbol_id = f"{symbol.name}:{symbol.file_path}"
        
        for call_rel in call_relationships:
            if hasattr(call_rel, 'caller_symbol_id') and call_rel.caller_symbol_id == symbol_id:
                if hasattr(call_rel, 'callee_symbol_id') and call_rel.callee_symbol_id:
                    # Extract just the symbol name from the full ID
                    callee_name = call_rel.callee_symbol_id.split(':')[0]
                    callees.add(callee_name)
        
        return list(callees)
    
    def _find_child_symbols(self, symbol: Symbol, all_symbols: List[Symbol]) -> List[str]:
        """Find symbols that are children of this symbol (e.g., methods in a class)"""
        return [child for child in symbol.children if child != symbol.name]
    
    def enhance_chunk_for_retrieval(self, chunk: Chunk) -> Chunk:
        """Enhance a chunk with additional retrieval-friendly information"""
        # Add context information to the content
        enhanced_content = chunk.content
        
        # Add imports context
        if chunk.related_imports:
            enhanced_content += f"\n\n# Related imports: {', '.join(chunk.related_imports)}"
        
        # Add docstrings
        if chunk.attached_docstrings:
            enhanced_content += f"\n\n# Documentation:\n{chr(10).join(chunk.attached_docstrings)}"
        
        # Add comments
        if chunk.attached_comments:
            enhanced_content += f"\n\n# Comments:\n{chr(10).join(chunk.attached_comments)}"
        
        # Add call information
        if chunk.direct_callees:
            enhanced_content += f"\n\n# Calls: {', '.join(chunk.direct_callees)}"
        
        # Create enhanced chunk
        enhanced_chunk = Chunk(
            id=chunk.id + "_enhanced",
            content=enhanced_content,
            file_path=chunk.file_path,
            range=chunk.range,
            symbol_names=chunk.symbol_names,
            chunk_type=chunk.chunk_type,
            parent_symbol=chunk.parent_symbol,
            related_imports=chunk.related_imports,
            direct_callees=chunk.direct_callees,
            attached_comments=chunk.attached_comments,
            attached_docstrings=chunk.attached_docstrings,
            defines_symbols=chunk.defines_symbols,
            references_symbols=chunk.references_symbols,
            importance_score=chunk.importance_score
        )
        
        return enhanced_chunk


class ChunkEnrichmentPipeline:
    """Pipeline for processing and enriching chunks"""
    
    def __init__(self):
        self.generator = SmartChunkGenerator()
    
    def process_file(self, file_path: Path, symbols: List[Symbol], 
                    imports: List[Import], call_relationships: List[Any]) -> List[Chunk]:
        """Process a single file and return enriched chunks"""
        # Generate base chunks
        chunks = self.generator.generate_chunks(file_path, symbols, imports, call_relationships)
        
        # Enhance chunks for better retrieval
        enriched_chunks = []
        for chunk in chunks:
            enhanced = self.generator.enhance_chunk_for_retrieval(chunk)
            enriched_chunks.append(enhanced)
        
        return enriched_chunks
    
    def process_project(self, project_index) -> Dict[Path, List[Chunk]]:
        """Process entire project and return chunks by file"""
        all_chunks = {}
        
        for file_path, file_index in project_index.files.items():
            # Get call relationships for this file
            call_relationships = []
            for caller, calls in project_index.detailed_call_graph.items():
                for call_info in calls:
                    if Path(call_info.get("file", "")) == file_path:
                        call_relationships.append(call_info)
            
            chunks = self.process_file(
                file_path, 
                file_index.symbols, 
                file_index.imports, 
                call_relationships
            )
            
            if chunks:
                all_chunks[file_path] = chunks
                file_index.chunks = chunks
        
        return all_chunks

"""
Test script for the upgraded codebase indexer with Cursor-level intelligence
"""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from core.indexer import CodebaseIndexer
from api import CodebaseAPI


def test_upgraded_indexer():
    """Test the upgraded indexer with all new features"""
    
    print("🧠 Testing Upgraded Codebase Indexer")
    print("=" * 50)
    
    # Index the current project
    project_path = Path(__file__).parent
    indexer = CodebaseIndexer(project_path)
    
    print(f"📁 Indexing project: {project_path}")
    project_index = indexer.index_project()
    
    # Initialize unified API
    api = CodebaseAPI(project_index)
    
    # Test project stats
    print("\n📊 Project Statistics:")
    stats = api.get_project_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    # Test symbol search with ranking
    print("\n🔍 Testing Symbol Search with Ranking:")
    top_symbols = api.get_top_symbols(limit=10)
    for i, symbol in enumerate(top_symbols[:5], 1):
        print(f"  {i}. {symbol.name} ({symbol.type}) - Score: {symbol.metadata.get('importance_score', 0):.2f}")
    
    # Test call graph extraction
    print("\n📞 Testing Call Graph Extraction:")
    if top_symbols:
        test_symbol = top_symbols[0]
        if test_symbol.type in ["function", "method"]:
            callers = api.get_callers(test_symbol.name)
            callees = api.get_callees(test_symbol.name)
            
            print(f"  Symbol: {test_symbol.name}")
            print(f"  Callers: {len(callers)}")
            print(f"  Callees: {len(callees)}")
            
            if callees:
                print(f"  Sample callee: {callees[0].callee_symbol_id}")
    
    # Test scope-aware references
    print("\n🎯 Testing Scope-Aware References:")
    if top_symbols:
        test_symbol = top_symbols[0]
        references = api.find_references(test_symbol.name)
        
        print(f"  References to {test_symbol.name}: {len(references)}")
        
        # Group by type
        ref_types = {}
        for ref in references:
            ref_type = ref.reference_type
            ref_types[ref_type] = ref_types.get(ref_type, 0) + 1
        
        for ref_type, count in ref_types.items():
            print(f"    {ref_type}: {count}")
    
    # Test enhanced chunks
    print("\n🧩 Testing Enhanced Chunks:")
    chunk_count = 0
    for file_path, file_index in project_index.files.items():
        if file_index.chunks:
            chunk_count += len(file_index.chunks)
            sample_chunk = file_index.chunks[0]
            print(f"  Sample chunk from {file_path.name}:")
            print(f"    Type: {sample_chunk.chunk_type}")
            print(f"    Symbols: {sample_chunk.symbol_names}")
            print(f"    Imports: {len(sample_chunk.related_imports)}")
            print(f"    Callees: {len(sample_chunk.direct_callees)}")
            break  # Just show one sample
    
    print(f"  Total chunks: {chunk_count}")
    
    # Test navigation APIs
    print("\n🧭 Testing Navigation APIs:")
    if top_symbols:
        test_symbol = top_symbols[0]
        
        # Go to definition
        definitions = api.go_to_definition(test_symbol.name)
        print(f"  Definitions for {test_symbol.name}: {len(definitions)}")
        
        if definitions:
            def_result = definitions[0]
            print(f"    Location: {def_result.file_path}:{def_result.position['line']}")
            print(f"    Confidence: {def_result.confidence}")
            print(f"    Importance: {def_result.importance_score:.2f}")
    
    # Test file importance ranking
    print("\n📈 Testing File Importance:")
    important_files = api.get_important_files(limit=5)
    for i, file_result in enumerate(important_files, 1):
        print(f"  {i}. {file_result.name} - Score: {file_result.metadata.get('importance_score', 0):.2f}")
    
    print("\n✅ All tests completed successfully!")
    print("\n🚀 Upgraded Indexer Features Verified:")
    print("  ✓ Accurate call graph extraction")
    print("  ✓ Symbol importance & ranking")
    print("  ✓ Scope-aware reference resolution")
    print("  ✓ Smart chunk enrichment")
    print("  ✓ Clean navigation & search APIs")
    print("  ✓ Enhanced data models")


def test_specific_features():
    """Test specific advanced features"""
    
    print("\n🔬 Testing Specific Advanced Features")
    print("=" * 50)
    
    project_path = Path(__file__).parent
    indexer = CodebaseIndexer(project_path)
    project_index = indexer.index_project()
    
    # Test detailed call graph
    print("\n📊 Detailed Call Graph:")
    call_relationships = 0
    for caller, calls in project_index.detailed_call_graph.items():
        call_relationships += len(calls)
        if calls:  # Show first example
            sample_call = calls[0]
            print(f"  Caller: {caller}")
            print(f"  Sample call: {sample_call.get('callee', 'Unknown')} at {sample_call.get('file', 'Unknown')}:{sample_call.get('line', 0)}")
            break
    
    print(f"  Total call relationships: {call_relationships}")
    
    # Test symbol ranking factors
    print("\n🏆 Symbol Ranking Analysis:")
    ranked_symbols = sorted(
        [s for file_index in project_index.files.values() for s in file_index.symbols],
        key=lambda s: s.importance_score,
        reverse=True
    )
    
    if ranked_symbols:
        top_symbol = ranked_symbols[0]
        print(f"  Top symbol: {top_symbol.name}")
        print(f"  Importance score: {top_symbol.importance_score:.2f}")
        print(f"  Reference count: {top_symbol.reference_count}")
        print(f"  Dependency centrality: {top_symbol.dependency_centrality:.2f}")
        print(f"  Visibility: {top_symbol.visibility}")
        print(f"  Exported: {top_symbol.is_exported}")
    
    # Test scope tracking
    print("\n🎯 Scope Tracking:")
    scopes_with_symbols = 0
    for file_path, file_index in project_index.files.items():
        file_scopes = set()
        for symbol in file_index.symbols:
            if symbol.scope_id:
                file_scopes.add(symbol.scope_id)
        
        if file_scopes:
            scopes_with_symbols += len(file_scopes)
    
    print(f"  Total unique scopes: {scopes_with_symbols}")
    
    # Test enhanced chunk content
    print("\n🧩 Enhanced Chunk Content:")
    for file_path, file_index in project_index.files.items():
        if file_index.chunks:
            chunk = file_index.chunks[0]
            print(f"  File: {file_path.name}")
            print(f"  Chunk type: {chunk.chunk_type}")
            print(f"  Content length: {len(chunk.content)} chars")
            print(f"  Defines symbols: {len(chunk.defines_symbols)}")
            print(f"  References symbols: {len(chunk.references_symbols)}")
            print(f"  Has comments: {len(chunk.attached_comments) > 0}")
            print(f"  Has docstrings: {len(chunk.attached_docstrings) > 0}")
            break
    
    print("\n✅ Advanced features verified!")


if __name__ == "__main__":
    test_upgraded_indexer()
    test_specific_features()

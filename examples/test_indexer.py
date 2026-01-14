"""
Test script to demonstrate the codebase indexer functionality
"""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from core.indexer import CodebaseIndexer
from search.navigation import NavigationEngine
from search.fuzzy_search import FuzzySearchEngine
from search.semantic_search import SemanticSearchEngine


def test_indexer():
    """Test the basic indexing functionality"""
    print("🔍 Testing Codebase Indexer")
    print("=" * 50)
    
    # Index the sample project
    project_path = Path(__file__).parent
    print(f"Indexing project: {project_path}")
    
    indexer = CodebaseIndexer(project_path)
    project_index = indexer.index_project()
    
    print(f"✅ Indexed {project_index.total_files} files")
    print(f"✅ Found {project_index.total_symbols} symbols")
    print(f"✅ Languages: {', '.join(project_index.languages)}")
    
    return project_index


def test_navigation(project_index):
    """Test navigation functionality"""
    print("\n🧭 Testing Navigation")
    print("=" * 30)
    
    nav_engine = NavigationEngine(project_index)
    
    # Test go-to definition
    print("\n1. Go-to Definition for 'DataProcessor':")
    definitions = nav_engine.go_to_definition("DataProcessor")
    for i, result in enumerate(definitions, 1):
        print(f"   {i}. {result.file_path}:{result.position[0]} ({result.context})")
    
    # Test find references
    print("\n2. Find References for 'config':")
    references = nav_engine.find_all_references("config")
    for i, result in enumerate(references[:5], 1):  # Limit to 5
        print(f"   {i}. {result.file_path}:{result.position[0]} (confidence: {result.confidence:.2f})")
    
    # Test call hierarchy
    print("\n3. Call Hierarchy for 'main':")
    hierarchy = nav_engine.get_call_hierarchy("main")
    print(f"   Callers: {len(hierarchy['callers'])}")
    print(f"   Callees: {len(hierarchy['callees'])}")


def test_fuzzy_search(project_index):
    """Test fuzzy search functionality"""
    print("\n🔎 Testing Fuzzy Search")
    print("=" * 30)
    
    search_engine = FuzzySearchEngine(project_index)
    
    # Test symbol search
    queries = ["data", "config", "process", "valid"]
    
    for query in queries:
        print(f"\nSearching for '{query}':")
        results = search_engine.search_symbols(query, limit=3)
        
        for i, result in enumerate(results, 1):
            print(f"   {i}. {result.name} ({result.symbol_type}) - {result.score:.2f}")
            print(f"      {result.context}")


def test_semantic_search(project_index):
    """Test semantic search functionality"""
    print("\n🧠 Testing Semantic Search")
    print("=" * 32)
    
    try:
        search_engine = SemanticSearchEngine(project_index)
        
        # Test natural language queries
        queries = [
            "how to load data from file",
            "error handling in data processing", 
            "configuration validation",
            "saving results to output"
        ]
        
        for query in queries:
            print(f"\nQuery: '{query}'")
            results = search_engine.search(query, limit=2)
            
            for i, result in enumerate(results, 1):
                print(f"   {i}. {result.chunk_type} (score: {result.score:.2f})")
                print(f"      File: {result.file_path.name}")
                print(f"      Explanation: {result.explanation}")
    
    except Exception as e:
        print(f"Semantic search not available: {e}")
        print("This requires sentence-transformers package")


def test_file_structure(project_index):
    """Test file structure visualization"""
    print("\n📁 Testing File Structure")
    print("=" * 30)
    
    nav_engine = NavigationEngine(project_index)
    
    # Get structure of sample project
    sample_file = Path(__file__).parent / "sample_project.py"
    structure = nav_engine.get_file_structure(sample_file)
    
    print(f"File: {structure['file']}")
    print(f"Language: {structure['language']}")
    print(f"Imports: {', '.join(structure['imports'])}")
    print(f"Exports: {', '.join(structure['exports'])}")
    
    print("\nSymbols:")
    for symbol in structure['symbols']:
        print(f"  - {symbol['name']} ({symbol['type']}) at line {symbol['range']['start']['line']}")


def main():
    """Run all tests"""
    print("🚀 Codebase Indexer Test Suite")
    print("=" * 50)
    
    try:
        # Test indexing
        project_index = test_indexer()
        
        if project_index.total_symbols == 0:
            print("❌ No symbols found - test cannot continue")
            return
        
        # Test other components
        test_navigation(project_index)
        test_fuzzy_search(project_index)
        test_semantic_search(project_index)
        test_file_structure(project_index)
        
        print("\n✅ All tests completed successfully!")
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

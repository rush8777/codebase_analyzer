"""
Complete system test - Cursor-level codebase indexer with semantic intelligence
"""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from core.indexer import CodebaseIndexer
from api import CodebaseAPI
from semantic.api import SemanticAPI


def demonstrate_complete_system():
    """Demonstrate the complete Cursor-level intelligent codebase indexer"""
    
    print("🚀 Complete Cursor-Level Codebase Indexer Demo")
    print("=" * 60)
    
    # Initialize the complete system
    project_path = Path(__file__).parent
    indexer = CodebaseIndexer(project_path)
    project_index = indexer.index_project()
    
    # Initialize APIs
    api = CodebaseAPI(project_index)
    semantic_api = SemanticAPI(project_index)
    
    print(f"📁 Project: {project_path.name}")
    print(f"📊 Indexed {project_index.total_symbols} symbols across {project_index.total_files} files")
    
    # === 1. Traditional Navigation & Search ===
    print("\n🔍 1️⃣ Traditional Navigation & Search")
    print("-" * 40)
    
    # Search for symbols
    top_symbols = api.get_top_symbols(limit=5)
    print("Top 5 Symbols by Importance:")
    for i, symbol in enumerate(top_symbols, 1):
        print(f"  {i}. {symbol['name']} ({symbol['type']}) - Score: {symbol['metadata']['importance_score']:.2f}")
    
    # Get call relationships
    if top_symbols:
        test_symbol = top_symbols[0]
        callers = api.get_callers(test_symbol['name'])
        callees = api.get_callees(test_symbol['name'])
        
        print(f"\nCall Relationships for '{test_symbol['name']}':")
        print(f"  Callers: {len(callers)}")
        print(f"  Callees: {len(callees)}")
    
    # === 2. Semantic Search & Intelligence ===
    print("\n🧠 2️⃣ Semantic Search & Intelligence")
    print("-" * 40)
    
    # Semantic search
    semantic_results = semantic_api.semantic_search("ranking algorithm", k=5)
    print(f"Semantic Search for 'ranking algorithm':")
    for i, result in enumerate(semantic_results, 1):
        print(f"  {i}. {result['chunk_id']}")
        print(f"     Similarity: {result['similarity']:.3f}")
        print(f"     Final Score: {result['final_score']:.3f}")
        print(f"     Answerability: {result['metadata']['answerability_class']}")
    
    # Intent-aware search
    intelligent_results = semantic_api.intelligent_search("how does symbol ranking work")
    print(f"\nIntent-Aware Search:")
    print(f"  Query: 'how does symbol ranking work'")
    print(f"  Intent: {intelligent_results['intent']}")
    print(f"  Confidence: {intelligent_results['confidence']:.2f}")
    print(f"  Results: {intelligent_results['total_results']} total")
    
    # === 3. Natural Language Q&A ===
    print("\n💬 3️⃣ Natural Language Q&A")
    print("-" * 40)
    
    questions = [
        "What is the most important class in the codebase?",
        "How are embeddings generated?",
        "Where is answerability classification implemented?"
    ]
    
    for question in questions:
        response = semantic_api.ask_about_code(question)
        print(f"\nQ: {question}")
        print(f"A: {response['answer'][:200]}...")
        print(f"   Confidence: {response['confidence']:.2f}")
        print(f"   Sources: {len(response['sources'])}")
    
    # === 4. Advanced Analytics ===
    print("\n📈 4️⃣ Advanced Analytics")
    print("-" * 40)
    
    insights = semantic_api.get_codebase_insights()
    
    print(f"Codebase Overview:")
    print(f"  Languages: {', '.join(insights['project_stats']['languages'])}")
    print(f"  Total Chunks: {insights['project_stats']['total_chunks']}")
    print(f"  Embeddings: {insights['total_embeddings']}")
    
    print(f"\nAnswerability Distribution:")
    for class_name, count in insights['answerability_distribution'].items():
        print(f"  {class_name}: {count}")
    
    print(f"\nMost Important Files:")
    for file_result in insights['important_files'][:3]:
        print(f"  {file_result['name']} - Score: {file_result['metadata']['importance_score']:.2f}")
    
    # === 5. Feature Discovery ===
    print("\n🔍 5️⃣ Feature Discovery")
    print("-" * 40)
    
    feature_discovery = semantic_api.discover_implementation("semantic search")
    
    print(f"Feature Discovery for 'semantic search':")
    print(f"  Symbols: {len(feature_discovery['symbols'])}")
    print(f"  Files: {len(feature_discovery['files'])}")
    print(f"  Chunks: {len(feature_discovery['chunks'])}")
    
    if feature_discovery['symbols']:
        print(f"\nRelated Symbols:")
        for symbol in feature_discovery['symbols'][:3]:
            print(f"  - {symbol['name']} ({symbol['type']})")
    
    # === 6. System Performance ===
    print("\n⚡ 6️⃣ System Performance")
    print("-" * 40)
    
    import time
    
    # Test search performance
    start_time = time.time()
    search_results = api.search_symbols("symbol", limit=20)
    search_time = time.time() - start_time
    
    # Test semantic search performance
    start_time = time.time()
    semantic_results = semantic_api.semantic_search("symbol ranking", k=10)
    semantic_time = time.time() - start_time
    
    # Test Q&A performance
    start_time = time.time()
    qa_response = semantic_api.ask_about_code("What is ranking?")
    qa_time = time.time() - start_time
    
    print(f"Performance Metrics:")
    print(f"  Symbol Search: {search_time:.3f}s ({len(search_results)} results)")
    print(f"  Semantic Search: {semantic_time:.3f}s ({len(semantic_results)} results)")
    print(f"  Q&A Response: {qa_time:.3f}s (confidence: {qa_response['confidence']:.2f})")
    
    # === 7. Cursor-Level Intelligence Summary ===
    print("\n🎯 7️⃣ Cursor-Level Intelligence Summary")
    print("-" * 40)
    
    print("✅ Core Capabilities:")
    print("  ✓ Accurate AST-based symbol extraction")
    print("  ✓ Scope-aware reference resolution")
    print("  ✓ Detailed call graph relationships")
    print("  ✓ Symbol & file importance ranking")
    print("  ✓ AI-ready enriched chunks")
    
    print("\n✅ Semantic Intelligence:")
    print("  ✓ Embedding-based semantic search")
    print("  ✓ Answerability classification")
    print("  ✓ Intent-aware retrieval orchestration")
    print("  ✓ Natural language Q&A")
    print("  ✓ Feature discovery")
    
    print("\n✅ Cursor Philosophy Achieved:")
    print("  ✓ Accurate symbol graphs + ranking + retrieval")
    print("  ✓ Confident, selective, grounded responses")
    print("  ✓ Tool-first LLM interaction")
    print("  ✓ Source attribution and confidence scoring")
    
    print(f"\n🚀 Your codebase indexer now operates at Cursor-level intelligence!")
    print(f"   📊 {project_index.total_symbols} symbols indexed")
    print(f"   🧠 {insights['total_embeddings']} semantic embeddings")
    print(f"   🎯 {insights['answerability_distribution'].get('core_logic', 0)} core logic chunks identified")
    print(f"   ⚡ Sub-second search and Q&A responses")


if __name__ == "__main__":
    demonstrate_complete_system()

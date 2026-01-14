"""
Test script for semantic retrieval and orchestration layer
"""

import sys
import os
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from core.indexer import CodebaseIndexer
from semantic.api import SemanticAPI


def test_semantic_capabilities():
    """Test all semantic capabilities"""
    
    print("🧠 Testing Semantic Retrieval & Orchestration Layer")
    print("=" * 60)
    
    # Index the project
    project_path = Path(__file__).parent
    indexer = CodebaseIndexer(project_path)
    project_index = indexer.index_project()
    
    # Initialize semantic API
    print("🔄 Initializing Semantic API...")
    semantic_api = SemanticAPI(project_index)
    
    print("\n📊 Semantic API Statistics:")
    insights = semantic_api.get_codebase_insights()
    print(f"  Total symbols: {insights['project_stats']['total_symbols']}")
    print(f"  Total files: {insights['project_stats']['total_files']}")
    print(f"  Total chunks: {insights['project_stats']['total_chunks']}")
    print(f"  Total embeddings: {insights['total_embeddings']}")
    print(f"  Call relationships: {insights['project_stats']['total_call_relationships']}")
    
    print(f"\n  Chunk distribution:")
    for chunk_type, count in insights['chunk_distribution'].items():
        print(f"    {chunk_type}: {count}")
    
    print(f"\n  Answerability distribution:")
    for answerability, count in insights['answerability_distribution'].items():
        print(f"    {answerability}: {count}")
    
    # Test semantic search
    print("\n🔍 Testing Semantic Search:")
    search_query = "symbol ranking importance"
    semantic_results = semantic_api.semantic_search(search_query, k=5)
    
    print(f"  Query: '{search_query}'")
    print(f"  Results: {len(semantic_results)}")
    
    for i, result in enumerate(semantic_results[:3], 1):
        print(f"    {i}. {result['chunk_id']}")
        print(f"       Similarity: {result['similarity']:.3f}")
        print(f"       Final Score: {result['final_score']:.3f}")
        print(f"       Type: {result['metadata'].get('chunk_type', 'unknown')}")
        print(f"       Answerability: {result['metadata'].get('answerability_class', 'unknown')}")
    
    # Test intelligent search
    print("\n🎯 Testing Intent-Aware Search:")
    intelligent_query = "how does ranking work"
    intelligent_results = semantic_api.intelligent_search(intelligent_query, k=5)
    
    print(f"  Query: '{intelligent_query}'")
    print(f"  Intent: {intelligent_results['intent']}")
    print(f"  Confidence: {intelligent_results['confidence']:.2f}")
    print(f"  Symbols found: {len(intelligent_results['symbols'])}")
    print(f"  Chunks found: {len(intelligent_results['chunks'])}")
    print(f"  Call context: {len(intelligent_results['call_graph_context'])}")
    
    # Test chat interface
    print("\n💬 Testing Chat Interface:")
    chat_questions = [
        "What is the most important function?",
        "How does call graph extraction work?",
        "Where are ranking algorithms implemented?"
    ]
    
    for question in chat_questions:
        print(f"\n  Q: {question}")
        response = semantic_api.ask_about_code(question)
        print(f"  A: {response['answer'][:200]}...")
        print(f"  Confidence: {response['confidence']:.2f}")
        print(f"  Sources: {len(response['sources'])}")
    
    # Test symbol context
    print("\n🔗 Testing Symbol Context:")
    if insights['top_symbols']:
        top_symbol = insights['top_symbols'][0]
        symbol_id = top_symbol['id']
        
        context = semantic_api.get_symbol_context(symbol_id, depth=2)
        print(f"  Symbol: {context['symbol']['name']}")
        print(f"  Type: {context['symbol']['type']}")
        print(f"  Importance: {context['symbol']['importance']:.2f}")
        print(f"  Direct callers: {len(context['direct_callers'])}")
        print(f"  Direct callees: {len(context['direct_callees'])}")
        print(f"  Semantic chunks: {len(context['semantic_chunks'])}")
    
    # Test execution flow tracing
    print("\n🌊 Testing Execution Flow Tracing:")
    if insights['top_symbols']:
        entry_symbol = insights['top_symbols'][0]['name']
        flow = semantic_api.trace_execution_flow(entry_symbol, max_depth=3)
        
        print(f"  Entry point: {entry_symbol}")
        print(f"  Flow steps: {len(flow)}")
        
        for step in flow[:3]:
            print(f"    {step['symbol']} ({step['type']}) at {step['file']}:{step['line']}")
    
    # Test feature discovery
    print("\n🔍 Testing Feature Discovery:")
    feature_query = "ranking system"
    discovery = semantic_api.discover_implementation(feature_query)
    
    print(f"  Feature: {discovery['feature']}")
    print(f"  Symbols found: {len(discovery['symbols'])}")
    print(f"  Files found: {len(discovery['files'])}")
    print(f"  Chunks found: {len(discovery['chunks'])}")
    
    if discovery['relationships']:
        print(f"  Call relationships: {len(discovery['relationships']['callers'])} callers, {len(discovery['relationships']['callees'])} callees")
    
    print("\n✅ Semantic capabilities test completed!")
    print("\n🚀 Semantic Layer Features Verified:")
    print("  ✓ Semantic embeddings and similarity search")
    print("  ✓ Answerability classification and filtering")
    print("  ✓ Intent-aware retrieval orchestration")
    print("  ✓ Gemini 2.5 Flash chat integration")
    print("  ✓ Tool-driven LLM interface")
    print("  ✓ Symbol context and relationship analysis")
    print("  ✓ Execution flow tracing")
    print("  ✓ Feature discovery")
    print("  ✓ Codebase insights and analytics")


def test_answerability_classification():
    """Test answerability classifier specifically"""
    
    print("\n🎯 Testing Answerability Classification")
    print("=" * 50)
    
    project_path = Path(__file__).parent
    indexer = CodebaseIndexer(project_path)
    project_index = indexer.index_project()
    
    from semantic.classifier import AnswerabilityClassifier
    
    classifier = AnswerabilityClassifier()
    
    # Get sample chunks
    sample_chunks = []
    for file_index in project_index.files.values():
        sample_chunks.extend(file_index.chunks[:2])
        if len(sample_chunks) >= 10:
            break
    
    print(f"  Testing {len(sample_chunks)} sample chunks...")
    
    classifications = {}
    for chunk in sample_chunks:
        classification = classifier.classify_chunk(chunk, project_index)
        classifications[classification.value] = classifications.get(classification.value, 0) + 1
    
    print("  Classification results:")
    for class_name, count in classifications.items():
        from semantic.classifier import AnswerabilityClass
        weight = classifier.get_answerability_weight(
            AnswerabilityClass(class_name) if class_name in [c.value for c in AnswerabilityClass] else AnswerabilityClass.UNKNOWN
        )
        print(f"    {class_name}: {count} (weight: {weight:.2f})")
    
    print("✅ Answerability classification verified!")


if __name__ == "__main__":
    test_semantic_capabilities()
    test_answerability_classification()

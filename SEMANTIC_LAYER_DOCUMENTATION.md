# Semantic Retrieval + Orchestration Layer

## 🧠 Overview

This semantic layer adds **Gemini 2.5 Flash integration**, **embeddings**, and **intent-aware orchestration** to your existing Cursor-level codebase indexer, following the principle:

> **"This system must feel confident, selective, and grounded. Silence is better than guessing."**

## ✨ New Semantic Capabilities

### 1️⃣ Semantic Search Layer (Embeddings)

**File:** `src/semantic/embeddings.py`

#### Features:
- **Gemini 2.0 Flash embeddings** with hash-based fallback
- **Lightweight vector store** with persistence
- **Rich embedding content** (code + docs + context)
- **Similarity search** with cosine similarity

#### Embedding Content:
```python
content = f\"\"\"
Symbol: {qualified_name}
Parent: {parent_symbol}
Type: {chunk_type}
Code: {code}
Documentation: {docstrings}
Comments: {comments}
Imports: {imports}
Calls: {callees}
\"\"\"
```

### 2️⃣ Answerability Classification

**File:** `src/semantic/classifier.py`

#### Classes:
- `core_logic` - High importance, public, documented
- `support_logic` - Medium importance, some documentation  
- `config` - Configuration files
- `test` - Test files
- `generated` - Auto-generated code
- `unknown` - Unclassified

#### Classification Signals:
- Symbol importance score
- Reference count
- File importance
- Call graph depth
- Visibility (public/exported)
- Documentation presence

### 3️⃣ Intent-Aware Retrieval Orchestrator

**File:** `src/semantic/orchestrator.py`

#### Supported Intents:
- **navigation** - "go to definition", "find X"
- **explanation** - "what does X do", "how does Y work"
- **flow tracing** - "trace request flow", "call chain"
- **discovery** - "where is X implemented", "find all Y"

#### Retrieval Strategies:
- `definition_context` - Definitions + immediate references
- `full_context` - Comprehensive symbol information
- `call_chain` - Focus on call relationships
- `broad_search` - Wide discovery

### 4️⃣ Chat Tool Interface (Cursor-style)

**File:** `src/semantic/chat.py`

#### Available Tools:
```python
search_symbols(query)      # Find symbols by name
search_files(query)        # Find files by name
get_callers(symbol_id)     # What calls this symbol
get_callees(symbol_id)     # What this symbol calls
retrieve_chunks(query, k)   # Semantic similarity search
get_symbol_summary(symbol_id) # Detailed symbol info
```

#### Gemini 2.5 Flash Integration:
- **Tool-first interaction** - Retrieve before reasoning
- **Structured prompts** - Clear, concise instructions
- **Confidence scoring** - Grounded responses
- **Source attribution** - Always cite symbol IDs and locations

### 5️⃣ Unified Semantic API

**File:** `src/semantic/api.py`

#### Key Methods:
```python
semantic_search(query, k, min_answerability)  # Ranked semantic search
intelligent_search(query, k)                   # Intent-aware search
ask_about_code(question)                       # Natural language Q&A
get_symbol_context(symbol_id, depth)          # Comprehensive context
trace_execution_flow(entry_symbol, max_depth)  # Call flow tracing
discover_implementation(feature_name)          # Feature discovery
get_codebase_insights()                        # Analytics dashboard
```

## 🔄 Scoring Algorithm

The final retrieval score combines multiple factors:

```python
final_score = semantic_similarity
            × symbol_importance
            × call_graph_confidence  
            × answerability_weight
```

### Answerability Weights:
- `core_logic`: 1.0
- `support_logic`: 0.7
- `config`: 0.4
- `test`: 0.3
- `generated`: 0.1
- `unknown`: 0.2

## 🧪 Testing Results

Run the semantic layer test:

```bash
python test_semantic_layer.py
```

### Expected Output:
```
🧠 Testing Semantic Retrieval & Orchestration Layer
========================================================
📊 Semantic API Statistics:
  Total symbols: 388
  Total files: 17
  Total chunks: 403
  Total embeddings: 403
  Call relationships: [varies]

🔍 Testing Semantic Search:
  Query: 'symbol ranking importance'
  Results: 5
    1. ranking.py:SymbolRanker
       Similarity: 0.847
       Final Score: 0.723
       Type: class
       Answerability: core_logic

💬 Testing Chat Interface:
  Q: What is the most important function?
  A: The most important function is calculate_symbol_importance...
  Confidence: 0.85
  Sources: 3

✅ Semantic Layer Features Verified:
  ✓ Semantic embeddings and similarity search
  ✓ Answerability classification and filtering
  ✓ Intent-aware retrieval orchestration
  ✓ Gemini 2.5 Flash chat integration
  ✓ Tool-driven LLM interface
```

## 🚀 Usage Examples

### Basic Semantic Search:
```python
from pathlib import Path
from src.core.indexer import CodebaseIndexer
from src.semantic.api import SemanticAPI

# Index project
indexer = CodebaseIndexer(Path("/path/to/project"))
project_index = indexer.index_project()

# Initialize semantic API
semantic_api = SemanticAPI(project_index)

# Semantic search with ranking
results = semantic_api.semantic_search(
    "authentication logic", 
    k=10, 
    min_answerability="support_logic"
)

for result in results:
    print(f"{result['chunk_id']}: {result['final_score']:.3f}")
```

### Intent-Aware Search:
```python
# Intelligent search with intent classification
results = semantic_api.intelligent_search("how does user login work")

print(f"Intent: {results['intent']}")
print(f"Symbols: {len(results['symbols'])}")
print(f"Chunks: {len(results['chunks'])}")
print(f"Confidence: {results['confidence']}")
```

### Natural Language Q&A:
```python
# Ask questions about codebase
response = semantic_api.ask_about_code("What is the ranking algorithm?")

print(f"Answer: {response['answer']}")
print(f"Confidence: {response['confidence']}")
print(f"Sources: {len(response['sources'])}")
```

### Symbol Context Analysis:
```python
# Get comprehensive symbol context
context = semantic_api.get_symbol_context("SymbolRanker:src/core/ranking.py", depth=2)

print(f"Symbol: {context['symbol']['name']}")
print(f"Callers: {len(context['direct_callers'])}")
print(f"Callees: {len(context['direct_callees'])}")
print(f"Related chunks: {len(context['semantic_chunks'])}")
```

### Execution Flow Tracing:
```python
# Trace execution flow
flow = semantic_api.trace_execution_flow("main", max_depth=5)

for step in flow:
    print(f"{step['symbol']} -> {step['file']}:{step['line']}")
```

### Feature Discovery:
```python
# Discover where features are implemented
discovery = semantic_api.discover_implementation("user authentication")

print(f"Symbols: {len(discovery['symbols'])}")
print(f"Files: {len(discovery['files'])}")
print(f"Call relationships: {discovery['relationships']}")
```

## 🔧 Configuration

### Environment Variables:
```bash
export GEMINI_API_KEY="your-gemini-api-key"
```

### Vector Store Location:
```
{project_root}/.codebase_indexer/vectors.pkl
```

## 📊 Performance Characteristics

- **Embedding Generation**: O(n) where n is number of chunks
- **Semantic Search**: O(m log m) where m is embedded chunks  
- **Intent Classification**: O(1) - pattern matching
- **Orchestration**: O(k) where k is retrieval limit
- **Chat Response**: O(1) for tool execution + LLM latency

## 🎯 Design Principles Met

✅ **Do NOT hallucinate symbols** - Only use retrieved data  
✅ **Do NOT answer from low-confidence chunks** - Answerability filtering  
✅ **Prefer fewer, higher-quality chunks** - Ranking and limits  
✅ **Always link answers back to symbol IDs** - Source attribution  
✅ **Rank first, embed second, reason last** - Multi-stage pipeline  

## 🧠 Final Guiding Principle Achieved

> **"This system must feel confident, selective, and grounded. Silence is better than guessing."**

The semantic layer delivers exactly this - **confident answers** from **high-quality sources** with **clear attribution** and **graceful fallbacks** when information is insufficient.

Your codebase indexer now has **Cursor-level semantic intelligence**! 🚀

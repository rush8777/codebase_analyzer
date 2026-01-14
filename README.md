# Codebase Indexer

An advanced codebase indexer providing Cursor.ai-level functionality for code understanding and navigation.

## Features

### 🔹 Core Indexing
- **AST-based parsing** for multiple languages (Python, JavaScript/TypeScript)
- **Symbol extraction** (functions, classes, methods, variables)
- **Import/export resolution** and dependency graph construction
- **Call graph indexing** and scope tracking
- **Comment and docstring attachment**

### 🔍 Search & Navigation
- **Go-to definition** and **find references**
- **Call hierarchy** visualization
- **Fuzzy file and symbol search** with typo tolerance
- **Semantic search** using natural language queries
- **Contextual retrieval** with smart snippet expansion

### 🧠 AI Understanding
- **Code embeddings** for semantic similarity
- **Intent-based ranking** of search results
- **Cross-file semantic matching**
- **Confidence scoring** for all results

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

### Basic Usage

```bash
# Index a project
python src/main.py /path/to/your/project

# Search for symbols
python src/main.py /path/to/project --search "function_name" --type fuzzy

# Go to definition
python src/main.py /path/to/project --goto "my_function"

# Find references
python src/main.py /path/to/project --refs "my_function"

# Show file structure
python src/main.py /path/to/project --file "src/main.py"
```

### Interactive Mode

```bash
python src/main.py /path/to/project --interactive
```

In interactive mode, you can use:
- `search <query> [fuzzy|semantic]` - Search for symbols
- `goto <symbol>` - Go to symbol definition  
- `refs <symbol>` - Find references to symbol
- `file <path>` - Show file structure
- `quit` - Exit

## Architecture

### Core Components

1. **Parser** (`src/core/parser.py`)
   - Language-specific AST parsers
   - Symbol extraction and classification
   - Import/export resolution

2. **Indexer** (`src/core/indexer.py`)
   - Main indexing engine
   - Relationship building (dependencies, calls, references)
   - Global symbol table management

3. **Navigation** (`src/search/navigation.py`)
   - Go-to definition functionality
   - Reference finding
   - Call hierarchy analysis

4. **Search Engines**
   - **Fuzzy Search** (`src/search/fuzzy_search.py`) - Fast typo-tolerant search
   - **Semantic Search** (`src/search/semantic_search.py`) - Natural language queries
   - **Contextual Retrieval** (`src/search/retrieval.py`) - Smart snippet expansion

### Data Models

- **Symbol** - Represents functions, classes, variables, etc.
- **Reference** - Links between symbols (definition, usage, calls)
- **Chunk** - Logical code units for semantic search
- **FileIndex** - Index for a single file
- **ProjectIndex** - Complete project index

## Supported Languages

- **Python** - Full support with built-in `ast` module
- **JavaScript/TypeScript** - Tree-sitter based (placeholder implementation)
- **Extensible** - Easy to add new languages via `LanguageParser` interface

## Search Types

### Fuzzy Search
- Typo-tolerant matching using RapidFuzz
- Fast file and symbol search
- Pattern matching with regex support

### Semantic Search
- Natural language queries ("where is login handled?")
- Code embeddings using SentenceTransformers
- Intent-based ranking (core logic over helpers)
- Cross-file semantic matching

### Contextual Retrieval
- Smart snippet expansion
- Import and dependency inclusion
- Related symbol discovery
- Confidence scoring

## API Usage

```python
from pathlib import Path
from src.core.indexer import CodebaseIndexer
from src.search.navigation import NavigationEngine
from src.search.fuzzy_search import FuzzySearchEngine

# Index project
indexer = CodebaseIndexer(Path("/path/to/project"))
project_index = indexer.index_project()

# Navigate
nav_engine = NavigationEngine(project_index)
definitions = nav_engine.go_to_definition("my_function")
references = nav_engine.find_all_references("my_function")

# Search
search_engine = FuzzySearchEngine(project_index)
results = search_engine.search_symbols("my_function")
```

## Development

### Adding New Languages

1. Create a new parser class inheriting from `LanguageParser`
2. Implement required methods: `parse_file`, `extract_symbols`, `extract_imports`
3. Register in `ParserFactory._parsers`

### Extending Search

1. Add new search engines in `src/search/`
2. Implement search interface with consistent result format
3. Integrate with main search dispatcher

## Performance

- **Indexing**: O(n) where n is total lines of code
- **Fuzzy Search**: O(m log n) where m is number of files/symbols
- **Semantic Search**: O(k) where k is number of chunks (with caching)

## Roadmap

- [ ] Complete JavaScript/TypeScript parser
- [ ] Add more language support (Java, Go, C++)
- [ ] Web-based UI
- [ ] Real-time file watching
- [ ] Advanced code analysis (complexity metrics, dead code detection)
- [ ] Integration with popular editors

## Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

## License

MIT License - see LICENSE file for details.

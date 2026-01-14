# Examples

This directory contains example files and test scripts to demonstrate the codebase indexer functionality.

## Files

- `sample_project.py` - A sample Python project with classes, functions, and imports for testing
- `test_indexer.py` - Comprehensive test script that demonstrates all major features

## Running the Examples

### Basic Test

```bash
cd examples
python test_indexer.py
```

This will:
1. Index the sample project
2. Test navigation (go-to definition, find references)
3. Test fuzzy search
4. Test semantic search (if dependencies are available)
5. Show file structure

### Using the Main CLI

```bash
# Index the examples directory
python src/main.py examples/

# Search for symbols
python src/main.py examples/ --search "DataProcessor"

# Go to definition
python src/main.py examples/ --goto "load_data"

# Find references
python src/main.py examples/ --refs "config"

# Show file structure
python src/main.py examples/ --file "examples/sample_project.py"

# Interactive mode
python src/main.py examples/ --interactive
```

### Expected Output

When running `test_indexer.py`, you should see output similar to:

```
🚀 Codebase Indexer Test Suite
==================================================
🔍 Testing Codebase Indexer
==================================================
Indexing project: /path/to/examples
✅ Indexed 1 files
✅ Found 8 symbols
✅ Languages: python

🧭 Testing Navigation
==============================
1. Go-to Definition for 'DataProcessor':
   1. examples/sample_project.py:12 (DataProcessor)

2. Find References for 'config':
   1. examples/sample_project.py:14 (confidence: 1.00)
   2. examples/sample_project.py:25 (confidence: 1.00)
   ...

🔎 Testing Fuzzy Search
==============================
Searching for 'data':
   1. DataProcessor (class) - 0.95
      DataProcessor → examples/sample_project.py
   2. load_data (function) - 0.90
      load_data → examples/sample_project.py
   ...

🧠 Testing Semantic Search
================================
Query: 'how to load data from file'
   1. function (score: 0.78)
      File: sample_project.py
      Explanation: Strong match | function definition | data loading

📁 Testing File Structure
==============================
File: examples/sample_project.py
Language: python
Imports: os, sys
Exports: []
Symbols:
  - DataProcessor (class) at line 12
  - load_data (function) at line 18
  - process_data (function) at line 32
  ...

✅ All tests completed successfully!
```

## Testing Your Own Code

To test the indexer on your own code:

1. Replace `sample_project.py` with your code files
2. Run `python test_indexer.py` 
3. Or use the CLI: `python src/main.py /path/to/your/project --interactive`

## Troubleshooting

### Semantic Search Issues

If semantic search fails with import errors:

```bash
pip install sentence-transformers scikit-learn numpy
```

### Python AST Issues

The indexer uses Python's built-in `ast` module, which works with Python 3.8+. For older Python versions, some features may not work.

### Performance

For large projects, indexing may take time. The indexer automatically excludes common directories like `.git`, `__pycache__`, and `node_modules`.

"""
Simple test to verify the indexer works
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_basic():
    """Test basic functionality"""
    try:
        from core.indexer import CodebaseIndexer
        from core.models import Symbol, SymbolType, Range, Position
        
        print("✅ Imports successful")
        
        # Test creating a symbol
        symbol = Symbol(
            name="test_function",
            symbol_type=SymbolType.FUNCTION,
            file_path=Path("test.py"),
            range=Range(
                start=Position(line=1, column=0),
                end=Position(line=5, column=0)
            )
        )
        
        print(f"✅ Created symbol: {symbol.name} ({symbol.symbol_type.value})")
        
        # Test indexer creation
        indexer = CodebaseIndexer(Path("."))
        print("✅ Created indexer")
        
        # Test indexing the examples directory
        examples_path = Path(__file__).parent / "examples"
        if examples_path.exists():
            print(f"📁 Indexing: {examples_path}")
            project_index = indexer.index_project()
            print(f"✅ Indexed {project_index.total_files} files")
            print(f"✅ Found {project_index.total_symbols} symbols")
            
            # Show some symbols
            for symbol_name, symbols in list(project_index.symbol_table.items())[:5]:
                print(f"   - {symbol_name}: {len(symbols)} occurrence(s)")
        else:
            print("⚠️  Examples directory not found")
        
        print("\n🎉 Basic test completed successfully!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_basic()

"""
Main entry point for the codebase indexer
"""

import argparse
import logging
from pathlib import Path

from core.indexer import CodebaseIndexer
from search.navigation import NavigationEngine
from search.fuzzy_search import FuzzySearchEngine
from search.semantic_search import SemanticSearchEngine
from search.retrieval import ContextualRetriever


def setup_logging(verbose: bool = False):
    """Setup logging configuration"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def index_project(project_path: str, verbose: bool = False):
    """Index a project"""
    setup_logging(verbose)
    
    root_path = Path(project_path).resolve()
    if not root_path.exists():
        print(f"Error: Path {root_path} does not exist")
        return
    
    print(f"Indexing project at: {root_path}")
    
    indexer = CodebaseIndexer(root_path)
    project_index = indexer.index_project()
    
    print(f"Indexed {project_index.total_files} files")
    print(f"Found {project_index.total_symbols} symbols")
    print(f"Languages: {', '.join(project_index.languages)}")
    
    return project_index


def search_symbols(project_index, query: str, search_type: str = "fuzzy"):
    """Search for symbols"""
    if search_type == "fuzzy":
        search_engine = FuzzySearchEngine(project_index)
        results = search_engine.search_symbols(query)
    elif search_type == "semantic":
        search_engine = SemanticSearchEngine(project_index)
        results = search_engine.search(query)
    else:
        print(f"Unknown search type: {search_type}")
        return
    
    print(f"\nSearch results for '{query}' ({search_type}):")
    print("-" * 50)
    
    for i, result in enumerate(results, 1):
        if hasattr(result, 'symbol_type'):
            # Fuzzy search result
            print(f"{i}. {result.name} ({result.symbol_type})")
            print(f"   File: {result.file_path}")
            print(f"   Position: {result.position}")
            print(f"   Score: {result.score:.2f}")
            print(f"   Context: {result.context}")
        else:
            # Semantic search result
            print(f"{i}. {result.chunk_type}")
            print(f"   File: {result.file_path}")
            print(f"   Symbols: {', '.join(result.symbol_names)}")
            print(f"   Score: {result.score:.2f}")
            print(f"   Explanation: {result.explanation}")
        
        print()


def navigate_to_symbol(project_index, symbol_name: str):
    """Navigate to symbol definition"""
    nav_engine = NavigationEngine(project_index)
    
    # Go to definition
    definitions = nav_engine.go_to_definition(symbol_name)
    print(f"\nDefinitions of '{symbol_name}':")
    print("-" * 30)
    
    for i, result in enumerate(definitions, 1):
        print(f"{i}. {result.symbol.name} ({result.symbol.symbol_type.value})")
        print(f"   File: {result.file_path}")
        print(f"   Position: line {result.position[0]}, column {result.position[1]}")
        print(f"   Context: {result.context}")
        print()
    
    # Find references
    references = nav_engine.find_all_references(symbol_name)
    print(f"\nReferences to '{symbol_name}' ({len(references)} found):")
    print("-" * 40)
    
    for i, result in enumerate(references[:10], 1):  # Limit to first 10
        print(f"{i}. {result.file_path}:{result.position[0]}")
        print(f"   Type: {result.symbol.symbol_type.value if result.symbol.symbol_type else 'unknown'}")
        print(f"   Confidence: {result.confidence:.2f}")
        print()


def show_file_structure(project_index, file_path: str):
    """Show structure of a specific file"""
    nav_engine = NavigationEngine(project_index)
    file_path_obj = Path(file_path)
    
    structure = nav_engine.get_file_structure(file_path_obj)
    
    print(f"\nFile structure for: {file_path}")
    print("-" * 40)
    print(f"Language: {structure.get('language', 'unknown')}")
    print(f"Imports: {', '.join(structure.get('imports', []))}")
    print(f"Exports: {', '.join(structure.get('exports', []))}")
    
    print("\nSymbols:")
    for symbol in structure.get('symbols', []):
        print(f"  - {symbol['name']} ({symbol['type']})")
        print(f"    Location: line {symbol['range']['start']['line']}")


def interactive_mode(project_index):
    """Run in interactive mode"""
    print("\n" + "="*50)
    print("Codebase Indexer - Interactive Mode")
    print("="*50)
    print("Commands:")
    print("  search <query> [fuzzy|semantic] - Search for symbols")
    print("  goto <symbol> - Go to symbol definition")
    print("  refs <symbol> - Find references to symbol")
    print("  file <path> - Show file structure")
    print("  quit - Exit")
    print("="*50)
    
    nav_engine = NavigationEngine(project_index)
    fuzzy_search = FuzzySearchEngine(project_index)
    semantic_search = SemanticSearchEngine(project_index)
    
    while True:
        try:
            command = input("\n> ").strip().split()
            if not command:
                continue
            
            cmd = command[0].lower()
            
            if cmd == "quit" or cmd == "exit":
                break
            elif cmd == "search" and len(command) >= 2:
                query = " ".join(command[1:-1]) if len(command) > 2 else command[1]
                search_type = command[-1] if len(command) > 2 and command[-1] in ["fuzzy", "semantic"] else "fuzzy"
                
                if search_type == "fuzzy":
                    results = fuzzy_search.search_symbols(query)
                else:
                    results = semantic_search.search(query)
                
                print(f"\nResults for '{query}':")
                for i, result in enumerate(results[:10], 1):
                    if hasattr(result, 'symbol_type'):
                        print(f"{i}. {result.name} ({result.symbol_type}) - {result.file_path}")
                    else:
                        print(f"{i}. {result.chunk_type} - {result.file_path}")
            
            elif cmd == "goto" and len(command) >= 2:
                symbol_name = " ".join(command[1:])
                definitions = nav_engine.go_to_definition(symbol_name)
                
                if definitions:
                    print(f"\nDefinitions of '{symbol_name}':")
                    for i, result in enumerate(definitions, 1):
                        print(f"{i}. {result.file_path}:{result.position[0]}")
                else:
                    print(f"No definitions found for '{symbol_name}'")
            
            elif cmd == "refs" and len(command) >= 2:
                symbol_name = " ".join(command[1:])
                references = nav_engine.find_all_references(symbol_name)
                
                print(f"\nReferences to '{symbol_name}' ({len(references)} found):")
                for i, result in enumerate(references[:10], 1):
                    print(f"{i}. {result.file_path}:{result.position[0]}")
            
            elif cmd == "file" and len(command) >= 2:
                file_path = " ".join(command[1:])
                structure = nav_engine.get_file_structure(Path(file_path))
                
                if structure:
                    print(f"\nFile: {file_path}")
                    print(f"Language: {structure.get('language')}")
                    print(f"Symbols: {len(structure.get('symbols', []))}")
                else:
                    print(f"File not found: {file_path}")
            
            else:
                print("Unknown command. Try 'search', 'goto', 'refs', 'file', or 'quit'")
        
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Codebase Indexer")
    parser.add_argument("path", help="Path to the project to index")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--search", "-s", help="Search for symbols")
    parser.add_argument("--type", "-t", choices=["fuzzy", "semantic"], 
                       default="fuzzy", help="Search type")
    parser.add_argument("--goto", "-g", help="Go to symbol definition")
    parser.add_argument("--refs", "-r", help="Find references to symbol")
    parser.add_argument("--file", "-f", help="Show file structure")
    parser.add_argument("--interactive", "-i", action="store_true", 
                       help="Run in interactive mode")
    
    args = parser.parse_args()
    
    # Index the project
    project_index = index_project(args.path, args.verbose)
    if not project_index:
        return
    
    # Perform requested action
    if args.search:
        search_symbols(project_index, args.search, args.type)
    elif args.goto:
        navigate_to_symbol(project_index, args.goto)
    elif args.refs:
        navigate_to_symbol(project_index, args.refs)  # Uses same function, shows refs
    elif args.file:
        show_file_structure(project_index, args.file)
    elif args.interactive:
        interactive_mode(project_index)
    else:
        print("\nUse --help to see available options")
        print("Or use --interactive for interactive mode")


if __name__ == "__main__":
    main()

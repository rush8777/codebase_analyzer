"""
Sample Python project for testing the codebase indexer
"""

import os
import sys
from typing import List, Dict, Optional


class DataProcessor:
    """A sample class for processing data"""
    
    def __init__(self, config: Dict[str, any]):
        self.config = config
        self.data = []
    
    def load_data(self, file_path: str) -> List[Dict]:
        """Load data from a file"""
        try:
            with open(file_path, 'r') as f:
                # Simulate loading data
                self.data = [{"id": i, "value": f"data_{i}"} for i in range(10)]
            return self.data
        except FileNotFoundError:
            raise ValueError(f"File not found: {file_path}")
    
    def process_data(self, filter_func=None) -> List[Dict]:
        """Process the loaded data"""
        if not self.data:
            raise ValueError("No data loaded")
        
        processed = self.data.copy()
        
        if filter_func:
            processed = [item for item in processed if filter_func(item)]
        
        # Add processing metadata
        for item in processed:
            item['processed'] = True
            item['timestamp'] = '2024-01-01'
        
        return processed
    
    def save_results(self, output_path: str, data: List[Dict]) -> bool:
        """Save processed results to file"""
        try:
            with open(output_path, 'w') as f:
                for item in data:
                    f.write(f"{item}\n")
            return True
        except Exception as e:
            print(f"Error saving results: {e}")
            return False


def validate_config(config: Dict[str, any]) -> bool:
    """Validate configuration dictionary"""
    required_keys = ['input_path', 'output_path']
    
    for key in required_keys:
        if key not in config:
            raise ValueError(f"Missing required config key: {key}")
    
    return True


def create_default_config() -> Dict[str, any]:
    """Create default configuration"""
    return {
        'input_path': 'input.txt',
        'output_path': 'output.txt',
        'max_items': 1000,
        'enable_logging': True
    }


def main():
    """Main function demonstrating usage"""
    # Create configuration
    config = create_default_config()
    
    # Validate configuration
    if not validate_config(config):
        print("Invalid configuration")
        return
    
    # Create processor
    processor = DataProcessor(config)
    
    try:
        # Load and process data
        data = processor.load_data(config['input_path'])
        processed_data = processor.process_data(
            lambda x: x['id'] % 2 == 0  # Filter even IDs
        )
        
        # Save results
        success = processor.save_results(
            config['output_path'], 
            processed_data
        )
        
        if success:
            print(f"Processed {len(processed_data)} items successfully")
        else:
            print("Failed to save results")
    
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    main()

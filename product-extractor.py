import json
import csv
import os
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urlencode

def clean_product_url(url):
    """
    Clean product URL to keep only the base URL and variant parameter
    Example: removes utm_medium, utm_source, utm_content, utm_campaign, currency
    Keeps: base URL + variant parameter
    """
    if not url:
        return 'N/A'
    
    try:
        # Parse the URL
        parsed = urlparse(url)
        
        # Get query parameters
        params = parse_qs(parsed.query)
        
        # Keep only the variant parameter if it exists
        if 'variant' in params:
            clean_query = f"variant={params['variant'][0]}"
            return f"{parsed.scheme}://{parsed.netloc}{parsed.path}?{clean_query}"
        else:
            # No variant parameter, return just the base URL
            return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    except:
        return url  # Return original if parsing fails

def load_sku_mapping(csv_file):
    """
    Load the all.csv file and create a mapping of SKU to ID and product link
    """
    sku_to_data = {}
    
    try:
        with open(csv_file, 'r', encoding='utf-8', newline='') as f:
            # Auto-detect delimiter (handles tab- or comma-delimited files)
            sample = f.read(8192)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=[',', '\t', ';', '|'])
                delimiter = dialect.delimiter
            except Exception:
                # Heuristic fallback: prefer tab if it looks common in sample
                delimiter = '\t' if sample.count('\t') > sample.count(',') else ','

            reader = csv.DictReader(f, delimiter=delimiter)
            for row in reader:
                sku = row.get('sku', '').strip()
                product_id = row.get('id', '').strip()
                product_link = row.get('link', '').strip()
                
                if sku and product_id:
                    sku_to_data[sku] = {
                        'id': product_id,
                        'link': clean_product_url(product_link)
                    }
        
        print(f"✓ Loaded {len(sku_to_data)} SKU mappings from {csv_file}")
        return sku_to_data
    
    except FileNotFoundError:
        print(f"✗ Error: Could not find {csv_file}")
        return {}
    except Exception as e:
        print(f"✗ Error loading CSV: {e}")
        return {}

def process_json_file(json_file, sku_mapping):
    """
    Process a single JSON file and extract product data
    """
    results = []
    
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        products = data.get('products', [])
        print(f"\n✓ Processing {json_file}")
        print(f"  Found {len(products)} products")
        
        for product in products:
            title = product.get('title', 'N/A')
            variants = product.get('variants', [])
            
            # Process each variant
            for variant in variants:
                sku = variant.get('sku', 'N/A').strip()
                
                # Look up the ID and link from the CSV mapping
                sku_data = sku_mapping.get(sku)
                if sku_data:
                    product_id = sku_data['id']
                    product_link = sku_data['link']
                else:
                    product_id = 'NOT FOUND'
                    product_link = 'NOT FOUND'
                
                # Combine title with variant title if available
                variant_title = variant.get('title')
                if variant_title and variant_title.lower() != 'default title':
                    full_title = f"{title} | {variant_title}"
                else:
                    full_title = title
                
                results.append({
                    'title': full_title,
                    'url': product_link,
                    'sku': sku,
                    'id': product_id
                })
        
        print(f"  Extracted {len(results)} product variants")
        return results
    
    except FileNotFoundError:
        print(f"✗ Error: Could not find {json_file}")
        return []
    except json.JSONDecodeError as e:
        print(f"✗ Error: Invalid JSON in {json_file}: {e}")
        return []
    except Exception as e:
        print(f"✗ Error processing {json_file}: {e}")
        return []

def write_master_file(results, output_file):
    """
    Write all results to a master CSV file
    """
    try:
        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            fieldnames = ['title', 'url', 'sku', 'id']
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            
            writer.writeheader()
            writer.writerows(results)
        
        print(f"\n✓ Successfully wrote {len(results)} rows to {output_file}")
        
        # Print summary statistics
        found_count = sum(1 for r in results if r['id'] != 'NOT FOUND')
        not_found_count = len(results) - found_count
        
        print(f"\nSummary:")
        print(f"  Total variants processed: {len(results)}")
        print(f"  IDs found: {found_count}")
        print(f"  IDs not found: {not_found_count}")
        
        if not_found_count > 0:
            print(f"\n⚠ Warning: {not_found_count} SKUs were not found in all.csv")
    
    except Exception as e:
        print(f"✗ Error writing output file: {e}")

def main():
    """
    Main function to orchestrate the extraction process
    """
    print("=" * 70)
    print("Product Extractor - Heritage Traditions")
    print("=" * 70)
    
    # Define file paths
    base_dir = Path(__file__).parent
    csv_file = base_dir / "all.csv"
    
    # Prompt user for JSON file path (required)
    print("\nEnter the path to the JSON file to process:")
    print("Example: classic/classic-caps.json or newsboy/newsboy.json")
    json_input = input("> ").strip()
    
    # Validate that user provided a file path
    if not json_input:
        print("\n✗ Error: You must specify a JSON file to process.")
        print("Exiting.")
        return
    
    # Convert to Path object
    json_file = Path(json_input) if os.path.isabs(json_input) else base_dir / json_input
    
    # Check if file exists
    if not json_file.exists():
        print(f"\n✗ Error: File not found: {json_file}")
        print("Exiting.")
        return
    
    # Create output file name based on input JSON filename
    # Example: baseball.json -> baseball-products.csv
    json_filename = json_file.stem  # Gets filename without extension
    output_file = base_dir / f"{json_filename}-products.csv"
    
    print(f"\nConfiguration:")
    print(f"  CSV lookup file: {csv_file}")
    print(f"  JSON input file: {json_file}")
    print(f"  Output file: {output_file}")
    print()
    
    # Step 1: Load SKU mapping from CSV
    sku_mapping = load_sku_mapping(csv_file)
    
    if not sku_mapping:
        print("\n✗ Cannot proceed without SKU mapping. Exiting.")
        return
    
    # Step 2: Process JSON file
    results = process_json_file(json_file, sku_mapping)
    
    if not results:
        print("\n✗ No data extracted. Exiting.")
        return
    
    # Step 3: Write master output file
    write_master_file(results, output_file)
    
    print("\n" + "=" * 70)
    print("Processing complete!")
    print("=" * 70)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Script to regenerate download_summary.json from existing downloaded files.
Uses the EXACT same format as download_papers_with_metadata function.
"""

import os
import json
import glob

def regenerate_download_summary(download_dir):
    """
    Regenerate download_summary.json with EXACT format matching download_papers_with_metadata.
    
    Args:
        download_dir (str): Directory containing downloaded papers
    """
    if not os.path.exists(download_dir):
        print(f"❌ Directory not found: {download_dir}")
        return
    
    print(f"🔍 Scanning directory: {download_dir}")
    
    # Find all PDF files
    pdf_pattern = os.path.join(download_dir, "*.pdf")
    pdf_files = glob.glob(pdf_pattern)
    
    print(f"📄 Found {len(pdf_files)} PDF files")
    
    summary_records = []
    processed_count = 0
    
    for pdf_path in pdf_files:
        # Look for corresponding JSON metadata file
        base_name = os.path.splitext(pdf_path)[0]
        json_path = base_name + ".json"
        
        metadata_dict = {}
        
        if os.path.exists(json_path):
            try:
                # Load metadata from JSON file
                with open(json_path, 'r', encoding='utf-8') as f:
                    file_metadata = json.load(f)
                
                # Use the EXACT format from download_papers_with_metadata
                # (the function uses lowercase keys in the JSON files)
                metadata_dict = {
                    "title": file_metadata.get('title', ''),
                    "url": file_metadata.get('url', ''),
                    "authors": file_metadata.get('authors', ''),
                    "year": file_metadata.get('year', ''),
                    "citations": file_metadata.get('citations', ''),
                    "venue": file_metadata.get('venue', '')
                }
                
                print(f"✅ Loaded metadata for: {os.path.basename(pdf_path)}")
                
            except Exception as e:
                print(f"⚠️ Error reading metadata for {os.path.basename(pdf_path)}: {e}")
                # Create minimal metadata
                metadata_dict = {
                    "title": os.path.splitext(os.path.basename(pdf_path))[0],
                    "url": "",
                    "authors": "",
                    "year": "",
                    "citations": "",
                    "venue": ""
                }
        else:
            print(f"⚠️ No JSON metadata found for: {os.path.basename(pdf_path)}")
            # Create minimal metadata
            metadata_dict = {
                "title": os.path.splitext(os.path.basename(pdf_path))[0],
                "url": "",
                "authors": "",
                "year": "",
                "citations": "",
                "venue": ""
            }
        
        # Create record with EXACT format from download_papers_with_metadata
        record = {
            "file_path": pdf_path,
            "metadata": metadata_dict
        }
        
        summary_records.append(record)
        processed_count += 1
    
    # Save the regenerated summary
    summary_path = os.path.join(download_dir, "download_summary.json")
    
    try:
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary_records, f, indent=4)
        
        print(f"\n✅ Successfully regenerated download_summary.json")
        print(f"📊 Summary statistics:")
        print(f"   • Total PDF files found: {len(pdf_files)}")
        print(f"   • Records created: {processed_count}")
        print(f"   • Summary saved to: {summary_path}")
        
        # Verify the format by showing a sample
        if summary_records:
            print(f"\n📋 Sample record format:")
            sample = summary_records[0]
            print(f"   • file_path: {sample['file_path']}")
            print(f"   • metadata keys: {list(sample['metadata'].keys())}")
            print(f"   • title: '{sample['metadata']['title'][:50]}...'")
        
    except Exception as e:
        print(f"❌ Error saving summary file: {e}")

def main():
    """Main function to regenerate summaries for all download directories."""
    
    # List of directories to check
    directories_to_check = [
        "downloaded_papers",    # Manual downloads
        "new_papers",          # From manual paper processing  
        "auto_papers",         # From auto-search
        "papers"               # Any other paper directory
    ]
    
    print("🔄 Regenerating download summaries with correct format...")
    print("=" * 60)
    
    for directory in directories_to_check:
        if os.path.exists(directory):
            print(f"\n📁 Processing directory: {directory}")
            regenerate_download_summary(directory)
        else:
            print(f"\n⏭️ Skipping (not found): {directory}")
    
    print("\n" + "=" * 60)
    print("✅ Summary regeneration complete!")
    
    # Verify that format matches expectations
    print("\n🔍 Verifying format compatibility...")
    for directory in directories_to_check:
        summary_path = os.path.join(directory, "download_summary.json")
        if os.path.exists(summary_path):
            try:
                with open(summary_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                if data:
                    sample = data[0]
                    expected_keys = {'title', 'url', 'authors', 'year', 'citations', 'venue'}
                    actual_keys = set(sample['metadata'].keys())
                    
                    if expected_keys == actual_keys:
                        print(f"✅ {directory}: Format verified correctly")
                    else:
                        print(f"⚠️ {directory}: Format mismatch!")
                        print(f"   Expected: {expected_keys}")
                        print(f"   Actual: {actual_keys}")
                else:
                    print(f"ℹ️ {directory}: Empty summary file")
                    
            except Exception as e:
                print(f"❌ {directory}: Error verifying format: {e}")

if __name__ == "__main__":
    main()
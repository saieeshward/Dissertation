import os
import glob
import subprocess
from pathlib import Path

def process_all_jsons(root_dir, output_dir):
    """
    Finds all JSON files in the root_dir (recursively) and runs layout_engine.py on them.
    """
    # Output directory
    output_dir = "batch_output"
    img_out_dir = os.path.join(output_dir, "images")
    txt_out_dir = os.path.join(output_dir, "text")
    
    os.makedirs(img_out_dir, exist_ok=True)
    os.makedirs(txt_out_dir, exist_ok=True)
    
    # Find all .json and .xml files
    # We exclude the vrti_mvp_outputs.json as it's a metadata file, not a page transcription
    json_files = glob.glob(os.path.join(root_dir, "**/*.json"), recursive=True)
    xml_files = glob.glob(os.path.join(root_dir, "**/*.xml"), recursive=True)
    
    all_files = json_files + xml_files
    
    count = 0
    for file_path in all_files:
        if "vrti_mvp_outputs.json" in file_path:
            continue
        
        # Skip non-transcription XMLs if any (e.g. metadata only), but based on file view, they look like PAGE xmls.
        # We can add a check if needed, but layout_engine will just find 0 lines if structure doesn't match.
            
        filename = os.path.basename(file_path)
        name_stem = Path(file_path).stem
        
        # Define output paths
        img_path = os.path.join(img_out_dir, f"{name_stem}.png")
        txt_path = os.path.join(txt_out_dir, f"{name_stem}.txt")
        
        # Try to find corresponding image file
        # Assumption: Image is in a parallel 'images' directory or similar structure
        # We search for a file with the same stem in the whole project or relative
        # A simpler way given the structure (json/..., images/...) is to replace 'json' with 'images' in path
        
        source_image_path = None
        # Try common extensions
        for ext in ['.jpg', '.jpeg', '.png', '.tif', '.tiff']:
            # Handle both json and transcript directories
            possible_path = file_path.replace('/json/', '/images/').replace('/transcript/', '/images/').replace('.json', ext).replace('.xml', ext)
            if os.path.exists(possible_path):
                source_image_path = possible_path
                break
        
        # If not found with simple replacement, try a glob search (slower but more robust)
        if not source_image_path:
             # Search in the same parent directory's sibling 'images' folder
             parent_dir = os.path.dirname(os.path.dirname(file_path))
             images_dir = os.path.join(parent_dir, 'images')
             if os.path.exists(images_dir):
                 for ext in ['.jpg', '.jpeg', '.png', '.tif', '.tiff']:
                     possible_path = os.path.join(images_dir, name_stem + ext)
                     if os.path.exists(possible_path):
                         source_image_path = possible_path
                         break
        
        print(f"[{count+1}] Processing {filename}...")
        if source_image_path:
            print(f"   Found source image: {source_image_path}")
        else:
            print(f"   No source image found, using default sizing.")
        
        # Call layout_engine.py
        cmd = [
            "python", "layout_engine.py",
            file_path,
            img_path,
            "--export-text", txt_path
        ]
        
        if source_image_path:
            cmd.extend(["--image-path", source_image_path])
        
        try:
            subprocess.run(cmd, check=True)
            count += 1
        except subprocess.CalledProcessError as e:
            print(f"Error processing {filename}: {e}")
            
    print(f"Batch processing complete. Processed {count} files.")
    print(f"Images saved to: {img_out_dir}")
    print(f"Text saved to: {txt_out_dir}")

if __name__ == "__main__":
    # Root directory of the project
    ROOT_DIR = "." 
    OUTPUT_DIR = "batch_output"
    
    process_all_jsons(ROOT_DIR, OUTPUT_DIR)

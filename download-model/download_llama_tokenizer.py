from huggingface_hub import hf_hub_download, login
from pathlib import Path
import os
from env_loader import load_env_file

load_env_file()

def download_llama_tokenizer_only(output_dir="../models/Llama-3.2-1B"):
    """
    Download ONLY Llama-3.2-1B tokenizer files (~5MB total)
    NOT the full model (which is 5GB)
    """
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("Downloading Llama-3.2-1B Tokenizer ONLY")
    print("=" * 60)
    print(f"Size: ~5MB (not the full 5GB model!)")
    print(f"Target: {output_path.absolute()}")
    
    # Login if token available
    hf_token = os.getenv("HF_TOKEN")
    if hf_token:
        login(token=hf_token)
        print("✓ Logged in to HuggingFace")
    else:
        print("⚠ No HF_TOKEN found")
        print("  You may need to accept license at:")
        print("  https://huggingface.co/meta-llama/Llama-3.2-1B")
        print("  Then run: huggingface-cli login")
    
    # List of tokenizer files to download
    tokenizer_files = [
        "tokenizer.json",           # Main tokenizer
        "tokenizer_config.json",    # Configuration
        "special_tokens_map.json",  # Special tokens
        "config.json",              # Model config (needed for tokenizer)
    ]
    
    print("\nDownloading tokenizer files...")
    
    downloaded = []
    for filename in tokenizer_files:
        try:
            print(f"  Downloading {filename}...")
            
            file_path = hf_hub_download(
                repo_id="meta-llama/Llama-3.2-1B",
                filename=filename,
                local_dir=str(output_path),
                local_dir_use_symlinks=False,
            )
            
            file_size = Path(file_path).stat().st_size / 1024  # KB
            print(f"    ✓ {filename} ({file_size:.1f} KB)")
            downloaded.append(filename)
            
        except Exception as e:
            print(f"    ✗ Failed: {e}")
    
    print("\n" + "=" * 60)
    print("Download Complete!")
    print("=" * 60)
    print(f"Location: {output_path.absolute()}")
    print(f"Files downloaded: {len(downloaded)}/{len(tokenizer_files)}")
    
    # Calculate total size
    total_size = sum(
        (output_path / f).stat().st_size 
        for f in downloaded 
        if (output_path / f).exists()
    ) / (1024 * 1024)  # MB
    
    print(f"Total size: {total_size:.2f} MB")
    
    if len(downloaded) == len(tokenizer_files):
        print("\n✓ All tokenizer files downloaded successfully!")
        print("\nYou can now use CSM with:")
        print("  - Llama tokenizer for speech generation")
        print("  - GPT-2 in LM Studio for conversation")
        return True
    else:
        print("\n⚠ Some files failed to download")
        return False


if __name__ == "__main__":
    success = download_llama_tokenizer_only()
    
    if not success:
        print("\n" + "=" * 60)
        print("Alternative: Use huggingface-cli")
        print("=" * 60)
        print("Run this command:")
        print('huggingface-cli download meta-llama/Llama-3.2-1B \\')
        print('  --include "tokenizer*" "config.json" \\')
        print('  --local-dir ../models/Llama-3.2-1B')
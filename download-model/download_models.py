import os
from huggingface_hub import hf_hub_download, snapshot_download, login
from pathlib import Path
from dotenv import load_env_file

load_env_file()

hf_token = os.getenv("HF_TOKEN")
if hf_token:
    login(token=hf_token)

def download_csm_models(base_dir="./models"):
    """
    Download all required models for CSM offline usage.
    Reuses Llama-3.2-1B from LM Studio if available.
    """
    
    base_path = Path(base_dir)
    base_path.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("CSM Model Downloader")
    print("=" * 60)
    
    # 1. Download CSM-1B (Main speech model)
    print("\n[1/3] Downloading CSM-1B speech model...")
    print("Size: ~18GB | This may take a while...")
    try:
        csm_path = base_path / "csm-1b"
        snapshot_download(
            repo_id="sesame/csm-1b",
            local_dir=str(csm_path),
            local_dir_use_symlinks=False,
            resume_download=True,
            max_workers=1
        )
        print(f"✓ CSM-1B downloaded to: {csm_path}")
    except Exception as e:
        print(f"✗ Error downloading CSM-1B: {e}")
        return False
    
    # 2. Download Mimi audio codec
    print("\n[2/3] Downloading Mimi audio codec...")
    print("Size: ~366MB")
    try:
        mimi_path = base_path / "mimi"
        snapshot_download(
            repo_id="kyutai/mimi",
            local_dir=str(mimi_path),
            local_dir_use_symlinks=False,
            resume_download=True,
        )
        print(f"✓ Mimi downloaded to: {mimi_path}")
    except Exception as e:
        print(f"✗ Error downloading Mimi: {e}")
        return False
    
    # 3. Download voice prompts (optional but recommended)
    print("\n[3/3] Downloading voice prompts...")
    print("Size: ~1MB")
    try:
        prompts_path = csm_path / "prompts"
        prompts_path.mkdir(parents=True, exist_ok=True)
        
        # Download conversational_a.wav
        hf_hub_download(
            repo_id="sesame/csm-1b",
            filename="prompts/conversational_a.wav",
            local_dir=str(csm_path),
            local_dir_use_symlinks=False,
            resume_download=True,
        )
        
        # Download conversational_b.wav
        hf_hub_download(
            repo_id="sesame/csm-1b",
            filename="prompts/conversational_b.wav",
            local_dir=str(csm_path),
            local_dir_use_symlinks=False,
            resume_download=True,
        )
        print(f"✓ Voice prompts downloaded to: {prompts_path}")
    except Exception as e:
        print(f"✗ Error downloading prompts: {e}")
        print("  (Prompts are optional, you can continue without them)")
    
    # Check for LM Studio Llama
    print("\n" + "=" * 60)
    print("Checking for Llama-3.2-1B...")
    print("=" * 60)
    
    lm_studio_paths = [
        Path.home() / "D:\\.lmstudio\\models\\afrideva\\smol_llama-220M-openhermes-GGUF",
        # Path.home() / ".cache/lm-studio/models/lmstudio-community/Meta-Llama-3.2-1B-Instruct-GGUF",
        # Path.home() / ".cache/lm-studio/models/lmstudio-ai/Llama-3.2-1B-Instruct-GGUF",
    ]
    
    llama_found = False
    for path in lm_studio_paths:
        if path.exists():
            print(f"✓ Found Llama-3.2-1B at: {path}")
            llama_found = True
            break
    
    if not llama_found:
        print("✗ Llama-3.2-1B not found in LM Studio")
        print("\nOptions:")
        print("  1. Download via LM Studio (recommended)")
        print("  2. Download via this script (see download_llama() function)")
        
        download_llama = input("\nDownload Llama-3.2-1B now? (y/n): ").lower()
        if download_llama == 'y':
            download_llama_tokenizer(base_path)
    
    print("\n" + "=" * 60)
    print("Download Complete!")
    print("=" * 60)
    print(f"\nModels saved to: {base_path.absolute()}")
    print("\nNext steps:")
    print("  1. Run: python example_simple.py")
    print("  2. Check output.wav")
    
    return True


def download_llama_tokenizer(base_path):
    """Download Llama-3.2-1B tokenizer (only tokenizer, not the full model)"""
    print("\nDownloading Llama-3.2-1B tokenizer...")
    print("Note: We only need the tokenizer, not the full model weights")
    
    try:
        llama_path = base_path / "Llama-3.2-1B"
        
        # Download only tokenizer files
        files_to_download = [
            "tokenizer.json",
            "tokenizer_config.json",
            "special_tokens_map.json",
            "config.json",
        ]
        
        for file in files_to_download:
            hf_hub_download(
                repo_id="meta-llama/Llama-3.2-1B",
                filename=file,
                local_dir=str(llama_path),
                local_dir_use_symlinks=False,
                resume_download=True,
            )
        
        print(f"✓ Llama tokenizer downloaded to: {llama_path}")
    except Exception as e:
        print(f"✗ Error downloading Llama tokenizer: {e}")
        print("  You may need to accept the license at:")
        print("  https://huggingface.co/meta-llama/Llama-3.2-1B")


def check_disk_space(base_dir="./local_models"):
    """Check if there's enough disk space"""
    import shutil
    
    _total, _used, free = shutil.disk_usage(base_dir if os.path.exists(base_dir) else ".")
    free_gb = free // (2**30)
    
    print(f"\nDisk space check:")
    print(f"  Free space: {free_gb} GB")
    
    required_gb = 3  # ~2GB for CSM + ~100MB for Mimi + buffer
    
    if free_gb < required_gb:
        print(f"  ✗ Warning: Less than {required_gb}GB free")
        print(f"    This may not be enough space")
        return False
    else:
        print(f"  ✓ Sufficient space available")
        return True


def main():
    """Main download function"""
    print("CSM Model Downloader")
    print("This will download:")
    print("  - CSM-1B speech model (~2GB)")
    print("  - Mimi audio codec (~100MB)")
    print("  - Voice prompts (~1MB)")
    print("  - Llama tokenizer (if needed, ~5MB)")
    
    # Check disk space
    if not check_disk_space():
        proceed = input("\nContinue anyway? (y/n): ").lower()
        if proceed != 'y':
            print("Download cancelled.")
            return
    
    # Check for HuggingFace token
    print("\nChecking authentication...")
    try:
        from huggingface_hub import HfFolder
        token = HfFolder.get_token()
        if token:
            print("✓ HuggingFace token found")
        else:
            print("✗ No HuggingFace token found")
            print("\nYou need to login first:")
            print("  1. Get token from: https://huggingface.co/settings/tokens")
            print("  2. Run: huggingface-cli login")
            print("  Or set HF_TOKEN environment variable")
            
            proceed = input("\nHave you logged in? (y/n): ").lower()
            if proceed != 'y':
                print("\nPlease login first, then run this script again.")
                return
    except Exception as e:
        print(f"Warning: Could not check authentication: {e}")
    
    # Start download
    print("\n" + "=" * 60)
    input("Press ENTER to start downloading...")
    
    success = download_csm_models()
    
    if success:
        print("\n✓ All done! You can now use CSM offline.")
    else:
        print("\n✗ Download failed. Please check the errors above.")


if __name__ == "__main__":
    main()
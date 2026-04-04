import os
from huggingface_hub import hf_hub_download, snapshot_download, login
from pathlib import Path
from env_loader import load_env_file

load_env_file()

hf_token = os.getenv("HF_TOKEN")
if hf_token:
    login(token=hf_token)

def download_csm_models(base_dir="../models"):
    """
    Download all required models for CSM offline usage.
    Uses GPT-2 tokenizer (minimal setup, no Llama needed!)
    """
    
    base_path = Path(base_dir)
    base_path.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("CSM Model Downloader (Minimal Setup)")
    print("=" * 60)
    
    # 1. Download CSM-1B (Main speech model)
    print("\n[1/3] Downloading CSM-1B speech model...")
    print("Size: ~2GB | This may take a while...")
    
    csm_path = base_path / "csm-1b"
    if csm_path.exists():
        print(f"✓ CSM-1B already exists at: {csm_path}")
    else:
        try:
            snapshot_download(
                repo_id="sesame/csm-1b",
                local_dir=str(csm_path),
                local_dir_use_symlinks=False,
                resume_download=True,
            )
            print(f"✓ CSM-1B downloaded to: {csm_path}")
        except Exception as e:
            print(f"✗ Error downloading CSM-1B: {e}")
            return False
    
    # 2. Download GPT-2 tokenizer (replaces Llama!)
    print("\n[2/3] Downloading GPT-2 tokenizer...")
    print("Size: ~1MB (very small!)")
    
    gpt2_path = base_path / "gpt2"
    if gpt2_path.exists():
        print(f"✓ GPT-2 tokenizer already exists at: {gpt2_path}")
    else:
        try:
            # Download GPT-2 tokenizer files
            snapshot_download(
                repo_id="gpt2",  # Changed from "huggingface/gpt2"
                local_dir=str(gpt2_path),
                local_dir_use_symlinks=False,
                resume_download=True,
            )
            print(f"✓ GPT-2 tokenizer downloaded to: {gpt2_path}")
        except Exception as e:
            print(f"✗ Error downloading GPT-2: {e}")
            print("  GPT-2 will auto-download on first use (~1MB)")
    
    # 3. Download voice prompts (optional but recommended)
    print("\n[3/3] Downloading voice prompts...")
    print("Size: ~1MB")
    try:
        prompts_path = csm_path / "prompts"
        prompts_path.mkdir(parents=True, exist_ok=True)
        
        # Check if prompts already exist
        prompt_a = prompts_path / "conversational_a.wav"
        prompt_b = prompts_path / "conversational_b.wav"
        
        if prompt_a.exists() and prompt_b.exists():
            print(f"✓ Voice prompts already exist at: {prompts_path}")
        else:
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
    
    print("\n" + "=" * 60)
    print("Download Complete!")
    print("=" * 60)
    print(f"\nModels saved to: {base_path.absolute()}")
    print(f"\n📦 What was downloaded:")
    print(f"  ✓ CSM-1B: {csm_path}")
    print(f"  ✓ GPT-2 tokenizer: {gpt2_path}")
    print(f"  ✓ Voice prompts: {prompts_path}")
    print(f"\n📥 What will auto-download on first run:")
    print(f"  - Mimi codec (~100MB) - handled by moshi package")
    print(f"  - GPT-2 tokenizer (~1MB) - if not already cached")
    print("\nNext steps:")
    print("  1. Run: python test_minimal.py")
    print("  2. Or run: python api_server.py")
    
    return True


def check_disk_space(base_dir="../models"):
    """Check if there's enough disk space"""
    import shutil
    
    # Create directory if it doesn't exist
    Path(base_dir).mkdir(parents=True, exist_ok=True)
    
    _total, _used, free = shutil.disk_usage(base_dir if os.path.exists(base_dir) else ".")
    free_gb = free // (2**30)
    
    print(f"\nDisk space check:")
    print(f"  Free space: {free_gb} GB")
    
    required_gb = 3  # ~2GB for CSM + buffers
    
    if free_gb < required_gb:
        print(f"  ✗ Warning: Less than {required_gb}GB free")
        print(f"    This may not be enough space")
        return False
    else:
        print(f"  ✓ Sufficient space available")
        return True


def main():
    """Main download function"""
    print("=" * 60)
    print("CSM Minimal Model Downloader")
    print("=" * 60)
    print("\nThis will download:")
    print("  - CSM-1B speech model (~2GB)")
    print("  - GPT-2 tokenizer (~1MB)")
    print("  - Voice prompts (~1MB)")
    print("\nTotal: ~2.1GB (much smaller than with Llama!)")
    print("\nNote: Mimi codec (~100MB) downloads automatically on first run")
    
    # Check disk space
    if not check_disk_space():
        proceed = input("\nContinue anyway? (y/n): ").lower()
        if proceed != 'y':
            print("Download cancelled.")
            return
    
    # Check for HuggingFace token
    print("\n" + "=" * 60)
    print("Checking authentication...")
    print("=" * 60)
    try:
        from huggingface_hub import HfFolder
        token = HfFolder.get_token()
        if token:
            print("✓ HuggingFace token found")
        else:
            print("⚠ No HuggingFace token found")
            print("\nFor some models, you may need to login:")
            print("  1. Get token from: https://huggingface.co/settings/tokens")
            print("  2. Run: huggingface-cli login")
            print("  Or set HF_TOKEN in .env file")
            
            proceed = input("\nContinue without token? (y/n): ").lower()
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
        print("\n" + "=" * 60)
        print("✓ All done! You can now use CSM offline.")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("✗ Download failed. Please check the errors above.")
        print("=" * 60)


if __name__ == "__main__":
    main()
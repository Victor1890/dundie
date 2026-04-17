import os
from huggingface_hub import hf_hub_download, snapshot_download, login
from pathlib import Path
from env_loader import load_env_file

load_env_file()

hf_token = os.getenv("HF_TOKEN")
if hf_token:
    login(token=hf_token)


def download_llama_model(base_dir="../models"):
    """
    Download the full Llama-3.2-1B model required by CSM.
    """
    base_path = Path(base_dir)
    llama_path = base_path / "Llama-3.2-1B"
    llama_path.mkdir(parents=True, exist_ok=True)

    print("\n[2/3] Downloading Llama-3.2-1B model...")
    print("Size: ~2GB | Requires accepted license on Hugging Face")

    # A quick completeness check for a prior successful download.
    required_files = ["config.json", "tokenizer.json"]
    has_required_files = all((llama_path / f).exists() for f in required_files)
    has_model_weights = any(llama_path.glob("*.safetensors"))
    if has_required_files and has_model_weights:
        print(f"✓ Llama-3.2-1B already exists at: {llama_path}")
        return llama_path

    try:
        snapshot_download(
            repo_id="meta-llama/Llama-3.2-1B",
            local_dir=str(llama_path),
            local_dir_use_symlinks=False,
            resume_download=True,
        )
        print(f"✓ Llama-3.2-1B downloaded to: {llama_path}")
        return llama_path
    except Exception as e:
        print(f"✗ Error downloading Llama-3.2-1B: {e}")
        print("  Make sure you requested and accepted model access:")
        print("  https://huggingface.co/meta-llama/Llama-3.2-1B")
        return None

def download_mimi_model(base_dir="../models"):
    """
    Download the Moshi-compatible Mimi checkpoint expected by generator_offline.py.

    The runtime loader looks for:
      ../models/mimi/model.safetensors
    """
    import shutil

    base_path = Path(base_dir)
    mimi_path = base_path / "mimi"
    mimi_path.mkdir(parents=True, exist_ok=True)

    repo_id = "kyutai/moshiko-pytorch-bf16"
    source_filename = "tokenizer-e351c8d8-checkpoint125.safetensors"
    target_file = mimi_path / "model.safetensors"

    print("\n[3/3] Downloading Mimi codec...")
    print("Size: ~100MB")

    if target_file.exists():
        print(f"✓ Mimi codec already exists at: {target_file}")
        return target_file

    if (mimi_path / "config.json").exists() or (mimi_path / "preprocessor_config.json").exists():
        print("⚠ Existing Hugging Face Mimi files detected in ../models/mimi")
        print("  They are not the same format expected by the Moshi loader.")
        print("  The correct Moshi checkpoint will be saved as model.safetensors.")

    try:
        downloaded_file = hf_hub_download(
            repo_id=repo_id,
            filename=source_filename
        )

        shutil.copy2(downloaded_file, target_file)
        print(f"✓ Mimi codec downloaded to: {target_file}")
        return target_file
    except Exception as e:
        print(f"✗ Error downloading Mimi codec: {e}")
        return None

def download_models(base_dir="../models"):
    """
    Download all required models for CSM offline usage.
    """
    
    base_path = Path(base_dir)
    base_path.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("CSM Model Downloader")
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

    llama_path = download_llama_model(base_dir)
    if llama_path is None:
        return False
    
    mimi_file = download_mimi_model(base_dir)
    if mimi_file is None:
        return False
    
    print("\n" + "=" * 60)
    print("Download Complete!")
    print("=" * 60)
    print(f"\nModels saved to: {base_path.absolute()}")
    print("\nWhat was downloaded:")
    print(f"  ✓ CSM-1B: {csm_path}")
    print(f"  ✓ Llama-3.2-1B: {llama_path}")
    print(f"  ✓ Mimi codec: {mimi_file}")
    print("\nNext steps:")
    print("  1. Run: python backend/test_generator.py")

    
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
    
    required_gb = 10
    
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
    print("CSM Model Downloader")
    print("=" * 60)
    print("\nThis will download:")
    print("  - CSM-1B speech model (~2GB)")
    print("  - Llama-3.2-1B model (~2GB)")
    print("  - Mimi codec (~100MB)")
    print("\nTotal: ~4.1GB")
    print("\nNote: Llama access is gated; accept the license on Hugging Face first")
    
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
    
    success = download_models()
    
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
import os
import sys

def rename_files():
    # Current directory mein saare files list karo
    current_dir = os.getcwd()
    files = sorted(f for f in os.listdir(current_dir) if os.path.isfile(os.path.join(current_dir, f)))
    
    # Script file ko exclude karo
    script_name = os.path.basename(__file__)
    files = [f for f in files if f != script_name]
    
    if not files:
        print("Koi files nahi mili!")
        return
    
    print(f"\nTotal {len(files)} files mili:")
    for i, file in enumerate(files, 1):
        print(f"  {i}. {file}")
    
    # Prefix pucho
    print("\n" + "="*50)
    prefix = input("Prefix kya hoga? (e.g., 'image', 'photo', 'file'): ").strip()
    
    if not prefix:
        print("Prefix nahi diya gaya. Script cancel ho rahi hai.")
        return
    
    # Renaming mode pucho
    print("\nRenaming mode:")
    print("1. Automatic numbering (prefix_1, prefix_2, prefix_3...)")
    print("2. Custom names (har file ke liye alag naam)")
    
    mode = input("Mode select karo (1 ya 2): ").strip()
    
    if mode == "1":
        # Automatic numbering
        print(f"\nFiles ko rename kar raha hoon: {prefix}_1, {prefix}_2, ...")
        
        # File extensions preserve karo
        renamed_count = 0
        for i, file in enumerate(files, 1):
            file_ext = os.path.splitext(file)[1]  # Extension (.jpg, .png, etc.)
            new_name = f"{prefix}_{i}{file_ext}"
            old_path = os.path.join(current_dir, file)
            new_path = os.path.join(current_dir, new_name)
            
            # Agar same name ki file already hai, skip karo
            if os.path.exists(new_path) and old_path != new_path:
                print(f"  ⚠️  Skip: {file} -> {new_name} (already exists)")
                continue
            
            try:
                os.rename(old_path, new_path)
                print(f"  ✓ {file} -> {new_name}")
                renamed_count += 1
            except Exception as e:
                print(f"  ✗ Error renaming {file}: {e}")
        
        print(f"\n✅ Total {renamed_count} files rename ho gayi!")
    
    elif mode == "2":
        # Custom names
        print(f"\nHar file ke liye custom name do:")
        
        renamed_count = 0
        for i, file in enumerate(files, 1):
            file_ext = os.path.splitext(file)[1]
            print(f"\nFile {i}/{len(files)}: {file}")
            custom_name = input(f"  Naya naam (extension {file_ext} automatically add hoga): ").strip()
            
            if not custom_name:
                print(f"  ⚠️  Skip: {file} (no name provided)")
                continue
            
            # Extension add karo agar nahi hai
            if not custom_name.endswith(file_ext):
                custom_name = custom_name + file_ext
            
            old_path = os.path.join(current_dir, file)
            new_path = os.path.join(current_dir, custom_name)
            
            # Agar same name ki file already hai, skip karo
            if os.path.exists(new_path) and old_path != new_path:
                print(f"  ⚠️  Skip: {file} -> {custom_name} (already exists)")
                continue
            
            try:
                os.rename(old_path, new_path)
                print(f"  ✓ {file} -> {custom_name}")
                renamed_count += 1
            except Exception as e:
                print(f"  ✗ Error renaming {file}: {e}")
        
        print(f"\n✅ Total {renamed_count} files rename ho gayi!")
    
    else:
        print("Invalid mode! Script cancel ho rahi hai.")

if __name__ == "__main__":
    try:
        rename_files()
    except KeyboardInterrupt:
        print("\n\nScript cancel ho gayi!")
        sys.exit(0)
    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)


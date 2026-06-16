import os
from PIL import Image, ImageDraw

def process_icons():
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src_icon_path = os.path.join(project_root, "blan_-Arika1758162581422.jpg")
    
    if not os.path.exists(src_icon_path):
        print(f"Source icon not found at {src_icon_path}")
        return False
        
    print(f"Loading source icon: {src_icon_path}")
    img = Image.open(src_icon_path)
    
    # Define resolutions
    res_dirs = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192
    }
    
    res_base_path = os.path.join(project_root, "android", "app", "src", "main", "res")
    
    for dir_name, size in res_dirs.items():
        target_dir = os.path.join(res_base_path, dir_name)
        os.makedirs(target_dir, exist_ok=True)
        
        # 1. Square Icon (ic_launcher.webp)
        square_img = img.resize((size, size), Image.Resampling.LANCZOS)
        square_img_path = os.path.join(target_dir, "ic_launcher.webp")
        square_img.save(square_img_path, "WEBP")
        print(f"Saved {square_img_path}")
        
        # 2. Round Icon (ic_launcher_round.webp)
        # Create circular crop
        rgba_img = img.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((0, 0, size, size), fill=255)
        
        round_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        round_img.paste(rgba_img, (0, 0), mask=mask)
        
        round_img_path = os.path.join(target_dir, "ic_launcher_round.webp")
        round_img.save(round_img_path, "WEBP")
        print(f"Saved {round_img_path}")
        
    # Delete adaptive launcher XML files to ensure fallback to webp raster icons
    anydpi_path = os.path.join(res_base_path, "mipmap-anydpi-v26")
    for xml_name in ["ic_launcher.xml", "ic_launcher_round.xml"]:
        xml_path = os.path.join(anydpi_path, xml_name)
        if os.path.exists(xml_path):
            try:
                os.remove(xml_path)
                print(f"Removed adaptive icon reference: {xml_path}")
            except Exception as e:
                print(f"Failed to remove {xml_path}: {e}")
                
    print("Icon processing complete.")
    return True

if __name__ == "__main__":
    process_icons()

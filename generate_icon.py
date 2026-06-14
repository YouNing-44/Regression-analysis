import os
from PIL import Image

def generate_ico_from_jpg(jpg_path, output_path):
    if not os.path.exists(jpg_path):
        print(f"Error: {jpg_path} not found.")
        return False
        
    img = Image.open(jpg_path)
    # Convert to RGBA
    rgba_img = img.convert("RGBA")
    
    # Save as ICO with standard sizes
    ico_sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    rgba_img.save(output_path, format="ICO", sizes=ico_sizes)
    print(f"Successfully generated {output_path} from {jpg_path}")
    return True

if __name__ == "__main__":
    out_dir = os.path.dirname(os.path.abspath(__file__))
    jpg_path = os.path.join(out_dir, "blan_-Arika1758162581422.jpg")
    icon_path = os.path.join(out_dir, "app_icon.ico")
    generate_ico_from_jpg(jpg_path, icon_path)

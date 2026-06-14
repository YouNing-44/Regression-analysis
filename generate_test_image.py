from PIL import Image, ImageDraw, ImageFont
import os

def generate():
    # Create a larger high-res white image
    img = Image.new("RGB", (800, 600), "white")
    draw = ImageDraw.Draw(img)
    
    # Try loading a common sans-serif font
    font = None
    try:
        font = ImageFont.truetype("arial.ttf", 36)
    except IOError:
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 36)
        except IOError:
            font = ImageFont.load_default()
            
    # Write some headers and data points
    text = (
        "X_val\tY_val\n"
        "1.0\t2.1\n"
        "2.0\t3.9\n"
        "3.0\t6.2\n"
        "4.0\t8.0\n"
        "5.0\t9.9"
    )
    
    # Draw text row by row
    lines = text.split('\n')
    y = 100
    for line in lines:
        parts = line.split('\t')
        draw.text((100, y), parts[0], fill="black", font=font)
        draw.text((450, y), parts[1], fill="black", font=font)
        y += 70
        
    # Draw some grid lines to make it look like a table
    draw.line([(60, 80), (740, 80)], fill="black", width=4)
    draw.line([(60, 170), (740, 170)], fill="black", width=2)
    draw.line([(60, 520), (740, 520)], fill="black", width=4)
    
    # Draw vertical separator
    draw.line([(350, 80), (350, 520)], fill="black", width=2)
    
    # Save the image
    img.save("test_table.png")
    print("Generated high-res test_table.png successfully.")

if __name__ == "__main__":
    generate()

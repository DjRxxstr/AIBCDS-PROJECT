import cv2
import os
import pandas as pd
import numpy as np

# --- EXACT PATHS ---
IMAGE_DIR = "dataset/images"
MASK_DIR = "masks" 
OUTPUT_DIR = "dataset/cropped_tumors" 
EXCEL_PATH = "dataset/dataset.xlsx" 

os.makedirs(OUTPUT_DIR, exist_ok=True)

print("Loading Excel data...")
df = pd.read_excel(EXCEL_PATH)

# Filter: We ONLY want to train on actual tumors (Benign vs Malignant)
df = df[df['tumor'] == 1]
print(f"Generating perfect crops for {len(df)} tumor images...")

count = 0
for index, row in df.iterrows():
    raw_id = str(row['image_id']).replace('.jpeg', '').replace('.jpg', '').strip()
    
    img_path = os.path.join(IMAGE_DIR, f"{raw_id}.jpeg")
    mask_path = os.path.join(MASK_DIR, f"{raw_id}.png")
    
    if not os.path.exists(img_path) or not os.path.exists(mask_path):
        continue
        
    img = cv2.imread(img_path)
    mask = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
    
    if img is not None and mask is not None:
        mask = cv2.resize(mask, (img.shape[1], img.shape[0]))
        _, binary_mask = cv2.threshold(mask, 127, 255, cv2.THRESH_BINARY)
        
        y_coords, x_coords = np.where(binary_mask > 0)
        
        if len(y_coords) > 0 and len(x_coords) > 0:
            y_min, y_max = np.min(y_coords), np.max(y_coords)
            x_min, x_max = np.min(x_coords), np.max(x_coords)
            
            # THE FIX: Crop the raw image tightly around the tumor. NO black space.
            crop = img[y_min:y_max, x_min:x_max]
            
            cv2.imwrite(os.path.join(OUTPUT_DIR, f"{raw_id}.jpeg"), crop)
            count += 1

print(f"\nSUCCESS: Generated {count} raw tumor crops in '{OUTPUT_DIR}'")
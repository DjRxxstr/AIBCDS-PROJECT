import cv2
import os
import pandas as pd
import numpy as np

# --- 1. EXACT SETUP PATHS ---
IMAGE_DIR = "dataset/images"
MASK_DIR = "masks"  # <--- THE MAGIC FIX: No longer looking inside dataset!
OUTPUT_DIR = "dataset/perfect_segmented"
EXCEL_PATH = "dataset/dataset.xlsx" 

os.makedirs(OUTPUT_DIR, exist_ok=True)

print(f"Loading data from {EXCEL_PATH}...")
df = pd.read_excel(EXCEL_PATH)

print("Generating perfect training data using .png masks...")

count = 0
missing = 0

for index, row in df.iterrows():
    # 1. Get the raw ID from Excel (e.g., "IMG000001")
    raw_id = str(row['image_id']).replace('.jpeg', '').replace('.jpg', '').strip()
    
    # 2. Map directly to your .jpeg images and .png masks
    img_path = os.path.join(IMAGE_DIR, f"{raw_id}.jpeg")
    mask_path = os.path.join(MASK_DIR, f"{raw_id}.png")
    
    if not os.path.exists(img_path) or not os.path.exists(mask_path):
        missing += 1
        continue
        
    img = cv2.imread(img_path)
    mask = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
    
    if img is not None and mask is not None:
        # Match sizes
        mask = cv2.resize(mask, (img.shape[1], img.shape[0]))
        
        # Make the mask strictly black (0) and white (255)
        _, binary_mask = cv2.threshold(mask, 127, 255, cv2.THRESH_BINARY)
        
        # Apply the mask to the image
        mask_3d = cv2.merge([binary_mask, binary_mask, binary_mask]).astype(np.float32) / 255.0
        perfect_segmented = (img.astype(np.float32) * mask_3d).astype(np.uint8)
        
        # Save the result as .jpeg for EfficientNet
        cv2.imwrite(os.path.join(OUTPUT_DIR, f"{raw_id}.jpeg"), perfect_segmented)
        count += 1
    else:
        missing += 1

print(f"\n--- DONE ---")
print(f"Successfully Created: {count} perfect segments")
print(f"Failed/Missing: {missing}")
import os
import cv2
import numpy as np
import pandas as pd
import tensorflow as tf

# Load the model and Excel file
print("Loading model and dataset...")
model = tf.keras.models.load_model('models/bone_cancer_model.h5', compile=False)
df = pd.read_excel('dataset/dataset.xlsx')

# Get 5 Malignant and 5 Benign image IDs
malignant_ids = df[df['malignant'] == 1]['image_id'].head(5).tolist()
benign_ids = df[df['benign'] == 1]['image_id'].head(5).tolist()
test_images = malignant_ids + benign_ids

print("\n" + "="*50)
print(f"{'IMAGE ID':<15} | {'TRUE LABEL':<10} | {'AI PREDICTION':<15} | {'CONFIDENCE'}")
print("="*50)

for img_id in test_images:
    # Clean up the ID string just in case
    img_id = str(img_id).strip()
    img_path = os.path.join('dataset/perfect_segmented', img_id)
    
    if not os.path.exists(img_path):
        continue
        
    # Standard local preprocessing
    img = cv2.imread(img_path)
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img_resized = cv2.resize(img_rgb, (224, 224))
    input_arr = np.expand_dims(img_resized, axis=0).astype(np.float32)
    
    # Predict
    pred = model.predict(input_arr, verbose=0)[0][0]
    is_malignant = pred > 0.5
    
    ai_label = "Malignant" if is_malignant else "Benign"
    confidence = pred * 100 if is_malignant else (1 - pred) * 100
    true_label = "Malignant" if img_id in malignant_ids else "Benign"
    
    # Print the row
    print(f"{img_id:<15} | {true_label:<10} | {ai_label:<15} | {confidence:.2f}%")

print("="*50)
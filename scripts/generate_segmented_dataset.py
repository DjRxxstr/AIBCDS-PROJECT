import os
import cv2
import numpy as np
import tensorflow as tf

# --- 1. SETUP PATHS ---
IMG_DIR = "dataset/images"
OUT_DIR = "dataset/segmented_images" # The new folder for EfficientNet data
MODEL_PATH = "models/unet_model.keras"

os.makedirs(OUT_DIR, exist_ok=True)

IMG_SIZE = (256, 256)

# --- 2. CUSTOM MATH (Required to load U-Net) ---
POS_WEIGHT = 2.0

def focal_loss(y_true, y_pred, gamma=2.0):
    eps = tf.keras.backend.epsilon()
    y_pred = tf.clip_by_value(y_pred, eps, 1.0 - eps)
    bce = -(POS_WEIGHT * y_true * tf.math.log(y_pred) + (1.0 - y_true) * tf.math.log(1.0 - y_pred))
    p_t = y_true * y_pred + (1.0 - y_true) * (1.0 - y_pred)
    focal = bce * tf.pow(1.0 - p_t, gamma)
    return tf.reduce_mean(focal)

def dice_loss(y_true, y_pred, smooth=1.0):
    y_true_f = tf.reshape(y_true, [tf.shape(y_true)[0], -1])
    y_pred_f = tf.reshape(y_pred, [tf.shape(y_pred)[0], -1])
    intersection = tf.reduce_sum(y_true_f * y_pred_f, axis=1)
    union = tf.reduce_sum(y_true_f, axis=1) + tf.reduce_sum(y_pred_f, axis=1)
    return tf.reduce_mean(1.0 - (2.0 * intersection + smooth) / (union + smooth))

def focal_dice_loss(y_true, y_pred):
    return focal_loss(y_true, y_pred) + dice_loss(y_true, y_pred)

# --- 3. LOAD U-NET ---
print("Loading U-Net Model...")
unet_model = tf.keras.models.load_model(
    MODEL_PATH,
    custom_objects={
        "focal_dice_loss": focal_dice_loss,
        "focal_loss": focal_loss,
        "dice_loss": dice_loss
    }
)
print("Model loaded! Starting dataset generation...")

# --- 4. PROCESS ALL IMAGES ---
image_names = [x for x in os.listdir(IMG_DIR) if x.endswith((".jpeg", ".jpg"))]
processed_count = 0

for img_name in image_names:
    img_path = os.path.join(IMG_DIR, img_name)
    
    # Read and resize image
    img = cv2.imread(img_path)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img_resized = cv2.resize(img, IMG_SIZE)
    
    # Normalize and predict
    img_input = np.expand_dims(img_resized / 255.0, axis=0)
    pred_raw = unet_model.predict(img_input, verbose=0)[0]
    
    # Create a strict binary mask (0 for background, 1 for tumor/bone)
    pred_mask = (pred_raw > 0.5).astype(np.uint8) # Shape: (256, 256, 1)
    
    # Duplicate the 1-channel mask into 3 channels so it matches the RGB image
    pred_mask_3d = np.repeat(pred_mask, 3, axis=-1)
    
    # MULTIPLY: This keeps original pixels where mask is 1, and turns background to 0 (Black)
    segmented_img = img_resized * pred_mask_3d
    
    # Convert back to BGR for saving
    segmented_img_bgr = cv2.cvtColor(segmented_img.astype(np.uint8), cv2.COLOR_RGB2BGR)
    
    # Save to the new folder
    out_path = os.path.join(OUT_DIR, img_name)
    cv2.imwrite(out_path, segmented_img_bgr)
    
    processed_count += 1
    if processed_count % 100 == 0:
        print(f"Processed {processed_count} / {len(image_names)} images...")

print(f"Success! {processed_count} segmented images saved to {OUT_DIR}")
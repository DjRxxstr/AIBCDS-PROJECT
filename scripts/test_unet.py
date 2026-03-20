import os
import random
import cv2
import numpy as np
import tensorflow as tf
import matplotlib.pyplot as plt

# --- LOCAL PATHS ---
IMG_DIR = "dataset/images" 
MODEL_PATH = "models/unet_model.keras"

IMG_SIZE = (256, 256)

# --- CUSTOM LOSS FUNCTIONS (Required to load the model) ---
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

# --- LOAD MODEL ---
print("Loading model...")
model = tf.keras.models.load_model(
    MODEL_PATH,
    custom_objects={
        "focal_dice_loss": focal_dice_loss,
        "focal_loss": focal_loss,
        "dice_loss": dice_loss
    }
)
print("Model loaded successfully!")

# --- PICK RANDOM IMAGE ---
image_names = [x for x in os.listdir(IMG_DIR) if x.endswith((".jpeg", ".jpg"))]
random_img_name = "IMG000001.jpeg"
img_path = os.path.join(IMG_DIR, random_img_name)

print(f"Testing on: {random_img_name}")

# --- PREPROCESS ---
img = cv2.imread(img_path)
img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
img_resized = cv2.resize(img, IMG_SIZE)
img_input = np.expand_dims(img_resized / 255.0, axis=0)

# --- PREDICT ---
pred_raw = model.predict(img_input, verbose=0)[0]
pred_mask = (pred_raw > 0.5).astype(np.uint8)
positive_pixels = pred_mask.sum()

# --- OVERLAY ---
overlay = img_resized.copy().astype(np.float32)
mask_2d = pred_mask[:, :, 0]
if positive_pixels > 0:
    overlay[mask_2d == 1, 0] = np.clip(overlay[mask_2d == 1, 0] * 0.4 + 255 * 0.6, 0, 255)
    overlay[mask_2d == 1, 1] = overlay[mask_2d == 1, 1] * 0.4
    overlay[mask_2d == 1, 2] = overlay[mask_2d == 1, 2] * 0.4
overlay = overlay.astype(np.uint8)

# --- PLOT ---
fig, axes = plt.subplots(1, 3, figsize=(14, 5))
axes[0].set_title("Original X-ray")
axes[0].imshow(img_resized)
axes[0].axis("off")

axes[1].set_title(f"Model Confidence (Max: {pred_raw.max():.3f})")
im = axes[1].imshow(pred_raw[:, :, 0], cmap="hot", vmin=0, vmax=1)
axes[1].axis("off")
plt.colorbar(im, ax=axes[1], fraction=0.046)

axes[2].set_title(f"Tumor Overlay ({positive_pixels} px)")
axes[2].imshow(overlay)
axes[2].axis("off")

plt.tight_layout()
plt.show()